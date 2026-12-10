"""Izvede vse kodne celice zvezka (kot Run all), izpiše izpise celic in na koncu shrani pripravljene tabele (pickle),
da jih lahko uporabljajo skripte za hierarhični model brez ponovnega zagona zvezka.
Ukaze z ! izpusti (podatki so že lokalno), /content/ zamenja z lokalno potjo, grafov ne riše.
Usage: python -P zagon_in_tabele.py <Gusel.ipynb> <mapa, ki vsebuje nevarni-cestni-odseki/datasets> <izhodna mapa>"""
import io
import json
import os
import sys
import traceback

sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
nb_pot, podatki, izhod = [os.path.abspath(a) for a in sys.argv[1:4]]
os.makedirs(izhod, exist_ok=True)
os.chdir(podatki)

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402

pd.set_option("display.width", 220, "display.max_columns", 30, "display.max_rows", 60, "display.max_colwidth", 45)
go.Figure.show = lambda self, *a, **k: print("[graf]")
plt.show = lambda *a, **k: plt.close("all")


def display(x=None, *a, **k):
    if x is None or "folium" in type(x).__module__:
        return
    print(x.to_string()[:4000] if hasattr(x, "to_string") else x)


ns = {"display": display, "__name__": "__main__"}
for i, c in enumerate(json.load(io.open(nb_pot, encoding="utf-8"))["cells"]):
    if c["cell_type"] != "code":
        continue
    koda = "\n".join(v[:len(v) - len(v.lstrip())] + "pass" if v.lstrip().startswith("!") else v
                     for v in "".join(c["source"]).split("\n")).replace("/content/", "./")
    print(f"\n======== celica {i}")
    try:
        exec(compile(koda, f"celica_{i}", "exec"), ns)
    except Exception:
        traceback.print_exc(file=sys.stdout)
        sys.exit(f"USTAVLJENO PRI CELICI {i}")

shranjene = []
for ime, v in ns.items():
    if isinstance(v, (pd.DataFrame, pd.Series)) and not ime.startswith("_"):
        try:
            v.to_pickle(os.path.join(izhod, ime + ".pkl"))
            shranjene.append(f"{ime} {getattr(v, 'shape', '')}")
        except Exception as e:
            print("ni shranjeno:", ime, e)
print("\nSHRANJENE TABELE:\n" + "\n".join(shranjene))
