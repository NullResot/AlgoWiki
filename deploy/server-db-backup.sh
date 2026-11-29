#!/usr/bin/env bash

set -euo pipefail
umask 077

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROJECT_DIR="${ALGOWIKI_PROJECT_DIR:-$ROOT_DIR}"
ENV_FILE="deploy/.env.production"
BACKUP_DIR="/var/backups/algowiki/db"
RETENTION_DAYS=7
LOCK_DIR="${ALGOWIKI_LOCK_DIR:-/run/algowiki}"
LOCK_FILE="${LOCK_DIR}/db-backup.lock"
CLI_AGE_RECIPIENT=""
CLI_GPG_RECIPIENT=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --env-file)
      ENV_FILE="$2"
      shift 2
      ;;
    --backup-dir)
      BACKUP_DIR="$2"
      shift 2
      ;;
    --retention-days)
      RETENTION_DAYS="$2"
      shift 2
      ;;
    --age-recipient)
      CLI_AGE_RECIPIENT="$2"
      shift 2
      ;;
    --gpg-recipient)
      CLI_GPG_RECIPIENT="$2"
      shift 2
      ;;
    *)
      echo "Usage: $0 [--env-file path] [--backup-dir path] [--retention-days days] [--age-recipient key] [--gpg-recipient id]" >&2
      exit 1
      ;;
  esac
done

if [[ ! "$RETENTION_DAYS" =~ ^[0-9]+$ ]]; then
  echo "Invalid retention days: $RETENTION_DAYS" >&2
  exit 1
fi

cd "$PROJECT_DIR"

if ! command -v flock >/dev/null 2>&1; then
  echo "flock not found." >&2
  exit 1
fi
if [[ "${EUID}" -eq 0 ]]; then
  install -d -o root -g root -m 0700 "$LOCK_DIR"
else
  install -d -m 0700 "$LOCK_DIR"
fi
if [[ -L "$LOCK_FILE" ]]; then
  echo "Refusing symlink lock file: $LOCK_FILE" >&2
  exit 1
fi
exec 8>"$LOCK_FILE"
if ! flock -w 300 8; then
  echo "Timed out waiting for another database backup to finish." >&2
  exit 1
fi

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Env file not found: $ENV_FILE" >&2
  exit 1
fi

