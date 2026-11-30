"""Проверяет, открываются ли адреса каталога отсюда. Каталог не меняет.

python3 -I check_urls.py "<каталог.md>" <рабочая папка>

Пишет <рабочая папка>/url_check.tsv (код, адрес, название) и печатает адреса с ошибкой.
Код 000 — соединение не установилось: у белорусских и российских госсайтов это обычно
ограничение сети, а не мёртвая страница, поэтому строку не удаляй, а помечай «не открылся отсюда».
403 и 429 — сайт не пускает скрипты; проверь в браузере.
"""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

if len(sys.argv) < 3 or "-h" in sys.argv or "--help" in sys.argv:
    sys.exit(__doc__)
catalog, S = sys.argv[1], sys.argv[2]
rows, in_table = [], False
for line in open(catalog, encoding="utf-8"):
    if line.startswith("#"):
        in_table = False
    elif line.startswith("| Название |"):
        in_table = True
    elif in_table and line.startswith("| "):  # только таблицы категорий, не «Приоритеты»
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        m = re.search(r"https?://[^\s,;)]+", c[1] if len(c) > 1 else "")
        if m:
            rows.append((m.group(0).rstrip("."), c[0]))


def code(u):
    r = subprocess.run(
        ["curl", "-s", "-L", "-o", "/dev/null", "--max-time", "20", "-w", "%{http_code}", u],
        capture_output=True, text=True,
    )
    return r.stdout.strip() or "000"


with ThreadPoolExecutor(12) as ex:
    codes = list(ex.map(code, [u for u, _ in rows]))

with open(f"{S}/url_check.tsv", "w", encoding="utf-8") as f:
    for (u, n), c in zip(rows, codes):
        f.write(f"{c}\t{u}\t{n}\n")
bad = [(c, u, n) for (u, n), c in zip(rows, codes) if not c.startswith(("2", "3"))]
print(f"проверено {len(rows)}, с ошибкой {len(bad)}")
for c, u, n in bad:
    print(c, u, "—", n[:60])
