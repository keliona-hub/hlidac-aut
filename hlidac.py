#!/usr/bin/env python3
"""Hlídač aut: hledá na Bazoši vozidla pod tržní cenou a posílá je e-mailem.

Tržní cenu si odhaduje sám: ukládá si všechny inzeráty (za jakoukoli cenu) a pro
každý nový inzerát spočítá medián ceny stejného modelu podobného roku a nájezdu.
"""

import json
import os
import re
import smtplib
import statistics
import sys
import time
from datetime import date, datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
import yaml
from bs4 import BeautifulSoup

import dashboard
from modely import rozpoznej

ROOT = Path(__file__).parent
CONFIG_FILE = ROOT / "config.yaml"
DATA_FILE = ROOT / "trh.json"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")
DNI_HISTORIE = 180       # jak staré inzeráty brát pro odhad tržní ceny
MAX_PER_EMAIL = 300
MAX_PENDING = 80         # max. neodeslaných nálezů na hledání, které čekají na další pokus
DNI_NABIDKY = 30         # jak dlouho držet nabídky ve webovém přehledu
PAUZA = 1.0              # sekundy mezi dotazy (šetrně k Bazoši)


# ---------------------------------------------------------------- parsování

def parse_price(text: str) -> int | None:
    digits = re.sub(r"\D", "", text)
    return int(digits) if digits and len(digits) <= 8 else None


def parse_year(text: str) -> int | None:
    max_year = date.today().year + 1
    t = re.sub(r"(stk|tk|emise|záruk\w*|platn\w*|do)\s*(do)?\s*:?\s*(\d{1,2}[./]\s*)?(19|20)\d{2}",
               " ", text, flags=re.I)
    m = re.search(r"\b(?:r\.?\s*v\.?|rok(?:\s*výroby)?|výroba|r\.|vyrobeno|1\.\s*registrace)"
                  r"\s*:?\s*(?:\d{1,2}[./]\s*)?((?:19|20)\d{2})\b", t, re.I)
    if not m:
        m = re.search(r"(?:jezdí od|registrace|registrováno)\s*:?\s*(?:\d{1,2}[./]\s*)?((?:19|20)\d{2})", t, re.I)
    candidates = [m.group(1)] if m else re.findall(r"\b((?:19[5-9]|20[0-2])\d)\b", t)
    for c in candidates:
        if 1950 <= int(c) <= max_year:
            return int(c)
    return None


def parse_km(text: str) -> int | None:
    t = text.replace("\xa0", " ")
    m = re.search(r"(\d{1,3}(?:[ .]\d{3})+|\d{4,7})\s*km", t, re.I)
    if m:
        return int(re.sub(r"\D", "", m.group(1)))
    m = re.search(r"(\d{1,3})\s*(?:tis\.?|t)\s*km|(\d{1,3})\s*tis\.?\s*(?:najeto|km)?", t, re.I)
    if m:
        return int(m.group(1) or m.group(2)) * 1000
    return None


# ---------------------------------------------------------------- stahování

def list_url(web: str, kat: str, offset: int, search: dict) -> tuple[str, dict]:
    path = f"/{kat.strip('/')}/" if kat else "/"
    if offset:
        path += f"{offset}/"
    # stejný tvar jako odkazy na stránkování přímo na Bazoši
    params = {"hledat": search.get("hledat", ""), "hlokalita": search.get("psc", ""),
              "humkreis": search.get("okruh_km", "") if search.get("psc") else "",
              "cenaod": "", "cenado": "", "order": ""}
    if not any(params.values()):
        params = {}
    return f"https://{web}.bazos.cz{path}", params


