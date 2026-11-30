"""Сводит каталог и новые таблицы агентов в merged.json без дублей.

python3 -I merge.py "<каталог.md>" <рабочая папка> > <рабочая папка>/merged.json

Известные строки — таблицы самого каталога (раздел «## Категория», колонки
Название | Адрес | Что там | Доступ | Статус). Новые — <рабочая папка>/sources_*.md с колонками
Категория | Название | Адрес | Что там | Доступ | Проверка.
Дубль — тот же адрес без схемы, www, хвостового «/» и регистра. Новая строка с сайта, который уже
есть в каталоге или в known_domains.txt, получает пометку «раздел известного сайта».
Новая категория — добавь её в ORDER (и в бриф агентам), иначе merge сообщит о ней в badcats.
"""
import datetime
import json
import os
import re
import sys
from urllib.parse import urlsplit

if len(sys.argv) < 3 or "-h" in sys.argv or "--help" in sys.argv:
    sys.exit(__doc__)
catalog, S = sys.argv[1], sys.argv[2]

ORDER = [
    "Архивы Беларуси", "Архивы России и других стран", "Путеводители и описи",
    "Местные органы власти", "Религиозные учреждения", "Музеи",
    "Библиотеки и электронные библиотеки", "Газеты и журналы",
    "Репозитории университетов и научных институтов",
    "Поисковые системы и агрегаторы", "Базы данных: Беларусь", "Базы данных: войны",
    "Базы данных: репрессии", "Кладбища и захоронения",
    "Карты и справочники населённых мест", "Деревья и ДНК", "Форумы",
    "Группы и каналы в соцсетях", "Краеведы и генеалоги", "Исследователи на заказ",
    "Облачные папки и полки",
]


def cells(line):
    c = [x.strip() for x in line.strip().strip("|").split("|")]
    return c


def catalog_rows(path):
    out, cat, in_table = [], None, False
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8"):
        if line.startswith("## "):
            cat, in_table = line[3:].strip(), False
            continue
        if line.startswith("| Название |"):
            in_table = True
            continue
        if not in_table or not line.startswith("|") or line.startswith("|---"):
            continue
        c = cells(line)
        if len(c) > 5:  # «|» внутри текста
            c = c[:2] + [" / ".join(c[2:-2])] + c[-2:]
        c += [""] * (5 - len(c))
        out.append(dict(cat=cat, name=c[0], url=c[1], what=c[2], access=c[3], status=c[4]))
    return out


def agent_rows(fn):
    out = []
    for line in open(os.path.join(S, fn), encoding="utf-8"):
        if not line.startswith("|") or line.startswith("|---") or "| Категория |" in line:
            continue
        c = cells(line)
        if len(c) > 6:
            c = c[:3] + [" / ".join(c[3:-2])] + c[-2:]
        c += [""] * (6 - len(c))
        out.append(dict(cat=c[0], name=c[1], url=c[2], what=c[3], access=c[4], check=c[5]))
    return out


def norm(u):
    m = re.search(r"https?://\S+", u)
    if not m:
        return u.strip().lower()
    p = urlsplit(m.group(0).rstrip(".,;"))
    host = p.netloc.lower().removeprefix("www.")
    return host + p.path.rstrip("/").lower() + (("?" + p.query) if p.query else "")


def host(u):
    return norm(u).split("/")[0]


known = catalog_rows(catalog)
seen = {norm(r["url"]) for r in known}
kn_hosts = {host(r["url"]) for r in known}
kd = os.path.join(S, "known_domains.txt")
if os.path.exists(kd):
    kn_hosts |= set(open(kd, encoding="utf-8").read().split())

today = datetime.date.today().strftime("%d.%m")
new, dup = [], []
for fn in sorted(f for f in os.listdir(S) if re.fullmatch(r"sources_\d+\.md", f)):
    for r in agent_rows(fn):
        n = norm(r["url"])
        if n in seen:
            dup.append((r["name"], r["url"], fn))
            continue
        seen.add(n)
        chk = r.pop("check")
        r["name"] = re.sub(r"\s*\(раздел известного сайта\)|;\s*раздел известного сайта(?=\))", "", r["name"])
        mark = "раздел известного сайта; " if host(r["url"]) in kn_hosts else ""
        r["status"] = f"новый {today}; {mark}проверка: {chk}"
        new.append(r)

allr = known + new
bad = sorted({r["cat"] for r in allr} - set(ORDER))
json.dump(dict(rows=allr, dup=dup, badcats=bad, order=ORDER + bad), sys.stdout, ensure_ascii=False, indent=0)
print(f"в каталоге={len(known)} новых={len(new)} дублей={len(dup)} неизвестные категории={bad}", file=sys.stderr)
