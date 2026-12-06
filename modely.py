"""Rozpoznání značky a modelu vozidla z názvu inzerátu."""

import re
import unicodedata


def norm(text: str) -> str:
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = t.replace("-", " ").replace("'", "")
    return re.sub(r"[^a-z0-9. ]+", " ", t)


# kategorie Bazoše -> značka
KATEGORIE_ZNACKA = {
    "alfa": "alfa romeo", "mercedes": "mercedes", "citroen": "citroen",
}

# modely podle značky (normalizované, víceslovné povoleny)
MODELY = {
    "skoda": "fabia octavia superb rapid roomster yeti kodiaq karoq kamiq scala citigo felicia "
             "favorit forman praktik enyaq 120 105 130 136",
    "volkswagen": "golf passat polo touran sharan tiguan touareg caddy transporter multivan caravelle "
                  "up fox lupo bora jetta scirocco arteon t roc t cross beetle eos phaeton amarok cc "
                  "crafter taigo",
    "audi": "a1 a2 a3 a4 a5 a6 a7 a8 q2 q3 q5 q7 q8 tt 80 100 allroad",
    "ford": "focus fiesta mondeo galaxy s max c max b max kuga ka fusion transit ranger puma ecosport "
            "escort sierra mustang tourneo",
    "opel": "astra corsa vectra insignia zafira meriva signum omega agila tigra combo vivaro mokka "
            "crossland grandland antara frontera adam karl movano",
    "peugeot": "106 107 108 206 207 208 306 307 308 406 407 408 508 607 1007 2008 3008 4008 5008 "
               "partner expert boxer bipper rifter rcz",
    "renault": "clio megane scenic laguna thalia twingo kangoo espace captur kadjar koleos modus "
               "fluence talisman trafic master zoe arkana",
    "citroen": "c1 c2 c3 c4 c5 c6 c8 c elysee xsara saxo berlingo jumpy jumper ds3 ds4 ds5 nemo "
               "xantia picasso",
    "fiat": "500x 500l 500 punto panda bravo brava stilo doblo ducato tipo croma multipla seicento "
            "cinquecento uno sedici freemont qubo fiorino idea linea scudo marea",
    "hyundai": "i10 i20 i30 i40 ix20 ix35 ix55 tucson santa fe getz accent elantra matrix atos kona "
               "coupe h1 trajet terracan sonata bayon ioniq",
    "kia": "ceed rio picanto sportage sorento venga carens carnival soul optima stonic niro xceed "
           "proceed magentis shuma",
    "dacia": "logan sandero duster dokker lodgy spring jogger",
    "toyota": "yaris corolla avensis auris aygo rav4 rav 4 prius verso land cruiser hilux camry "
              "celica c hr chr iq urban cruiser proace previa starlet carina",
    "honda": "civic accord jazz cr v crv hr v hrv fr v frv insight city legend prelude s2000 stream "
             "shuttle",
    "mazda": "mx 5 cx 30 cx 3 cx 5 cx 7 cx 60 rx 8 323 626 premacy tribute bt 50 121 demio",
    "nissan": "qashqai micra note juke x trail navara primera almera pathfinder murano patrol leaf "
              "pixo terrano tiida primastar 350z 370z cube pulsar interstar",
    "mitsubishi": "lancer outlander colt pajero asx l200 space star carisma galant grandis eclipse",
    "seat": "ibiza leon toledo altea alhambra cordoba arosa exeo ateca arona tarraco mii inca",
    "suzuki": "swift grand vitara vitara sx4 ignis jimny splash alto wagon r baleno liana s cross "
              "celerio samurai kizashi swace",
    "volvo": "v40 v50 v60 v70 v90 s40 s60 s80 s90 xc40 xc60 xc70 xc90 c30 c70 850 940 960 740",
    "chevrolet": "spark aveo cruze lacetti captiva matiz kalos orlando nubira epica trax tacuma "
                 "camaro corvette",
    "alfa romeo": "147 156 159 166 145 146 155 164 giulietta giulia mito brera gt stelvio spider "
                  "tonale",
}
def _seznam(text: str) -> list[str]:
    """Rozdělí seznam modelů; víceslovné modely (např. 'santa fe') rozpozná ze slovníku."""
    tokens = text.split()
    out, i = [], 0
    dvojslovne = {"t roc", "t cross", "s max", "c max", "b max", "c elysee", "santa fe", "rav 4",
                  "land cruiser", "c hr", "urban cruiser", "cr v", "hr v", "fr v", "mx 5", "cx 30",
                  "cx 3", "cx 5", "cx 7", "cx 60", "rx 8", "bt 50", "x trail", "space star",
                  "grand vitara", "wagon r", "s cross"}
    while i < len(tokens):
        pair = " ".join(tokens[i:i + 2])
        if pair in dvojslovne:
            out.append(pair)
            i += 2
        else:
            out.append(tokens[i])
            i += 1
    return sorted(set(out), key=len, reverse=True)


