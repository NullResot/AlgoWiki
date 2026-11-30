#!/usr/bin/env bash
set -euo pipefail
umask 077

template_env="deploy/env.test.example"
production_env="deploy/.env.production"
test_env="deploy/.env.test"
test_domain="${ALGOWIKI_TEST_DOMAIN:-test.example.com}"
test_port="8002"
test_db_name="algowiki_test"
test_image_repository="${ALGOWIKI_TEST_IMAGE_REPOSITORY:-ghcr.io/example/algowiki-web}"
github_repository="${ALGOWIKI_GITHUB_REPOSITORY:-example/AlgoWiki}"
network_subnet="192.168.255.0/24"
create_db="0"
prepare_network="1"

usage() {
  cat <<'EOF'
Usage:
  ./deploy/server-prepare-test-env.sh [--template-env path] [--test-env path] [--domain test.example.com] [--port 8002] [--db-name algowiki_test] [--image-repo ref] [--github-repo owner/repo] [--network-subnet 192.168.255.0/24] [--skip-network] [--create-db]

Notes:
  - Creates the test env from a placeholder-only test template; production secrets are never copied.
  - Replace every <PLACEHOLDER> with credentials dedicated to the test environment.
  - The test environment uses an independent Compose project, port, Django hosts, release branch and database name.
  - The test environment image repository should be provided with --image-repo or ALGOWIKI_TEST_IMAGE_REPOSITORY.
  - By default it pre-creates the algowiki_test_default Docker network with a non-conflicting subnet.
  - --create-db runs CREATE DATABASE IF NOT EXISTS with the dedicated test DB credentials. It requires mysql client and DB_CREATE permission.
EOF
}

get_env_value() {
  local key="$1"
  local file="$2"
  local line

  line="$(grep -E "^${key}=" "${file}" | tail -n 1 || true)"
  if [[ -z "${line}" ]]; then
    return 1
  fi

  line="${line%$'\r'}"
  printf '%s\n' "${line#*=}"
}

set_env_value() {
  local key="$1"
  local value="$2"
  local file="$3"
  local staged_file

  if [[ ! "${key}" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
    echo "Invalid environment key: ${key}" >&2
    return 1
  fi
  if [[ "${value}" == *$'\n'* || "${value}" == *$'\r'* ]]; then
    echo "Environment value for ${key} must not contain newlines." >&2
    return 1
  fi

  staged_file="$(mktemp "${file}.tmp.XXXXXX")"
  AWK_KEY="${key}" AWK_VAL="${value}" awk '
    BEGIN { updated = 0; key = ENVIRON["AWK_KEY"]; val = ENVIRON["AWK_VAL"] }
    index($0, key "=") == 1 {
      if (!updated) { print key "=" val; updated = 1 }
      next
    }
    { print }
    END {
      if (!updated) print key "=" val
    }
  ' "${file}" >"${staged_file}"
  chmod 0600 "${staged_file}"
  mv -f -- "${staged_file}" "${file}"
}

assert_test_credentials_are_isolated() {
  local key test_value production_value
  local sensitive_keys=(
    DJANGO_SECRET_KEY
    AI_ASSISTANT_ENCRYPTION_KEY
    REDIS_PASSWORD
    DB_NAME
    DB_USER
    DB_PASSWORD
    EMAIL_HOST_PASSWORD
    TURNSTILE_SECRET_KEY
    GEETEST_CAPTCHA_KEY
    SUPERADMIN_PASSWORD
    ALIYUN_IMAGE_MODERATION_ACCESS_KEY_SECRET
    ALIYUN_IDVERIFY_ACCESS_KEY_SECRET
    ALIYUN_PNVS_ACCESS_KEY_SECRET
  )

  [[ -f "${production_env}" ]] || return 0
  for key in "${sensitive_keys[@]}"; do
    test_value="$(get_env_value "${key}" "${test_env}" || true)"
    production_value="$(get_env_value "${key}" "${production_env}" || true)"
    if [[ -n "${test_value}" && "${test_value}" == "${production_value}" ]]; then
      echo "Refusing to reuse production credential in test env: ${key}" >&2
      echo "Replace it in ${test_env} with a test-only value, then rerun." >&2
      exit 1
    fi
  done
}

prepare_test_network() {
  local network_name="algowiki_test_default"
  local existing_subnet

  if ! command -v docker >/dev/null 2>&1; then
    echo "docker is not available. Skipped Docker network preparation."
    return 0
  fi

  existing_subnet="$(docker network inspect "${network_name}" --format '{{range .IPAM.Config}}{{.Subnet}}{{end}}' 2>/dev/null || true)"
  if [[ -n "${existing_subnet}" ]]; then
    if [[ "${existing_subnet}" == "${network_subnet}" ]]; then
      echo "Docker network already exists: ${network_name} (${existing_subnet})"
    else
      echo "Docker network already exists: ${network_name} (${existing_subnet})" >&2
      echo "If the test container cannot reach RDS, remove the test container and recreate this network with ${network_subnet}." >&2
    fi
    return 0
  fi

  docker network create \
    --driver bridge \
    --subnet "${network_subnet}" \
    --label com.docker.compose.project=algowiki_test \
    --label com.docker.compose.network=default \
    "${network_name}" >/dev/null

  echo "Docker network created: ${network_name} (${network_subnet})"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --template-env)
      template_env="$2"
      shift 2
      ;;
    --test-env)
      test_env="$2"
      shift 2
      ;;
    --domain)
      test_domain="$2"
      shift 2
      ;;
    --port)
      test_port="$2"
      shift 2
      ;;
    --db-name)
      test_db_name="$2"
      shift 2
      ;;
    --image-repo)
      test_image_repository="$2"
      shift 2
      ;;
    --github-repo)
      github_repository="$2"
      shift 2
      ;;
    --network-subnet)
      network_subnet="$2"
      shift 2
      ;;
    --skip-network)
      prepare_network="0"
      shift
      ;;
    --create-db)
      create_db="1"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      usage >&2
      exit 1
      ;;
  esac
