#!/bin/sh
# Показывает все задания распознавания: сколько кадров готово и идёт ли процесс.
JOBS="$HOME/Library/Caches/bulk-ocr/jobs"
[ -d "$JOBS" ] || { echo "заданий нет"; exit 0; }
if [ -f "$JOBS/queue.pid" ] && kill -0 "$(cat "$JOBS/queue.pid")" 2>/dev/null; then
  echo "очередь идёт, последнее: $(tail -1 "$JOBS/queue.log" 2>/dev/null)"
fi
for j in "$JOBS"/*.job; do
  [ -f "$j" ] || continue
  NAME="$(basename "$j" .job)"
  IN="$(sed -n 1p "$j")"; OUT="$(sed -n 2p "$j")"; TOTAL="$(sed -n 3p "$j")"; OPTS="$(sed -n 4p "$j")"
  ENGINE="$(sed -n 5p "$j")"  # tesseract — задание run.py (Windows, Linux или Tesseract на Mac)
  DONE=$(grep -o '^=== frame [0-9]*' "$OUT" 2>/dev/null | tail -1 | awk '{print $3}')
  PID="$JOBS/$NAME.pid"
  if [ -f "$PID" ] && kill -0 "$(cat "$PID")" 2>/dev/null; then STATE="идёт"
  elif [ "${DONE:-0}" -ge "$TOTAL" ]; then STATE="готово"
  elif [ "$ENGINE" = tesseract ]; then STATE="остановлено, продолжить: python3 run.py \"$IN\" \"$OUT\" $OPTS"
  else STATE="остановлено, продолжить: sh run.sh \"$IN\" \"$OUT\" $OPTS"; fi
  echo "$NAME: ${DONE:-0}/$TOTAL — $STATE"
done
