"""Potek odsekov za zemljevid na strani Odločitvena analiza: docs/odseki_potek.json.
Potek je narisan enako kot v zvezku (razdelek 2.5): mediana koordinat nesreč na vsakih 500 m stacionaže.
Usage: python izvozi_potek.py <mapa s tabelami iz zagon_in_tabele.py> <repo nevarni-cestni-odseki>"""
import io
import json
import os
import sys

import pandas as pd
from pyproj import Transformer

T, REPO = sys.argv[1], sys.argv[2]
kljuc = ["cesta_key", "odsek_key"]
pov = pd.read_pickle(os.path.join(T, "df_povezane.pkl"))
odseki = pd.read_pickle(os.path.join(T, "df_odseki.pkl"))

t = pov[pov["povezava_ok"]].dropna(subset=["GeoKoordinataX", "GeoKoordinataY"])
t = t[t["GeoKoordinataX"].between(30000, 195000) & t["GeoKoordinataY"].between(370000, 630000)].copy()
t["lon"], t["lat"] = Transformer.from_crs("EPSG:3912", "EPSG:4326", always_xy=True).transform(t["GeoKoordinataY"].values, t["GeoKoordinataX"].values)
t = t.merge(odseki[kljuc + ["km"]], on=kljuc)
sredina_x, sredina_y = t.groupby(kljuc)["GeoKoordinataX"].transform("median"), t.groupby(kljuc)["GeoKoordinataY"].transform("median")
polmer = t["km"] * 1000 * 0.75 + 1500
t = t[((t["GeoKoordinataX"] - sredina_x).abs() < polmer) & ((t["GeoKoordinataY"] - sredina_y).abs() < polmer)].copy()
t["odsek_stac"] = (t["StacionazaDogodka"] // 500).astype(int)
tocke = t.groupby(kljuc + ["odsek_stac"])[["lat", "lon"]].median().reset_index()

potek = {f"{str(c).strip()}/{int(o)}": g.sort_values("odsek_stac")[["lat", "lon"]].round(4).values.tolist()
         for (c, o), g in tocke.groupby(kljuc)}
pot = os.path.join(REPO, "docs", "odseki_potek.json")
io.open(pot, "w", encoding="utf-8", newline="\n").write(json.dumps(potek, separators=(",", ":")) + "\n")
print("odsekov s potekom:", len(potek), "od", len(odseki), "|", os.path.getsize(pot) // 1024, "KB")
