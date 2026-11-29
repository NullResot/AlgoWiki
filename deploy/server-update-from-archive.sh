#!/usr/bin/env bash
set -euo pipefail
umask 077

env_file="deploy/.env.production"
archive=""
image=""
release=""
cleanup_archive="0"

usage() {
  cat <<'EOF'
Usage:
  ./deploy/server-update-from-archive.sh --archive path [--env-file path] [--image ref] [--release value] [--cleanup-archive]

Examples:
  ./deploy/server-update-from-archive.sh --archive /root/algowiki-web-quick-52ac8d2.tar --image algowiki-web:quick-52ac8d2 --release archive-52ac8d2
  ./deploy/server-update-from-archive.sh --archive /root/algowiki-web-quick-52ac8d2.tar --image algowiki-web:quick-52ac8d2 --cleanup-archive

Notes:
  - The script loads a prebuilt image archive on the server, updates APP_IMAGE, then recreates the web container.
  - The script removes the old web container for the configured Compose project before compose up to avoid the docker-compose v1 ContainerConfig recreate bug.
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

remove_old_web_container() {
  local project="$1"
  local containers

  containers="$(docker ps -a \
    --filter "label=com.docker.compose.project=${project}" \
    --filter "label=com.docker.compose.service=web" \
    --format '{{.Names}}' || true)"

  if [[ -z "${containers}" ]]; then
    containers="$(
      docker ps -a --format '{{.Names}}' | while read -r container_name; do
        if [[ "${container_name}" == "${project}_web_1" || "${container_name}" == "${project}-web-1" ]]; then
          printf '%s\n' "${container_name}"
        fi
      done
    )"
  fi

  if [[ -n "${containers}" ]]; then
    printf '%s\n' "${containers}" | xargs -r docker rm -f
  fi
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --env-file)
      env_file="$2"
      shift 2
      ;;
    --archive)
      archive="$2"
      shift 2
      ;;
    --image)
      image="$2"
      shift 2
      ;;
    --release)
      release="$2"
      shift 2
      ;;
    --cleanup-archive)
      cleanup_archive="1"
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

if [[ ! -f "${env_file}" ]]; then
  echo "Environment file not found: ${env_file}" >&2
  exit 1
fi

if [[ -z "${archive}" ]]; then
  echo "Archive path is required. Provide --archive <path>." >&2
  exit 1
fi

if [[ ! -f "${archive}" ]]; then
  echo "Archive file not found: ${archive}" >&2
  exit 1
fi

if [[ -z "${image}" ]]; then
  image="$(get_env_value "APP_IMAGE" "${env_file}" || true)"
fi

if [[ -z "${image}" ]]; then
  echo "APP_IMAGE is empty. Provide --image or set APP_IMAGE in ${env_file}." >&2
  exit 1
fi

backup_path="${env_file}.bak.$(date +%Y%m%d-%H%M%S)"
install -m 0600 "${env_file}" "${backup_path}"
configured_compose_project="$(get_env_value "COMPOSE_PROJECT_NAME" "${env_file}" || true)"
configured_compose_project="${configured_compose_project:-algowiki}"

set_env_value "APP_IMAGE" "${image}" "${env_file}"
if [[ -n "${release}" ]]; then
  set_env_value "ALGOWIKI_RELEASE" "${release}" "${env_file}"
fi

echo "Using env file: ${env_file}"
echo "Backup saved to: ${backup_path}"
echo "Compose project: ${configured_compose_project}"
echo "Loading archive: ${archive}"
echo "Target image: ${image}"

docker load -i "${archive}"
docker image inspect "${image}" >/dev/null

remove_old_web_container "${configured_compose_project}"

"$(dirname "$0")/server-compose-up.sh" --env-file "${env_file}"

if [[ "${cleanup_archive}" == "1" ]]; then
  rm -f "${archive}"
fi

app_port="$(get_env_value "APP_PORT" "${env_file}" || true)"
app_port="${app_port:-8001}"

echo "Health check:"
curl -fsS -H 'X-Forwarded-Proto: https' "http://127.0.0.1:${app_port}/api/health/"
printf '\n'
