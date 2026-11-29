#!/usr/bin/env bash

set -Eeuo pipefail
umask 077

PROJECT_DIR="/srv/algowiki"
DEPLOY_GROUP="algowiki-deploy"
TEST_USER="algowiki-deploy-test"
PRODUCTION_USER="algowiki-deploy-production"
LEGACY_USER="algowiki-deploy"
TEST_PUBLIC_KEY_FILE=""
PRODUCTION_PUBLIC_KEY_FILE=""
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
  cat >&2 <<'EOF'
Usage: server-install-ci-deploy.sh \
  --test-public-key-file /path/to/test-key.pub \
  --production-public-key-file /path/to/production-key.pub
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --test-public-key-file)
      TEST_PUBLIC_KEY_FILE="${2:-}"
      shift 2
      ;;
    --production-public-key-file)
      PRODUCTION_PUBLIC_KEY_FILE="${2:-}"
      shift 2
      ;;
    *)
      usage
      exit 2
      ;;
  esac
done

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run this installer as root." >&2
  exit 1
fi
if [[ -z "$TEST_PUBLIC_KEY_FILE" || ! -f "$TEST_PUBLIC_KEY_FILE" ]]; then
  usage
  exit 2
fi
if [[ -z "$PRODUCTION_PUBLIC_KEY_FILE" || ! -f "$PRODUCTION_PUBLIC_KEY_FILE" ]]; then
  usage
  exit 2
fi
if [[ ! -f "${SCRIPT_DIR}/server-ci-deploy.sh" || ! -f "${SCRIPT_DIR}/server-ci-ssh-dispatch.sh" || ! -f "${SCRIPT_DIR}/server-db-backup.sh" ]]; then
  echo "Run the installer from the repository deploy directory." >&2
  exit 1
fi