MODELY = {z: _seznam(v) for z, v in MODELY.items()}

ZNACKY_OSTATNI = [
    "land rover", "range rover", "jeep", "chrysler", "dodge", "lancia", "saab", "subaru", "smart",
    "mini", "porsche", "lexus", "infiniti", "jaguar", "ssangyong", "isuzu", "daewoo", "rover",
    "tesla", "cupra", "lada", "trabant", "wartburg", "tatra", "aro", "uaz", "moskvic", "zastava",
    "cadillac", "lincoln", "buick", "pontiac", "maserati", "ferrari", "lamborghini", "bentley",
    "daihatsu", "great wall", "mg", "byd", "polestar", "ds",
    # zbylé hlavní značky pro kategorie "ostatní" a "veteráni"
    "skoda", "volkswagen", "vw", "audi", "bmw", "mercedes", "ford", "opel", "peugeot", "renault",
    "citroen", "fiat", "hyundai", "kia", "dacia", "toyota", "honda", "mazda", "nissan",
    "mitsubishi", "seat", "suzuki", "volvo", "chevrolet", "alfa romeo",
]

ZNACKY_MOTO = [
    "harley davidson", "harley", "honda", "yamaha", "suzuki", "kawasaki", "ktm", "bmw", "ducati",
    "triumph", "aprilia", "husqvarna", "jawa", "cz", "simson", "babetta", "stadion", "piaggio",
    "vespa", "kymco", "sym", "peugeot", "gilera", "benelli", "cf moto", "cfmoto", "keeway", "junak",
    "romet", "beta", "gas gas", "gasgas", "sherco", "mv agusta", "moto guzzi", "indian",
    "royal enfield", "can am", "polaris", "linhai", "tgb", "access", "segway", "zipp", "mash",
    "hyosung", "derbi", "rieju", "mz", "dnepr", "ural", "manet", "velorex", "eska", "pionyr",
    "voskhod", "macbor", "bashan", "goes", "arctic cat", "yamaha", "zontes", "voge", "qjmotor",
]


def _dalsi_token(text: str, pos: int) -> str | None:
    """Model = slovo za značkou; písmena+číslo spojí (cbf 600 -> cbf600)."""
    tokens = text[pos:].split()
    STOP = {"prodam", "prodej", "na", "v", "ve", "s", "se", "a", "i", "rv", "r.v.", "rok", "model",
            "nova", "nove", "novy", "top", "super", "stav", "1.", "2.", "3.", "4."}
    tokens = [t.strip(".") for t in tokens if t.strip(".") and t not in STOP]
    if not tokens:
        return None
    t = tokens[0]
    if re.fullmatch(r"[a-z]{1,4}", t) and len(tokens) > 1 and re.fullmatch(r"[a-z]?\d{1,4}[a-z]?", tokens[1]):
        t += tokens[1]
    if re.fullmatch(r"\d+(\.\d+)?", t) and len(t) <= 2 and "." in t:  # objem motoru, ne model
        return None
    return t


def _bmw(t: str) -> str | None:
    if m := re.search(r"\b(x[1-7]|z[348]|i[38]|m[2-8])\b", t):
        return m.group(1)
    if m := re.search(r"\b([1-8])\d\d\s?(?:d|i|e|xd|xi|ci|td|tds|cd|sd)?\b", t):
        return f"rada {m.group(1)}"
    if m := re.search(r"\b(?:rada|serie|series)\s?([1-8])\b", t):
        return f"rada {m.group(1)}"
    return None


W_KODY = {"a": "168 169 176 177", "b": "245 246 247", "c": "202 203 204 205 206",
          "e": "124 210 211 212 213 214", "s": "140 220 221 222 223", "ml": "163 164 166",
          "clk": "208 209", "cls": "219 218 257", "slk": "170 171 172", "glk": "204"}


def _mercedes(t: str) -> str | None:
    if m := re.search(r"\b(vito|sprinter|viano|citan|vaneo|gle|glc|gla|glb|gls|glk|cla|clk|cls|slk"
                      r"|ml|gl|sl|amg gt)\b", t):
        return m.group(1)
    if m := re.search(r"\b(?:trida|class|klasse)\s?([abcegsv])\b", t) or \
            re.search(r"\b([abcegsv])\s?-?\s?(?:class|trida)\b", t):
        return m.group(1)
    if m := re.search(r"\b([abcegs])\s?(\d{3})\s?(?:cdi|d|i|t|td|kompressor|cgi|amg|4matic|bluetec)?\b", t):
        return m.group(1)
    if m := re.search(r"\bw\s?(\d{3})\b", t):
        for trida, kody in W_KODY.items():
            if m.group(1) in kody.split():
                return trida
    return None


