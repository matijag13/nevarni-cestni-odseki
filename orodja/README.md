# Spletna stran projekta

Spletna stran je v mapi `docs/` in jo GitHub Pages objavi neposredno iz veje `main`.
Grafi so izvoženi iz vseh treh zvezkov. Ko kdo spremeni svoj zvezek, stran ustvariš znova s spodnjima korakoma.

## 1. Izvoz grafov

```bash
python izvozi_grafe.py <izhodna mapa> <mapa s podatki> MOS_cestni_odseki_Gusel.ipynb MOS_cestni_odseki_Vollmeier.ipynb MOS_Vozniki_po_starosti_in_spolu_Labas.ipynb
```

- Zvezek `Gusel` skripta zažene lokalno, enako kot *Run all*. Potrebuje mapo, v kateri je `nevarni-cestni-odseki/datasets` z vsemi CSV datotekami.
- Iz zvezkov `Vollmeier` in `Labas` vzame grafe iz shranjenih izpisov. Ta dva zvezka morata biti zato v Colabu zagnana in shranjena z izpisi.
- V izhodno mapo zapiše `katalog.json` in vse grafe v podmapo `grafi/`.

Potrebne knjižnice: pandas 2.2, geopandas, plotly 5.24, folium 0.20, statsmodels, scipy, pyproj, requests, matplotlib, seaborn.

## 2. Sestava strani

```bash
python sestavi_stran.py <izhodna mapa iz koraka 1> MOS_cestni_odseki_Gusel.ipynb predloga.html ../docs
```

Skripta prepiše `docs/index.html` in grafe v `docs/grafi/`. Datoteke `docs/predstavitev.json` ne spreminja.

## Kje kaj urejaš

- **Na katero stran in podstran gre kateri graf** ter katerih 12 hipotez je v tabeli: v `sestavi_stran.py` (seznama `STRANI` in `HIPOTEZE`).
- **Število spremenljivk** pri grafu: v `sestavi_stran.py` (množici `TRI` in `ENA`, vsi ostali grafi imajo dve).
- **Besedila na straneh, ključne številke, tabele in videz**: v `predloga.html`.
- **Rezultati modela na strani *Odločitvena analiza*** (uteži, ujemanje z leti 2022–2024, 20 najnevarnejših odsekov, Monte Carlo): stran jih ob odprtju izračuna iz `model/ocene.csv`, `napoved.csv`, `utezi_podatki.csv`, `utezi_ahp.csv`, `odseki.csv` in `monte_carlo.csv` na veji `main` na GitHubu. Ko kdo potisne nove datoteke, se stran posodobi sama v nekaj minutah, brez ponovne gradnje. Imena in stolpci datotek morajo ostati enaki. Iz istih datotek stran izračuna še analizo občutljivosti uteži (vsaka utež posebej ±0,05, veje ±0,10; uteži ostanejo zaklenjene, nesreče 2022–2024 niso uporabljene).
- **Potek odsekov za zemljevid 20 najnevarnejših po modelu**: `docs/odseki_potek.json`, izvozi ga `python izvozi_potek.py <mapa s tabelami> ..` (tabele iz `model/skripte/zagon_in_tabele.py`). Potreben je samo, če se spremeni povezava nesreč z odseki.
- **Grafi za predstavitev**: v `docs/predstavitev.json` kot seznam oznak, na primer `["g001", "g017"]`. Na strani izbereš grafe z gumbom *Dodaj v predstavitev*, na strani *Predstavitev* klikneš *Kopiraj izbor* in kopirano prilepiš v to datoteko.

Grafi so oštevilčeni v vrstnem redu izvoza (`g001` do `g064`). Če kdo v zvezek doda ali odstrani graf, se številke za njim premaknejo, zato je treba preveriti seznama `STRANI` in `predstavitev.json`.