read_public_key() {
  local file="$1"
  local -a key_lines
  local key_type
  local key_blob
  mapfile -t key_lines <"$file"
  if [[ ${#key_lines[@]} -ne 1 || ! "${key_lines[0]}" =~ ^ssh-ed25519[[:space:]]+[A-Za-z0-9+/=]+([[:space:]].*)?$ ]]; then
    echo "Public key files must contain exactly one Ed25519 public key: $file" >&2
    return 1
  fi
  read -r key_type key_blob _ <<<"${key_lines[0]}"
  printf '%s %s' "$key_type" "$key_blob"
}

test_public_key="$(read_public_key "$TEST_PUBLIC_KEY_FILE")"
production_public_key="$(read_public_key "$PRODUCTION_PUBLIC_KEY_FILE")"
if [[ "$test_public_key" == "$production_public_key" ]]; then
  echo "Test and production must use different SSH keys." >&2
  exit 1
fi

if ! getent group "$DEPLOY_GROUP" >/dev/null; then
  groupadd --system "$DEPLOY_GROUP"
fi

for existing_user in "$TEST_USER" "$PRODUCTION_USER"; do
  if id "$existing_user" >/dev/null 2>&1 && id -nG "$existing_user" | tr ' ' '\n' | grep -Fxq docker; then
    echo "Refusing unsafe existing account: $existing_user belongs to the docker group." >&2
    exit 1
  fi
done

configure_deploy_user() {
  local user="$1"
  local public_key="$2"
  local environment="$3"
  local home="/home/${user}"
  local key_temp

  if ! id "$user" >/dev/null 2>&1; then
    useradd \
      --system \
      --gid "$DEPLOY_GROUP" \
      --home-dir "$home" \
      --create-home \
      --shell /bin/bash \
      "$user"
  fi
  usermod --lock --shell /bin/bash "$user"
  install -d -o root -g "$DEPLOY_GROUP" -m 0750 "$home" "${home}/.ssh"
  key_temp="$(mktemp)"
  printf 'command="/usr/local/sbin/algowiki-ci-ssh-dispatch %s",restrict %s\n' "$environment" "$public_key" >"$key_temp"
  install -o root -g "$DEPLOY_GROUP" -m 0640 "$key_temp" "${home}/.ssh/authorized_keys"
  rm -f -- "$key_temp"
}

install -o root -g "$DEPLOY_GROUP" -m 0750 \
  "${SCRIPT_DIR}/server-ci-deploy.sh" \
  /usr/local/sbin/algowiki-ci-deploy
install -o root -g root -m 0750 \
  "${SCRIPT_DIR}/server-db-backup.sh" \
  /usr/local/sbin/algowiki-db-backup
install -o root -g root -m 0755 \
  "${SCRIPT_DIR}/server-ci-ssh-dispatch.sh" \
  /usr/local/sbin/algowiki-ci-ssh-dispatch

install_fixed_wrapper() {
  local environment="$1"
  local destination="/usr/local/sbin/algowiki-ci-deploy-${environment}"
  local wrapper_temp
  wrapper_temp="$(mktemp)"
  {
    printf '%s\n' '#!/usr/bin/env bash'
    printf '%s\n' 'set -Eeuo pipefail'
    printf 'exec /usr/local/sbin/algowiki-ci-deploy "$@" --environment %q\n' "$environment"
  } >"$wrapper_temp"
  install -o root -g root -m 0755 "$wrapper_temp" "$destination"
  rm -f -- "$wrapper_temp"
}

install_fixed_wrapper test
install_fixed_wrapper production

configure_deploy_user "$TEST_USER" "$test_public_key" test
configure_deploy_user "$PRODUCTION_USER" "$production_public_key" production

install_sudo_rule() {
  local user="$1"
  local environment="$2"
  local sudoers_temp
  local destination="/etc/sudoers.d/algowiki-ci-deploy-${environment}"
  sudoers_temp="$(mktemp)"
  printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/algowiki-ci-deploy-%s\n' "$user" "$environment" >"$sudoers_temp"
  visudo -cf "$sudoers_temp" >/dev/null
  install -o root -g root -m 0440 "$sudoers_temp" "$destination"
  rm -f -- "$sudoers_temp"
}

install_sudo_rule "$TEST_USER" test
install_sudo_rule "$PRODUCTION_USER" production

# Remove the superseded shared CI identity so test credentials can never select production.
if id "$LEGACY_USER" >/dev/null 2>&1; then
  usermod --lock --shell /usr/sbin/nologin "$LEGACY_USER"
  rm -f -- "/home/${LEGACY_USER}/.ssh/authorized_keys"
fi
rm -f -- /etc/sudoers.d/algowiki-ci-deploy

install -d -o root -g "$DEPLOY_GROUP" -m 0750 "$PROJECT_DIR" "${PROJECT_DIR}/deploy"
chown root:"$DEPLOY_GROUP" "${PROJECT_DIR}/docker-compose.server.yml"
chmod 0640 "${PROJECT_DIR}/docker-compose.server.yml"

ensure_env_value() {
  local file="$1"
  local key="$2"
  local value="$3"
  if [[ -f "$file" ]] && ! grep -Eq "^[[:space:]]*${key}[[:space:]]*=" "$file"; then
    printf '\n%s=%s\n' "$key" "$value" >>"$file"
  fi
}

generate_secret_hex() {
  if command -v python3 >/dev/null 2>&1; then
    python3 -c 'import secrets; print(secrets.token_hex(24))'
  elif command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 24
  else
    od -An -N24 -tx1 /dev/urandom | tr -d ' \n'
    printf '\n'
  fi
}

ensure_redis_auth_env() {
  local file="$1"
  local db_index="$2"
  local expected_url="redis://:\${REDIS_PASSWORD}@redis:6379/${db_index}"
  local legacy_url="redis://redis:6379/${db_index}"
  local current_password=""
  local current_url=""
  local target_url=""
  local staged_file=""

  [[ -f "$file" ]] || return 0

  current_password="$(sed -n -E 's/^[[:space:]]*REDIS_PASSWORD[[:space:]]*=[[:space:]]*(.*)[[:space:]]*$/\1/p' "$file" | tail -n 1)"
  current_password="${current_password%$'\r'}"
  if [[ ${#current_password} -ge 2 && "${current_password:0:1}" == '"' && "${current_password: -1}" == '"' ]]; then
    current_password="${current_password:1:${#current_password}-2}"
  elif [[ ${#current_password} -ge 2 && "${current_password:0:1}" == "'" && "${current_password: -1}" == "'" ]]; then
    current_password="${current_password:1:${#current_password}-2}"
  fi
  if [[ -z "$current_password" ]]; then
    current_password="$(generate_secret_hex)"
  fi

  current_url="$(sed -n -E 's/^[[:space:]]*REDIS_URL[[:space:]]*=[[:space:]]*(.*)[[:space:]]*$/\1/p' "$file" | tail -n 1)"
  current_url="${current_url%$'\r'}"
  if [[ ${#current_url} -ge 2 && "${current_url:0:1}" == '"' && "${current_url: -1}" == '"' ]]; then
    current_url="${current_url:1:${#current_url}-2}"
  elif [[ ${#current_url} -ge 2 && "${current_url:0:1}" == "'" && "${current_url: -1}" == "'" ]]; then
    current_url="${current_url:1:${#current_url}-2}"
  fi
  if [[ -z "$current_url" || "$current_url" == "$legacy_url" ]]; then
    target_url="$expected_url"
  else
    target_url="$current_url"
  fi

  # Rewrite atomically so REDIS_PASSWORD is always defined BEFORE REDIS_URL,
  # matching Docker Compose's sequential top-to-bottom --env-file interpolation.
  staged_file="$(mktemp "${file}.tmp.XXXXXX")"
  AWK_PASS="$current_password" AWK_URL="$target_url" awk '
    BEGIN {
      emitted = 0
      pass = ENVIRON["AWK_PASS"]
      url = ENVIRON["AWK_URL"]
    }
    /^[[:space:]]*REDIS_PASSWORD[[:space:]]*=/ {
      next
    }
    /^[[:space:]]*REDIS_URL[[:space:]]*=/ {
      if (!emitted) {
        print "REDIS_PASSWORD=" pass
        print "REDIS_URL=" url
        emitted = 1
      }
      next
    }
    { print }
    END {
      if (!emitted) {
        print "REDIS_PASSWORD=" pass
        print "REDIS_URL=" url
      }
    }
  ' "$file" >"$staged_file"
  chown root:root "$staged_file"
  chmod 0600 "$staged_file"
  mv -f -- "$staged_file" "$file"
}

ensure_docker_volume_ownership() {
  local volume_name="$1"
  local mountpoint=""

  command -v docker >/dev/null 2>&1 || return 0
  if ! docker volume inspect "$volume_name" >/dev/null 2>&1; then
    return 0
  fi

  mountpoint="$(docker volume inspect --format '{{ .Mountpoint }}' "$volume_name" 2>/dev/null || true)"
  if [[ -n "$mountpoint" && -d "$mountpoint" && "$mountpoint" == */_data ]]; then
    find "$mountpoint" \( ! -uid 10001 -o ! -gid 10001 \) -exec chown 10001:10001 {} +
  fi
}

production_env="${PROJECT_DIR}/deploy/.env.production"
ensure_env_value "$production_env" APP_LOG_DIR /srv/algowiki/storage/logs
ensure_env_value "$production_env" DJANGO_LOG_DIR /app/storage/logs
ensure_env_value "$production_env" REDIS_IMAGE ghcr.io/nullresot/algowiki-redis@sha256:ff02b58f971e7d7d156a1267e283fcbbeee91773b6aa36c49dac28ecfe28eadf
ensure_redis_auth_env "$production_env" 0
ensure_env_value "$production_env" REDIS_MAXMEMORY 96mb
ensure_env_value "$production_env" REDIS_MEMORY_LIMIT 128m
ensure_env_value "$production_env" REDIS_CPU_LIMIT 0.15
ensure_env_value "$production_env" REDIS_PIDS_LIMIT 64
ensure_env_value "$production_env" WEB_MEMORY_LIMIT 768m
ensure_env_value "$production_env" WEB_CPU_LIMIT 1.25
ensure_env_value "$production_env" WEB_PIDS_LIMIT 256
ensure_env_value "$production_env" WORKER_MEMORY_LIMIT 256m
ensure_env_value "$production_env" WORKER_CPU_LIMIT 0.35
ensure_env_value "$production_env" WORKER_PIDS_LIMIT 128

test_env="${PROJECT_DIR}/deploy/.env.test"
ensure_env_value "$test_env" APP_LOG_DIR /srv/algowiki/storage/logs/test
ensure_env_value "$test_env" DJANGO_LOG_DIR /app/storage/logs
ensure_env_value "$test_env" REDIS_IMAGE ghcr.io/nullresot/algowiki-redis@sha256:ff02b58f971e7d7d156a1267e283fcbbeee91773b6aa36c49dac28ecfe28eadf
ensure_redis_auth_env "$test_env" 1
ensure_env_value "$test_env" REDIS_MAXMEMORY 64mb
ensure_env_value "$test_env" REDIS_MEMORY_LIMIT 96m
ensure_env_value "$test_env" REDIS_CPU_LIMIT 0.10
ensure_env_value "$test_env" REDIS_PIDS_LIMIT 64
ensure_env_value "$test_env" WEB_MEMORY_LIMIT 512m
ensure_env_value "$test_env" WEB_CPU_LIMIT 0.50
ensure_env_value "$test_env" WEB_PIDS_LIMIT 192
ensure_env_value "$test_env" WORKER_MEMORY_LIMIT 192m
ensure_env_value "$test_env" WORKER_CPU_LIMIT 0.20
ensure_env_value "$test_env" WORKER_PIDS_LIMIT 96

find "${PROJECT_DIR}/deploy" -maxdepth 1 -type f ! -name '.env*' -exec chown root:"$DEPLOY_GROUP" {} +
find "${PROJECT_DIR}/deploy" -maxdepth 1 -type f ! -name '.env*' -name '*.sh' -exec chmod 0750 {} +
find "${PROJECT_DIR}/deploy" -maxdepth 1 -type f ! -name '.env*' ! -name '*.sh' -exec chmod 0640 {} +
find "${PROJECT_DIR}/deploy" -maxdepth 1 -type f -name '.env*' -exec chown root:root {} +
find "${PROJECT_DIR}/deploy" -maxdepth 1 -type f -name '.env*' -exec chmod 0600 {} +
install -d -o root -g root -m 0700 /run/algowiki /var/lib/algowiki/deployments /var/backups/algowiki/db
install -d -o root -g adm -m 0750 "${PROJECT_DIR}/storage"
install -d -o 10001 -g adm -m 0750 "${PROJECT_DIR}/storage/logs" "${PROJECT_DIR}/storage/logs/test"
find "${PROJECT_DIR}/storage/logs" -maxdepth 2 -type f \( -name 'algowiki.log*' -o -name 'security.log*' \) -exec chown 10001:adm {} +

for project_volume in \
  algowiki_media_data \
  algowiki_storage_data \
  algowiki_test_media_data \
  algowiki_test_storage_data; do
  ensure_docker_volume_ownership "$project_volume"
done

for deploy_user in "$TEST_USER" "$PRODUCTION_USER"; do
  if id -nG "$deploy_user" | tr ' ' '\n' | grep -Fxq docker; then
    echo "Refusing unsafe configuration: $deploy_user must not belong to the docker group." >&2
    exit 1
  fi
done

echo "Installed environment-separated CI deployment identities for test and production."
