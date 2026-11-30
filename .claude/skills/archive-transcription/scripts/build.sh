#!/bin/sh
# Собирает prepare и crop в папку для бинарников (по умолчанию $TMPDIR/archive-transcription-bin)
# и печатает её путь. Повторный запуск ничего не пересобирает, если исходники не менялись.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
BIN="${1:-${TMPDIR:-/tmp}/archive-transcription-bin}"
mkdir -p "$BIN"
for t in prepare crop; do
  if [ ! -x "$BIN/$t" ] || [ "$HERE/$t.swift" -nt "$BIN/$t" ]; then
    swiftc -O "$HERE/$t.swift" -o "$BIN/$t" 2>&1 | grep -v "warning:" || true
  fi
done
echo "$BIN"
