"""Iz katalog.json in zvezkov sestavi podatke za spletno stran in index.html.
Usage: build_site.py <splet dir> <Gusel.ipynb> <template.html> [<docs dir>]
Če je podana mapa docs, vanjo prepiše index.html in uporabljene datoteke grafov (za GitHub Pages)."""
import io
import json
import os
import difflib
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
splet, nb_gusel, predloga = sys.argv[1:4]
k = json.load(io.open(os.path.join(splet, "katalog.json"), encoding="utf-8"))
cells_g = json.load(io.open(nb_gusel, encoding="utf-8"))["cells"]

STRANI = {
    "opisna": [
        ("cas", "Nesreče skozi čas", "Število nesreč in posledic po letih, mesecih, dnevih in urah.", [1, 2, 3, 4]),
        ("promet", "Promet", "Prevoženi kilometri na državnih cestah in tveganje na kilometer po skupinah cest.", [5, 6, 7]),
        ("okoliscine", "Okoliščine nesreč", "Tipi in vzroki nesreč, vreme in stanje vozišča.", [28, 29, 30, 31, 32]),
        ("udelezenci", "Udeleženci in vozniki", "Starost, spol in vozilo voznikov, alkohol, poškodbe in vozniki začetniki.", [46, 47, 48, 50, 51, 52, 53, 54, 55, 61]),
    ],
    "analiza": [
        ("odseki", "Nevarni odseki", "Kateri odseki imajo več nesreč, kot bi jih pričakovali glede na promet, dolžino in kategorijo ceste (empirična Bayesova ocena).", [8, 9, 10, 11, 12, 13, 14, 15, 16]),
        ("gruce", "Gruče odsekov", "Odseki, razvrščeni v štiri skupine po prometu, dolžini in vrstah nesreč (K-means, Wardova metoda, PCA).", [33, 34, 35, 36, 37, 38, 40, 39]),
        ("regije", "Regije", "Primerjava 12 statističnih regij na prebivalca, na prevožene kilometre, po gručah in po voznikih.", [17, 18, 19, 20, 21, 22, 42, 43, 44, 45, 62, 63]),
        ("vozniki", "Vozniki in tveganje", "Kateri vozniki povzročajo nesreče in kdaj so posledice najhujše.", [49, 56, 57, 58, 59, 60]),
        ("primerjava", "Primerjava z obstoječimi analizami", "Naše številke ob poročilih AVP in SURS, medijih in znanstvenem članku.", [23, 24, 64]),
        ("hipoteze", "Hipoteze in statistični testi", "Dvanajst hipotez, izbrani testi in odločitve.", [25, 26, 27]),
    ],
    "podatki": [("regije-meje", "Meje statističnih regij", "", [41])],
}
PREGLED = [1, 7, 17]
TRI = {8, 9, 14, 15, 16, 17, 19, 20, 21, 22, 23, 26, 35, 36, 37, 39, 40, 43, 44, 45, 49, 52, 56, 57, 58, 59, 60, 62, 63}
ENA = {1, 2, 28, 29, 41, 47}
assert sorted(i for sek in STRANI.values() for *_, ids in sek for i in ids) == list(range(1, len(k) + 1)), "vsak graf mora biti na natanko eni strani"


def razdelek_gusel(i):
    for j in range(i, -1, -1):
        m = re.match(r"\s*###\s+(2\.\d)\s", "".join(cells_g[j]["source"]))
        if m:
            return m.group(1)
    return ""


def cisto(t):
    t = re.sub(r"</?[A-Za-z][^>]*>", " ", t)
    t = re.sub(r"\$([^$]*)\$", lambda m: re.sub(r"\text\{([^}]*)\}|[\{}_]", lambda x: x.group(1) or "", m.group(1)), t)
    t = t.replace("**", "").replace("`", "").replace("*", "")
    return re.sub(r"\s+", " ", t).strip()


def povzetek(t, najvec=330):
    vrstice = [v for v in t.split("\n") if v.strip() and not re.match(r"\s*#{1,6}\s", v)]
    t = cisto(" ".join(v.lstrip("-* ").strip() for v in vrstice))
    t = re.sub(r"^(Ugotovitve( primerjave z literaturo)?\s*(\([^)]*\))?\s*[:–-]?\s*)", "", t, flags=re.I).strip()
    # pika za okrajšavo (npr., tj., oz., št.) ni konec stavka
    t = re.sub(r"\b(npr|tj|oz|št|ipd|itd)\.\s+", lambda m: m.group(1) + ".\x00", t)
    stavki = [s.replace("\x00", " ") for s in re.split(r"(?<=[.!?])\s+(?=[A-ZČŠŽ0-9])", t)]
    izbor = ""
    for s in stavki:
        if izbor and len(izbor) + len(s) > najvec:
            break
        izbor = (izbor + " " + s).strip()
    return izbor


