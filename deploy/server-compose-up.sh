#!/usr/bin/env bash
set -euo pipefail
umask 077

env_file="deploy/.env.production"
compose_file="docker-compose.server.yml"
profile=""
image_archive=""

resolve_compose_cmd() {
  if docker compose version >/dev/null 2>&1; then
    echo "docker compose"
    return 0
  fi

  if command -v docker-compose >/dev/null 2>&1; then
    echo "docker-compose"
    return 0
  fi

  echo "Docker Compose is not available. Install 'docker compose' or 'docker-compose' first." >&2
  exit 1
}

export_compose_env() {
  local env_source="$1"
  local key value
  while IFS= read -r raw_line || [[ -n "${raw_line}" ]]; do
    raw_line="${raw_line%$'\r'}"
    [[ -z "${raw_line}" || "${raw_line}" =~ ^[[:space:]]*# ]] && continue
    [[ "${raw_line}" != *=* ]] && continue
    key="${raw_line%%=*}"
    value="${raw_line#*=}"
    key="${key#"${key%%[![:space:]]*}"}"
    key="${key%"${key##*[![:space:]]}"}"
    [[ ! "${key}" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] && continue
    if [[ ${#value} -ge 2 && "${value:0:1}" == "'" && "${value: -1}" == "'" ]]; then
      value="${value:1:${#value}-2}"
    elif [[ ${#value} -ge 2 && "${value:0:1}" == '"' && "${value: -1}" == '"' ]]; then
      value="${value:1:${#value}-2}"
    fi
    export "${key}=${value}"
  done <"${env_source}"

  # Second pass so ${REDIS_PASSWORD} in REDIS_URL expands regardless of line order.
  local redis_placeholder='${REDIS_PASSWORD}'
  if [[ "${REDIS_URL:-}" == *"${redis_placeholder}"* && -n "${REDIS_PASSWORD:-}" ]]; then
    export "REDIS_URL=${REDIS_URL%%"${redis_placeholder}"*}${REDIS_PASSWORD}${REDIS_URL#*"${redis_placeholder}"}"
  fi
}

ensure_runtime_permissions_if_root() {
  [[ "${EUID}" -eq 0 ]] || return 0
  local project="${COMPOSE_PROJECT_NAME:-algowiki}"
  local app_log_dir="${APP_LOG_DIR:-/srv/algowiki/storage/logs}"
  if [[ -d "$(dirname "${app_log_dir}")" || "${app_log_dir}" == /srv/algowiki/* ]]; then
    install -d -o 10001 -g adm -m 0750 "${app_log_dir}"
    find "${app_log_dir}" -maxdepth 1 -type f \( -name 'algowiki.log*' -o -name 'security.log*' \) -exec chown 10001:adm {} +
  fi

  local volume_suffix volume_name mountpoint
  for volume_suffix in media_data storage_data; do
    volume_name="${project}_${volume_suffix}"
    if ! docker volume inspect "${volume_name}" >/dev/null 2>&1; then
      continue
    fi
    mountpoint="$(docker volume inspect --format '{{ .Mountpoint }}' "${volume_name}" 2>/dev/null || true)"
    if [[ -n "${mountpoint}" && -d "${mountpoint}" && "${mountpoint}" == */_data ]]; then
      find "${mountpoint}" \( ! -uid 10001 -o ! -gid 10001 \) -exec chown 10001:10001 {} +
    fi
  done
}

prepare_legacy_env() {
  local env_source="$1"
  local compose_target="$2"

  legacy_compose_dir="$(cd "$(dirname "${compose_target}")" && pwd)"
  legacy_env_path="${legacy_compose_dir}/.env"
  legacy_env_backup=""

  if [[ -e "${legacy_env_path}" && ! -L "${legacy_env_path}" ]]; then
    legacy_env_backup="${legacy_env_path}.bak.$(date +%s)"
    mv "${legacy_env_path}" "${legacy_env_backup}"
  elif [[ -L "${legacy_env_path}" ]]; then
    rm -f "${legacy_env_path}"
  fi

  ln -s "$(realpath "${env_source}")" "${legacy_env_path}"
}

cleanup_legacy_env() {
  if [[ -n "${legacy_env_path:-}" ]]; then
    rm -f "${legacy_env_path}"
  fi

  if [[ -n "${legacy_env_backup:-}" && -f "${legacy_env_backup}" ]]; then
    mv "${legacy_env_backup}" "${legacy_env_path}"
  fi
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --env-file)
      env_file="$2"
      shift 2
      ;;
    --profile)
      profile="$2"
      shift 2
      ;;
    --image-archive)
      image_archive="$2"
      shift 2
      ;;
    *)
      echo "Usage: $0 [--env-file path] [--profile local-db] [--image-archive path]" >&2
      exit 1
      ;;
  esac
done

if [[ ! -f "${env_file}" ]]; then
  echo "Environment file not found: ${env_file}" >&2
  exit 1
fi

export_compose_env "${env_file}"
export APP_ENV_FILE="${APP_ENV_FILE:-${env_file}}"

if [[ -n "${image_archive}" ]]; then
  docker load -i "${image_archive}"
fi

compose_runner="$(resolve_compose_cmd)"

if [[ "${compose_runner}" == "docker compose" ]]; then
  compose_cmd=(docker compose --env-file "${env_file}" -f "${compose_file}")
else
  prepare_legacy_env "${env_file}" "${compose_file}"
  trap cleanup_legacy_env EXIT
  compose_cmd=(docker-compose -f "${compose_file}")
fi

if [[ -n "${profile}" ]]; then
  compose_cmd+=(--profile "${profile}")
fi

ensure_runtime_permissions_if_root

"${compose_cmd[@]}" config >/dev/null
"${compose_cmd[@]}" up -d --no-build
"${compose_cmd[@]}" ps
