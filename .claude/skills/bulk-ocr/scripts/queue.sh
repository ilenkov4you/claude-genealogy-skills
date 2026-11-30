#!/bin/sh
# Очередь: по одному скачивает исходники и запускает распознавание (run.sh),
# держа одновременно не больше MAX заданий. Сама очередь тоже отвязана от Claude.
#
#   sh queue.sh <файл очереди> [MAX, по умолчанию 3]
#
# Строка файла очереди: ссылка|исходник|результат|опции ocr  (строки с # пропускаются).
# Ссылку можно оставить пустой, если исходник уже скачан. Повторный запуск продолжает
# недокачанное и недораспознанное.
HERE="$(cd "$(dirname "$0")" && pwd)"
JOBS="$HOME/Library/Caches/bulk-ocr/jobs"
mkdir -p "$JOBS"
if [ "$QUEUE_DETACHED" != 1 ]; then
  QUEUE_DETACHED=1 nohup perl -MPOSIX -e 'POSIX::setsid(); exec @ARGV' \
    sh "$0" "$@" > "$JOBS/queue.log" 2>&1 < /dev/null &
  echo $! > "$JOBS/queue.pid"
  echo "очередь запущена (pid $!), журнал: $JOBS/queue.log"
  exit 0
fi
MAX="${2:-3}"
running() {
  n=0
  for p in "$JOBS"/*.pid; do
    [ "$p" = "$JOBS/queue.pid" ] && continue
    [ -f "$p" ] && kill -0 "$(cat "$p")" 2>/dev/null && n=$((n + 1))
  done
  echo $n
}
grep -v '^#' "$1" | while IFS='|' read -r URL SRC OUT OPTS; do
  [ -n "$SRC" ] || continue
  if [ -n "$URL" ]; then
    mkdir -p "$(dirname "$SRC")"
    SIZE=$(curl -sIL -A "Mozilla/5.0" "$URL" < /dev/null | grep -i '^content-length' | tail -1 | tr -dc '0-9')
    for try in 1 2 3 4 5; do
      [ -n "$SIZE" ] && [ -f "$SRC" ] && [ "$(stat -f %z "$SRC")" = "$SIZE" ] && break
      curl -sL -C - -A "Mozilla/5.0" -o "$SRC" "$URL" < /dev/null
      sleep 10
    done
    echo "$(date '+%H:%M') скачано: $SRC ($(stat -f %z "$SRC") из ${SIZE:-?})"
  fi
  while [ "$(running)" -ge "$MAX" ]; do sleep 60; done
  # shellcheck disable=SC2086
  sh "$HERE/run.sh" "$SRC" "$OUT" $OPTS < /dev/null
  sleep 5
done
echo "$(date '+%H:%M') очередь пройдена"
rm -f "$JOBS/queue.pid"