done

if [[ ! "${test_domain}" =~ ^[A-Za-z0-9.-]+$ ]]; then
  echo "Invalid test domain: ${test_domain}" >&2
  exit 1
fi
if [[ ! "${test_port}" =~ ^[0-9]+$ ]] || (( test_port < 1 || test_port > 65535 )); then
  echo "Invalid test port: ${test_port}" >&2
  exit 1
fi
if [[ ! "${test_db_name}" =~ ^[A-Za-z0-9_]+$ ]]; then
  echo "Invalid database name (must match ^[A-Za-z0-9_]+$): ${test_db_name}" >&2
  exit 1
fi
if [[ ! "${test_image_repository}" =~ ^[A-Za-z0-9._:/-]+$ ]]; then
  echo "Invalid image repository reference: ${test_image_repository}" >&2
  exit 1
fi
if [[ ! "${github_repository}" =~ ^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$ ]]; then
  echo "Invalid GitHub repository slug: ${github_repository}" >&2
  exit 1
fi

if [[ ! -f "${template_env}" ]]; then
  echo "Test env template not found: ${template_env}" >&2
  exit 1
fi

if [[ -f "${test_env}" ]]; then
  backup_path="${test_env}.bak.$(date +%Y%m%d-%H%M%S)"
  install -m 0600 "${test_env}" "${backup_path}"
  echo "Existing test env backup saved to: ${backup_path}"
  assert_test_credentials_are_isolated
else
  install -m 0600 "${template_env}" "${test_env}"
fi
chmod 0600 "${test_env}"

