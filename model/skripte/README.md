# Hierarhični model: skripte

Skripte, s katerimi so nastale datoteke v mapi `model/`. Poganjajo se lokalno s Pythonom 3.12 (pandas, numpy, statsmodels, scipy).

| Korak | Skripta | Vhod | Izhod |
| --- | --- | --- | --- |
| 1 | `zagon_in_tabele.py` | zvezek `MOS_cestni_odseki_Gusel.ipynb` in podatki v `datasets/` | pripravljene tabele (pickle): `df_panel`, `df_povezane`, `df_master` … |
| 2 | `model_parametri_gusel.py` | tabele iz koraka 1, `model/odseki.csv` | `model/parametri_gusel.csv` (veji Izpostavljenost in Zgodovina nesreč) |
| 3 | `model_ocene_utezi.py` | tabele iz koraka 1, `model/odseki.csv`, `model/parametri_*.csv` | `model/ocene.csv`, `model/utezi_podatki.csv`, `model/napoved.csv` |

## Zagon

Iz mape, ki vsebuje klon `nevarni-cestni-odseki`:

```
python -P nevarni-cestni-odseki/model/skripte/zagon_in_tabele.py nevarni-cestni-odseki/MOS_cestni_odseki_Gusel.ipynb . tabele
python -P nevarni-cestni-odseki/model/skripte/model_parametri_gusel.py tabele nevarni-cestni-odseki
python -P nevarni-cestni-odseki/model/skripte/model_ocene_utezi.py tabele nevarni-cestni-odseki
```

Korak 1 zažene celoten zvezek (ukaze z `!` izpusti, `/content/` zamenja z lokalno potjo) in traja nekaj minut.

## Dogovor

- Ključ odseka je `cesta_key` + `odsek_key`, 964 odsekov iz `model/odseki.csv`.
- Učno obdobje 2014–2021, testno obdobje 2022–2024; leto 2025 ni celo in se ne uporablja.
- Deleži so glajeni: (k + 10·p) / (n + 10), kjer je p slovensko povprečje v obdobju.
- Ocene 1 do 5 s kvintili; lastni intervali pri kategoriji ceste (Gusel), hitrosti in čelnih trčenjih (Vollmeier) ter alkoholu in ranljivih udeležencih (Labas).
- Uteži iz podatkov: nenegativna linearna regresija ranga cilja na ocene. Ocene so iz let 2014–2018, cilj so hude in smrtne nesreče na km v 2019–2021, da učenje ne uporablja istih let kot cilj.
- Napoved: ocene iz 2014–2021 z naučenimi utežmi, preverjena na hudih in smrtnih nesrečah na km v 2022–2024 in primerjana z osnovo (hude in smrtne na km v 2014–2021).

Skripta 3 preveri, da se njeni parametri ujemajo z oddanimi `parametri_gusel.csv`, `parametri_vollmeier.csv` in `parametri_labas.csv`, in se ustavi, če se ne.
