"""Hierarhični model, veji Izpostavljenost in Zgodovina nesreč (Gusel): parametri za 964 odsekov iz učnega obdobja 2014–2021.
Vhod: tabele, ki jih shrani zagon_in_tabele.py (df_panel, df_povezane), in model/odseki.csv. Izhod: model/parametri_gusel.csv.
Usage: python -P model_parametri_gusel.py <mapa s tabelami> <repo nevarni-cestni-odseki>

Skupni dogovor (enako kot v navodilih kolegoma): ključ cesta_key + odsek_key, učno obdobje 2014–2021, deleži z glajenjem
(k + 10·p) / (n + 10), ocene 1 do 5 s kvintili, pri dveh parametrih lastni intervali (tu kategorija ceste; drugi je odprt)."""
import os
import sys

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

sys.stdout.reconfigure(encoding="utf-8")
T, REPO = sys.argv[1], sys.argv[2]
UCNO = (2014, 2021)
POL = 2017  # zadnje leto prve polovice učnega obdobja (za trend)
K_TREND = 5  # glajenje trenda: toliko "navideznih" nesreč v obeh polovicah

odseki = pd.read_csv(os.path.join(REPO, "model", "odseki.csv"), dtype={"cesta_key": str})
kljuc = ["cesta_key", "odsek_key"]
panel = pd.read_pickle(os.path.join(T, "df_panel.pkl"))
panel = panel[panel["leto"].between(*UCNO)].copy()
panel["odsek_key"] = panel["odsek_key"].astype(int)
pov = pd.read_pickle(os.path.join(T, "df_povezane.pkl"))
pov = pov[pov["povezava_ok"] & pov["leto"].between(*UCNO)].copy()
pov["odsek_key"] = pov["odsek_key"].astype(int)
assert len(pov) == 45059, len(pov)

# ---------- agregat odseka v učnem obdobju (enako kot v razdelku 2.4, le leta 2014–2021)
d = panel.groupby(kljuc).agg(kat=("kat_osnovna", "first"), km_u=("km", "mean"), pldp_u=("pldp", "mean"), leta=("delez_leta", "sum"),
                             nesrece=("nesrece", "sum"), hude=("huda_ali_smrt", "sum")).reset_index()
assert d["nesrece"].sum() == 45059

def empiricni_bayes(tabela, y):
    model = smf.negativebinomial(f"{y} ~ np.log(pldp_u) + np.log(km_u) + C(kat)", data=tabela, offset=np.log(tabela["leta"])).fit(disp=False, maxiter=300)
    mu = model.predict()
    utez = 1 / (1 + model.params["alpha"] * mu)
    return model, mu, utez * mu + (1 - utez) * tabela[y]

model, d["pricakovane"], d["eb"] = empiricni_bayes(d, "nesrece")
d["eb_indeks"] = d["eb"] / d["pricakovane"]
print(f"EB na 2014–2021: {len(d)} odsekov s štetjem, alfa = {model.params['alpha']:.3f}, "
      f"vpliv prometa {model.params['np.log(pldp_u)']:.2f}, dolžine {model.params['np.log(km_u)']:.2f}")

# trend: dejanske nesreče v 2018–2021 proti pričakovanim, če bi stopnja na prevožen km ostala kot v 2014–2017
pol = panel.assign(del_=np.where(panel["leto"] <= POL, "1", "2")).pivot_table(index=kljuc, columns="del_", values=["nesrece", "vozkm_leto"], aggfunc="sum")
pol.columns = [f"{a}_{b}" for a, b in pol.columns]
pol = pol.reset_index()
ok = pol["vozkm_leto_1"].gt(0) & pol["vozkm_leto_2"].gt(0)
pol["trend"] = np.where(ok, (pol["nesrece_2"] + K_TREND) / (pol["nesrece_1"] * pol["vozkm_leto_2"] / pol["vozkm_leto_1"].where(ok, 1) + K_TREND), 1.0)
d = d.merge(pol[kljuc + ["trend"]], on=kljuc, how="left")

