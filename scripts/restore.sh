#!/bin/sh
# Restore a backup into a database. Stops the app while restoring the real one.
#
#   scripts/restore.sh <backup.dump>                 restore over the real data
#   scripts/restore.sh <backup.dump> fooddate_check  restore into another database to inspect it
set -eu
file="${1:?Usage: scripts/restore.sh <backup.dump> [database]}"
database="${2:-fooddate}"
[ -f "$file" ] || { echo "No such file: $file" >&2; exit 1; }
cd "$(dirname "$0")/.."

if [ "$database" = "fooddate" ]; then
  printf 'This replaces ALL current data with %s. Type "restore" to continue: ' "$(basename "$file")"
  read -r answer
  [ "$answer" = "restore" ] || { echo "Nothing changed."; exit 1; }
  docker compose --profile production stop web
fi

docker compose exec -T db sh -c 'createdb -U "$POSTGRES_USER" "$1" 2>/dev/null || true' _ "$database" </dev/null
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" --dbname "$1" --clean --if-exists --no-owner' _ "$database" < "$file"
echo "Restored $(basename "$file") into $database."

if [ "$database" = "fooddate" ]; then
  docker compose --profile production start web
fi