set_env_value "APP_ENV_FILE" "${test_env}" "${test_env}"
set_env_value "COMPOSE_PROJECT_NAME" "algowiki_test" "${test_env}"
set_env_value "APP_IMAGE" "${test_image_repository}:test" "${test_env}"
set_env_value "APP_IMAGE_REPOSITORY" "${test_image_repository}" "${test_env}"
set_env_value "GITHUB_REPOSITORY" "${github_repository}" "${test_env}"
set_env_value "GITHUB_BRANCH" "test" "${test_env}"
set_env_value "DEPLOY_SYNC_GITHUB_BRANCH" "1" "${test_env}"
set_env_value "DJANGO_ALLOWED_HOSTS" "${test_domain},127.0.0.1,localhost" "${test_env}"
set_env_value "DJANGO_CSRF_TRUSTED_ORIGINS" "https://${test_domain}" "${test_env}"
set_env_value "ALGOWIKI_RELEASE" "gh-test" "${test_env}"
set_env_value "APP_BIND" "127.0.0.1" "${test_env}"
set_env_value "APP_PORT" "${test_port}" "${test_env}"
set_env_value "DB_NAME" "${test_db_name}" "${test_env}"
set_env_value "SITE_NAME" "AlgoWiki Test" "${test_env}"
set_env_value "PUBLIC_SITE_URL" "https://${test_domain}" "${test_env}"
set_env_value "MEDIA_ROOT" "/srv/algowiki-test/media" "${test_env}"
set_env_value "FRONTEND_DIST_DIR" "/srv/algowiki-test/frontend/dist" "${test_env}"

ensure_redis_auth_env() {
  local file="$1"
  local expected_url='redis://:${REDIS_PASSWORD}@redis:6379/1'
  local legacy_url='redis://redis:6379/1'
  local current_password=""
  local current_url=""
  local target_url=""
  local staged_file=""

  current_password="$(get_env_value "REDIS_PASSWORD" "${file}" || true)"
  if [[ -z "${current_password}" ]]; then
    current_password="<TEST_REDIS_PASSWORD>"
  fi

  current_url="$(get_env_value "REDIS_URL" "${file}" || true)"
  if [[ -z "${current_url}" || "${current_url}" == "${legacy_url}" ]]; then
    target_url="${expected_url}"
  else
    target_url="${current_url}"
  fi

  # Always place REDIS_PASSWORD immediately before REDIS_URL so Docker Compose
  # sequential --env-file interpolation expands ${REDIS_PASSWORD} reliably.
  staged_file="$(mktemp "${file}.tmp.XXXXXX")"
  AWK_PASS="${current_password}" AWK_URL="${target_url}" awk '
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
  ' "${file}" >"${staged_file}"
  chmod 0600 "${staged_file}"
  mv -f -- "${staged_file}" "${file}"
}

ensure_redis_auth_env "${test_env}"

echo "Prepared ${test_env}"
echo "Domain: ${test_domain}"
echo "App port: ${test_port}"
echo "Database: ${test_db_name}"
echo "Image repository: ${test_image_repository}"

if [[ "${prepare_network}" == "1" ]]; then
  prepare_test_network
fi

if [[ "${create_db}" != "1" ]]; then
  exit 0
fi

if ! command -v mysql >/dev/null 2>&1; then
  echo "mysql client is not available. Install it or create database ${test_db_name} manually." >&2
  exit 1
fi

db_host="$(get_env_value "DB_HOST" "${test_env}")"
db_port="$(get_env_value "DB_PORT" "${test_env}" || true)"
db_port="${db_port:-3306}"
db_user="$(get_env_value "DB_USER" "${test_env}")"
db_password="$(get_env_value "DB_PASSWORD" "${test_env}")"
db_charset="$(get_env_value "DB_CHARSET" "${test_env}" || true)"
db_charset="${db_charset:-utf8mb4}"
db_ssl_ca="$(get_env_value "DB_SSL_CA" "${test_env}" || true)"

if [[ ! "${db_port}" =~ ^[0-9]+$ ]] || (( db_port < 1 || db_port > 65535 )); then
  echo "Invalid DB_PORT in ${test_env}: ${db_port}" >&2
  exit 1
fi
if [[ ! "${db_charset}" =~ ^[A-Za-z0-9_]+$ ]]; then
  echo "Invalid DB_CHARSET in ${test_env}: ${db_charset}" >&2
  exit 1
fi

mysql_args=(
  -h "${db_host}"
  -P "${db_port}"
  -u "${db_user}"
)
if [[ -n "${db_ssl_ca}" ]]; then
  mysql_args+=(--ssl-ca "${db_ssl_ca}")
fi

MYSQL_PWD="${db_password}" mysql "${mysql_args[@]}" \
  -e "CREATE DATABASE IF NOT EXISTS \`${test_db_name}\` CHARACTER SET ${db_charset} COLLATE ${db_charset}_unicode_ci;"

echo "Database is ready: ${test_db_name}"