# ---------- vseh 964 odsekov
p_hude = pov["huda_ali_smrt"].mean()
n = pov.groupby(kljuc).agg(n_ucno=("id_nesrece", "size"), k_hude=("huda_ali_smrt", "sum")).reset_index()
t = odseki[kljuc + ["ime", "skupina", "km", "pldp"]].merge(d[kljuc + ["km_u", "pldp_u", "leta", "pricakovane", "eb", "eb_indeks", "trend"]], on=kljuc, how="left").merge(n, on=kljuc, how="left")
t[["n_ucno", "k_hude"]] = t[["n_ucno", "k_hude"]].fillna(0).astype(int)
t["stetje_ucno"] = t["leta"].fillna(0).round().astype(int)
brez = t["stetje_ucno"].eq(0)
assert t.loc[brez, "n_ucno"].sum() == 0  # brez štetja ni povezanih nesreč

t["pldp"] = t["pldp_u"].fillna(t["pldp"])          # brez štetja 2014–2021: povprečje vseh let iz odseki.csv
t["dolzina_km"] = t["km_u"].fillna(t["km"])
t["kategorija"] = t["skupina"]
t["eb_indeks"] = t["eb_indeks"].fillna(1.0)        # brez štetja: tako nevaren, kot je pričakovano
t["delez_hudih"] = (t["k_hude"] + 10 * p_hude) / (t["n_ucno"] + 10)
t["trend"] = t["trend"].fillna(1.0)

# ---------- funkcije koristnosti: ocene 1 (najmanj nevarno) do 5
KVINTILI = {"pldp": "ocena_pldp", "dolzina_km": "ocena_dolzina", "eb_indeks": "ocena_eb", "delez_hudih": "ocena_hude", "trend": "ocena_trend"}
meje = {}
for s, o in KVINTILI.items():
    t[o], robovi = pd.qcut(t[s], 5, labels=[1, 2, 3, 4, 5], retbins=True)
    t[o] = t[o].astype(int)
    meje[s] = robovi[1:-1]
# Kategorija ceste: lastni intervali po hudih in smrtnih nesrečah na milijardo prevoženih km (razdelek 2.3):
# avtoceste in hitre ceste 6,7; glavne 40,5; regionalne 44,8; turistične 98,4.
KAT = {"Avtoceste in hitre ceste": 1, "Glavne ceste": 3, "Regionalne ceste": 3, "Turistične ceste": 5}
t["ocena_kategorija"] = t["kategorija"].map(KAT)
assert t["ocena_kategorija"].notna().all()

stolpci = kljuc + ["n_ucno", "stetje_ucno", "pldp", "dolzina_km", "kategorija", "eb_indeks", "delez_hudih", "trend",
                   "ocena_pldp", "ocena_dolzina", "ocena_kategorija", "ocena_eb", "ocena_hude", "ocena_trend"]
izhod = t[stolpci]
assert len(izhod) == 964 and not izhod.duplicated(kljuc).any() and not izhod.isna().any().any()
izhod.to_csv(os.path.join(REPO, "model", "parametri_gusel.csv"), index=False, encoding="utf-8")

# ---------- kontrole za navodila in pregled
print(f"SLO delež hudih in smrtnih 2014–2021: {p_hude:.2%}; odsekov brez štetja v učnem obdobju: {int(brez.sum())}")
for s, m in meje.items():
    print(f"meje kvintilov {s:12s}: " + " · ".join(f"{x:.3f}" if x < 100 else f"{x:,.0f}" for x in m))
print("ocena kategorije:", izhod["ocena_kategorija"].value_counts().sort_index().to_dict())
r = t[(t["cesta_key"] == "105") & (t["odsek_key"] == 256)].iloc[0]
print(f"kontrola 105/256 {r['ime']}: n = {r['n_ucno']}, PLDP = {r['pldp']:,.0f}, km = {r['dolzina_km']:.3f}, EB indeks = {r['eb_indeks']:.3f}, "
      f"delež hudih = {r['delez_hudih']:.2%}, trend = {r['trend']:.3f}, ocene = {[int(r[c]) for c in stolpci if c.startswith('ocena_')]}")
print(izhod.describe().round(3).to_string())
print("zapisano model/parametri_gusel.csv")
