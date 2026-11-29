"""Sestaví webový přehled (site/index.html) z databáze trh.json."""

import json
import statistics
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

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
        model, year, _km, price, _day = v
        if model and year and price:
            by[model][year].append(price)
    out = {}
    for model, years in by.items():
        rows = {y: [int(statistics.median(p)), len(p), int(_q(p, .25)), int(_q(p, .75))]
                for y, p in years.items() if len(p) >= 3}
        if rows:
            out[model] = rows
    return out


def build(data: dict, config: dict):
    SITE.mkdir(exist_ok=True)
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
        "background_color": "#f6f7f9", "theme_color": "#1f6feb",
        "icons": [{"src": "icon.png", "sizes": "512x512", "type": "image/png"}],
    }, ensure_ascii=False), encoding="utf-8")
    icon = ROOT / "icon.png"
    if icon.exists():
        (SITE / "icon.png").write_bytes(icon.read_bytes())


TEMPLATE = r"""<!doctype html>
<html lang="cs">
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
<meta name="theme-color" content="#1f6feb">
<style>
:root{
  --bg:#f6f7f9;--card:#fff;--text:#1b1f24;--muted:#5f6b7a;--line:#e3e7ec;
  --accent:#1f6feb;--accent-soft:#e8f0fe;--good:#1a7f37;--good-soft:#dcf5e3;--price:#c4291c;
  --shadow:0 1px 2px rgba(16,24,40,.06),0 1px 3px rgba(16,24,40,.08);
}
@media (prefers-color-scheme:dark){:root{
  --bg:#0f1216;--card:#181c22;--text:#e8ebef;--muted:#9aa5b1;--line:#2a3038;
  --accent:#4c8dff;--accent-soft:#1b2a44;--good:#3fb950;--good-soft:#16301e;--price:#ff7b6b;
  --shadow:none;}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);
  font:15px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  padding-bottom:calc(72px + env(safe-area-inset-bottom))}
header{padding:calc(16px + env(safe-area-inset-top)) 16px 8px;max-width:900px;margin:0 auto}
h1{font-size:22px;margin:0}
.sub{color:var(--muted);font-size:13px;margin-top:2px}
main{max-width:900px;margin:0 auto;padding:0 16px}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:12px 0}
.stat{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 12px;box-shadow:var(--shadow)}
.stat b{display:block;font-size:20px;font-variant-numeric:tabular-nums}
.stat span{color:var(--muted);font-size:12px}
.filters{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0 12px;align-items:center}
.seg{display:inline-flex;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:2px}
.seg button{border:0;background:none;color:var(--muted);padding:6px 12px;border-radius:8px;font:inherit;font-size:14px;cursor:pointer}
.seg button.on{background:var(--accent-soft);color:var(--accent);font-weight:600}
select,input[type=number]{font:inherit;font-size:14px;padding:7px 10px;border-radius:10px;border:1px solid var(--line);
  background:var(--card);color:var(--text)}
.card{display:flex;gap:12px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:10px;
  margin-bottom:10px;box-shadow:var(--shadow);text-decoration:none;color:inherit}
.card img{width:120px;height:90px;object-fit:cover;border-radius:10px;flex:none;background:var(--line)}
.card .t{font-weight:600;line-height:1.3;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.row{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:4px}
.p{color:var(--price);font-weight:700;font-size:17px;font-variant-numeric:tabular-nums}
.badge{background:var(--good-soft);color:var(--good);font-weight:700;font-size:12px;border-radius:6px;padding:2px 6px}
.new{background:var(--accent-soft);color:var(--accent);font-weight:700;font-size:11px;border-radius:6px;padding:2px 6px}
.meta{color:var(--muted);font-size:13px}
.empty{background:var(--card);border:1px dashed var(--line);border-radius:14px;padding:24px;text-align:center;color:var(--muted)}
.panel{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px;box-shadow:var(--shadow);margin-bottom:12px}
.panel h2{font-size:16px;margin:0 0 10px}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
td,th{padding:7px 4px;border-bottom:1px solid var(--line);text-align:right;font-size:14px}
th{color:var(--muted);font-weight:500;font-size:12px}
td:first-child,th:first-child{text-align:left}
.bar{position:relative;height:8px;background:var(--line);border-radius:4px;min-width:80px}
.bar i{position:absolute;top:0;bottom:0;background:var(--accent);border-radius:4px;opacity:.55}
.bar b{position:absolute;top:-2px;width:3px;height:12px;background:var(--accent);border-radius:2px}
.topm{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--line);font-size:14px}
.topm:last-child{border:0}
nav{position:fixed;left:0;right:0;bottom:0;background:var(--card);border-top:1px solid var(--line);
  display:flex;justify-content:center;padding-bottom:env(safe-area-inset-bottom);z-index:5}
nav button{flex:1;max-width:220px;border:0;background:none;color:var(--muted);font:inherit;font-size:12px;
  padding:8px 0 10px;cursor:pointer;display:flex;flex-direction:column;align-items:center;gap:2px}
nav button svg{width:22px;height:22px}
nav button.on{color:var(--accent);font-weight:600}
.hide{display:none}
.note{color:var(--muted);font-size:12px;margin:8px 2px 16px}
@media (max-width:420px){.card img{width:96px;height:76px}.stat b{font-size:17px}}
</style>
</head>
<body>
<header>
  <h1>Hlídač aut</h1>
  <div class="sub" id="upd"></div>
</header>
<main>
  <section id="v-nabidky">
    <div class="stats" id="stats"></div>
    <div class="filters">
      <div class="seg" id="f-web"></div>
      <select id="f-sort" aria-label="Řazení">
        <option value="sleva">Nejvýhodnější</option>
        <option value="datum">Nejnovější</option>
        <option value="cena">Nejlevnější</option>
      </select>
      <select id="f-min" aria-label="Minimální sleva">
        <option value="0">Sleva: vše</option><option value="20">Sleva ≥ 20 %</option>
        <option value="30">Sleva ≥ 30 %</option><option value="40">Sleva ≥ 40 %</option>
      </select>
    </div>
    <div id="list"></div>
    <p class="note">Obvyklá cena = medián nabídkových cen stejného modelu (±1 rok, podobný nájezd) na Bazoši za posledních 180 dní. Nezohledňuje výbavu ani technický stav.</p>
  </section>

  <section id="v-cena" class="hide">
    <div class="panel">
      <h2>Kolik stojí…?</h2>
      <div class="filters" style="margin:0">
        <div class="seg" id="c-web"></div>
        <select id="c-brand" aria-label="Značka"></select>
        <select id="c-model" aria-label="Model"></select>
      </div>
    </div>
    <div class="panel"><div id="c-table"></div></div>
  </section>

  <section id="v-trh" class="hide">
    <div id="trh"></div>
  </section>
</main>
<nav>
  <button data-v="nabidky" class="on"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20.6 13.4 13.4 20.6a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8z"/><circle cx="7.5" cy="7.5" r="1.5"/></svg>Nabídky</button>
  <button data-v="cena"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="2" width="16" height="20" rx="2"/><path d="M8 6h8M8 10h2M14 10h2M8 14h2M14 14h2M8 18h2M14 18h2"/></svg>Odhad ceny</button>
  <button data-v="trh"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/></svg>Trh</button>
</nav>
<script type="application/json" id="data">__DATA__</script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
const $ = s => document.querySelector(s);
const fmt = n => n == null ? '?' : n.toLocaleString('cs-CZ');
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const NAMES = {skoda:'Škoda', citroen:'Citroën', 'alfa romeo':'Alfa Romeo', bmw:'BMW', ktm:'KTM', cz:'ČZ',
  'harley davidson':'Harley-Davidson', 'mv agusta':'MV Agusta', 'cf moto':'CFMoto', kia:'Kia', mg:'MG', ds:'DS',
  tgb:'TGB', sym:'SYM', mz:'MZ', 'can am':'Can-Am', pionyr:'Pionýr', moskvic:'Moskvič', uaz:'UAZ', aro:'ARO'};
const cap = s => NAMES[s] || s.replace(/(^|\s)\S/g, c => c.toUpperCase());
const modelName = mo => mo.startsWith('rada') ? 'řada ' + mo.slice(5) : /^i[x]?\d/.test(mo) ? mo : (mo.length <= 2 || /\d/.test(mo)) ? mo.toUpperCase() : cap(mo);
const label = m => { const [b, mo] = m.split('|'); return cap(b) + ' ' + modelName(mo); };
const webs = [...new Set(D.hledani.map(h => h.web))];
const webName = w => w === 'motorky' ? 'Motorky' : 'Auta';
const store = { get(k, d) { try { return localStorage.getItem(k) ?? d } catch { return d } },
                set(k, v) { try { localStorage.setItem(k, v) } catch {} } };

$('#upd').textContent = 'Aktualizováno ' + D.aktualizace;

// ---------- navigace
function show(v) {
  for (const s of ['nabidky', 'cena', 'trh']) $('#v-' + s).classList.toggle('hide', s !== v);
  document.querySelectorAll('nav button').forEach(b => b.classList.toggle('on', b.dataset.v === v));
  store.set('view', v); window.scrollTo(0, 0);
}
document.querySelectorAll('nav button').forEach(b => b.onclick = () => show(b.dataset.v));

function seg(el, opts, cur, cb) {
  el.innerHTML = opts.map(([v, t]) => `<button data-v="${v}" class="${v === cur ? 'on' : ''}">${t}</button>`).join('');
  el.querySelectorAll('button').forEach(b => b.onclick = () => {
    el.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b)); cb(b.dataset.v);
  });
}

// ---------- nabídky
const st = { web: store.get('web', 'vse'), sort: store.get('sort', 'sleva'), min: +store.get('min', 0) };
$('#f-sort').value = st.sort; $('#f-min').value = st.min;
seg($('#f-web'), [['vse', 'Vše'], ...webs.map(w => [w, webName(w)])], st.web, v => { st.web = v; store.set('web', v); renderList(); });
$('#f-sort').onchange = e => { st.sort = e.target.value; store.set('sort', st.sort); renderList(); };
$('#f-min').onchange = e => { st.min = +e.target.value; store.set('min', st.min); renderList(); };

const daysAgo = d => Math.round((new Date(D.dnes) - new Date(d)) / 864e5);
function renderStats() {
  const n = D.nabidky, today = n.filter(x => daysAgo(x.d) === 0).length;
  const week = n.filter(x => daysAgo(x.d) < 7).length;
  const total = D.hledani.reduce((a, h) => a + h.pocet, 0);
  $('#stats').innerHTML = `
    <div class="stat"><b>${today}</b><span>dnes nalezeno</span></div>
    <div class="stat"><b>${week}</b><span>za 7 dní</span></div>
    <div class="stat"><b>${fmt(total)}</b><span>sledovaných inzerátů</span></div>`;
}
function renderList() {
  let n = D.nabidky.filter(x => (st.web === 'vse' || x.w === st.web) && x.s >= st.min);
  const key = { sleva: x => -x.s, datum: x => -new Date(x.d) - x.s / 1000, cena: x => x.p }[st.sort];
  n.sort((a, b) => key(a) - key(b));
  if (!n.length) {
    $('#list').innerHTML = `<div class="empty">${D.nabidky.length ? 'Žádná nabídka neodpovídá filtru.' :
      'Zatím tu nic není. Hlídač každý den kolem 15:00 projde nové inzeráty a výhodné nabídky se objeví tady.'}</div>`;
    return;
  }
  $('#list').innerHTML = n.slice(0, 300).map(x => {
    const age = daysAgo(x.d);
    const info = [x.y && 'rok ' + x.y, x.k && fmt(x.k) + ' km', x.l].filter(Boolean).map(esc).join(' · ');
    return `<a class="card" href="${esc(x.u)}" target="_blank" rel="noopener">
      <img src="${esc(x.i)}" alt="" loading="lazy">
      <div style="min-width:0">
        <div class="t">${esc(x.t)}</div>
        <div class="row"><span class="p">${fmt(x.p)} Kč</span><span class="badge">−${x.s} %</span>${age === 0 ? '<span class="new">NOVÉ</span>' : ''}</div>
        <div class="meta">obvykle ≈ ${fmt(x.m)} Kč (${x.n}× srovnáno)</div>
        <div class="meta">${info}${age > 0 ? ' · před ' + age + (age === 1 ? ' dnem' : ' dny') : ''}</div>
      </div></a>`;
  }).join('');
}

// ---------- odhad ceny
const cs = { web: webs[0] };
seg($('#c-web'), webs.map(w => [w, webName(w)]), cs.web, v => { cs.web = v; fillBrands(); });
function trh() { return Object.assign({}, ...D.hledani.filter(h => h.web === cs.web).map(h => h.trh)); }
function fillBrands() {
  const t = trh();
  const brands = [...new Set(Object.keys(t).map(m => m.split('|')[0]))].sort((a, b) => a.localeCompare(b, 'cs'));
  $('#c-brand').innerHTML = brands.map(b => `<option value="${esc(b)}">${esc(cap(b))}</option>`).join('');
  const pref = cs.web === 'auto' ? 'skoda' : 'honda';
  if (brands.includes(pref)) $('#c-brand').value = pref;
  fillModels();
}
function fillModels() {
  const t = trh(), b = $('#c-brand').value;
  const models = Object.keys(t).filter(m => m.split('|')[0] === b)
    .map(m => [m, Object.values(t[m]).reduce((a, r) => a + r[1], 0)]).sort((x, y) => y[1] - x[1]);
  $('#c-model').innerHTML = models.map(([m, c]) => `<option value="${esc(m)}">${esc(modelName(m.split('|')[1]))} (${c})</option>`).join('');
  renderTable();
}
$('#c-brand').onchange = fillModels; $('#c-model').onchange = renderTable;
function renderTable() {
  const m = $('#c-model').value, rows = trh()[m];
  if (!rows) { $('#c-table').innerHTML = '<div class="meta">Pro tuto značku zatím není dost dat.</div>'; return; }
  const ys = Object.keys(rows).sort((a, b) => b - a);
  const max = Math.max(...ys.map(y => rows[y][3]));
  $('#c-table').innerHTML = `<h2>${esc(label(m))}</h2><table><tr><th>Rok</th><th>Obvyklá cena</th><th style="width:38%">Rozpětí (25–75 %)</th><th>Inz.</th></tr>` +
    ys.map(y => { const [med, n, lo, hi] = rows[y];
      return `<tr><td>${y}</td><td><b>${fmt(med)}</b></td>
        <td><div class="bar" title="${fmt(lo)} – ${fmt(hi)} Kč"><i style="left:${lo / max * 100}%;width:${Math.max(1, (hi - lo) / max * 100)}%"></i><b style="left:calc(${med / max * 100}% - 1px)"></b></div>
        <div class="meta" style="font-size:11px;text-align:left">${fmt(lo)} – ${fmt(hi)}</div></td><td>${n}</td></tr>`; }).join('') +
    '</table><p class="note">Nabídkové ceny z Bazoše za posledních 180 dní, jen roky s aspoň 3 inzeráty.</p>';
}

// ---------- trh
function renderTrh() {
  $('#trh').innerHTML = D.hledani.map(h => `<div class="panel">
    <h2>${esc(h.nazev)}</h2>
    <div class="meta" style="margin-bottom:8px">${fmt(h.pocet)} inzerátů v databázi · hledá se do ${fmt(h.cena_do)} Kč${h.km_do ? ', do ' + fmt(h.km_do) + ' km' : ''}, aspoň ${h.pod} % pod trhem</div>
    ${h.top.map(([m, c]) => `<div class="topm"><span>${esc(label(m))}</span><span class="meta">${fmt(c)}</span></div>`).join('')}
  </div>`).join('');
}

renderStats(); renderList(); fillBrands(); renderTrh();
show(store.get('view', 'nabidky'));
</script>
</body>
</html>
"""