def podnaslov(pot, avtor, naslov_kartice):
    try:
        fig = json.load(io.open(os.path.join(splet, pot), encoding="utf-8"))
    except Exception:
        return ""
    naslov = (fig.get("layout", {}).get("title") or {})
    t = naslov.get("text", "") if isinstance(naslov, dict) else str(naslov)
    if avtor == "Gusel":
        m = re.search(r"<span[^>]*>(.*?)</span>", t, re.S)
        return cisto(m.group(1)) if m else ""
    t = re.sub(r"^\s*Graf\s*\d+\s*[:.–-]\s*", "", cisto(t))
    podobnost = difflib.SequenceMatcher(None, t.lower(), naslov_kartice.lower()).ratio()
    return "" if not t or podobnost > 0.6 or t.lower() in naslov_kartice.lower() else t


grafi, ponovitve = [], {}
for n, e in enumerate(k, 1):
    naslov = cisto(e["naslov"])
    if e["avtor"] == "Gusel":
        ref = "zvezek Gusel, razdelek " + razdelek_gusel(e["celica"])
        if e["vrsta"] == "map":
            naslov = {15: "Odseki po indeksu tveganja, 20 najnevarnejših, smrtne nesreče in gostota",
                      16: "Gostota nesreč po letih", 22: "Trije najnevarnejši odseki v vsaki regiji"}[n]
    else:
        m = re.match(r"(Graf \d+|\d+\.)\s*:?\s*(.*)", naslov)
        ref = f"zvezek {e['avtor']}, " + ((m.group(1).rstrip(".").lower() if m.group(1).startswith("Graf") else "regije " + m.group(1).rstrip(".")) if m else "regije")
        naslov = m.group(2) if m else naslov
    if n == 64:
        naslov, ref = "Primerjava naših kazalnikov z uradnimi analizami in literaturo", "zvezek Labas, primerjava z literaturo"
    kljuc = (e["avtor"], naslov)
    ponovitve[kljuc] = ponovitve.get(kljuc, 0) + 1
    opis = povzetek(e["ugotovitve"]) if e["ugotovitve"] else ""
    pod = podnaslov(e["datoteka"], e["avtor"], naslov) if e["vrsta"] == "plotly" else ""
    datoteka = e["datoteka"].replace(".html", ".png") if e["vrsta"] == "map" else e["datoteka"]
    grafi.append(dict(id=f"g{n:03d}", avtor=e["avtor"], vrsta=e["vrsta"], datoteka=datoteka, html=e["datoteka"] if e["vrsta"] == "map" else "", naslov=naslov, ref=ref, opis=opis, podnaslov=pod,
                      spremenljivke=3 if n in TRI else 1 if n in ENA else 2, visina=e.get("visina") or 460, okvirjev=e.get("okvirjev", 0)))
zaporedje = {}
for g in grafi:
    kljuc = (g["avtor"], g["naslov"])
    if ponovitve[kljuc] > 1:
        zaporedje[kljuc] = zaporedje.get(kljuc, 0) + 1
        g["naslov"] += f" ({zaporedje[kljuc]}. del)"

