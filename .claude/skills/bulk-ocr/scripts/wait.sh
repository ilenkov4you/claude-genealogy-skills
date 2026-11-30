#!/bin/sh
# Ждёт, пока закончатся все задания распознавания, и печатает итог.
# Запускай через Bash с run_in_background: Claude получит уведомление, когда всё готово.
# Если Claude перезапустится, ожидание пропадёт, а само распознавание продолжится.
HERE="$(cd "$(dirname "$0")" && pwd)"
JOBS="$HOME/Library/Caches/bulk-ocr/jobs"
while :; do
  BUSY=0
  for p in "$JOBS"/*.pid; do
    [ -f "$p" ] && kill -0 "$(cat "$p")" 2>/dev/null && BUSY=1
  done
  [ $BUSY -eq 0 ] && break
  sleep 30
done
sh "$HERE/status.sh"
