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
        ("udelezenci", "Udeleženci in vozniki", "Starost, spol in vozilo voznikov, alkohol, poškodbe in vozniki začetniki.", [49, 50, 51, 53, 54, 55, 56, 57, 58, 64]),
    ],
    "analiza": [
        ("odseki", "Nevarni odseki", "Kateri odseki imajo več nesreč, kot bi jih pričakovali glede na promet, dolžino in kategorijo ceste (empirična Bayesova ocena).", [8, 9, 10, 11, 12, 13, 14, 15, 16]),
        ("gruce", "Gruče odsekov", "Odseki, razvrščeni v štiri skupine po prometu, dolžini in vrstah nesreč (K-means, Wardova metoda, PCA).", [33, 34, 35, 36, 37, 38, 40, 39]),
        ("regije", "Regije", "Primerjava 12 statističnih regij na prebivalca, na prevožene kilometre, po gručah in po voznikih.", [17, 18, 19, 20, 21, 22, 42, 43, 44, 45, 65, 66, 67]),
        ("vozniki", "Vozniki in tveganje", "Kateri vozniki povzročajo nesreče in kdaj so posledice najhujše.", [52, 59, 60, 61, 62, 63]),
        ("primerjava", "Primerjava z obstoječimi analizami", "Naše številke ob poročilih AVP in SURS, medijih in znanstvenem članku.", [23, 24, 68]),
        ("hipoteze", "Hipoteze in statistični testi", "Dvanajst hipotez, izbrani testi in odločitve.", [25, 26, 27]),
    ],
    "podatki": [("regije-meje", "Meje statističnih regij", "", [41])],
    "odlocitve": [("grafi", "Grafi modela iz zvezkov", "Funkcije koristnosti, primerjava uteži AHP in uteži iz podatkov ter Monte Carlo, kot so v zvezkih Vollmeier in Labas.", [46, 47, 48, 69, 70])],
}
PREGLED = [1, 7, 17]
TRI = {8, 9, 14, 15, 16, 17, 19, 20, 21, 22, 23, 26, 35, 36, 37, 39, 40, 43, 44, 45, 52, 55, 59, 60, 61, 62, 63, 65, 66, 67}
ENA = {1, 2, 28, 29, 41, 50}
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
        m = re.match(r"(Graf \d+[a-z]?|\d+\.)\s*:?\s*(.*)", naslov)
        ref = f"zvezek {e['avtor']}, " + ((m.group(1).rstrip(".").lower() if m.group(1).startswith("Graf") else "regije " + m.group(1).rstrip(".")) if m else "regije")
        naslov = m.group(2) if m else naslov
    if n == 68:
        naslov, ref = "Primerjava naših kazalnikov z uradnimi analizami in literaturo", "zvezek Labas, primerjava z literaturo"
    # grafi hierarhičnega modela iz zvezkov kolegov (njihovi naslovi niso v obliki "Graf N")
    naslov, ref = {46: ("Porazdelitev parametrov okoliščin z mejami ocen 1–5", "zvezek Vollmeier, funkcije koristnosti"),
                   47: ("Globalne uteži AHP in uteži iz podatkov", "zvezek Vollmeier, primerjava uteži"),
                   48: ("Ocena nevarnosti odsekov z utežmi AHP in z utežmi iz podatkov", "zvezek Vollmeier, primerjava uteži"),
                   69: ("Porazdelitev parametrov udeležencev z mejami ocen 1–5", "zvezek Labas, 5.2 funkcije koristnosti"),
                   70: ("Monte Carlo: verjetnost, da je odsek med 20 najnevarnejšimi", "zvezek Labas, 5.3 Monte Carlo")}.get(n, (naslov, ref))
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

