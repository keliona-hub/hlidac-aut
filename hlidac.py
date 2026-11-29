#!/usr/bin/env python3
"""Hlídač aut: sleduje nové inzeráty na auto.bazos.cz a motorky.bazos.cz a posílá je e-mailem."""

import json
import os
import re
import smtplib
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape
from pathlib import Path

import requests
import yaml
from bs4 import BeautifulSoup

ROOT = Path(__file__).parent
CONFIG_FILE = ROOT / "config.yaml"
SEEN_FILE = ROOT / "seen.json"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")
MAX_SEEN = 20000  # kolik ID si pamatovat
MAX_PER_EMAIL = 500  # pojistka proti obřím e-mailům


# ---------------------------------------------------------------- stahování

def build_url(search: dict, kategorie: str, offset: int) -> tuple[str, dict]:
    web = search.get("web", "auto")
    kategorie = (kategorie or "").strip("/")
    path = f"/{kategorie}/" if kategorie else "/"
    if offset:
        path += f"{offset}/"
    params = {
        "hledat": search.get("hledat", ""),
        "rubriky": web,
        "hlokalita": search.get("psc", ""),
        "humkreis": search.get("okruh_km", 25),
        "cenaod": search.get("cena_od", ""),
        "cenado": search.get("cena_do", ""),
        "Submit": "Hledat",
        "order": "",  # výchozí řazení = nejnovější
        "crp": "",
        "kitx": "ano",
    }
    return f"https://{web}.bazos.cz{path}", params


def parse_price(text: str) -> int | None:
    digits = re.sub(r"\D", "", text)
    return int(digits) if digits else None


def parse_year(text: str) -> int | None:
    max_year = time.localtime().tm_year + 1
    # odstraníme data typu "STK do 2028", "platí do 2027", "záruka do 2026"
    t = re.sub(r"(stk|tk|emise|záruk\w*|platn\w*|do)\s*(do)?\s*:?\s*(\d{1,2}[./]\s*)?(19|20)\d{2}", " ", text, flags=re.I)
    m = re.search(r"\b(?:r\.?\s*v\.?|rok(?:\s*výroby)?|výroba|r\.)\s*:?\s*((?:19|20)\d{2})\b", t, re.I)
    candidates = [m.group(1)] if m else re.findall(r"\b((?:199|200|201|202)\d)\b", t)
    for c in candidates:
        if 1990 <= int(c) <= max_year:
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


def fetch_listings(session: requests.Session, search: dict, known: set) -> list[dict]:
    results = []
    seen_ids = set()
    kategorie = search.get("kategorie") or ""
    if isinstance(kategorie, str):
        kategorie = [kategorie]
    pages = [(k, p) for k in kategorie for p in range(int(search.get("stranek", 1)))]
    done = set()  # kategorie, kde už jsme narazili na známé inzeráty
    for kat, page in pages:
        if kat in done:
            continue
        url, params = build_url(search, kat, page * 40)
        try:
            r = session.get(url, params=params, timeout=30)
            r.raise_for_status()
        except requests.RequestException as e:
            print(f"  {url}: {e}", file=sys.stderr)
            continue
        base = url.split(".cz/")[0] + ".cz"
        soup = BeautifulSoup(r.text, "html.parser")
        boxes = soup.select("div.inzeraty.inzeratyflex")
        if not boxes:
            done.add(kat)
            continue
        page_new = 0
        for box in boxes:
            a = box.select_one("h2.nadpis a")
            if not a:
                continue
            href = a["href"]
            m = re.search(r"/inzerat/(\d+)/", href)
            if not m or m.group(1) in seen_ids:
                continue
            seen_ids.add(m.group(1))
            if m.group(1) not in known and not box.select_one(".ztop"):
                page_new += 1
            img = box.select_one("img.obrazek")
            popis = box.select_one("div.popis")
            cena = box.select_one("div.inzeratycena")
            lok = box.select_one("div.inzeratylok")
            datum = box.select_one("span.velikost10")
            title = a.get_text(" ", strip=True)
            desc = popis.get_text(" ", strip=True) if popis else ""
            results.append({
                "id": m.group(1),
                "title": title,
                "url": href if href.startswith("http") else base + href,
                "img": img["src"] if img else "",
                "desc": desc,
                "price": parse_price(cena.get_text()) if cena else None,
                "price_text": cena.get_text(" ", strip=True) if cena else "",
                "location": lok.get_text(" ", strip=True) if lok else "",
                "date": (re.search(r"\[(.*?)\]", datum.get_text()) or [None, ""])[1] if datum else "",
                "top": bool(box.select_one(".ztop")),
                "year": parse_year(title + " " + desc),
                "km": parse_km(title + " " + desc),
            })
        if page_new < len(boxes) // 2 or not known:
            done.add(kat)  # dál už jsou jen starší inzeráty
        time.sleep(1)  # šetrně k serveru
    return results


