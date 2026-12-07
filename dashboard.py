"""Sestaví webový přehled (site/index.html) z databáze trh.json."""

import json
import statistics
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from modely import parse_specs, rozpoznej

ROOT = Path(__file__).parent
SITE = ROOT / "site"


def _q(vals, p):
    vals = sorted(vals)
    i = (len(vals) - 1) * p
    lo, hi = int(i), min(int(i) + 1, len(vals) - 1)
    return vals[lo] + (vals[hi] - vals[lo]) * (i - lo)


def aggregate(db: dict) -> dict:
    """{model: {rok: [medián, počet, p25, p75]}} pro modely s aspoň 3 inzeráty v daném roce."""
    by = defaultdict(lambda: defaultdict(list))
    for v in db.values():
        model, year, _km, price = v[:4]
        if model and year and price:
            by[model][year].append(price)
    out = {}
    for model, years in by.items():
        rows = {y: [int(statistics.median(p)), len(p), int(_q(p, .25)), int(_q(p, .75))]
                for y, p in years.items() if len(p) >= 3}
        if rows:
            out[model] = rows
    return out


def _migrate_deals(deals: list[dict]):
    for d in deals:
        if "mo" not in d:
            b, m = rozpoznej(d["t"], "ostatni" if d["w"] == "auto" else "", d["w"])
            d["mo"] = f"{b}|{m}" if m else None
        if "f" not in d:
            d["f"], d["g"], d["kw"] = parse_specs(d["t"])


def build(data: dict, config: dict):
    SITE.mkdir(exist_ok=True)
    _migrate_deals(data.get("nabidky", []))
    now = datetime.now(ZoneInfo("Europe/Prague"))
    searches = []
    for s in config["hledani"]:
        db = data["inzeraty"].get(s["nazev"], {})
        agg = aggregate(db)
        counts = defaultdict(int)
        for v in db.values():
            if v[0]:
                counts[v[0]] += 1
        searches.append({
            "nazev": s["nazev"],
            "web": s.get("web", "auto"),
            "pocet": len(db),
            "trh": agg,
            "top": sorted(counts.items(), key=lambda x: -x[1])[:12],
            "pod": s.get("trzni_cena", {}).get("pod_trhem_procent", 15),
            "cena_do": s.get("cena_do"),
            "km_do": s.get("km_do"),
        })
    payload = {
        "aktualizace": now.strftime("%-d. %-m. %Y %H:%M"),
        "dnes": now.date().isoformat(),
        "nabidky": data.get("nabidky", []),
        "hledani": searches,
    }
    html = TEMPLATE.replace("__DATA__", json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
                            .replace("</", "<\\/"))
    (SITE / "index.html").write_text(html, encoding="utf-8")
    (SITE / "manifest.json").write_text(json.dumps({
        "name": "Hlídač aut", "short_name": "Hlídač aut", "start_url": ".", "display": "standalone",
        "background_color": "#0b0c0e", "theme_color": "#0b0c0e",
        "icons": [{"src": "icon.png", "sizes": "512x512", "type": "image/png"}],
    }, ensure_ascii=False), encoding="utf-8")
    icon = ROOT / "icon.png"
    if icon.exists():
        (SITE / "icon.png").write_bytes(icon.read_bytes())