HIPOTEZE = [
    ("Regije", "Stopnja smrtnih nesreč na prebivalca se med regijami razlikuje.", "hi-kvadrat test homogenosti", "χ² = 71,6; p (Holm) < 0,001", "potrjena", "razlika 2,6-kratna"),
    ("Regije", "Resnost nesreče je odvisna od regije.", "hi-kvadrat test neodvisnosti", "χ² = 1.765; p (Holm) < 0,001", "potrjena", "Cramérjev V = 0,055 (šibko)"),
    ("Regije", "Hude nesreče na prebivalca so se med 2014–16 in 2022–24 spremenile.", "Wilcoxonov test predznačenih rangov", "W = 26; p (Holm) = 0,339", "ni potrjena", "7 regij manj, 5 več"),
    ("Regije", "Delež hudih nesreč je povezan z deležem prometa po avtocestah.", "Spearman, permutacijski test", "ρ = −0,60; p (Holm) = 0,133", "ni potrjena", "samo 12 regij"),
    ("Regije", "Nesreče na prebivalca so povezane z nesrečami na prevožene km.", "Spearman, permutacijski test", "ρ = −0,50; p (Holm) = 0,205", "ni potrjena", "meri dajeta različen vrstni red"),
    ("Gruče odsekov", "Regija in pripadnost odseka gruči sta povezani.", "hi-kvadrat test neodvisnosti", "χ²(33) = 65,1; p < 0,001", "potrjena", "Cramérjev V = 0,171"),
    ("Gruče odsekov", "Prometna obremenitev (PLDP) se med gručami razlikuje.", "Kruskal-Wallisov test", "H(3) = 515,5; p < 0,001", "potrjena", "razlikuje se 5 od 6 parov gruč"),
    ("Nevarni odseki", "PLDP in indeks tveganja odseka sta monotono povezana.", "Spearmanova korelacija", "ρ = −0,009; p = 0,810", "ni potrjena", "746 odsekov"),
    ("Vozniki", "Pozitiven alkotest in povzročiteljstvo nesreče sta povezana.", "hi-kvadrat test", "χ² = 10.429; p (Holm) < 0,001", "potrjena", "razmerje obetov 6,41"),
    ("Vozniki", "Povzročitelji zaradi neprilagojene hitrosti so mlajši.", "Mann-Whitneyjev U test", "p (Holm) < 0,001", "potrjena", "r = 0,285"),
    ("Vozniki", "Delež voznikov, starih 65 let ali več, skozi leta narašča.", "Spearmanova korelacija", "ρ = 0,955; p (Holm) < 0,001", "potrjena", "11 let"),
    ("Vozniki", "Alkoholiziranost povzročiteljev se med regijami razlikuje.", "hi-kvadrat test", "χ² = 272,6; p (Holm) < 0,001", "potrjena", "Cramérjev V = 0,041 (šibko)"),
]
podatki = dict(strani={ime: [dict(id=i, naslov=n, opis=o, grafi=[f"g{x:03d}" for x in ids]) for i, n, o, ids in sek] for ime, sek in STRANI.items()},
               pregled=[f"g{x:03d}" for x in PREGLED], grafi={g["id"]: g for g in grafi}, hipoteze=HIPOTEZE)
stran = io.open(predloga, encoding="utf-8").read().replace("/*__PODATKI__*/null", json.dumps(podatki, ensure_ascii=False))
io.open(os.path.join(splet, "index.html"), "w", encoding="utf-8").write(stran)
print("grafov", len(grafi), "| index.html", os.path.getsize(os.path.join(splet, "index.html")) // 1024, "KB")
for g in grafi:
    if not g["opis"] and not g["podnaslov"]:
        print("  brez opisa:", g["id"], g["naslov"][:60])

if len(sys.argv) > 4:
    import shutil
    docs = sys.argv[4]
    os.makedirs(os.path.join(docs, "grafi"), exist_ok=True)
    uporabljene = {g["html"] if g["vrsta"] == "map" else g["datoteka"] for g in grafi}
    for f in uporabljene:
        shutil.copy2(os.path.join(splet, f), os.path.join(docs, f))
    # Predloga je odlomek brez <html> in <head> (tako jo pričakuje predogled claude.ai); za GitHub Pages jo zavijemo v celoten dokument
    odlomek = io.open(os.path.join(splet, "index.html"), encoding="utf-8").read()
    glava, telo = odlomek.split("</style>", 1)
    glava = glava.replace('<meta charset="utf-8">\n', "")
    dokument = ('<!doctype html>\n<html lang="sl">\n<head>\n<meta charset="utf-8">\n'
                '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
                + glava + "</style>\n</head>\n<body>" + telo + "</body>\n</html>\n")
    io.open(os.path.join(docs, "index.html"), "w", encoding="utf-8", newline="\n").write(dokument)
    open(os.path.join(docs, ".nojekyll"), "w").close()
    if not os.path.exists(os.path.join(docs, "predstavitev.json")):
        io.open(os.path.join(docs, "predstavitev.json"), "w", encoding="utf-8", newline="\n").write("[]\n")
    print("prepisano v", docs, ":", len(uporabljene), "grafov")