# ---------------------------------------------------------------- filtry

def matches(item: dict, s: dict) -> bool:
    text = (item["title"] + " " + item["desc"]).lower()
    if s.get("cena_od") and item["price"] and item["price"] < s["cena_od"]:
        return False
    if s.get("cena_do") and item["price"] and item["price"] > s["cena_do"]:
        return False
    if s.get("bez_ceny") is False and not item["price"]:
        return False
    # Rok a nájezd se odhadují z textu; pokud je nenajdeme, inzerát nevyřazujeme.
    if s.get("rok_od") and item["year"] and item["year"] < s["rok_od"]:
        return False
    if s.get("rok_do") and item["year"] and item["year"] > s["rok_do"]:
        return False
    if s.get("km_do") and item["km"] and item["km"] > s["km_do"]:
        return False
    for word in s.get("musi_obsahovat", []) or []:
        if word.lower() not in text:
            return False
    for word in s.get("vyloucit", []) or []:
        if word.lower() in text:
            return False
    return True


# ---------------------------------------------------------------- e-mail

def fmt_num(n):
    return f"{n:,}".replace(",", " ") if n else "?"


def render_email(found: dict[str, list[dict]]) -> str:
    parts = ['<div style="font-family:Arial,sans-serif;max-width:640px">']
    for name, items in found.items():
        parts.append(f'<h2 style="margin:24px 0 8px">{escape(name)} – {len(items)} nových</h2>')
        for it in items:
            info = " · ".join(x for x in [
                f"rok {it['year']}" if it["year"] else "",
                f"{fmt_num(it['km'])} km" if it["km"] else "",
                escape(it["location"]),
                escape(it["date"]),
            ] if x)
            parts.append(f"""
<table cellpadding="0" cellspacing="0" style="width:100%;border:1px solid #ddd;border-radius:8px;margin-bottom:12px">
<tr><td style="width:170px;padding:8px;vertical-align:top">
<a href="{escape(it['url'])}"><img src="{escape(it['img'])}" width="160" style="border-radius:6px;display:block"></a></td>
<td style="padding:8px;vertical-align:top">
<a href="{escape(it['url'])}" style="font-size:16px;font-weight:bold;color:#1a5fb4;text-decoration:none">{escape(it['title'])}</a>
<div style="font-size:18px;font-weight:bold;margin:6px 0;color:#c01c28">{escape(it['price_text'] or 'Cena neuvedena')}</div>
<div style="font-size:13px;color:#555">{info}</div>
<div style="font-size:13px;color:#333;margin-top:6px">{escape(it['desc'][:220])}…</div>
</td></tr></table>""")
    parts.append('<p style="font-size:12px;color:#888">Hlídač aut · Bazoš</p></div>')
    return "".join(parts)


