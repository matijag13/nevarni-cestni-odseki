"""Izvoz vseh grafov za spletno stran.
- Moj zvezek: kodo izvede (kot Run all) in vsak plotly graf shrani kot JSON, vsak folium zemljevid kot HTML.
- Zvezka kolegov: grafe vzame iz shranjenih izpisov (plotly -> JSON, matplotlib -> PNG, folium -> HTML).
Vsakemu grafu pripiše naslov in ugotovitve iz okoliških besedilnih celic. Rezultat: <out>/katalog.json in datoteke grafov.
Usage: export_figs.py <out dir> <podatki dir> <Gusel.ipynb> <Vollmeier.ipynb> <Labas.ipynb>"""
import base64
import html as htmlmod
import io
import json
import os
import re
import sys
import traceback

sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
out, podatki, nb_gusel, nb_vollmeier, nb_labas = [os.path.abspath(a) for a in sys.argv[1:6]]
os.makedirs(os.path.join(out, "grafi"), exist_ok=True)
katalog = []


def besedilo(c):
    return "".join(c["source"])


def okolica(cells, i):
    """Najbližji naslov nad celico in prvo besedilo z ugotovitvami pod njo."""
    naslov, razdelek, ugotovitve = "", "", ""
    for j in range(i - 1, -1, -1):
        t = besedilo(cells[j]) if cells[j]["cell_type"] == "markdown" else ""
        m = re.match(r"\s*(#{2,4})\s*(.+)", t)
        if m and not naslov:
            naslov = m.group(2).strip()
        m3 = re.match(r"\s*###\s*(.+)", t)
        if m3:
            razdelek = m3.group(1).strip()
            break
    for j in range(i + 1, min(i + 4, len(cells))):
        if cells[j]["cell_type"] == "code":
            break
        t = besedilo(cells[j])
        if "Ugotovitve" in t[:40] or "ugotovitve" in t[:60].lower():
            ugotovitve = t
            break
    return naslov, razdelek, ugotovitve


def dodaj(**k):
    katalog.append(k)
    print(f"  [{len(katalog):3d}] {k['avtor']:9s} {k['vrsta']:6s} {k['naslov'][:80]}")


# ---------------- Moj zvezek: izvedba
import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402

trenutna = {"i": None}
cells_g = json.load(io.open(nb_gusel, encoding="utf-8"))["cells"]


def shrani_plotly(self, *a, **k):
    n = len(katalog) + 1
    ime = f"grafi/g{n:03d}.json"
    io.open(os.path.join(out, ime), "w", encoding="utf-8").write(self.to_json())
    naslov_grafa = re.sub(r"<[^>]+>", " ", (self.layout.title.text or "")).strip()
    glavni = re.split(r"\s{2,}", naslov_grafa)[0] if naslov_grafa else ""
    nas, raz, ug = okolica(cells_g, trenutna["i"])
    dodaj(avtor="Gusel", vrsta="plotly", datoteka=ime, naslov=glavni or nas, razdelek=raz, ugotovitve=ug, celica=trenutna["i"],
          okvirjev=len(self.frames or []), visina=self.layout.height or 460)


go.Figure.show = shrani_plotly


def display(x=None, *a, **k):
    if "folium" in type(x).__module__:
        n = len(katalog) + 1
        ime = f"grafi/g{n:03d}.html"
        x.save(os.path.join(out, ime))
        nas, raz, ug = okolica(cells_g, trenutna["i"])
        dodaj(avtor="Gusel", vrsta="map", datoteka=ime, naslov=nas, razdelek=raz, ugotovitve=ug, celica=trenutna["i"])


pot_nazaj = os.getcwd()
os.chdir(podatki)
ns = {"display": display, "__name__": "__main__"}
for i, c in enumerate(cells_g):
    if c["cell_type"] != "code":
        continue
    trenutna["i"] = i
    koda = "\n".join(v[:len(v) - len(v.lstrip())] + "pass" if v.lstrip().startswith("!") else v for v in besedilo(c).split("\n"))
    koda = koda.replace("/content/", "./")
    try:
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(koda, f"celica_{i}", "exec"), ns)
    except Exception:
        traceback.print_exc(file=sys.stdout)
        sys.exit(f"USTAVLJENO PRI CELICI {i}")