def parse_list(html: str, base: str, web: str, kat: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for box in soup.select("div.inzeraty.inzeratyflex"):
        a = box.select_one("h2.nadpis a")
        m = re.search(r"/inzerat/(\d+)/", a["href"]) if a else None
        if not m:
            continue
        href = a["href"]
        img = box.select_one("img.obrazek")
        popis = box.select_one("div.popis")
        cena = box.select_one("div.inzeratycena")
        lok = box.select_one("div.inzeratylok")
        datum = box.select_one("span.velikost10")
        title = a.get_text(" ", strip=True)
        desc = popis.get_text(" ", strip=True) if popis else ""
        znacka, model = rozpoznej(title, kat, web)
        out.append({
            "id": m.group(1), "title": title, "desc": desc,
            "url": href if href.startswith("http") else base + href,
            "img": img["src"] if img else "",
            "price": parse_price(cena.get_text()) if cena else None,
            "price_text": cena.get_text(" ", strip=True) if cena else "",
            "location": lok.get_text(" ", strip=True) if lok else "",
            "date": (re.search(r"\[(.*?)\]", datum.get_text()) or [None, ""])[1] if datum else "",
            "top": bool(box.select_one(".ztop")),
            "model": f"{znacka}|{model}" if model else None,
            "year": parse_year(title + " " + desc),
            "km": parse_km(title + " " + desc),
        })
    return out


def fetch_new(session, search: dict, known: set, max_pages: int) -> list[dict]:
    """Projde kategorie od nejnovějších inzerátů, dokud nenarazí na už známé."""
    web = search.get("web", "auto")
    kategorie = search.get("kategorie") or [""]
    if isinstance(kategorie, str):
        kategorie = [kategorie]
    results, ids = [], set()
    for kat in kategorie:
        for page in range(max_pages):
            url, params = list_url(web, kat, page * 40, search)
            try:
                r = session.get(url, params=params, timeout=30)
                r.raise_for_status()
            except requests.RequestException as e:
                print(f"  {url}: {e}", file=sys.stderr)
                break
            items = parse_list(r.text, f"https://{web}.bazos.cz", web, kat)
            time.sleep(PAUZA)
            fresh = [it for it in items if it["id"] not in ids]
            ids.update(it["id"] for it in fresh)
            results += fresh
            new_normal = [it for it in fresh if it["id"] not in known]
            # Bazoš řadí podle data vložení/obnovení, nové jsou promíchané s obnovenými;
            # končíme až na stránce, kde není nic nového.
            if len(items) < 20 or (known and not new_normal):
                break
    return results


def enrich_from_detail(session, it: dict):
    """Dočte rok a nájezd z celého popisu inzerátu (ve výpisu bývá jen začátek)."""
    try:
        r = session.get(it["url"], timeout=30)
        r.raise_for_status()
    except requests.RequestException:
        return
    soup = BeautifulSoup(r.text, "html.parser")
    popis = soup.select_one("div.popisdetail")
    if popis:
        text = it["title"] + " " + popis.get_text(" ", strip=True)
        it["desc_full"] = popis.get_text(" ", strip=True)
        it["year"] = it["year"] or parse_year(text)
        it["km"] = it["km"] or parse_km(text)
    time.sleep(PAUZA / 2)


# ---------------------------------------------------------------- tržní cena

def text_ok(it: dict, s: dict) -> bool:
    text = (it["title"] + " " + it["desc"] + " " + it.get("desc_full", "")).lower()
    return not any(w.lower() in text for w in s.get("vyloucit", []) or [])


def market_value(it: dict, db: dict, s: dict) -> tuple[int, int] | None:
    """Medián cen podobných inzerátů -> (cena, počet srovnání)."""
    t = s.get("trzni_cena", {})
    min_n = t.get("min_srovnani", 5)
    y, km = it["year"], it["km"]
    if not it["model"] or not y:
        return None
    same = [v for k, v in db.items() if k != it["id"] and v[0] == it["model"] and v[1]]

    def km_close(v):
        return v[2] and abs(v[2] - km) <= max(40000, km * 0.3)

    near_year = [v for v in same if abs(v[1] - y) <= 1]
    if km:
        # nejdřív jen s podobným nájezdem, pak i ty bez uvedeného nájezdu
        attempts = [[v for v in near_year if km_close(v)],
                    [v for v in near_year if not v[2] or km_close(v)]]
    else:
        attempts = [near_year]
    for comp in attempts:
        if len(comp) >= min_n:
            return int(statistics.median(v[3] for v in comp)), len(comp)
    return None


def to_db_row(it: dict, today: int) -> list:
    return [it["model"], it["year"], it["km"], it["price"], today]


def db_usable(it: dict, s: dict) -> bool:
    return bool(it["model"] and it["price"] and 3000 <= it["price"] <= 10_000_000 and text_ok(it, s))


def save_deals(data: dict, hits: list[dict], web: str):
    """Uloží nalezené nabídky pro webový přehled (posledních DNI_NABIDKY dní)."""
    today = date.today()
    deals = {d["id"]: d for d in data.get("nabidky", [])
             if (today - date.fromisoformat(d["d"])).days < DNI_NABIDKY}
    for it in hits:
        mv, n = it["market"]
        deals.setdefault(it["id"], {
            "id": it["id"], "w": web, "t": it["title"], "u": it["url"], "i": it["img"],
            "p": it["price"], "m": mv, "n": n, "s": round(100 * (1 - it["price"] / mv)),
            "y": it["year"], "k": it["km"], "l": it["location"], "d": today.isoformat(),
        })
    data["nabidky"] = sorted(deals.values(), key=lambda d: d["d"], reverse=True)


# ---------------------------------------------------------------- e-mail

def fmt_num(n):
    return f"{n:,}".replace(",", " ") if n else "?"


def render_email(found: dict[str, list[dict]]) -> str:
    parts = ['<div style="font-family:Arial,sans-serif;max-width:640px">']
    for name, items in found.items():
        parts.append(f'<h2 style="margin:24px 0 8px">{escape(name)}: {len(items)}</h2>')
        for it in items:
            info = " · ".join(x for x in [
                f"rok {it['year']}" if it["year"] else "",
                f"{fmt_num(it['km'])} km" if it["km"] else "",
                escape(it["location"]), escape(it["date"]),
            ] if x)
            mv, n = it["market"]
            sleva = round(100 * (1 - it["price"] / mv))
            parts.append(f"""
<table cellpadding="0" cellspacing="0" style="width:100%;border:1px solid #ddd;border-radius:8px;margin-bottom:12px">
<tr><td style="width:170px;padding:8px;vertical-align:top">
<a href="{escape(it['url'])}"><img src="{escape(it['img'])}" width="160" style="border-radius:6px;display:block"></a></td>
<td style="padding:8px;vertical-align:top">
<a href="{escape(it['url'])}" style="font-size:16px;font-weight:bold;color:#1a5fb4;text-decoration:none">{escape(it['title'])}</a>
<div style="margin:6px 0"><span style="font-size:18px;font-weight:bold;color:#c01c28">{escape(it['price_text'])}</span>
<span style="background:#26a269;color:#fff;border-radius:4px;padding:2px 6px;font-size:13px;font-weight:bold;margin-left:6px">−{sleva} % pod trhem</span></div>
<div style="font-size:13px;color:#555">Obvyklá cena ≈ {fmt_num(mv)} Kč (z {n} podobných inzerátů)</div>
<div style="font-size:13px;color:#555;margin-top:2px">{info}</div>
<div style="font-size:13px;color:#333;margin-top:6px">{escape(it['desc'][:200])}…</div>
</td></tr></table>""")
    parts.append('<p style="font-size:12px;color:#888">Hlídač aut · Bazoš · obvyklá cena je odhad '
                 'z mediánu cen podobných inzerátů (stejný model, ±1 rok, podobný nájezd).</p></div>')
    return "".join(parts)


def send_email(found: dict[str, list[dict]]):
    total = sum(len(v) for v in found.values())
    host = os.environ.get("SMTP_HOST") or "smtp.seznam.cz"
    port = int(os.environ.get("SMTP_PORT") or "465")
    user = os.environ["SMTP_USER"]
    to = os.environ.get("EMAIL_TO") or user
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"🚗 {total} {'vozidlo' if total == 1 else 'vozidel'} pod tržní cenou na Bazoši"
    msg["From"] = user
    msg["To"] = to
    plain = "\n\n".join(f"{it['title']}\n{it['price_text']} (obvykle ~{fmt_num(it['market'][0])} Kč)"
                        f" | {it['location']}\n{it['url']}"
                        for items in found.values() for it in items)
    msg.attach(MIMEText(plain, "plain", "utf-8"))
    msg.attach(MIMEText(render_email(found), "html", "utf-8"))
    recipients = [a.strip() for a in to.split(",")]
    smtp_cls = smtplib.SMTP_SSL if port == 465 else smtplib.SMTP
    with smtp_cls(host, port, timeout=30) as s:
        if port != 465:
            s.starttls()
        s.login(user, os.environ["SMTP_PASS"])
        s.sendmail(user, recipients, msg.as_string())
    print(f"E-mail odeslán na {to}: {total} inzerátů")


# ---------------------------------------------------------------- hlavní běh

def main():
    dry = "--dry-run" in sys.argv
    config = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    data = json.loads(DATA_FILE.read_text()) if DATA_FILE.exists() else {}
    data.setdefault("meta", {})
    data.setdefault("inzeraty", {})

    if "--denne" in sys.argv:
        # GitHub spouští ve 12:45 a 13:45 UTC; poběží jen jednou, ve 14:xx pražského času
        # (letní/zimní čas), aby e-mail dorazil kolem 15:00.
        now = datetime.now(ZoneInfo("Europe/Prague"))
        if now.hour < 14 or data["meta"].get("posledni_denni_beh") == now.date().isoformat():
            print(f"Teď je {now:%H:%M} v Praze, denní kontrola se nespouští.")
            return
        data["meta"]["posledni_denni_beh"] = now.date().isoformat()

    session = requests.Session()
    session.headers.update({"User-Agent": UA, "Accept-Language": "cs-CZ,cs;q=0.9"})
    today = date.today().toordinal()
    found: dict[str, list[dict]] = {}

    for s in config["hledani"]:
        name = s["nazev"]
        db = data["inzeraty"].setdefault(name, {})
        first_run = not db
        known = set(db)
        max_pages = s.get("stranek_prvni_beh", 25) if first_run else s.get("stranek_max", 40)
        if first_run:
            print(f"[{name}] první běh: stahuji vzorek inzerátů pro odhad tržních cen…")
        items = fetch_new(session, s, known, max_pages)
        new = [it for it in items if it["id"] not in known]

        # kandidáti: nové inzeráty, které splňují cenu, nájezd a nemají zakázaná slova
        cands = []
        if not first_run:
            for it in new:
                if not it["price"] or it["price"] < s.get("cena_od", 0) or it["price"] > s.get("cena_do", 10**9):
                    continue
                if not it["model"] or not text_ok(it, s):
                    continue
                if not it["year"] or (s.get("km_do") and not it["km"]):
                    enrich_from_detail(session, it)
                if not text_ok(it, s):
                    continue
                if s.get("km_do") and it["km"] and it["km"] > s["km_do"]:
                    continue
                if s.get("rok_od") and it["year"] and it["year"] < s["rok_od"]:
                    continue
                cands.append(it)

        # uložit všechny nové inzeráty (i drahé) do databáze cen
        for it in new:
            db[it["id"]] = to_db_row(it, today) if db_usable(it, s) else [None, None, None, None, today]

        t = s.get("trzni_cena", {})
        pod = t.get("pod_trhem_procent", 15) / 100
        podezrele = t.get("podezrele_levne_procent", 60) / 100
        hits = []
        for it in cands:
            mv = market_value(it, db, s)
            if mv and mv[0] * (1 - podezrele) <= it["price"] <= mv[0] * (1 - pod):
                it["market"] = mv
                hits.append(it)
        hits.sort(key=lambda it: it["price"] / it["market"][0])
        print(f"[{name}] staženo {len(items)}, nových {len(new)}, kandidátů {len(cands)}, "
              f"pod tržní cenou {len(hits)}, v databázi {len(db)}")
        if hits:
            found[name] = hits[:MAX_PER_EMAIL]
        save_deals(data, hits, s.get("web", "auto"))

        # zapomenout staré inzeráty
        for k in [k for k, v in db.items() if v[4] < today - DNI_HISTORIE]:
            del db[k]

    names = {s["nazev"] for s in config["hledani"]}
    data["inzeraty"] = {k: v for k, v in data["inzeraty"].items() if k in names}

    if dry:
        for name, items in found.items():
            for it in items:
                print(f"  {it['title']} | {it['price']} Kč vs. ~{it['market'][0]} Kč "
                      f"({it['market'][1]}×) | rok {it['year']} | {it['km']} km | {it['url']}")
        if found:
            (ROOT / "nahled_emailu.html").write_text(render_email(found), encoding="utf-8")
            print("Náhled e-mailu uložen do nahled_emailu.html")
        return

    # Nálezy, které se minule nepodařilo odeslat (např. špatné heslo), pošleme znovu.
    pending = data.get("k_odeslani", {})
    keys = ("id", "title", "url", "img", "price", "price_text", "location", "date",
            "year", "km", "desc", "market")
    for name, items in found.items():
        have = {it["id"] for it in pending.get(name, [])}
        pending.setdefault(name, []).extend(
            {k: it[k] for k in keys} for it in items if it["id"] not in have)
    # Pojistka: když e-mail dlouho neodchází, posílat jen nejvýhodnější (zbytek je v aplikaci).
    for name in pending:
        pending[name] = sorted(pending[name], key=lambda it: it["price"] / it["market"][0])[:MAX_PENDING]
    data["k_odeslani"] = pending

    # Data a přehled uložit vždy, i když pak selže e-mail.
    def save():
        dashboard.build(data, config)
        DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))

    save()
    if pending:
        send_email(pending)  # při chybě skončí s chybou, nálezy zůstanou k odeslání příště
        data.pop("k_odeslani")
        save()

if __name__ == "__main__":
    main()