def send_email(found: dict[str, list[dict]]):
    total = sum(len(v) for v in found.values())
    host = os.environ.get("SMTP_HOST", "smtp.seznam.cz")
    port = int(os.environ.get("SMTP_PORT", "465"))
    user = os.environ["SMTP_USER"]
    password = os.environ["SMTP_PASS"]
    to = os.environ.get("EMAIL_TO", user)

    first = next(iter(found.values()))[0]
    subject = (f"🚗 {first['title'][:60]} – {first['price_text']}" if total == 1
               else f"🚗 {total} nových inzerátů na Bazoši")
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = to
    plain = "\n\n".join(f"{it['title']}\n{it['price_text']} | {it['location']}\n{it['url']}"
                        for items in found.values() for it in items)
    msg.attach(MIMEText(plain, "plain", "utf-8"))
    msg.attach(MIMEText(render_email(found), "html", "utf-8"))

    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=30) as s:
            s.login(user, password)
            s.sendmail(user, [a.strip() for a in to.split(",")], msg.as_string())
    else:
        with smtplib.SMTP(host, port, timeout=30) as s:
            s.starttls()
            s.login(user, password)
            s.sendmail(user, [a.strip() for a in to.split(",")], msg.as_string())
    print(f"E-mail odeslán na {to}: {total} inzerátů")


# ---------------------------------------------------------------- hlavní běh

def main():
    dry = "--dry-run" in sys.argv
    config = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    seen_data = json.loads(SEEN_FILE.read_text()) if SEEN_FILE.exists() else {}
    last_run = seen_data.pop("_posledni_denni_beh", None)

    if "--denne" in sys.argv:
        # GitHub spouští ve 12:45 a 13:45 UTC; běžíme jen jednou, ve 14:xx pražského času
        # (kvůli letnímu/zimnímu času), takže e-mail dorazí kolem 15:00.
        now = datetime.now(ZoneInfo("Europe/Prague"))
        if now.hour < 14 or last_run == now.date().isoformat():
            print(f"Teď je {now:%H:%M} v Praze, denní kontrola se nespouští.")
            return
        last_run = now.date().isoformat()

    session = requests.Session()
    session.headers.update({"User-Agent": UA, "Accept-Language": "cs-CZ,cs;q=0.9"})

    found: dict[str, list[dict]] = {}
    for search in config["hledani"]:
        name = search["nazev"]
        first_run = name not in seen_data  # nové hledání: stávající inzeráty jen uložíme
        seen = set(seen_data.get(name, []))
        try:
            items = fetch_listings(session, search, seen)
        except Exception as e:  # jedno hledání nesmí shodit ostatní
            print(f"[{name}] chyba při stahování: {e}", file=sys.stderr)
            continue
        new = [it for it in items if it["id"] not in seen]
        hits = [it for it in new if matches(it, search)]
        print(f"[{name}] staženo {len(items)}, nových {len(new)}, vyhovuje {len(hits)}"
              + (" (první běh – e-mail neposílám)" if first_run else ""))
        if hits and (not first_run or dry):
            found[name] = hits[:MAX_PER_EMAIL]
        seen_data[name] = ([it["id"] for it in items] + [i for i in seen_data.get(name, [])
                           if i not in {x["id"] for x in items}])[:MAX_SEEN]

    if found:
        if dry:
            for name, items in found.items():
                for it in items:
                    print(f"  {name}: {it['title']} | {it['price_text']} | rok {it['year']} | "
                          f"{it['km']} km | {it['location']} | {it['url']}")
            (ROOT / "nahled_emailu.html").write_text(render_email(found), encoding="utf-8")
            print("Náhled e-mailu uložen do nahled_emailu.html")
        else:
            send_email(found)

    if not dry:
        names = {x["nazev"] for x in config["hledani"]}
        seen_data = {k: v for k, v in seen_data.items() if k in names}  # smazaná hledání
        seen_data["_posledni_denni_beh"] = last_run
        SEEN_FILE.write_text(json.dumps(seen_data, ensure_ascii=False, indent=0))


if __name__ == "__main__":
    main()