def _model_ze_seznamu(t: str, znacka: str) -> str | None:
    best = None
    for model in MODELY.get(znacka, []):
        if m := re.search(rf"(?<![a-z0-9]){re.escape(model)}(?![a-z0-9])", t):
            if best is None or m.start() < best[0]:
                best = (m.start(), model)
    if best:
        return best[1].replace(" ", "")
    # mazda 3, mazda6 ...
    if znacka == "mazda" and (m := re.search(r"mazda\s?([2356])\b", t)):
        return m.group(1)
    return None


def rozpoznej(title: str, kategorie: str, web: str) -> tuple[str | None, str | None]:
    """Vrátí (značka, model) nebo (None, None)."""
    t = " " + norm(title) + " "
    if web == "motorky":
        for z in ZNACKY_MOTO:
            if m := re.search(rf"(?<![a-z0-9]){re.escape(z)}(?![a-z0-9])", t):
                model = _dalsi_token(t, m.end())
                z = {"harley": "harley davidson", "gasgas": "gas gas", "cfmoto": "cf moto"}.get(z, z)
                return (z, model) if model else (None, None)
        return None, None

    znacka = KATEGORIE_ZNACKA.get(kategorie, kategorie)
    if znacka in ("ostatni", "veterani", ""):
        znacka = None
        for z in ZNACKY_OSTATNI:
            if re.search(rf"(?<![a-z0-9]){re.escape(z)}(?![a-z0-9])", t):
                znacka = {"vw": "volkswagen"}.get(z, z)
                break
        if not znacka:
            return None, None
    if znacka == "bmw":
        return znacka, _bmw(t)
    if znacka == "mercedes":
        return znacka, _mercedes(t)
    model = _model_ze_seznamu(t, znacka)
    if model is None and znacka not in MODELY:
        if m := re.search(rf"(?<![a-z0-9]){re.escape(znacka)}(?![a-z0-9])", t):
            model = _dalsi_token(t, m.end())
    return (znacka, model) if model else (None, None)


# ---------------------------------------------------------------- palivo, převodovka, výkon

_PALIVO = [
    ("elektro", r"\b(elektromobil|bev|ev)\b|elektricky pohon|elektro auto"),
    ("hybrid", r"\b(hybrid\w*|phev|hev)\b"),
    ("LPG/CNG", r"\b(lpg|cng|g tec|tgi)\b"),
    ("nafta", r"\b(nafta|naftovy|diesel\w*|tdi|cdti|hdi|bluehdi|dci|crdi|d4d|tdci|jtd\w*|multijet|cdi"
              r"|i dtec|dtec|crd|sdi|tds|td|bluetec|ddis|tdi cr|\d\.\d ?d|[1-7]\d\dd|xd|\d{2,3} ?d)\b"),
    ("benzín", r"\b(benzin\w*|tsi|tfsi|fsi|mpi|vvt\w*|tce|t gdi|gdi|ecoboost|\d\.\d ?i|\d \di|[1-7]\d\di|turbo"
               r"|16v|8v|vti|thp|puretech|t jet|htp|sce|skyactiv g|mpfi|gti|ti)\b"),
]
_AUTOMAT = r"\b(automat|automaticka prevodovka|aut prevodovka|dsg|tiptronic|s tronic|stronic|multitronic" \
           r"|cvt|steptronic|powershift|edc|7g tronic|9g tronic|g tronic|easytronic|at6|at8)\b"
_MANUAL = r"\b(manual\w*|manualni prevodovka|[56] ?q|[56] ?stup\w*|[56] kvalt\w*|mt6|mt5)\b"


def parse_specs(text: str) -> tuple[str | None, str | None, int | None]:
    """(palivo, převodovka, výkon kW) z textu inzerátu; co nejde poznat, je None."""
    t = " " + norm(text) + " "
    palivo = next((p for p, rx in _PALIVO if re.search(rx, t)), None)
    prevodovka = "automat" if re.search(_AUTOMAT, t) else "manuál" if re.search(_MANUAL, t) else None
    kw = None
    if m := re.search(r"\b(\d{2,3})\s?kw\b", t):
        kw = int(m.group(1)) if 25 <= int(m.group(1)) <= 450 else None
    return palivo, prevodovka, kw
