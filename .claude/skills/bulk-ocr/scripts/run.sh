#!/bin/sh
# Запускает распознавание в фоне, отвязанным от Claude: переживает перезапуск приложения
# и не даёт Mac уснуть (caffeinate), пока идёт работа. Если выходной файл уже есть,
# продолжает с последнего кадра (его распознаёт заново: он мог записаться не полностью).
#
#   sh run.sh <файл.pdf|папка> <выход.txt> [опции ocr: --lang, --size, --to, --force-ocr]
#
# Бинарник, журналы и pid лежат в ~/Library/Caches/bulk-ocr.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
CACHE="$HOME/Library/Caches/bulk-ocr"
BIN="$CACHE/bin/ocr"
JOBS="$CACHE/jobs"
mkdir -p "$CACHE/bin" "$JOBS"
if [ ! -x "$BIN" ] || [ "$HERE/ocr.swift" -nt "$BIN" ]; then
  swiftc -O "$HERE/ocr.swift" -o "$BIN" 2>&1 | grep -v "warning:" || true
fi

IN="$1"; OUT="$2"; shift 2
[ -e "$IN" ] || { echo "нет входного файла: $IN"; exit 1; }
mkdir -p "$(dirname "$OUT")"
NAME="$(basename "$OUT" .txt)"
PID="$JOBS/$NAME.pid"
if [ -f "$PID" ] && kill -0 "$(cat "$PID")" 2>/dev/null; then
  echo "уже идёт: $NAME (pid $(cat "$PID"))"; exit 0
fi

FROM=1
if [ -s "$OUT" ]; then
  LAST=$(grep -o '^=== frame [0-9]*' "$OUT" | tail -1 | awk '{print $3}')
  if [ -n "$LAST" ]; then
    LINE=$(grep -nE "^=== frame $LAST( |\$)" "$OUT" | tail -1 | cut -d: -f1)
    head -n $((LINE - 1)) "$OUT" > "$OUT.tmp" && mv "$OUT.tmp" "$OUT"
    FROM=$LAST
  fi
fi
TOTAL=$("$BIN" --count "$IN")
TO=$(printf '%s\n' "$@" | grep -A1 -x -- '--to' | tail -1)
case "$TO" in ''|*[!0-9]*) ;; *) [ "$TO" -lt "$TOTAL" ] && TOTAL=$TO ;; esac
if [ "$FROM" -gt "$TOTAL" ]; then echo "готово: $NAME ($TOTAL кадров)"; exit 0; fi

printf '%s\n%s\n%s\n%s\n' "$IN" "$OUT" "$TOTAL" "$*" > "$JOBS/$NAME.job"
# setsid отвязывает процесс от сессии Claude, nohup — от закрытия терминала.
nohup perl -MPOSIX -e 'POSIX::setsid(); exec @ARGV' \
  caffeinate -i "$BIN" "$IN" "$OUT" --from "$FROM" "$@" > "$JOBS/$NAME.log" 2>&1 < /dev/null &
echo $! > "$PID"
echo "запущено: $NAME, кадры $FROM–$TOTAL (pid $!)"