# Skupna tabela hipotez. Polja so enaka kot v navodilih kolegoma za 8. teden. Vrstice kolegov združimo iz njunih zvezkov;
# kar sta po navodilih še dolžna dopolniti, je v polju "odprto" (na strani je označeno), dokler tega ne dodata v zvezek.
H = lambda **k: dict(dict(odprto=""), **k)
HIPOTEZE = [
    H(tema="Regije", vir="zvezek Gusel, 2.9, H1",
      hipoteza="Stopnja smrtnih nesreč na prebivalca se med regijami razlikuje.",
      h0="Stopnja smrtnih nesreč na prebivalca je v vseh 12 regijah enaka.", h1="Vsaj v eni regiji je stopnja drugačna.",
      spremenljivke="Regija: nominalna, 12 skupin. Smrtne nesreče: števna (dogodki), z izpostavljenostjo prebivalci 2014–2024.",
      test="Hi-kvadrat test homogenosti stopenj, pričakovano število sorazmerno prebivalcem.",
      zakaj="Štejemo dogodke v različno velikih populacijah, zato opazovano število primerjamo s pričakovanim glede na prebivalce. Štejemo nesreče in ne umrlih, ker umrli v isti nesreči niso neodvisni.",
      predpostavke="Neodvisni dogodki. Pričakovano število v vsaki regiji vsaj 5 (najmanjše je 24,7).",
      ucinek="Najvišja stopnja je 2,6-krat večja od najnižje.", rezultat="χ²(11) = 71,6; p (Holm) < 0,001", odlocitev="potrjena"),
    H(tema="Regije", vir="zvezek Gusel, 2.9, H2",
      hipoteza="Resnost nesreče je odvisna od regije.",
      h0="Resnost nesreče ni odvisna od regije.", h1="Resnost nesreče je odvisna od regije.",
      spremenljivke="Regija: nominalna, 12 skupin. Resnost: ordinalna, 4 stopnje (od materialne škode do smrtnega izida).",
      test="Hi-kvadrat test neodvisnosti na tabeli 12 × 4.",
      zakaj="Obe spremenljivki sta kategorialni, nesreč je veliko (193.706), zato asimptotski test zadošča.",
      predpostavke="Vsaka nesreča je šteta enkrat. Pričakovane frekvence vsaj 5 (najmanjša je 16,7).",
      ucinek="Cramérjev V = 0,055 (šibko)", rezultat="χ²(33) = 1.765; p (Holm) < 0,001", odlocitev="potrjena"),
    H(tema="Regije", vir="zvezek Gusel, 2.9, H3",
      hipoteza="Stopnja hudih in smrtnih nesreč na prebivalca se je med 2014–2016 in 2022–2024 spremenila.",
      h0="Mediana spremembe stopnje po regijah je 0.", h1="Mediana spremembe ni 0.",
      spremenljivke="Hude in smrtne nesreče na 10.000 prebivalcev: razmernostna, izmerjena dvakrat v istih 12 regijah (pari).",
      test="Wilcoxonov test predznačenih rangov.",
      zakaj="Iste regije merimo dvakrat, zato parni test. Pri 12 parih normalnosti razlik ne moremo predpostaviti, zato ne parni t-test.",
      predpostavke="Regije so med seboj neodvisne, razlike so simetrično porazdeljene okoli mediane.",
      ucinek="r = −0,33; mediana spremembe −0,17 na 10.000 prebivalcev; 7 regij manj, 5 več", rezultat="W = 26; p (Holm) = 0,339", odlocitev="ni potrjena"),
    H(tema="Regije", vir="zvezek Gusel, 2.9, H4",
      hipoteza="Delež hudih in smrtnih nesreč je povezan z deležem prometa po avtocestah.",
      h0="Povezave ni (ρ = 0).", h1="Povezava obstaja (ρ ≠ 0).",
      spremenljivke="Delež hudih in smrtnih nesreč ter delež prometa po avtocestah: razmernostni, 12 regij.",
      test="Spearmanova korelacija s permutacijskim testom (99.999 premešanj).",
      zakaj="Regij je samo 12 in povezava ni nujno linearna. Permutacijski test ne potrebuje predpostavke o porazdelitvi.",
      predpostavke="Monotona povezanost, neodvisne regije. Moč testa je majhna: značilen je šele |ρ| okoli 0,6.",
      ucinek="ρ² = 0,35", rezultat="ρ = −0,60; p = 0,044; p (Holm) = 0,133", odlocitev="ni potrjena"),
    H(tema="Regije", vir="zvezek Gusel, 2.9, H5",
      hipoteza="Nesreče na prebivalca so povezane z nesrečami na prevožene kilometre.",
      h0="Povezave ni (ρ = 0).", h1="Povezava obstaja (ρ ≠ 0).",
      spremenljivke="Nesreče na 1.000 prebivalcev in na milijon prevoženih km: razmernostni, 12 regij.",
      test="Spearmanova korelacija s permutacijskim testom (99.999 premešanj).",
      zakaj="Primerjamo dva vrstna reda istih 12 regij. Permutacijski test ne potrebuje predpostavke o porazdelitvi.",
      predpostavke="Monotona povezanost, neodvisne regije. Moč testa je majhna kot pri H4.",
      ucinek="ρ² = 0,25", rezultat="ρ = −0,50; p (Holm) = 0,205", odlocitev="ni potrjena"),
    H(tema="Gruče odsekov", vir="zvezek Vollmeier, H1",
      hipoteza="Regija in pripadnost odseka gruči sta povezani.",
      h0="Med regijo in pripadnostjo odseka gruči ni povezanosti.", h1="Med regijo in pripadnostjo odseka gruči obstaja povezanost.",
      spremenljivke="Regija: nominalna, 12 skupin. Gruča (K-means): nominalna, 4 skupine. 745 odsekov.",
      test="Hi-kvadrat test neodvisnosti na tabeli 12 × 4.",
      zakaj="Obe spremenljivki sta nominalni.",
      predpostavke="Odseki so neodvisni. Najmanjša pričakovana frekvenca je 2,01; pod 5 je 7 od 48 celic (14,6 %), kar je pod pragom 20 %.",
      ucinek="Cramérjev V = 0,171", rezultat="χ²(33) = 65,1; p < 0,001", odlocitev="potrjena"),
    H(tema="Gruče odsekov", vir="zvezek Vollmeier, H2",
      hipoteza="Prometna obremenitev se med gručami odsekov razlikuje.",
      h0="Porazdelitev PLDP je v vseh štirih gručah enaka.", h1="Porazdelitev PLDP se vsaj v eni gruči razlikuje.",
      spremenljivke="PLDP: številska, razmernostna, močno asimetrična. Gruča: nominalna, 4 skupine.",
      test="Kruskal-Wallisov test, po njem primerjave parov s Holmovim popravkom.",
      zakaj="Več kot dve neodvisni skupini, PLDP ni normalno porazdeljen, zato ne ANOVA.",
      predpostavke="Odseki so neodvisni, lestvica vsaj ordinalna. Shapiro-Wilkov test: PLDP v nobeni gruči ni normalen (p < 0,05). PLDP je bil uporabljen pri oblikovanju gruč, zato test gruče predvsem opiše.",
      ucinek="", rezultat="H(3) = 515,5; p < 0,001; razlikuje se 5 od 6 parov gruč", odlocitev="potrjena",
      odprto="Velikost učinka ε² (Vollmeier)."),
    H(tema="Nevarni odseki", vir="zvezek Vollmeier, H3",
      hipoteza="PLDP in indeks tveganja odseka sta monotono povezana.",
      h0="Med PLDP in indeksom tveganja ni monotone povezanosti.", h1="Med PLDP in indeksom tveganja obstaja monotona povezanost.",
      spremenljivke="PLDP: številska, močno asimetrična. Indeks tveganja (empirična Bayesova ocena): številska. 746 odsekov.",
      test="Spearmanova korelacija.",
      zakaj="Nobena od spremenljivk ni normalna, iščemo monotono in ne nujno linearno povezavo.",
      predpostavke="Odseki so neodvisni. Shapiro-Wilkov test: PLDP W = 0,635, indeks W = 0,891, oba p < 0,001.",
      ucinek="ρ = −0,009 (povezave praktično ni)", rezultat="ρ = −0,009; p = 0,810", odlocitev="ni potrjena"),
    H(tema="Vozniki", vir="zvezek Labas, H_B1",
      hipoteza="Pozitiven alkotest in povzročiteljstvo nesreče sta povezana.",
      h0="Pozitiven alkotest in povzročiteljstvo sta neodvisna.", h1="Pozitiven alkotest in povzročiteljstvo sta povezana.",
      spremenljivke="Alkotest: binarna (pozitiven ali ne). Povzročitelj: binarna.",
      test="Hi-kvadrat test neodvisnosti na tabeli 2 × 2, s Holmovim popravkom čez štiri hipoteze.",
      zakaj="Obe spremenljivki sta kategorialni, vzorec je velik, zato ne Fisherjev test.",
      predpostavke="Pričakovane frekvence vsaj 5 (najmanjša je 9.963,6).",
      ucinek="razmerje obetov OR = 6,41; Cramérjev V = 0,181", rezultat="χ²(1) = 10.429,4; p (Holm) < 0,001", odlocitev="potrjena",
      odprto="Neodvisnost opazovanj: kako je upoštevano, da sta voznika iz iste nesreče povezana (Labas)."),
    H(tema="Vozniki", vir="zvezek Labas, H_B2",
      hipoteza="Povzročitelji zaradi neprilagojene hitrosti so mlajši.",
      h0="Starost povzročiteljev je pri neprilagojeni hitrosti enako porazdeljena kot pri ostalih vzrokih.", h1="Povzročitelji zaradi neprilagojene hitrosti so mlajši.",
      spremenljivke="Starost: številska, asimetrična. Vzrok: binarna (neprilagojena hitrost ali drug vzrok).",
      test="Mann-Whitneyjev U test.",
      zakaj="Primerjamo dve neodvisni skupini, starost ni normalno porazdeljena, zato ne t-test.",
      predpostavke="Povzročitelji so neodvisni. Skupini: 34.229 in 133.767 povzročiteljev.",
      ucinek="r = 0,285; mediana 33 proti 44 let", rezultat="U = 1.636.692.576; p (Holm) < 0,001", odlocitev="potrjena"),
    H(tema="Vozniki", vir="zvezek Labas, H_B3",
      hipoteza="Delež voznikov, starih 65 let ali več, skozi leta narašča.",
      h0="Delež voznikov, starih 65 let ali več, nima monotonega trenda (ρ = 0).", h1="Delež voznikov, starih 65 let ali več, narašča.",
      spremenljivke="Leto: ordinalna, 11 let (2014–2024, brez nepopolnega 2025). Delež voznikov 65+: razmernostna.",
      test="Spearmanova korelacija.",
      zakaj="Preverja monotoni trend brez predpostavke o linearnosti ali normalnosti.",
      predpostavke="Vsako leto je eno opazovanje.",
      ucinek="ρ = 0,955; delež z 9,53 % na 14,09 %", rezultat="ρ = 0,955; p (Holm) < 0,001", odlocitev="potrjena",
      odprto="Zanesljivost p pri samo 11 letih, na primer s permutacijskim testom (Labas)."),
    H(tema="Vozniki", vir="zvezek Labas, H_B4",
      hipoteza="Alkoholiziranost povzročiteljev se med regijami razlikuje.",
      h0="Delež povzročiteljev s pozitivnim alkotestom je v vseh 12 regijah enak.", h1="Delež se med regijami razlikuje.",
      spremenljivke="Regija: nominalna, 12 skupin. Alkotest povzročitelja: binarna.",
      test="Hi-kvadrat test neodvisnosti na tabeli 12 × 2.",
      zakaj="Obe spremenljivki sta kategorialni, vzorec je velik.",
      predpostavke="Pričakovane frekvence vsaj 5 (najmanjša je 319,5).",
      ucinek="Cramérjev V = 0,041 (šibko); delež od 9,61 % do 15,01 %", rezultat="χ²(11) = 272,6; p (Holm) < 0,001", odlocitev="potrjena"),
    H(tema="Hierarhični model", vir="zvezek Labas, hierarhični model",
      hipoteza="Model razvrsti odseke po dejanski nevarnosti 2022–2024 bolje kot osnova.",
      h0="Spearmanov ρ modela z dejanskim stanjem ni večji od ρ osnove.", h1="ρ modela je večji od ρ osnove (enostranski test).",
      spremenljivke="Ocena modela in osnova (hude in smrtne nesreče na km 2014–2021): številski. Dejansko stanje: hude in smrtne nesreče na km 2022–2024. 964 odsekov.",
      test="Parni bootstrap po odsekih: 10.000 vzorcev s ponavljanjem, statistika ρ_model − ρ_osnova.",
      zakaj="Oba ρ sta izračunana na istih odsekih, zato nista neodvisna in navaden test razlike dveh korelacij ne velja. Bootstrap ne potrebuje predpostavke o porazdelitvi.",
      predpostavke="Odseki so med seboj neodvisni, vzorčimo cele odseke.",
      ucinek="Razlika ρ s 95 % intervalom; zadetki med 20 najnevarnejšimi (naključna izbira jih zadene 0,4).", rezultat="", odlocitev="v pripravi",
      odprto="Rezultat po napovedi modela."),
]
for i, h in enumerate(HIPOTEZE, 1):
    h["id"] = f"H{i}"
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
