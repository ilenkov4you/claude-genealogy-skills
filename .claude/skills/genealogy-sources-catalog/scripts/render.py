"""Перерисовывает таблицы каталога из merged.json.

python3 -I render.py <рабочая папка>/merged.json "<каталог.md>"

Меняет всё от первого раздела-категории до «## Чего не нашли»; вступление, «Чего не нашли»
и «Что дальше» пишутся руками и остаются как есть. Если каталога ещё нет, создаёт его
с заготовками этих разделов.
"""
import json
import os
import sys

if len(sys.argv) < 3 or "-h" in sys.argv or "--help" in sys.argv:
    sys.exit(__doc__)
d = json.load(open(sys.argv[1], encoding="utf-8"))
path = sys.argv[2]
esc = lambda s: s.replace("|", "/")

by = {}
for r in d["rows"]:
    by.setdefault(r["cat"], []).append(r)
L = []
for c in d["order"]:
    if c not in by:
        continue
    L += [f"## {c}", "", "| Название | Адрес | Что там | Доступ | Статус |", "|---|---|---|---|---|"]
    L += ["| " + " | ".join(esc(r[k]) for k in ("name", "url", "what", "access", "status")) + " |" for r in by[c]]
    L.append("")
tables = "\n".join(L) + "\n"  # пустая строка перед «## Чего не нашли»

if os.path.exists(path):
    t = open(path, encoding="utf-8").read()
    starts = [t.find(f"\n## {c}\n") for c in by if t.find(f"\n## {c}\n") >= 0]
    end = t.find("## Чего не нашли")
    if end < 0:
        t = t.rstrip("\n") + "\n\n## Чего не нашли\n\n## Что дальше\n"
        end = t.find("## Чего не нашли")
    first = min(starts) + 1 if starts else end
    t = t[:first] + tables + t[end:]
else:
    t = f"# Интернет-источники\n\n{tables}## Чего не нашли\n\n## Что дальше\n"
open(path, "w", encoding="utf-8").write(t)
print(len(d["rows"]), "строк в", len(by), "категориях")