while IFS= read -r raw_line || [[ -n "$raw_line" ]]; do
  raw_line="${raw_line%$'\r'}"
  [[ -z "$raw_line" || "$raw_line" =~ ^[[:space:]]*# ]] && continue
  [[ "$raw_line" != *=* ]] && continue
  key="${raw_line%%=*}"
  value="${raw_line#*=}"
  key="${key#"${key%%[![:space:]]*}"}"
  key="${key%"${key##*[![:space:]]}"}"
  if [[ ! "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
    echo "Ignoring invalid environment key in ${ENV_FILE}: ${key}" >&2
    continue
  fi
  value="${value#"${value%%[![:space:]]*}"}"
  value="${value%"${value##*[![:space:]]}"}"
  if [[ ${#value} -ge 2 && "${value:0:1}" == "'" && "${value: -1}" == "'" ]]; then
    value="${value:1:${#value}-2}"
  elif [[ ${#value} -ge 2 && "${value:0:1}" == "\"" && "${value: -1}" == "\"" ]]; then
    value="${value:1:${#value}-2}"
  fi
  export "${key}=${value}"
done <"$ENV_FILE"

if [[ -n "$CLI_AGE_RECIPIENT" ]]; then
  BACKUP_AGE_RECIPIENT="$CLI_AGE_RECIPIENT"
fi
if [[ -n "$CLI_GPG_RECIPIENT" ]]; then
  BACKUP_GPG_RECIPIENT="$CLI_GPG_RECIPIENT"
fi

if [[ -n "${BACKUP_AGE_RECIPIENT:-}" && -n "${BACKUP_GPG_RECIPIENT:-}" ]]; then
  echo "Specify at most one of BACKUP_AGE_RECIPIENT or BACKUP_GPG_RECIPIENT." >&2
  exit 1
fi

install -d -m 700 "$BACKUP_DIR"

timestamp="$(date +%Y%m%d-%H%M%S-%N)"
backup_base="algowiki-db-${timestamp}"
temporary_file=""
temporary_encrypted=""
temporary_checksum=""

cleanup_temporary_files() {
  if [[ -n "$temporary_file" ]]; then
    rm -f -- "$temporary_file"
  fi
  if [[ -n "$temporary_encrypted" ]]; then
    rm -f -- "$temporary_encrypted"
  fi
  if [[ -n "$temporary_checksum" ]]; then
    rm -f -- "$temporary_checksum"
  fi
}
trap cleanup_temporary_files EXIT

case "${DB_ENGINE:-mysql}" in
  mysql)
    if ! command -v mysqldump >/dev/null 2>&1; then
      echo "mysqldump not found. Install default-mysql-client first." >&2
      exit 1
    fi

    output_file="${BACKUP_DIR}/${backup_base}.sql.gz"
    temporary_file="$(mktemp "${BACKUP_DIR}/.${backup_base}.XXXXXX.sql.gz")"
    dump_cmd=(
      mysqldump
      --single-transaction
      --quick
      --default-character-set="${DB_CHARSET:-utf8mb4}"
      --host="${DB_HOST:-127.0.0.1}"
      --port="${DB_PORT:-3306}"
      --user="${DB_USER:-root}"
    )

    if [[ -n "${DB_SSL_CA:-}" ]]; then
      dump_cmd+=("--ssl-ca=${DB_SSL_CA}")
    fi
    if [[ -n "${DB_SSL_CERT:-}" ]]; then
      dump_cmd+=("--ssl-cert=${DB_SSL_CERT}")
    fi
    if [[ -n "${DB_SSL_KEY:-}" ]]; then
      dump_cmd+=("--ssl-key=${DB_SSL_KEY}")
    fi

    export MYSQL_PWD="${DB_PASSWORD:-}"
    "${dump_cmd[@]}" "${DB_NAME:-algowiki}" | gzip -9 >"$temporary_file"
    unset MYSQL_PWD
    gzip -t "$temporary_file"
    ;;
  sqlite)
    sqlite_path="${SQLITE_NAME:-storage/db_live.sqlite3}"
    if [[ ! -f "$sqlite_path" ]]; then
      echo "SQLite database not found: $sqlite_path" >&2
      exit 1
    fi
    output_file="${BACKUP_DIR}/${backup_base}.sqlite3.gz"
    temporary_file="$(mktemp "${BACKUP_DIR}/.${backup_base}.XXXXXX.sqlite3.gz")"
    gzip -9 -c "$sqlite_path" >"$temporary_file"
    gzip -t "$temporary_file"
    ;;
  *)
    echo "Unsupported DB_ENGINE: ${DB_ENGINE}" >&2
    exit 1
    ;;
esac

if [[ -n "${BACKUP_AGE_RECIPIENT:-}" ]]; then
  if ! command -v age >/dev/null 2>&1; then
    echo "BACKUP_AGE_RECIPIENT is set, but 'age' is not installed." >&2
    exit 1
  fi
  output_file="${output_file}.age"
  temporary_encrypted="$(mktemp "${BACKUP_DIR}/.${backup_base}.XXXXXX.age")"
  chmod 0600 "$temporary_encrypted"
  age -r "${BACKUP_AGE_RECIPIENT}" -o "$temporary_encrypted" "$temporary_file"
  rm -f -- "$temporary_file"
  temporary_file="$temporary_encrypted"
  temporary_encrypted=""
elif [[ -n "${BACKUP_GPG_RECIPIENT:-}" ]]; then
  if ! command -v gpg >/dev/null 2>&1; then
    echo "BACKUP_GPG_RECIPIENT is set, but 'gpg' is not installed." >&2
    exit 1
  fi
  output_file="${output_file}.gpg"
  temporary_encrypted="$(mktemp "${BACKUP_DIR}/.${backup_base}.XXXXXX.gpg")"
  chmod 0600 "$temporary_encrypted"
  gpg --batch --yes --trust-model always --encrypt \
    --recipient "${BACKUP_GPG_RECIPIENT}" \
    --output "$temporary_encrypted" \
    "$temporary_file"
  rm -f -- "$temporary_file"
  temporary_file="$temporary_encrypted"
  temporary_encrypted=""
fi

temporary_checksum="$(mktemp "${BACKUP_DIR}/.${backup_base}.XXXXXX.sha256")"
checksum="$(sha256sum "$temporary_file" | awk '{ print $1 }')"
printf '%s  %s\n' "$checksum" "$(basename "$output_file")" >"$temporary_checksum"
chmod 0600 "$temporary_file" "$temporary_checksum"
mv -f -- "$temporary_file" "$output_file"
temporary_file=""
mv -f -- "$temporary_checksum" "${output_file}.sha256"
temporary_checksum=""

find "$BACKUP_DIR" -type f \( \
  -name "algowiki-db-*.sql.gz" \
  -o -name "algowiki-db-*.sql.gz.age" \
  -o -name "algowiki-db-*.sql.gz.gpg" \
  -o -name "algowiki-db-*.sqlite3.gz" \
  -o -name "algowiki-db-*.sqlite3.gz.age" \
  -o -name "algowiki-db-*.sqlite3.gz.gpg" \
  -o -name "algowiki-db-*.sha256" \
\) -mtime +"$RETENTION_DAYS" -delete

echo "Backup written to: $output_file"
echo "Checksum written to: ${output_file}.sha256"