os.chdir(pot_nazaj)
print("Gusel:", sum(k["avtor"] == "Gusel" for k in katalog))


# ---------------- Zvezka kolegov: shranjeni izpisi
def plotly_iz_html(h):
    """Iz HTML izpisa Colaba izlušči argumente klicev Plotly.newPlot(id, data, layout, config)."""
    dec, figs = json.JSONDecoder(), []
    for m in re.finditer(r"Plotly\.newPlot\(\s*", h):
        p = m.end()
        try:
            _, p = dec.raw_decode(h, p)
            p = h.index(",", p) + 1
            while h[p].isspace():
                p += 1
            data, p = dec.raw_decode(h, p)
            p = h.index(",", p) + 1
            while h[p].isspace():
                p += 1
            layout, p = dec.raw_decode(h, p)
        except Exception as e:
            print("    plotly ni prebran:", e)
            continue
        frames = []
        f = re.search(r"Plotly\.addFrames\([^,]+,\s*", h[p:])
        if f:
            try:
                frames, _ = dec.raw_decode(h, p + f.end())
            except Exception:
                frames = []
        figs.append({"data": data, "layout": layout, "frames": frames})
    return figs


for avtor, pot in [("Vollmeier", nb_vollmeier), ("Labas", nb_labas)]:
    cells = json.load(io.open(pot, encoding="utf-8"))["cells"]
    for i, c in enumerate(cells):
        if c["cell_type"] != "code":
            continue
        for o in c.get("outputs", []):
            d = o.get("data", {})
            nas, raz, ug = okolica(cells, i)
            h = "".join(d.get("text/html", [])) if isinstance(d.get("text/html"), list) else d.get("text/html", "")
            if "image/png" in d:
                n = len(katalog) + 1
                ime = f"grafi/g{n:03d}.png"
                open(os.path.join(out, ime), "wb").write(base64.b64decode(d["image/png"]))
                dodaj(avtor=avtor, vrsta="png", datoteka=ime, naslov=nas, razdelek=raz, ugotovitve=ug, celica=i)
            elif "Plotly.newPlot" in h:
                for fig in plotly_iz_html(h):
                    n = len(katalog) + 1
                    ime = f"grafi/g{n:03d}.json"
                    io.open(os.path.join(out, ime), "w", encoding="utf-8").write(json.dumps(fig, ensure_ascii=False))
                    t = re.sub(r"<[^>]+>", " ", str((fig["layout"].get("title") or {}).get("text", "") if isinstance(fig["layout"].get("title"), dict) else fig["layout"].get("title", ""))).strip()
                    dodaj(avtor=avtor, vrsta="plotly", datoteka=ime, naslov=nas, naslov_grafa=t, razdelek=raz, ugotovitve=ug, celica=i,
                          okvirjev=len(fig["frames"]), visina=fig["layout"].get("height") or 460)
            elif "leaflet" in h.lower() or "folium" in h:
                n = len(katalog) + 1
                ime = f"grafi/g{n:03d}.html"
                m = re.search(r'data-html=([\'"])(.*?)\1', h, re.S) or re.search(r'srcdoc=([\'"])(.*?)\1', h, re.S)
                vsebina = htmlmod.unescape(m.group(2)) if m else h
                if m and "base64," in vsebina[:200]:
                    vsebina = base64.b64decode(vsebina.split("base64,", 1)[1]).decode("utf-8", "replace")
                io.open(os.path.join(out, ime), "w", encoding="utf-8").write(vsebina)
                dodaj(avtor=avtor, vrsta="map", datoteka=ime, naslov=nas, razdelek=raz, ugotovitve=ug, celica=i)
    print(avtor + ":", sum(k["avtor"] == avtor for k in katalog))

io.open(os.path.join(out, "katalog.json"), "w", encoding="utf-8").write(json.dumps(katalog, ensure_ascii=False, indent=1))
print("SKUPAJ", len(katalog))
