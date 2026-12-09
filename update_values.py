#!/usr/bin/env python3
"""
Собирает values.json (рыночная стоимость игроков Ливерпуля) из открытого набора
Transfermarkt Datasets (github.com/dcaribou/transfermarkt-datasets, обновляется раз в неделю).

Запуск:   python3 update_values.py            (нужен только Python 3.8+, без сторонних библиотек)
Результат: values.json рядом со скриптом. Значения в млн €.
Игроков, которых нет в наборе, скрипт не трогает: остаются прежние значения из values.json.
"""
import csv, gzip, io, json, os, sys, unicodedata, urllib.request
from datetime import datetime, timezone

URL = os.environ.get("PLAYERS_URL", "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/players.csv.gz")
OUT = os.environ.get("VALUES_OUT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "values.json"))
LIVERPOOL_ID = os.environ.get("CLUB_ID", "31")      # id Liverpool FC на Transfermarkt
LIVERPOOL_NAME = "liverpool"

# ключи — те же, что в приложении (фамилия латиницей, без диакритики)
KEYS = ["alisson", "mamardashvili", "woodman", "jaros", "gomez", "van dijk", "jacquet", "kerkez", "conor bradley", "leoni",
        "tsimikas", "frimpong", "araujo", "chambers", "endo", "wirtz", "szoboszlai", "mac allister", "gravenberch", "nyoni",
        "mcconnell", "isak", "chiesa", "gakpo", "ekitike", "munoz", "barcola", "koumas", "ngumoha", "danns"]

def norm(s):
    return unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower().replace("-", " ").strip()

def download(url):
    req = urllib.request.Request(url, headers={"User-Agent": "lfc-values-updater/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read(); modified = r.headers.get("Last-Modified", "")
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return data.decode("utf-8", "replace"), modified

def main():
    text, modified = download(URL)
    rows = list(csv.DictReader(io.StringIO(text)))
    need = {"name", "current_club_name", "market_value_in_eur"}
    if not rows or not need <= set(rows[0].keys()):
        sys.exit("В файле нет нужных колонок %s. Есть: %s" % (sorted(need), list(rows[0].keys()) if rows else "пусто"))

    old = {}
    try:
        old = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        pass
    values = dict(old.get("values", {})) if isinstance(old, dict) else {}
    sources = dict(old.get("sources", {})) if isinstance(old, dict) else {}
    for k in KEYS:
        values.setdefault(k, None)

    found = 0
    for r in rows:
        club_ok = (r.get("current_club_id") == LIVERPOOL_ID) or (LIVERPOOL_NAME in norm(r.get("current_club_name")))
        if not club_ok:
            continue
        try:
            mv = float(r.get("market_value_in_eur") or "")
        except ValueError:
            continue
        name = norm(r["name"])
        for k in KEYS:
            if k in name:
                values[k] = round(mv / 1e6, 1)
                sources[k] = "transfermarkt-datasets"
                found += 1
                break

    when = ""
    if modified:
        try:
            when = datetime.strptime(modified, "%a, %d %b %Y %H:%M:%S %Z").strftime("%d.%m.%Y")
        except ValueError:
            when = modified
    as_of = "Transfermarkt Datasets (файл от %s), обновлено %s" % (when or "дата неизвестна", datetime.now(timezone.utc).strftime("%d.%m.%Y"))
    json.dump({"asOf": as_of, "sources": sources, "values": values}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    missing = [k for k in KEYS if values.get(k) is None]
    print("Обновлено игроков из набора: %d. Без значения: %s" % (found, ", ".join(missing) or "нет"))

if __name__ == "__main__":
    main()