TEMPLATE = r"""<!doctype html>
<html lang="cs" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Hlídač aut</title>
<meta name="robots" content="noindex">
<link rel="manifest" href="manifest.json">
<link rel="apple-touch-icon" href="icon.png">
<link rel="icon" href="icon.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Hlídač aut">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="theme-color" content="#0b0c0e">
<script>try{var t=localStorage.getItem('theme');if(t==='light'||t==='dark')document.documentElement.dataset.theme=t}catch(e){}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap">
<style>
/* ===================================================== vizuální systém */
:root{
  --font:"Inter",ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  --r-xs:6px;--r-sm:8px;--r:12px;--r-lg:16px;
  --ease:cubic-bezier(.2,.7,.2,1);
  --maxw:1240px;
}
:root,:root[data-theme="dark"]{
  --bg:#0b0c0e;--bg-2:#0f1113;--surface:#141619;--surface-2:#1a1d21;--surface-3:#22262b;
  --line:rgba(255,255,255,.07);--line-2:rgba(255,255,255,.12);--line-3:rgba(255,255,255,.2);
  --text:#ededee;--text-2:#b6bac1;--muted:#8b9099;--faint:#5f646d;
  --accent:#c5f82a;--accent-hover:#d3ff52;--on-accent:#0b0c0e;--accent-text:#c5f82a;
  --accent-soft:rgba(197,248,42,.09);--accent-line:rgba(197,248,42,.3);
  --warm:#f0a35e;--warm-soft:rgba(240,163,94,.11);--warm-line:rgba(240,163,94,.32);
  --shadow:0 1px 0 rgba(255,255,255,.035) inset,0 10px 30px -18px rgba(0,0,0,.75);
  --shadow-lift:0 1px 0 rgba(255,255,255,.05) inset,0 18px 40px -20px rgba(0,0,0,.9);
  --glass:rgba(11,12,14,.72);--scrim:rgba(8,9,10,.55);
  --skel-a:#16191c;--skel-b:#1e2226;
  color-scheme:dark;
}
:root[data-theme="light"]{
  --bg:#f3f4f1;--bg-2:#eceee9;--surface:#ffffff;--surface-2:#f7f8f5;--surface-3:#eceee9;
  --line:rgba(17,19,21,.08);--line-2:rgba(17,19,21,.13);--line-3:rgba(17,19,21,.22);
  --text:#111315;--text-2:#3b4046;--muted:#626870;--faint:#9ba1a8;
  --accent:#c5f82a;--accent-hover:#b6ec12;--on-accent:#111315;--accent-text:#3d6a00;
  --accent-soft:rgba(110,160,0,.1);--accent-line:rgba(90,140,0,.38);
  --warm:#b35f0c;--warm-soft:rgba(214,120,30,.1);--warm-line:rgba(179,95,12,.35);
  --shadow:0 1px 2px rgba(17,19,21,.04),0 10px 28px -20px rgba(17,19,21,.25);
  --shadow-lift:0 1px 2px rgba(17,19,21,.05),0 18px 40px -22px rgba(17,19,21,.35);
  --glass:rgba(243,244,241,.8);--scrim:rgba(255,255,255,.7);
  --skel-a:#eceee9;--skel-b:#f6f7f4;
  color-scheme:light;
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--text);font:14px/1.5 var(--font);
  font-feature-settings:"cv11","ss01","ss03";-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale;
  padding-bottom:calc(76px + env(safe-area-inset-bottom));
  background-image:radial-gradient(1200px 400px at 50% -200px,rgba(197,248,42,.05),transparent 70%);background-repeat:no-repeat}
:root[data-theme="light"] body{background-image:none}
button,input,select{font:inherit;color:inherit}
button{cursor:pointer}
a{color:inherit}
.num{font-variant-numeric:tabular-nums}
.hide,[hidden]{display:none!important}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:var(--r-sm)}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}

/* ===================================================== horní lišta */
.top{position:sticky;top:0;z-index:20;background:var(--glass);backdrop-filter:saturate(1.4) blur(14px);
  -webkit-backdrop-filter:saturate(1.4) blur(14px);border-bottom:1px solid var(--line);padding-top:env(safe-area-inset-top)}
.top-in{max-width:var(--maxw);margin:0 auto;height:60px;padding:0 20px;display:flex;align-items:center;gap:24px}
.brand{display:flex;align-items:center;gap:10px;border:0;background:none;padding:0;font-weight:650;font-size:15px;letter-spacing:-.01em;color:var(--text)}
.brand svg{width:28px;height:28px;flex:none}
.tabs{display:flex;gap:2px;height:100%}
.tabs button{position:relative;border:0;background:none;color:var(--muted);padding:0 12px;font-weight:500;font-size:13.5px;
  transition:color .2s var(--ease)}
.tabs button:hover{color:var(--text)}
.tabs button.on{color:var(--text)}
.tabs button.on::after{content:"";position:absolute;left:12px;right:12px;bottom:-1px;height:2px;border-radius:2px;background:var(--accent)}
.top-r{margin-left:auto;display:flex;align-items:center;gap:8px}
.status{display:flex;align-items:center;gap:8px;height:32px;padding:0 12px;border:1px solid var(--line);border-radius:999px;
  background:var(--surface);color:var(--text-2);font-size:12.5px;white-space:nowrap}
.status i{width:7px;height:7px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 3px var(--accent-soft)}
.status.stale i{background:var(--warm);box-shadow:0 0 0 3px var(--warm-soft)}
.icon-btn{width:34px;height:34px;display:grid;place-items:center;border:1px solid var(--line);border-radius:var(--r-sm);
  background:var(--surface);color:var(--text-2);padding:0;transition:border-color .2s,color .2s,background .2s}
.icon-btn:hover{border-color:var(--line-3);color:var(--text)}
.icon-btn svg{width:16px;height:16px}
.th-sun{display:none}
:root[data-theme="light"] .th-sun{display:block}:root[data-theme="light"] .th-moon{display:none}

/* spodní lišta na mobilu */
.tabbar{position:fixed;left:0;right:0;bottom:0;z-index:20;display:flex;justify-content:center;background:var(--glass);
  backdrop-filter:saturate(1.4) blur(14px);-webkit-backdrop-filter:saturate(1.4) blur(14px);
  border-top:1px solid var(--line);padding-bottom:env(safe-area-inset-bottom)}
.tabbar button{flex:1;max-width:200px;border:0;background:none;color:var(--muted);font-size:11.5px;font-weight:500;
  padding:9px 0 10px;display:flex;flex-direction:column;align-items:center;gap:3px;transition:color .2s}
.tabbar button svg{width:22px;height:22px}
.tabbar button.on{color:var(--text)}
.tabbar button.on svg{color:var(--accent-text)}

/* ===================================================== obsah */
main{max-width:var(--maxw);margin:0 auto;padding:0 20px}
.view{animation:enter .35s var(--ease) both}
@keyframes enter{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.eyebrow{display:inline-flex;align-items:center;gap:8px;color:var(--muted);font-size:12px;font-weight:500;letter-spacing:.06em;text-transform:uppercase}
.eyebrow::before{content:"";width:6px;height:6px;border-radius:2px;background:var(--accent)}
.hero{padding:44px 0 26px;max-width:720px}
.hero h1{font-size:clamp(28px,4.2vw,40px);line-height:1.1;letter-spacing:-.035em;font-weight:650;margin:14px 0 12px}
.lede{color:var(--text-2);font-size:15.5px;line-height:1.6;margin:0;max-width:620px}
.sec-head{padding:36px 0 20px}
.sec-head h2{font-size:clamp(22px,3vw,28px);letter-spacing:-.03em;font-weight:650;margin:12px 0 8px;line-height:1.15}
.sec-head .lede{font-size:14.5px}

/* KPI */
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--line);border:1px solid var(--line);
  border-radius:var(--r-lg);overflow:hidden;box-shadow:var(--shadow);margin-bottom:20px}
.kpi{background:var(--surface);padding:16px 18px 15px;min-width:0}
.kpi .k-l{color:var(--muted);font-size:12.5px;font-weight:500;display:flex;align-items:center;gap:6px}
.kpi .k-v{font-size:26px;font-weight:600;letter-spacing:-.03em;margin-top:6px;line-height:1.1;font-variant-numeric:tabular-nums;white-space:nowrap}
.kpi .k-v small{font-size:14px;color:var(--muted);font-weight:500;letter-spacing:0;margin-left:3px}
.kpi .k-v.acc{color:var(--accent-text)}
.kpi .k-h{color:var(--faint);font-size:12px;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.kpis.in{box-shadow:none;border-radius:var(--r);margin:0}
.kpis.in .kpi{background:var(--surface-2)}
.kpis.in .k-v{font-size:21px}

/* ovládací prvky */
.panel{background:var(--surface);border:1px solid var(--line);border-radius:var(--r-lg);box-shadow:var(--shadow);padding:20px;margin-bottom:16px}
.panel-h{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:16px;flex-wrap:wrap}
.panel h3{font-size:16px;font-weight:600;letter-spacing:-.015em;margin:0}
.panel .sub{color:var(--muted);font-size:13px;margin-top:3px}
.seg{display:inline-flex;background:var(--bg-2);border:1px solid var(--line);border-radius:var(--r);padding:3px;gap:2px;flex:none}
.seg button{border:0;background:none;color:var(--muted);height:30px;padding:0 12px;border-radius:9px;font-size:13px;font-weight:500;
  white-space:nowrap;transition:background .2s,color .2s}
.seg button:hover{color:var(--text)}
.seg button.on{background:var(--surface-3);color:var(--text);box-shadow:0 1px 2px rgba(0,0,0,.2)}
:root[data-theme="light"] .seg button.on{background:var(--surface);box-shadow:0 1px 2px rgba(17,19,21,.1),0 0 0 1px var(--line)}
.field{display:flex;flex-direction:column;gap:6px;min-width:0}
.field>span{font-size:12px;color:var(--muted);font-weight:500}
select,input[type=number],input[type=search]{height:38px;border:1px solid var(--line-2);border-radius:var(--r-sm);background:var(--bg-2);
  color:var(--text);font-size:13.5px;padding:0 12px;width:100%;transition:border-color .2s,background .2s;min-width:0}
select{appearance:none;-webkit-appearance:none;padding-right:32px;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' fill='none' stroke='%238b9099' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M3 4.5l3 3 3-3'/%3E%3C/svg%3E");
  background-repeat:no-repeat;background-position:right 11px center}
select:hover,input:hover{border-color:var(--line-3)}
select:focus,input:focus{outline:none;border-color:var(--accent-line);box-shadow:0 0 0 3px var(--accent-soft)}
select:disabled{opacity:.5;cursor:not-allowed}
option{background:var(--surface);color:var(--text)}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;height:38px;padding:0 14px;border-radius:var(--r-sm);
  border:1px solid var(--line-2);background:var(--surface-2);color:var(--text);font-size:13.5px;font-weight:500;
  transition:border-color .2s,background .2s,color .2s;white-space:nowrap}
.btn:hover{border-color:var(--line-3);background:var(--surface-3)}
.btn svg{width:16px;height:16px}
.btn.primary{background:var(--accent);border-color:transparent;color:var(--on-accent);font-weight:600}
.btn.primary:hover{background:var(--accent-hover)}
.btn.link{border:0;background:none;color:var(--muted);padding:0 4px;height:auto}
.btn.link:hover{color:var(--text)}
.count{min-width:18px;height:18px;padding:0 5px;border-radius:9px;background:var(--accent);color:var(--on-accent);font-size:11px;
  font-weight:700;display:inline-grid;place-items:center}
.count:empty{display:none}
.switch{display:inline-flex;align-items:center;gap:10px;color:var(--text-2);font-size:13px;cursor:pointer;user-select:none}
.switch input{position:absolute;opacity:0;width:1px;height:1px}
.switch i{position:relative;width:34px;height:20px;border-radius:10px;background:var(--surface-3);border:1px solid var(--line-2);transition:background .2s,border-color .2s;flex:none}
.switch i::after{content:"";position:absolute;top:2px;left:2px;width:14px;height:14px;border-radius:50%;background:var(--muted);transition:transform .2s var(--ease),background .2s}
.switch input:checked+i{background:var(--accent-soft);border-color:var(--accent-line)}
.switch input:checked+i::after{transform:translateX(14px);background:var(--accent)}
.switch input:focus-visible+i{outline:2px solid var(--accent);outline-offset:2px}

/* filtrační panel */
.filters{background:var(--surface);border:1px solid var(--line);border-radius:var(--r-lg);box-shadow:var(--shadow);margin-bottom:20px;
  position:sticky;top:calc(60px + env(safe-area-inset-top));z-index:10}
.f-row{display:flex;gap:10px;align-items:center;padding:14px 14px 0}
.search{position:relative;flex:1;min-width:0}
.search svg{position:absolute;left:12px;top:50%;width:16px;height:16px;transform:translateY(-50%);color:var(--muted);pointer-events:none}
.search input{padding-left:36px}
input[type=search]::-webkit-search-cancel-button{-webkit-appearance:none}
.f-toggle{display:none}
.f-more{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;padding:12px 14px 14px}
.f-foot{display:flex;flex-wrap:wrap;align-items:center;gap:10px 18px;padding:10px 14px;border-top:1px solid var(--line);background:var(--bg-2);
  border-radius:0 0 var(--r-lg) var(--r-lg)}
.f-res{margin-left:auto;color:var(--muted);font-size:12.5px}
.f-res b{color:var(--text);font-weight:600}

/* karty nabídek */
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:16px}
.card{position:relative;background:var(--surface);border:1px solid var(--line);border-radius:var(--r-lg);overflow:hidden;box-shadow:var(--shadow);
  transition:transform .3s var(--ease),border-color .3s,box-shadow .3s;display:flex;flex-direction:column}
.card:hover{transform:translateY(-2px);border-color:var(--line-2);box-shadow:var(--shadow-lift)}
.card .lnk{display:flex;flex-direction:column;flex:1;text-decoration:none;color:inherit}
.card .lnk:focus-visible{outline-offset:-2px;border-radius:var(--r-lg)}
.ph{position:relative;aspect-ratio:16/10;overflow:hidden;background:var(--skel-a)}
.ph::before{content:"";position:absolute;inset:0;background:linear-gradient(100deg,transparent 20%,var(--skel-b) 50%,transparent 80%);
  background-size:200% 100%;animation:shimmer 1.4s linear infinite}
.ph.ok::before,.ph.err::before{display:none}
.ph img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:0;transition:opacity .4s,transform .6s var(--ease)}
.ph.ok img{opacity:1}
.card:hover .ph img{transform:scale(1.035)}
.ph .noimg{position:absolute;inset:0;display:none;place-items:center;color:var(--faint)}
.ph .noimg svg{width:40px;height:40px}
.ph.err .noimg{display:grid}
.ph::after{content:"";position:absolute;inset:auto 0 0 0;height:40%;background:linear-gradient(to top,rgba(0,0,0,.35),transparent);pointer-events:none}
.ph:not(.ok)::after{display:none}
.disc{position:absolute;left:12px;top:12px;z-index:1;height:26px;padding:0 9px;border-radius:var(--r-xs);background:var(--accent);color:#0b0c0e;
  font-weight:700;font-size:13px;display:inline-flex;align-items:center;font-variant-numeric:tabular-nums;letter-spacing:-.01em}
.disc.up{background:var(--warm);color:#0b0c0e}
.disc.flat{background:var(--surface-3);color:var(--text)}
.card.gone .ph img{filter:grayscale(1);opacity:.5}
.gone-ov{position:absolute;inset:0;z-index:1;display:grid;place-items:center;background:var(--scrim)}
.gone-ov span{padding:6px 12px;border-radius:var(--r-xs);background:var(--surface);border:1px solid var(--line-2);font-size:12px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--text-2)}
.acts{position:absolute;top:10px;right:10px;z-index:2;display:flex;gap:6px}
.act{width:34px;height:34px;display:grid;place-items:center;border-radius:var(--r-sm);border:1px solid rgba(255,255,255,.14);
  background:rgba(12,13,15,.55);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);color:#e9eaec;padding:0;
  transition:background .2s,color .2s,border-color .2s,transform .2s var(--ease)}
.act:hover{background:rgba(12,13,15,.8);border-color:rgba(255,255,255,.3)}
.act:active{transform:scale(.94)}
.act svg{width:16px;height:16px}
.act.on{color:#0b0c0e;background:var(--accent);border-color:transparent}
.body{padding:14px 16px 16px;display:flex;flex-direction:column;gap:10px;flex:1}
.tags{display:flex;flex-wrap:wrap;gap:6px;min-height:22px}
.tag{display:inline-flex;align-items:center;gap:5px;height:22px;padding:0 8px;border-radius:var(--r-xs);font-size:11.5px;font-weight:600;
  border:1px solid var(--line-2);color:var(--text-2);background:var(--surface-2);white-space:nowrap}
.tag.good{color:var(--accent-text);background:var(--accent-soft);border-color:var(--accent-line)}
.tag.warm{color:var(--warm);background:var(--warm-soft);border-color:var(--warm-line)}
.tag.new::before{content:"";width:6px;height:6px;border-radius:50%;background:var(--accent)}
.t{font-size:15px;font-weight:600;letter-spacing:-.015em;line-height:1.35;margin:0;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.specs{display:flex;flex-wrap:wrap;gap:4px 12px;color:var(--muted);font-size:12.5px}
.specs span{display:inline-flex;align-items:center;gap:5px;white-space:nowrap}
.specs svg{width:13px;height:13px;color:var(--faint)}
.price-row{display:flex;align-items:baseline;gap:10px;margin-top:auto;padding-top:4px}
.price{font-size:24px;font-weight:650;letter-spacing:-.03em;font-variant-numeric:tabular-nums;line-height:1}
.price small{font-size:14px;font-weight:500;color:var(--muted);letter-spacing:0;margin-left:2px}
.old{color:var(--faint);text-decoration:line-through;font-size:13px;font-variant-numeric:tabular-nums}
.cmp-track{position:relative;height:6px;border-radius:3px;background:var(--surface-3);margin:2px 0 0}
.cmp-track i{position:absolute;left:0;top:0;bottom:0;border-radius:3px;background:var(--accent)}
.cmp-track i.up{background:var(--warm)}
.cmp-track b{position:absolute;top:-4px;width:2px;height:14px;margin-left:-1px;border-radius:1px;background:var(--text)}
.cmp-t{display:flex;justify-content:space-between;gap:8px;font-size:12px;color:var(--muted);font-variant-numeric:tabular-nums}
.cmp-t b{color:var(--text-2);font-weight:600}
.cmp-t .gd{color:var(--accent-text)}.cmp-t .wm{color:var(--warm)}
.foot{display:flex;justify-content:space-between;gap:10px;padding-top:10px;border-top:1px solid var(--line);color:var(--faint);font-size:12px}
.foot span{display:inline-flex;align-items:center;gap:5px;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.foot svg{width:13px;height:13px;flex:none}
@keyframes shimmer{from{background-position:150% 0}to{background-position:-50% 0}}
.more-wrap{display:flex;justify-content:center;padding:24px 0 4px}

/* prázdné a chybové stavy */
.empty{grid-column:1/-1;display:flex;flex-direction:column;align-items:center;text-align:center;padding:56px 24px;border:1px dashed var(--line-2);
  border-radius:var(--r-lg);background:var(--surface);color:var(--muted)}
.empty .ic{width:48px;height:48px;border-radius:var(--r);display:grid;place-items:center;background:var(--surface-2);border:1px solid var(--line);color:var(--text-2);margin-bottom:16px}
.empty .ic svg{width:22px;height:22px}
.empty h4{margin:0 0 6px;color:var(--text);font-size:15px;font-weight:600}
.empty p{margin:0;max-width:420px;font-size:13.5px;line-height:1.55}
.empty .btn{margin-top:18px}
.empty.err .ic{color:var(--warm);background:var(--warm-soft);border-color:var(--warm-line)}
.note{color:var(--faint);font-size:12.5px;line-height:1.6;margin:20px 2px 28px;max-width:820px}

/* analytika */
.toolbar{display:grid;grid-template-columns:auto minmax(0,1fr) minmax(0,1fr);gap:12px;align-items:end}
.ana{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(0,1fr);gap:16px;align-items:start}
.chart{position:relative;width:100%;height:280px;margin-top:18px}
.chart svg{display:block;width:100%;height:100%;overflow:visible}
.ax text{fill:var(--faint);font-size:11px;font-family:var(--font);font-variant-numeric:tabular-nums}
.ax line{stroke:var(--line)}
.legend{display:flex;flex-wrap:wrap;gap:16px;color:var(--muted);font-size:12px;margin-top:12px}
.legend span{display:inline-flex;align-items:center;gap:7px}
.legend i{display:inline-block;width:14px;height:2px;border-radius:1px;background:var(--accent)}
.legend i.band{height:10px;border-radius:3px;background:var(--accent-soft);border:1px solid var(--accent-line)}
.calc{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.3fr);gap:10px}
.verdict{margin-top:16px;padding:16px;border-radius:var(--r);background:var(--surface-2);border:1px solid var(--line)}
.verdict .v-big{font-size:22px;font-weight:650;letter-spacing:-.025em;font-variant-numeric:tabular-nums}
.verdict .v-big.gd{color:var(--accent-text)}.verdict .v-big.wm{color:var(--warm)}
.verdict p{margin:4px 0 0;color:var(--text-2);font-size:13px}
.gauge{position:relative;height:44px;margin:18px 4px 4px}
.gauge .g-track{position:absolute;left:0;right:0;top:18px;height:8px;border-radius:4px;background:var(--surface-3)}
.gauge .g-band{position:absolute;top:18px;height:8px;border-radius:4px;background:var(--accent-soft);border:1px solid var(--accent-line)}
.gauge .g-med{position:absolute;top:13px;width:2px;height:18px;margin-left:-1px;background:var(--text-2);border-radius:1px}
.gauge .g-you{position:absolute;top:12px;width:20px;height:20px;margin-left:-10px;border-radius:50%;background:var(--accent);border:3px solid var(--surface-2);box-shadow:0 0 0 1px var(--accent-line)}
.gauge .g-you.up{background:var(--warm);box-shadow:0 0 0 1px var(--warm-line)}
.gauge .g-lab{position:absolute;top:36px;font-size:11px;color:var(--faint);transform:translateX(-50%);white-space:nowrap;font-variant-numeric:tabular-nums}
.gauge .g-lab.t{top:-4px;color:var(--text-2)}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
th,td{padding:11px 8px;border-bottom:1px solid var(--line);text-align:right;font-size:13.5px;white-space:nowrap}
th{color:var(--muted);font-weight:500;font-size:12px}
tr:last-child td{border-bottom:0}
td:first-child,th:first-child{text-align:left;padding-left:0}
td:last-child,th:last-child{padding-right:0}
td.rng{width:42%;min-width:140px}
.bar{position:relative;height:6px;background:var(--surface-3);border-radius:3px}
.bar i{position:absolute;top:0;bottom:0;background:var(--accent-soft);border:1px solid var(--accent-line);border-radius:3px}
.bar b{position:absolute;top:-4px;width:2px;height:14px;margin-left:-1px;background:var(--accent);border-radius:1px}
.rng small{display:block;text-align:left;color:var(--faint);font-size:11px;margin-top:5px}
.table-wrap{overflow-x:auto;margin:0 -2px;padding:0 2px}

/* trh */
.mkt{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px;margin-top:16px;align-items:start}
.mkt .box{background:var(--surface-2);border:1px solid var(--line);border-radius:var(--r);padding:16px}
.mkt .box.wide{grid-column:1/-1}
.box h4{margin:0 0 2px;font-size:13.5px;font-weight:600}
.box .sub{color:var(--muted);font-size:12px;margin:0 0 14px}
.hb{display:grid;grid-template-columns:minmax(90px,150px) minmax(0,1fr) auto;align-items:center;gap:10px;padding:5px 6px;margin:0 -6px;border-radius:var(--r-xs);
  font-size:13px;border:0;background:none;width:calc(100% + 12px);text-align:left;color:var(--text-2)}
button.hb:hover{background:var(--surface-3);color:var(--text)}
button.hb:hover .hb-bar i{background:var(--accent-hover)}
.hb .hb-n{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.hb-bar{height:8px;border-radius:0 4px 4px 0;position:relative}
.hb-bar i{position:absolute;left:0;top:0;bottom:0;background:var(--accent);border-radius:0 4px 4px 0;opacity:.9;transition:background .2s}
.hb .hb-v{color:var(--muted);font-size:12px;font-variant-numeric:tabular-nums;min-width:44px;text-align:right}
.cols{display:flex;align-items:flex-end;gap:4px;height:150px;border-bottom:1px solid var(--line-2);padding:0 1px}
.cols .c{flex:1;height:100%;display:flex;align-items:flex-end;min-width:0;cursor:default}
.cols .c i{display:block;width:100%;max-width:44px;margin:0 auto;background:var(--accent);border-radius:4px 4px 0 0;min-height:0;transition:opacity .2s}
.cols .c i.z{background:transparent}
.cols:hover .c i{opacity:.45}.cols .c:hover i{opacity:1}
.cols-x{display:flex;justify-content:space-between;color:var(--faint);font-size:11px;margin-top:6px;font-variant-numeric:tabular-nums}
.cols-x.even span{flex:1;text-align:center}
#tip{position:fixed;z-index:50;pointer-events:none;background:var(--surface-3);border:1px solid var(--line-2);color:var(--text);
  border-radius:var(--r-sm);padding:8px 10px;font-size:12px;line-height:1.45;box-shadow:0 12px 32px -12px rgba(0,0,0,.6);
  max-width:240px;font-variant-numeric:tabular-nums;transform:translate(-50%,calc(-100% - 10px))}
#tip b{font-weight:600}
#tip .m{color:var(--muted)}

/* ===================================================== responzivita */
@media (min-width:900px){
  body{padding-bottom:0}
  .tabbar{display:none}
}
@media (max-width:899px){
  .tabs{display:none}
  .filters{top:calc(60px + env(safe-area-inset-top))}
  .ana{grid-template-columns:1fr}
}
@media (max-width:1040px){
  .f-more{grid-template-columns:repeat(3,minmax(0,1fr))}
}
@media (max-width:720px){
  main{padding:0 14px}
  .top-in{padding:0 14px;gap:12px;height:56px}
  .filters{top:calc(56px + env(safe-area-inset-top))}
  .status{padding:0 10px}
  .status .s-long{display:none}
  .hero{padding:28px 0 20px}
  .lede{font-size:14.5px}
  .kpis{grid-template-columns:repeat(2,1fr)}
  .kpi{padding:14px}
  .kpi .k-v{font-size:22px}
  .f-row{padding:12px 12px 0;flex-wrap:wrap}
  .f-row .search{flex:1 1 100%}
  .f-row .seg{flex:1}
  .f-row .seg button{flex:1}
  .f-toggle{display:inline-flex}
  .f-more{display:none;grid-template-columns:1fr 1fr;padding:12px}
  .filters.open .f-more{display:grid}
  .filters{position:relative;top:auto}
  .f-foot{padding:10px 12px}
  .f-foot .seg{width:100%}
  .f-foot .seg button{flex:1}
  .f-res{margin-left:0}
  #f-reset{margin-left:auto}
  .grid{grid-template-columns:1fr;gap:14px}
  .toolbar{grid-template-columns:1fr 1fr}
  .toolbar .seg{grid-column:1/-1;justify-self:start}
  .panel{padding:16px}
  .mkt{grid-template-columns:1fr}
  .chart{height:230px}
  .calc{grid-template-columns:1fr}
}
@media (max-width:380px){ .brand span{display:none} }
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation:none!important;transition:none!important}
}
</style>
</head>
<body>
<header class="top">
  <div class="top-in">
    <button class="brand" data-view="nabidky" aria-label="Hlídač aut – nabídky">
      <svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="#c5f82a"/><path d="M8.5 20.5a7.5 7.5 0 0 1 15 0" fill="none" stroke="#0b0c0e" stroke-width="2.4" stroke-linecap="round"/><path d="M16 20.5l4.2-5" stroke="#0b0c0e" stroke-width="2.4" stroke-linecap="round"/><circle cx="16" cy="20.5" r="1.9" fill="#0b0c0e"/></svg>
      <span>Hlídač aut</span>
    </button>
    <nav class="tabs" aria-label="Sekce">
      <button data-view="nabidky">Nabídky</button>
      <button data-view="cena">Odhad ceny</button>
      <button data-view="trh">Trh</button>
    </nav>
    <div class="top-r">
      <div class="status" id="status" role="status"><i></i><span></span></div>
      <button class="icon-btn" id="theme" aria-label="Přepnout vzhled" title="Přepnout světlý / tmavý vzhled">
        <svg class="th-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/></svg>
        <svg class="th-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>
      </button>
    </div>
  </div>
</header>

<main id="main">
  <section id="v-nabidky" class="view">
    <div class="hero">
      <div class="eyebrow">Auta a motorky z Bazoše</div>
      <h1>Najdi auto za správnou cenu.</h1>
      <p class="lede">Hlídač každý den projde nové inzeráty, porovná je s cenami podobných vozidel a ukáže jen ty, které jsou výrazně pod obvyklou cenou.</p>
    </div>
    <div class="kpis" id="stats"></div>

    <div class="filters" id="filters">
      <div class="f-row">
        <label class="search"><span class="sr">Hledat</span>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
          <input type="search" id="f-q" placeholder="Hledat model, motor nebo místo…" autocomplete="off" enterkeyhint="search">
        </label>
        <div class="seg" id="f-web" role="group" aria-label="Druh vozidla"></div>
        <button class="btn f-toggle" id="f-toggle" aria-expanded="false" aria-controls="f-more">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 6h16M7 12h10M10 18h4"/></svg>Filtry<span class="count" id="f-count"></span>
        </button>
      </div>
      <div class="f-more" id="f-more">
        <label class="field"><span>Značka</span><select id="f-brand"></select></label>
        <label class="field"><span>Model</span><select id="f-model"></select></label>
        <label class="field"><span>Sleva oproti trhu</span>
          <select id="f-min"><option value="0">Jakákoli</option><option value="20">aspoň 20 %</option>
            <option value="30">aspoň 30 %</option><option value="40">aspoň 40 %</option></select></label>
        <label class="field"><span>Cena</span>
          <select id="f-max"><option value="0">Jakákoli</option><option value="30000">do 30 000 Kč</option>
            <option value="50000">do 50 000 Kč</option><option value="75000">do 75 000 Kč</option></select></label>
        <label class="field"><span>Řazení</span>
          <select id="f-sort"><option value="sleva">Nejvýhodnější</option><option value="datum">Nejnovější</option>
            <option value="cena">Nejlevnější</option></select></label>
      </div>
      <div class="f-foot">
        <div class="seg" id="f-show" role="group" aria-label="Zobrazit"></div>
        <label class="switch"><input type="checkbox" id="f-gone"><i></i><span>Zobrazit prodané</span></label>
        <span class="f-res" id="f-res" aria-live="polite"></span>
        <button class="btn link" id="f-reset" hidden>Zrušit filtry</button>
      </div>
    </div>

    <div id="list" class="grid"></div>
    <div class="more-wrap"><button class="btn" id="more" hidden></button></div>
    <p class="note">Obvyklá cena = medián nabídkových cen stejného modelu (±1 rok, podobný nájezd; když je dost dat, i stejné palivo, převodovka a výkon) na Bazoši za posledních 180 dní. Nezohledňuje výbavu ani technický stav. Oblíbené a skryté se pamatují jen v tomto zařízení.</p>
  </section>

  <section id="v-cena" class="view hide">
    <div class="sec-head">
      <div class="eyebrow">Odhad ceny</div>
      <h2>Cenová analýza modelu</h2>
      <p class="lede">Obvyklé nabídkové ceny podle ročníku, spočítané ze skutečných inzerátů na Bazoši za posledních 180 dní.</p>
    </div>
    <div class="panel toolbar">
      <div class="seg" id="c-web" role="group" aria-label="Druh vozidla"></div>
      <label class="field"><span>Značka</span><select id="c-brand"></select></label>
      <label class="field"><span>Model</span><select id="c-model"></select></label>
    </div>
    <div id="c-out"></div>
  </section>

  <section id="v-trh" class="view hide">
    <div class="sec-head">
      <div class="eyebrow">Trh</div>
      <h2>Přehled trhu</h2>
      <p class="lede">Co hlídač sleduje, které modely se nabízejí nejčastěji a jak velké slevy nalezené nabídky mají.</p>
    </div>
    <div id="trh"></div>
  </section>
</main>

<nav class="tabbar" aria-label="Sekce">
  <button data-view="nabidky"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20.6 13.4 13.4 20.6a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8z"/><circle cx="7.5" cy="7.5" r="1.5"/></svg>Nabídky</button>
  <button data-view="cena"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="2" width="16" height="20" rx="2"/><path d="M8 6h8M8 10h2M14 10h2M8 14h2M14 14h2M8 18h2M14 18h2"/></svg>Odhad ceny</button>
  <button data-view="trh"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/></svg>Trh</button>
</nav>
<div id="tip" hidden></div>

<script type="application/json" id="data">__DATA__</script>
<script>
(function () {
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const fmt = n => n == null ? '?' : n.toLocaleString('cs-CZ');
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const kc = n => fmt(n) + ' Kč';
const short = n => n >= 1e6 ? (n / 1e6).toLocaleString('cs-CZ', {maximumFractionDigits: 1}) + ' mil.' : n >= 1000 ? Math.round(n / 1000) + ' tis.' : String(n);
const NAMES = {skoda:'Škoda', citroen:'Citroën', 'alfa romeo':'Alfa Romeo', bmw:'BMW', ktm:'KTM', cz:'ČZ',
  'harley davidson':'Harley-Davidson', 'mv agusta':'MV Agusta', 'cf moto':'CFMoto', kia:'Kia', mg:'MG', ds:'DS',
  tgb:'TGB', sym:'SYM', mz:'MZ', 'can am':'Can-Am', pionyr:'Pionýr', moskvic:'Moskvič', uaz:'UAZ', aro:'ARO'};
const cap = s => NAMES[s] || s.replace(/(^|\s)\S/g, c => c.toUpperCase());
const modelName = mo => mo.startsWith('rada') ? 'řada ' + mo.slice(5) : /^i[x]?\d/.test(mo) ? mo : (mo.length <= 2 || /\d/.test(mo)) ? mo.toUpperCase() : cap(mo);
const label = m => { const [b, mo] = m.split('|'); return cap(b) + ' ' + modelName(mo); };
const norm = s => String(s ?? '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
const store = { get(k, d) { try { return localStorage.getItem(k) ?? d } catch { return d } },
                set(k, v) { try { localStorage.setItem(k, v) } catch {} } };
const plural = (n, one, few, many) => n === 1 ? one : n >= 2 && n <= 4 ? few : many;

const IC = {
  star: f => `<svg viewBox="0 0 24 24" fill="${f ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M12 3l2.8 5.7 6.2.9-4.5 4.4 1.1 6.2L12 17.3 6.4 20.2l1.1-6.2L3 9.6l6.2-.9z"/></svg>`,
  hide: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3l18 18"/><path d="M10.6 5.1A10 10 0 0 1 12 5c6 0 9.5 7 9.5 7a17 17 0 0 1-2.6 3.4M6.6 6.6A17 17 0 0 0 2.5 12S6 19 12 19a9.6 9.6 0 0 0 5.4-1.6"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/></svg>',
  show: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 12S6 5 12 5s9.5 7 9.5 7-3.5 7-9.5 7-9.5-7-9.5-7z"/><circle cx="12" cy="12" r="3"/></svg>',
  pin: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/></svg>',
  clock: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
  cal: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/></svg>',
  road: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 21 9 3M19 21 15 3M12 5v2M12 11v2M12 17v2"/></svg>',
  fuel: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 21V5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v16M3 21h12M4 10h10"/><path d="M14 8h2a2 2 0 0 1 2 2v6a1.5 1.5 0 0 0 3 0V9l-3-3"/></svg>',
  gear: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="6" cy="6" r="2"/><circle cx="12" cy="6" r="2"/><circle cx="18" cy="6" r="2"/><circle cx="6" cy="18" r="2"/><circle cx="12" cy="18" r="2"/><path d="M6 8v8M12 8v8M18 8v4H6"/></svg>',
  bolt: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M13 2 4 14h7l-1 8 9-12h-7z"/></svg>',
  car: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 17H3v-5l2.2-5.2A2 2 0 0 1 7 5.5h10a2 2 0 0 1 1.8 1.3L21 12v5h-2"/><path d="M3 12h18"/><circle cx="7" cy="17" r="2"/><circle cx="17" cy="17" r="2"/><path d="M9 17h6"/></svg>',
  search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>',
  inbox: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 13h5l1.5 3h5L16 13h5"/><path d="M5.5 5h13L21 13v6H3v-6z"/></svg>',
  warn: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17.5v.5"/></svg>',
  chart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/></svg>',
};
const emptyState = (icon, title, text, action = '', err = false) =>
  `<div class="empty${err ? ' err' : ''}"><div class="ic">${IC[icon]}</div><h4>${title}</h4><p>${text}</p>${action}</div>`;

// ---------- vzhled (výchozí tmavý)
const root = document.documentElement;
function applyTheme(t) {
  root.dataset.theme = t;
  $('meta[name="theme-color"]').setAttribute('content', t === 'light' ? '#f3f4f1' : '#0b0c0e');
  $('#theme').setAttribute('aria-label', t === 'light' ? 'Přepnout na tmavý vzhled' : 'Přepnout na světlý vzhled');
}
applyTheme(root.dataset.theme === 'light' ? 'light' : 'dark');
$('#theme').onclick = () => { const t = root.dataset.theme === 'light' ? 'dark' : 'light'; store.set('theme', t); applyTheme(t); };

// ---------- bublina s hodnotou u grafů
const tip = $('#tip');
function tipAt(html, x, y) {
  tip.innerHTML = html; tip.hidden = false;
  const w = tip.offsetWidth / 2 + 8;
  tip.style.left = Math.min(Math.max(x, w), innerWidth - w) + 'px';
  tip.style.top = Math.max(y, tip.offsetHeight + 16) + 'px';
}
document.addEventListener('pointerover', e => {
  const el = e.target.closest('[data-tip]'); if (!el) return;
  const r = el.getBoundingClientRect(); tipAt(el.dataset.tip, r.left + r.width / 2, r.top);
});
document.addEventListener('pointerout', e => {
  const el = e.target.closest('[data-tip]'); if (el && !el.contains(e.relatedTarget)) tip.hidden = true;
});
addEventListener('scroll', () => { tip.hidden = true }, {passive: true});

// ---------- fotky: skeleton, dokud se nenačtou; při chybě náhradní obrázek
document.addEventListener('load', e => {
  if (e.target.tagName === 'IMG' && e.target.parentNode.classList.contains('ph')) e.target.parentNode.classList.add('ok');
}, true);
document.addEventListener('error', e => {
  const img = e.target; if (img.tagName !== 'IMG' || !img.parentNode.classList.contains('ph')) return;
  if (img.dataset.fb && img.getAttribute('src') !== img.dataset.fb) { img.src = img.dataset.fb; return; }
  img.parentNode.classList.add('err');
}, true);
// Bazoš má u každé fotky i větší verzi (/img/1/ místo náhledu /img/1t/); když není, použije se náhled.
const bigImg = u => /\/img\/1t\//.test(u || '') ? u.replace('/img/1t/', '/img/1/') : u;

let D;
try {
  D = JSON.parse(document.getElementById('data').textContent);
  if (!D || !Array.isArray(D.nabidky) || !Array.isArray(D.hledani)) throw new Error('neplatná data');
} catch (err) {
  $('#main').innerHTML = '<div style="padding:48px 0">' + emptyState('warn', 'Data se nepodařilo načíst',
    'Přehled je pravděpodobně poškozený nebo se právě aktualizuje. Zkuste stránku za chvíli obnovit. Pokud potíž trvá, pomůže ručně spustit hlídač na GitHubu (Actions → Run workflow).',
    '<button class="btn" onclick="location.reload()">Obnovit stránku</button>', true) + '</div>';
  console.error(err);
  return;
}

const webs = [...new Set(D.hledani.map(h => h.web))];
const webName = w => w === 'motorky' ? 'Motorky' : 'Auta';
const podFor = w => (D.hledani.find(h => h.web === w) || {}).pod || 15;
const daysAgo = d => Math.round((new Date(D.dnes) - new Date(d)) / 864e5);

// ---------- stav aktualizace
(function () {
  const t = new Date(), today = `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, '0')}-${String(t.getDate()).padStart(2, '0')}`;
  const age = Math.round((new Date(today) - new Date(D.dnes)) / 864e5);
  const time = (D.aktualizace.split(' ').pop() || '');
  const el = $('#status');
  el.classList.toggle('stale', age > 1);
  el.querySelector('span').innerHTML = age <= 0 ? `<span class="s-long">Aktualizováno </span>dnes ${esc(time)}`
    : age === 1 ? `<span class="s-long">Aktualizováno </span>včera ${esc(time)}`
    : `Data ${age} ${plural(age, 'den', 'dny', 'dní')} stará`;
  el.title = 'Poslední aktualizace ' + D.aktualizace + '. Hlídač kontroluje nové inzeráty každý den kolem 15:00.';
})();

// ---------- navigace
const VIEWS = ['nabidky', 'cena', 'trh'];
function show(v) {
  if (!VIEWS.includes(v)) v = 'nabidky';
  for (const s of VIEWS) $('#v-' + s).classList.toggle('hide', s !== v);
  $$('.tabs [data-view], .tabbar [data-view]').forEach(b => {
    b.classList.toggle('on', b.dataset.view === v);
    b.dataset.view === v ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current');
  });
  store.set('view', v); window.scrollTo(0, 0); tip.hidden = true;
  if (v === 'cena') renderAnalysis();
}
$$('[data-view]').forEach(b => b.onclick = () => show(b.dataset.view));

function seg(el, opts, cur, cb) {
  el.innerHTML = opts.map(([v, t]) => `<button data-v="${v}" class="${v === cur ? 'on' : ''}" aria-pressed="${v === cur}">${t}</button>`).join('');
  el.querySelectorAll('button').forEach(b => b.onclick = () => {
    el.querySelectorAll('button').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', x === b); });
    cb(b.dataset.v);
  });
}

// ---------- nabídky
const loadSet = k => { try { return new Set(JSON.parse(localStorage.getItem(k) || '[]')) } catch { return new Set() } };
const saveSet = (k, v) => { try { localStorage.setItem(k, JSON.stringify([...v])) } catch {} };
const fav = loadSet('fav'), hid = loadSet('hid');
const brandOf = x => x.mo ? x.mo.split('|')[0] : '';
const st = { web: store.get('web', 'vse'), sort: store.get('sort', 'sleva'), min: +store.get('min', 0),
             brand: store.get('brand', ''), model: store.get('model', ''), max: +store.get('max', 0),
             show: 'vse', gone: store.get('gone', '0') === '1', q: '' };
const PAGE = 60;
let limit = PAGE;

function fillBrandFilter() {
  const counts = {};
  D.nabidky.filter(x => st.web === 'vse' || x.w === st.web).forEach(x => { const b = brandOf(x); if (b) counts[b] = (counts[b] || 0) + 1; });
  const brands = Object.keys(counts).sort((a, b) => cap(a).localeCompare(cap(b), 'cs'));
  if (st.brand && !brands.includes(st.brand)) st.brand = '';
  $('#f-brand').innerHTML = '<option value="">Všechny značky</option>' +
    brands.map(b => `<option value="${esc(b)}">${esc(cap(b))} (${counts[b]})</option>`).join('');
  $('#f-brand').value = st.brand;
  fillModelFilter();
}
function fillModelFilter() {
  const sel = $('#f-model');
  if (!st.brand) { st.model = ''; sel.innerHTML = '<option value="">Nejdřív vyberte značku</option>'; sel.disabled = true; return; }
  const counts = {};
  D.nabidky.filter(x => (st.web === 'vse' || x.w === st.web) && brandOf(x) === st.brand)
    .forEach(x => { counts[x.mo] = (counts[x.mo] || 0) + 1; });
  const models = Object.keys(counts).sort((a, b) => modelName(a.split('|')[1]).localeCompare(modelName(b.split('|')[1]), 'cs'));
  if (st.model && !models.includes(st.model)) st.model = '';
  sel.disabled = false;
  sel.innerHTML = '<option value="">Všechny modely</option>' +
    models.map(m => `<option value="${esc(m)}">${esc(modelName(m.split('|')[1]))} (${counts[m]})</option>`).join('');
  sel.value = st.model;
}
function renderShow() {
  seg($('#f-show'), [['vse', 'Vše'], ['fav', `Oblíbené <span class="num">${fav.size}</span>`], ['hid', `Skryté <span class="num">${hid.size}</span>`]], st.show,
      v => { st.show = v; renderList(); });
}
$('#f-sort').value = st.sort; $('#f-min').value = st.min; $('#f-max').value = st.max; $('#f-gone').checked = st.gone;
seg($('#f-web'), [['vse', 'Vše'], ...webs.map(w => [w, webName(w)])], st.web,
    v => { st.web = v; store.set('web', v); fillBrandFilter(); renderList(); });
$('#f-sort').onchange = e => { st.sort = e.target.value; store.set('sort', st.sort); renderList(); };
$('#f-min').onchange = e => { st.min = +e.target.value; store.set('min', st.min); renderList(); };
$('#f-max').onchange = e => { st.max = +e.target.value; store.set('max', st.max); renderList(); };
$('#f-brand').onchange = e => { st.brand = e.target.value; store.set('brand', st.brand); st.model = ''; store.set('model', ''); fillModelFilter(); renderList(); };
$('#f-model').onchange = e => { st.model = e.target.value; store.set('model', st.model); renderList(); };
$('#f-gone').onchange = e => { st.gone = e.target.checked; store.set('gone', st.gone ? '1' : '0'); renderList(); };
let qTimer;
$('#f-q').oninput = e => { clearTimeout(qTimer); qTimer = setTimeout(() => { st.q = e.target.value.trim(); renderList(); }, 120); };
$('#f-toggle').onclick = () => {
  const open = $('#filters').classList.toggle('open');
  $('#f-toggle').setAttribute('aria-expanded', open);
};
function resetFilters() {
  Object.assign(st, {brand: '', model: '', min: 0, max: 0, q: '', show: 'vse', gone: false});
  for (const k of ['brand', 'model']) store.set(k, '');
  store.set('min', 0); store.set('max', 0); store.set('gone', '0');
  $('#f-q').value = ''; $('#f-min').value = 0; $('#f-max').value = 0; $('#f-gone').checked = false;
  fillBrandFilter(); renderShow(); renderList();
}
$('#f-reset').onclick = resetFilters;
$('#list').onclick = e => {
  if (e.target.closest('[data-reset]')) { resetFilters(); return; }
  const b = e.target.closest('button[data-a]'); if (!b) return;
  const id = b.dataset.id, set = b.dataset.a === 'fav' ? fav : hid;
  set.has(id) ? set.delete(id) : set.add(id);
  saveSet(b.dataset.a, set); renderShow(); renderList(false);
};
$('#more').onclick = () => { limit += PAGE; renderList(false); };

function renderStats() {
  const n = D.nabidky.filter(x => !x.x), today = n.filter(x => daysAgo(x.d) === 0).length;
  const total = D.hledani.reduce((a, h) => a + h.pocet, 0);
  const avg = n.length ? Math.round(n.reduce((a, x) => a + x.s, 0) / n.length) : null;
  const kpi = (l, v, h, acc) => `<div class="kpi"><div class="k-l">${l}</div><div class="k-v${acc ? ' acc' : ''}">${v}</div><div class="k-h">${h}</div></div>`;
  $('#stats').innerHTML =
    kpi('Nové dnes', fmt(today), 'z poslední denní kontroly', today > 0) +
    kpi('Dostupné nabídky', fmt(n.length), 'pod cenou trhu, za 30 dní') +
    kpi('Sledované inzeráty', fmt(total), 'v databázi pro výpočet cen') +
    kpi('Průměrná sleva', avg == null ? '–' : avg + '<small>%</small>', 'u dostupných nabídek');
}

function dealLabel(x) {
  if (x.x) return '';
  if (x.s >= 30) return '<span class="tag good">Výrazně pod cenou trhu</span>';
  if (x.s >= podFor(x.w)) return '<span class="tag good">Pod cenou trhu</span>';
  if (x.s > 0) return '<span class="tag">Blízko tržní ceny</span>';
  if (x.s < 0) return '<span class="tag warm">Nad tržní cenou</span>';
  return '<span class="tag">Za tržní cenu</span>';
}
function card(x) {
  const age = daysAgo(x.d), isFav = fav.has(x.id), isHid = hid.has(x.id);
  const specs = [x.y && [IC.cal, x.y], x.k && [IC.road, fmt(x.k) + ' km'], x.f && [IC.fuel, x.f], x.g && [IC.gear, x.g], x.kw && [IC.bolt, x.kw + ' kW']]
    .filter(Boolean).map(([i, t]) => `<span>${i}${esc(t)}</span>`).join('');
  const tags = dealLabel(x)
    + (!x.x && age === 0 ? '<span class="tag new">Nové</span>' : '')
    + (x.p0 && x.p0 > x.p ? '<span class="tag good">Zlevněno</span>' : '')
    + (x.p0 && x.p0 < x.p ? '<span class="tag warm">Zdraženo</span>' : '');
  const diff = x.m - x.p, scale = Math.max(x.m, x.p) * 1.08;
  const discCls = x.s > 0 ? '' : x.s < 0 ? ' up' : ' flat';
  const when = age <= 0 ? 'nalezeno dnes' : age === 1 ? 'nalezeno včera' : `nalezeno před ${age} dny`;
  return `<article class="card${x.x ? ' gone' : ''}">
    <a class="lnk" href="${esc(x.u)}" target="_blank" rel="noopener" aria-label="${esc(x.t)}, ${esc(kc(x.p))} – otevřít inzerát na Bazoši">
      <div class="ph">
        <img src="${esc(bigImg(x.i))}" data-fb="${esc(x.i)}" alt="" loading="lazy" decoding="async">
        <div class="noimg">${IC.car}</div>
        <span class="disc${discCls}">${x.s > 0 ? '−' + x.s : x.s < 0 ? '+' + -x.s : '±0'} %</span>
        ${x.x ? '<div class="gone-ov"><span>Prodáno / smazáno</span></div>' : ''}
      </div>
      <div class="body">
        <div class="tags">${tags}</div>
        <h3 class="t">${esc(x.t)}</h3>
        ${specs ? `<div class="specs">${specs}</div>` : ''}
        <div class="price-row"><span class="price">${fmt(x.p)}<small>Kč</small></span>${x.p0 && x.p0 !== x.p ? `<span class="old">${fmt(x.p0)} Kč</span>` : ''}</div>
        <div>
          <div class="cmp-track" title="Nabídka ${esc(kc(x.p))}, obvyklá cena ≈ ${esc(kc(x.m))}"><i class="${diff < 0 ? 'up' : ''}" style="width:${(x.p / scale * 100).toFixed(1)}%"></i><b style="left:${(x.m / scale * 100).toFixed(1)}%"></b></div>
          <div class="cmp-t" style="margin-top:8px">
            <span>${diff > 0 ? `<b class="gd">o ${kc(diff)} levněji</b>` : diff < 0 ? `<b class="wm">o ${kc(-diff)} dráž</b>` : '<b>za obvyklou cenu</b>'}</span>
            <span>obvykle ≈ <b>${kc(x.m)}</b></span>
          </div>
          <div class="cmp-t" style="margin-top:2px"><span>srovnáno s ${x.n} ${plural(x.n, 'podobným inzerátem', 'podobnými inzeráty', 'podobnými inzeráty')}${x.c ? ': ' + esc(x.c) : ''}</span></div>
        </div>
        <div class="foot"><span>${x.l ? IC.pin + esc(x.l) : ''}</span><span>${IC.clock}${when}</span></div>
      </div>
    </a>
    <div class="acts">
      <button class="act${isFav ? ' on' : ''}" data-a="fav" data-id="${esc(x.id)}" aria-pressed="${isFav}" aria-label="${isFav ? 'Odebrat z oblíbených' : 'Přidat do oblíbených'}" title="${isFav ? 'Odebrat z oblíbených' : 'Přidat do oblíbených'}">${IC.star(isFav)}</button>
      <button class="act" data-a="hid" data-id="${esc(x.id)}" aria-label="${isHid ? 'Znovu zobrazit' : 'Skrýt'}" title="${isHid ? 'Znovu zobrazit' : 'Skrýt'}">${isHid ? IC.show : IC.hide}</button>
    </div>
  </article>`;
}

function renderList(reset = true) {
  if (reset) limit = PAGE;
  const q = norm(st.q).split(/\s+/).filter(Boolean);
  let n = D.nabidky.filter(x => (st.web === 'vse' || x.w === st.web) && x.s >= st.min
    && (!st.brand || brandOf(x) === st.brand) && (!st.model || x.mo === st.model) && (!st.max || x.p <= st.max)
    && (st.gone || !x.x || fav.has(x.id))
    && (st.show === 'fav' ? fav.has(x.id) : st.show === 'hid' ? hid.has(x.id) : !hid.has(x.id))
    && (!q.length || (h => q.every(w => h.includes(w)))(norm([x.t, x.mo && label(x.mo), x.l, x.f, x.g, x.y].join(' ')))));
  const key = { sleva: x => -x.s, datum: x => -new Date(x.d) - x.s / 1000, cena: x => x.p }[st.sort];
  n.sort((a, b) => key(a) - key(b));

  const active = [st.brand, st.model, st.min, st.max].filter(Boolean).length;
  $('#f-count').textContent = active || '';
  const anyFilter = active || st.q || st.show !== 'vse' || st.gone;
  $('#f-reset').hidden = !anyFilter;
  $('#f-res').innerHTML = `<b>${fmt(n.length)}</b> ${plural(n.length, 'nabídka', 'nabídky', 'nabídek')}`;

  if (!n.length) {
    const resetBtn = '<button class="btn" data-reset>Zrušit filtry</button>';
    $('#list').innerHTML = !D.nabidky.length
      ? emptyState('inbox', 'Zatím tu nic není', 'Hlídač každý den kolem 15:00 projde nové inzeráty a výhodné nabídky se objeví tady.')
      : st.show === 'fav' ? emptyState('inbox', 'Zatím nemáte žádné oblíbené', 'Přidáte je hvězdičkou v rohu fotky u nabídky. Pamatují se v tomto zařízení.')
      : st.show === 'hid' ? emptyState('inbox', 'Nemáte nic skrytého', 'Nabídky, které vás nezajímají, skryjete ikonou přeškrtnutého oka.')
      : emptyState('search', 'Žádná nabídka neodpovídá filtru', 'Zkuste upravit hledaný text nebo zmírnit některé z filtrů.', resetBtn);
    $('#more').hidden = true;
    return;
  }
  $('#list').innerHTML = n.slice(0, limit).map(card).join('');
  $$('#list .ph img').forEach(img => { if (img.complete && img.naturalWidth) img.parentNode.classList.add('ok'); });
  const rest = n.length - limit;
  $('#more').hidden = rest <= 0;
  $('#more').textContent = `Zobrazit další (${fmt(Math.min(rest, PAGE))} z ${fmt(rest)})`;
}

// ---------- odhad ceny
const cs = { web: webs[0] };
seg($('#c-web'), webs.map(w => [w, webName(w)]), cs.web, v => { cs.web = v; fillBrands(); });
function trh() { return Object.assign({}, ...D.hledani.filter(h => h.web === cs.web).map(h => h.trh)); }
function fillBrands(pick) {
  const t = trh();
  const brands = [...new Set(Object.keys(t).map(m => m.split('|')[0]))].sort((a, b) => a.localeCompare(b, 'cs'));
  $('#c-brand').innerHTML = brands.map(b => `<option value="${esc(b)}">${esc(cap(b))}</option>`).join('');
  const pref = pick ? pick.split('|')[0] : cs.web === 'auto' ? 'skoda' : 'honda';
  if (brands.includes(pref)) $('#c-brand').value = pref;
  fillModels(pick);
}
function fillModels(pick) {
  const t = trh(), b = $('#c-brand').value;
  const models = Object.keys(t).filter(m => m.split('|')[0] === b)
    .map(m => [m, Object.values(t[m]).reduce((a, r) => a + r[1], 0)]).sort((x, y) => y[1] - x[1]);
  $('#c-model').innerHTML = models.map(([m, c]) => `<option value="${esc(m)}">${esc(modelName(m.split('|')[1]))} (${c})</option>`).join('');
  if (pick && t[pick]) $('#c-model').value = pick;
  renderAnalysis();
}
$('#c-brand').onchange = () => fillModels(); $('#c-model').onchange = () => renderAnalysis();

function niceMax(v) {
  const p = Math.pow(10, Math.floor(Math.log10(v))), f = v / p;
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * p;
}
function drawChart(el, rows) {
  const ys = Object.keys(rows).map(Number).sort((a, b) => a - b);
  const W = el.clientWidth, H = el.clientHeight; if (!W) return;
  const L = 52, R = 12, T = 10, B = 26, iw = W - L - R, ih = H - T - B;
  const top = niceMax(Math.max(...ys.map(y => rows[y][3])) * 1.05);
  const x = i => L + (ys.length === 1 ? iw / 2 : i / (ys.length - 1) * iw);
  const y = v => T + ih - v / top * ih;
  let g = '<g class="ax">';
  for (let i = 0; i <= 4; i++) { const v = top / 4 * i, yy = y(v).toFixed(1);
    g += `<line x1="${L}" x2="${W - R}" y1="${yy}" y2="${yy}"${i ? ' stroke-dasharray="2 4"' : ''}/><text x="${L - 10}" y="${yy}" dy="4" text-anchor="end">${v ? short(v) : '0'}</text>`; }
  const every = Math.max(1, Math.ceil(ys.length / Math.max(2, Math.floor(iw / 48))));
  ys.forEach((yr, i) => { if (i % every === 0)
    g += `<text x="${x(i).toFixed(1)}" y="${H - 6}" text-anchor="middle">${yr}</text>`; });
  g += '</g>';
  const band = ys.map((yr, i) => `${x(i).toFixed(1)},${y(rows[yr][3]).toFixed(1)}`).join(' ') + ' ' +
    ys.slice().reverse().map((yr, j) => `${x(ys.length - 1 - j).toFixed(1)},${y(rows[yr][2]).toFixed(1)}`).join(' ');
  const line = ys.map((yr, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(rows[yr][0]).toFixed(1)}`).join('');
  const dots = ys.map((yr, i) => `<circle cx="${x(i).toFixed(1)}" cy="${y(rows[yr][0]).toFixed(1)}" r="${ys.length > 18 ? 3 : 4}" fill="var(--accent)" stroke="var(--surface)" stroke-width="2"/>`).join('');
  el.innerHTML = `<svg role="img" aria-label="Graf obvyklé ceny podle ročníku">${g}
    ${ys.length > 1 ? `<polygon points="${band}" fill="var(--accent-soft)" stroke="var(--accent-line)" stroke-width="1"/>` : `<line x1="${x(0)}" x2="${x(0)}" y1="${y(rows[ys[0]][3])}" y2="${y(rows[ys[0]][2])}" stroke="var(--accent-line)" stroke-width="10" stroke-linecap="round"/>`}
    <path d="${line}" fill="none" stroke="var(--accent)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>
    <line class="xh" x1="0" x2="0" y1="${T}" y2="${T + ih}" stroke="var(--line-3)" stroke-dasharray="3 3" visibility="hidden"/>
    ${dots}<circle class="hl" r="6" fill="var(--accent)" stroke="var(--surface)" stroke-width="2.5" visibility="hidden"/>
    <rect x="${L}" y="${T}" width="${iw}" height="${ih}" fill="transparent"/></svg>`;
  const svg = el.firstChild, xh = svg.querySelector('.xh'), hl = svg.querySelector('.hl');
  const move = e => {
    const r = svg.getBoundingClientRect(), px = e.clientX - r.left;
    let i = ys.length === 1 ? 0 : Math.round((px - L) / iw * (ys.length - 1)); i = Math.max(0, Math.min(ys.length - 1, i));
    const yr = ys[i], [med, n, lo, hi] = rows[yr], cx = x(i), cy = y(med);
    xh.setAttribute('x1', cx); xh.setAttribute('x2', cx); xh.setAttribute('visibility', 'visible');
    hl.setAttribute('cx', cx); hl.setAttribute('cy', cy); hl.setAttribute('visibility', 'visible');
    tipAt(`<b>Ročník ${yr}</b><br>Obvyklá cena: <b>${kc(med)}</b><br><span class="m">Rozpětí ${fmt(lo)} – ${fmt(hi)} Kč · ${n} inz.</span>`, r.left + cx, r.top + cy);
  };
  svg.addEventListener('pointermove', move); svg.addEventListener('pointerdown', move);
  svg.addEventListener('pointerleave', () => { tip.hidden = true; xh.setAttribute('visibility', 'hidden'); hl.setAttribute('visibility', 'hidden'); });
}

function renderAnalysis() {
  const m = $('#c-model').value, rows = m && trh()[m];
  const out = $('#c-out');
  if (!rows) {
    out.innerHTML = emptyState('chart', 'Pro tento výběr zatím není dost dat', 'Cenová analýza se ukáže u modelů, které mají v databázi aspoň 3 inzeráty ze stejného ročníku.');
    return;
  }
  const ys = Object.keys(rows).map(Number).sort((a, b) => b - a);
  const total = ys.reduce((a, yr) => a + rows[yr][1], 0), newest = ys[0];
  const cheapest = ys.reduce((a, yr) => rows[yr][0] < rows[a][0] ? yr : a, ys[0]);
  const kpi = (l, v, h) => `<div class="kpi"><div class="k-l">${l}</div><div class="k-v">${v}</div><div class="k-h">${h}</div></div>`;
  const max = Math.max(...ys.map(y => rows[y][3]));
  out.innerHTML = `
  <div class="ana">
    <div class="panel">
      <div class="panel-h"><div><h3>${esc(label(m))}</h3><div class="sub">Obvyklá nabídková cena podle ročníku</div></div></div>
      <div class="kpis in" style="grid-template-columns:repeat(3,1fr)">
        ${kpi('Inzerátů v analýze', fmt(total), 'za posledních 180 dní')}
        ${kpi('Ročníky', ys.length > 1 ? `${ys[ys.length - 1]}–${newest}` : newest, `${ys.length} ${plural(ys.length, 'ročník', 'ročníky', 'ročníků')} s dostatkem dat`)}
        ${kpi(`Ročník ${newest}`, short(rows[newest][0]) + '<small>Kč</small>', 'obvyklá cena nejnovějšího')}
      </div>
      <div class="chart" id="c-chart"></div>
      <div class="legend"><span><i></i>Obvyklá cena (medián)</span><span><i class="band"></i>Běžné rozpětí (prostřední polovina nabídek)</span></div>
    </div>
    <div class="panel">
      <h3>Porovnat konkrétní nabídku</h3>
      <div class="sub" style="margin-bottom:16px">Zadejte ročník a cenu z inzerátu, který zvažujete.</div>
      <div class="calc">
        <label class="field"><span>Ročník</span><select id="k-year">${ys.map(yr => `<option value="${yr}">${yr}</option>`).join('')}</select></label>
        <label class="field"><span>Cena v inzerátu (Kč)</span><input type="number" id="k-price" inputmode="numeric" min="0" step="1000" placeholder="např. ${fmt(Math.round(rows[newest][0] * 0.9 / 1000) * 1000)}"></label>
      </div>
      <div id="k-out"></div>
    </div>
  </div>
  <div class="panel">
    <div class="panel-h"><div><h3>Ceny podle ročníku</h3><div class="sub">Nejlevnější ročník podle obvyklé ceny: ${cheapest} (${kc(rows[cheapest][0])})</div></div></div>
    <div class="table-wrap"><table><thead><tr><th>Ročník</th><th>Obvyklá cena</th><th class="rng">Běžné rozpětí (25–75 %)</th><th>Inzerátů</th></tr></thead><tbody>` +
    ys.map(yr => { const [med, n, lo, hi] = rows[yr];
      return `<tr><td>${yr}</td><td><b>${fmt(med)}</b> Kč</td>
        <td class="rng"><div class="bar" data-tip="${esc(`<b>${yr}</b>: ${fmt(lo)} – ${fmt(hi)} Kč<br><span class='m'>obvykle ${kc(med)}</span>`)}"><i style="left:${(lo / max * 100).toFixed(1)}%;width:${Math.max(1, (hi - lo) / max * 100).toFixed(1)}%"></i><b style="left:${(med / max * 100).toFixed(1)}%"></b></div><small>${fmt(lo)} – ${fmt(hi)} Kč</small></td>
        <td>${n}</td></tr>`; }).join('') +
    `</tbody></table></div>
    <p class="note" style="margin:14px 0 0">Nabídkové ceny z Bazoše za posledních 180 dní, jen ročníky s aspoň 3 inzeráty. Tento přehled bere v úvahu jen model a ročník; obvyklá cena u nalezených nabídek se navíc počítá i podle nájezdu a výbavy, proto se může lišit.</p>
  </div>`;
  drawChart($('#c-chart'), rows);
  const calc = () => {
    const yr = +$('#k-year').value, price = +$('#k-price').value, [med, n, lo, hi] = rows[yr];
    const o = $('#k-out');
    if (!price) { o.innerHTML = `<div class="verdict"><div class="v-big">${kc(med)}</div><p>obvyklá cena ročníku ${yr} (${n} inz.), běžně ${fmt(lo)} – ${fmt(hi)} Kč</p></div>`; return; }
    const pct = Math.round((1 - price / med) * 100), diff = med - price;
    const lo0 = Math.min(lo, price) * .85, hi0 = Math.max(hi, price) * 1.1, pos = v => ((v - lo0) / (hi0 - lo0) * 100).toFixed(1);
    const where = price < lo ? 'Levnější než většina podobných nabídek (pod spodní čtvrtinou trhu).'
      : price > hi ? 'Dražší než většina podobných nabídek (nad horní čtvrtinou trhu).' : 'V běžném rozpětí, za které se tento ročník nabízí.';
    o.innerHTML = `<div class="verdict">
      <div class="v-big ${pct > 0 ? 'gd' : pct < 0 ? 'wm' : ''}">${pct > 0 ? pct + ' % pod' : pct < 0 ? -pct + ' % nad' : 'Přesně na'} obvyklou cenou</div>
      <p>${diff ? `o ${kc(Math.abs(diff))} ${diff > 0 ? 'levněji' : 'dráž'} než obvyklých ${kc(med)}. ` : ''}${where}</p>
      <div class="gauge" aria-hidden="true">
        <div class="g-track"></div>
        <div class="g-band" style="left:${pos(lo)}%;width:${(pos(hi) - pos(lo)).toFixed(1)}%"></div>
        <div class="g-med" style="left:${pos(med)}%"></div>
        <div class="g-you${pct < 0 ? ' up' : ''}" style="left:${pos(price)}%"></div>
        <div class="g-lab" style="left:${pos(lo)}%">${short(lo)}</div>
        <div class="g-lab" style="left:${pos(hi)}%">${short(hi)}</div>
        <div class="g-lab t" style="left:${pos(med)}%">obvykle</div>
      </div>
    </div>`;
  };
  $('#k-year').onchange = calc; $('#k-price').oninput = calc; calc();
}
let rT;
addEventListener('resize', () => { clearTimeout(rT); rT = setTimeout(() => {
  const el = $('#c-chart'), m = $('#c-model').value, rows = m && trh()[m];
  if (el && rows && !$('#v-cena').classList.contains('hide')) drawChart(el, rows);
}, 150); });

// ---------- trh
function renderTrh() {
  $('#trh').innerHTML = D.hledani.map((h, hi) => {
    const deals = D.nabidky.filter(x => x.w === h.web), avail = deals.filter(x => !x.x);
    const avg = avail.length ? Math.round(avail.reduce((a, x) => a + x.s, 0) / avail.length) : null;
    const kpi = (l, v, s) => `<div class="kpi"><div class="k-l">${l}</div><div class="k-v">${v}</div><div class="k-h">${s}</div></div>`;
    const topMax = Math.max(1, ...h.top.map(t => t[1]));
    const top = h.top.length ? h.top.map(([m, c]) => {
      const inner = `<span class="hb-n">${esc(label(m))}</span><span class="hb-bar"><i style="width:${(c / topMax * 100).toFixed(1)}%"></i></span><span class="hb-v">${fmt(c)}</span>`;
      return h.trh[m] ? `<button class="hb" data-model="${esc(m)}" data-web="${esc(h.web)}" title="Zobrazit cenovou analýzu">${inner}</button>` : `<div class="hb">${inner}</div>`;
    }).join('') : '<p class="sub">Zatím žádná data.</p>';
    // rozložení slev (po 5 %)
    let hist = '<p class="sub">Zatím žádné nabídky.</p>';
    if (deals.length) {
      const bins = {}; deals.forEach(x => { const b = Math.floor(x.s / 5) * 5; bins[b] = (bins[b] || 0) + 1; });
      const keys = Object.keys(bins).map(Number), lo = Math.min(...keys), hiK = Math.max(...keys), arr = [];
      for (let b = lo; b <= hiK; b += 5) arr.push([b, bins[b] || 0]);
      const mx = Math.max(...arr.map(a => a[1]));
      hist = `<div class="cols">${arr.map(([b, c]) => `<div class="c" data-tip="${esc(`<b>${b}–${b + 4} %</b> pod trhem<br>${c} ${plural(c, 'nabídka', 'nabídky', 'nabídek')}`)}"><i class="${c ? '' : 'z'}" style="height:${(c / mx * 100).toFixed(1)}%"></i></div>`).join('')}</div>
        <div class="cols-x even">${arr.map(([b]) => `<span>${b}</span>`).join('')}</div>`;
    }
    // nové nabídky podle dne (posledních 30 dní)
    const days = []; for (let i = 29; i >= 0; i--) { const d = new Date(D.dnes); d.setDate(d.getDate() - i); days.push(d.toISOString().slice(0, 10)); }
    const per = {}; deals.forEach(x => { per[x.d] = (per[x.d] || 0) + 1; });
    const dmx = Math.max(1, ...days.map(d => per[d] || 0));
    const dlab = d => { const [, mo, da] = d.split('-'); return `${+da}. ${+mo}.`; };
    const daily = `<div class="cols">${days.map(d => { const c = per[d] || 0;
      return `<div class="c" data-tip="${esc(`<b>${dlab(d)}</b><br>${c} ${plural(c, 'nová nabídka', 'nové nabídky', 'nových nabídek')}`)}"><i class="${c ? '' : 'z'}" style="height:${(c / dmx * 100).toFixed(1)}%"></i></div>`; }).join('')}</div>
      <div class="cols-x"><span>${dlab(days[0])}</span><span>${dlab(days[15])}</span><span>dnes</span></div>`;
    return `<div class="panel">
      <div class="panel-h"><div><h3>${esc(h.nazev)}</h3>
        <div class="sub">Hledá se do ${kc(h.cena_do)}${h.km_do ? ', do ' + fmt(h.km_do) + ' km' : ''}, aspoň ${h.pod} % pod obvyklou cenou</div></div></div>
      <div class="kpis in">
        ${kpi('Inzerátů v databázi', fmt(h.pocet), 'za posledních 180 dní')}
        ${kpi('Modelů s cenou', fmt(Object.keys(h.trh).length), 'mají dost dat pro odhad')}
        ${kpi('Nalezené nabídky', fmt(deals.length), `${fmt(avail.length)} stále v prodeji`)}
        ${kpi('Průměrná sleva', avg == null ? '–' : avg + '<small>%</small>', 'u dostupných nabídek')}
      </div>
      <div class="mkt">
        <div class="box"><h4>Nejčastější modely</h4><p class="sub">Počet inzerátů v databázi. Kliknutím otevřete cenovou analýzu.</p>${top}</div>
        <div class="box"><h4>Rozložení slev</h4><p class="sub">Kolik nalezených nabídek je o kolik procent pod obvyklou cenou.</p>${hist}</div>
        <div class="box wide"><h4>Nové výhodné nabídky podle dne</h4><p class="sub">Posledních 30 dní</p>${daily}</div>
      </div>
    </div>`;
  }).join('') || emptyState('chart', 'Zatím žádná data', 'Statistika trhu se ukáže po prvním běhu hlídače.');
}
$('#trh').onclick = e => {
  const b = e.target.closest('[data-model]'); if (!b) return;
  cs.web = b.dataset.web;
  seg($('#c-web'), webs.map(w => [w, webName(w)]), cs.web, v => { cs.web = v; fillBrands(); });
  fillBrands(b.dataset.model); show('cena');
};

renderStats(); fillBrandFilter(); renderShow(); renderList(); fillBrands(); renderTrh();
show(store.get('view', 'nabidky'));
})();
</script>
</body>
</html>
"""
