# Hlídač aut (Bazoš)

Jednou denně kolem 15:00 projde auto.bazos.cz a motorky.bazos.cz a pošle e-mailem
**jen vozidla, která jsou výrazně pod tržní cenou** (výchozí: aspoň o 15 % levnější).
Běží zdarma v cloudu přes GitHub Actions.

## Jak se počítá tržní cena

Bazoš tržní cenu neuvádí, hlídač si ji odhaduje sám:

1. Každý den si uloží **všechny** nové inzeráty (za jakoukoli cenu) do databáze
   (větev `data`, soubor `trh.json`; drží se 180 dní).
2. Z názvu rozpozná značku a model, z textu rok výroby a nájezd.
3. Pro nový inzerát v cenovém rozsahu najde podobné inzeráty: stejný model, ±1 rok,
   podobný nájezd (±30 %, min. ±40 tis. km). Medián jejich cen = obvyklá cena.
4. Pošle ho, pokud je aspoň o `pod_trhem_procent` levnější, ale ne o víc než
   `podezrele_levne_procent` (to bývá chyba v ceně, podvod nebo auto na díly).

Omezení: jde o **nabídkové** ceny z inzerátů, ne skutečné prodejní. Výbava, motor
a stav se nerozlišují. Pokud nejde zjistit model nebo rok, nebo je podobných inzerátů
méně než `min_srovnani`, inzerát se neposílá.

## Webový přehled (aplikace)

Po každém běhu se sestaví stránka s nalezenými nabídkami (posledních 30 dní),
kalkulačkou obvyklé ceny podle modelu a roku a statistikou trhu. Zveřejňuje se přes
GitHub Pages z větve `data`: https://keliona-hub.github.io/hlidac-aut/
V mobilu ji lze přidat na plochu (Sdílet → Přidat na plochu) a chová se jako aplikace.

## Nastavení

Secrets (Settings → Secrets and variables → Actions):
`SMTP_USER`, `SMTP_PASS`, `EMAIL_TO`, `SMTP_HOST` (`smtp.seznam.cz`), `SMTP_PORT` (`465`).

Hledání se upravuje v `config.yaml` (přímo na GitHubu přes ikonu tužky).

První běh (ruční „Run workflow“) trvá asi 20–30 minut: stahuje vzorek inzerátů
pro odhad cen a e-mail neposílá. Další běhy trvají pár minut.

## Lokální vyzkoušení

```bash
pip install -r requirements.txt
python hlidac.py            # první běh: naplní databázi
python hlidac.py --dry-run  # vypíše nalezená vozidla a uloží náhled e-mailu, nic neposílá
```
