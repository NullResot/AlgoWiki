#!/usr/bin/env bash
set -euo pipefail

env_file="deploy/.env.production"
compose_file="docker-compose.server.yml"
project=""
command_args=()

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

usage() {
  cat <<'EOF'
Usage:
  ./deploy/server-manage.sh [--env-file path] -- <command...>

Example:
  ./deploy/server-manage.sh --env-file deploy/.env.test -- python manage.py purge_expired_media --limit 1000
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --env-file)
      env_file="$2"
      shift 2
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    --)
      shift
      command_args=("$@")
      break
      ;;
    *)
      usage >&2
      exit 1
      ;;
  esac
done

if [[ ${#command_args[@]} -eq 0 ]]; then
  usage >&2
  exit 1
fi

if [[ ! -f "${env_file}" ]]; then
  echo "Environment file not found: ${env_file}" >&2
  exit 1
fi

project="$(get_env_value "COMPOSE_PROJECT_NAME" "${env_file}" || true)"
project="${project:-algowiki}"

compose_runner="$(resolve_compose_cmd)"

echo "Compose project: ${project}"
printf 'Command:'
printf ' %q' "${command_args[@]}"
printf '\n'

if [[ "${compose_runner}" == "docker compose" ]]; then
  docker compose -p "${project}" --env-file "${env_file}" -f "${compose_file}" exec -T web "${command_args[@]}"
else
  docker-compose -p "${project}" -f "${compose_file}" exec -T web "${command_args[@]}"
fi
