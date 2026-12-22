#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/srv/apps/rap_app/app}"
ENV_FILE="${ENV_FILE:-$APP_DIR/.env}"
BACKUP_ROOT="${BACKUP_ROOT:-/srv/backups/rap_app}"
MEDIA_ROOT_DEFAULT="/srv/apps/rap_app/shared/media"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"

require_command() {
  local cmd="$1"
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Erreur: la commande '$cmd' est introuvable." >&2
    exit 1
  fi
}

read_env() {
  local key="$1"
  local value
  value="$(grep -E "^${key}=" "$ENV_FILE" | tail -n 1 | cut -d= -f2- || true)"
  printf '%s' "$value"
}

require_command pg_dump
require_command tar
require_command gzip

if [ ! -f "$ENV_FILE" ]; then
  echo "Erreur: fichier .env introuvable: $ENV_FILE" >&2
  exit 1
fi

DB_NAME="$(read_env DB_NAME)"
DB_USER="$(read_env DB_USER)"
DB_PASSWORD="$(read_env DB_PASSWORD)"
DB_HOST="$(read_env DB_HOST)"
DB_PORT="$(read_env DB_PORT)"
MEDIA_ROOT="${MEDIA_ROOT:-$(read_env MEDIA_ROOT)}"

DB_HOST="${DB_HOST:-127.0.0.1}"
DB_PORT="${DB_PORT:-5432}"
MEDIA_ROOT="${MEDIA_ROOT:-$MEDIA_ROOT_DEFAULT}"

if [ -z "$DB_NAME" ] || [ -z "$DB_USER" ] || [ -z "$DB_PASSWORD" ]; then
  echo "Erreur: variables DB_NAME / DB_USER / DB_PASSWORD manquantes dans $ENV_FILE" >&2
  exit 1
fi

umask 077
[[ $(hostname) == srv781699 && $EUID != 0 ]] || exit 80
[[ "$BACKUP_ROOT" == /srv/backups/rap_app && "$DB_NAME" == rap_app_backend ]] || exit 81
safe_dir() {
  [[ -O "$1" && -d "$1" && ! -L "$1" && $(stat -c %a "$1") == 700 ]] || exit 82
}
safe_dir "$BACKUP_ROOT"
safe_dir "$BACKUP_ROOT/db"
safe_dir "$BACKUP_ROOT/media"
exec 8<"$BACKUP_ROOT"
flock -xn 8 || exit 83
DB_FILE="$BACKUP_ROOT/db/${DB_NAME}_${TIMESTAMP}.dump"
MEDIA_FILE="$BACKUP_ROOT/media/media_${TIMESTAMP}.tar.gz"

db=${DB_FILE##*/}
media=${MEDIA_FILE##*/}
for f in "$DB_FILE" "$MEDIA_FILE" "$DB_FILE.sha256"; do
  [[ ! -e "$f" && ! -L "$f" ]] || exit 85
done
work="$(mktemp -d "$BACKUP_ROOT/.pair.XXXXXXXX")"
trap 'rm -f -- "$work/$db" "$work/$media" "$work/$db.sha256"; rmdir -- "$work"' EXIT
echo "==> Backup PostgreSQL -> $DB_FILE"
PGPASSWORD="$DB_PASSWORD" pg_dump \
  --format=custom \
  --host="$DB_HOST" \
  --port="$DB_PORT" \
  --username="$DB_USER" \
  --file="$work/$db" \
  "$DB_NAME"

echo "==> Backup media -> $MEDIA_FILE"
tar -czf "$work/$media" -C "$MEDIA_ROOT" .

pg_restore --list "$work/$db" >/dev/null
tar -tzf "$work/$media" >/dev/null
(cd "$work" && sha256sum "$db" "$media" > "$db.sha256")
mv -T -- "$work/$db" "$DB_FILE"
mv -T -- "$work/$media" "$MEDIA_FILE"
mv -T -- "$work/$db.sha256" "$DB_FILE.sha256"
rmdir -- "$work"
trap - EXIT
/usr/bin/python3 -I -B /usr/local/libexec/rotation10.py pair "$TIMESTAMP"
echo "==> Backup termine"
echo "DB: $DB_FILE"
echo "MEDIA: $MEDIA_FILE"
