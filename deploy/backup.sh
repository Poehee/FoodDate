#!/bin/sh
# Runs in the backup container: a backup at start, then every 24 hours, kept 30 days.
set -eu
mkdir -p /backups
while true; do
  file="/backups/fooddate-$(date +%Y-%m-%d_%H%M).dump"
  if pg_dump --format=custom --file="$file.partial"; then
    mv "$file.partial" "$file"
    echo "Backup written: $(basename "$file") ($(du -h "$file" | cut -f1))"
  else
    rm -f "$file.partial"
    echo "Backup FAILED" >&2
  fi
  find /backups -name 'fooddate-*.dump' -mtime +30 -delete
  sleep 86400
done
