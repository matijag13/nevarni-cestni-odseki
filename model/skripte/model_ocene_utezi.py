"""Hierarhični model: ocene vseh 16 parametrov, uteži iz podatkov in napoved za 964 odsekov.
Vhod: tabele, ki jih shrani zagon_in_tabele.py (df_panel, df_povezane, df_master), model/odseki.csv in model/parametri_gusel.csv.
Izhod: model/ocene.csv, model/utezi_podatki.csv, model/napoved.csv.
Usage: python -P model_ocene_utezi.py <mapa s tabelami> <repo nevarni-cestni-odseki>

Parametri kolegov (veji Okoliščine in Udeleženci) so izračunani po definicijah iz njunih navodil in preverjeni proti
model/parametri_vollmeier.csv in model/parametri_labas.csv; ocene so njune (kvintili oz. njuni lastni intervali).

Uteži brez puščanja: ocene iz let 2014–2018, cilj hude in smrtne nesreče na km v 2019–2021. Končna ocena in napoved
uporabita ocene iz 2014–2021 (učno obdobje) in se preverita na 2022–2024, ki ga model nikjer ne vidi."""
import os
import sys

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy.optimize import nnls
from scipy.stats import spearmanr

sys.stdout.reconfigure(encoding="utf-8")
T, REPO = sys.argv[1], sys.argv[2]
KLJUC = ["cesta_key", "odsek_key"]
UCNO, UCENJE_UTEZI, CILJ_UTEZI, TEST = (2014, 2021), (2014, 2018), (2019, 2021), (2022, 2024)
K_TREND, M_GLAJENJE = 5, 10

odseki = pd.read_csv(os.path.join(REPO, "model", "odseki.csv"), dtype={"cesta_key": str})
panel_vse = pd.read_pickle(os.path.join(T, "df_panel.pkl"))
panel_vse["odsek_key"] = panel_vse["odsek_key"].astype(int)
pov_vse = pd.read_pickle(os.path.join(T, "df_povezane.pkl"))
pov_vse = pov_vse[pov_vse["povezava_ok"]].copy()
pov_vse["odsek_key"] = pov_vse["odsek_key"].astype(int)
master = pd.read_pickle(os.path.join(T, "df_master.pkl"))

# ---------- značilnosti nesreč (definicije iz navodil kolegoma)
VOZISCE = {"MOKRO", "SPOLZKO", "SNEŽENO - NEPLUŽENO", "SNEŽENO - PLUŽENO", "POLEDENELO - NEPOSIPANO", "POLEDENELO - POSIPANO", "BLATNO"}
RANLJIVI = {"PEŠEC", "KOLESAR", "VOZNIK MOTORNEGA KOLESA", "VOZNIK MOPEDA", "VOZNIK MOPEDA DO 25 KM/H"}
pov_vse["noc"] = (pov_vse["ura"] >= 20) | (pov_vse["ura"] < 6)
pov_vse["vozisce"] = pov_vse["StanjeVozisca"].isin(VOZISCE)
pov_vse["hitrost"] = pov_vse["VzrokNesrece"].eq("NEPRILAGOJENA HITROST")
pov_vse["celno"] = pov_vse["TipNesrece"].eq("ČELNO TRČENJE")
pov_vse["zlet"] = pov_vse["TipNesrece"].isin({"TRČENJE V OBJEKT", "PREVRNITEV VOZILA"})
povz = master["Povzrocitelj"].eq("POVZROČITELJ")
oseba = pd.DataFrame({
    "id_nesrece": master["id_nesrece"],
    "alkohol": povz & master["VrednostAlkotesta"].gt(0),
    "mladi": povz & master["Starost"].between(18, 24),
    "starejsi": povz & master["Starost"].ge(65),
    "ranljivi": master["VrstaUdelezenca"].isin(RANLJIVI),
    "tovorna": master["VrstaUdelezenca"].eq("VOZNIK TOVORNEGA VOZILA"),
}).groupby("id_nesrece").any()
pov_vse = pov_vse.merge(oseba, left_on="id_nesrece", right_index=True, how="left")
DELEZI = ["noc", "vozisce", "hitrost", "celno", "zlet", "alkohol", "mladi", "starejsi", "ranljivi", "tovorna"]
pov_vse[DELEZI] = pov_vse[DELEZI].fillna(False).astype(bool)

# ---------- drevo: veja, parameter (ime kot v AHP preglednici), stolpec ocene
DREVO = [
    ("Izpostavljenost", "PLDP", "ocena_pldp"), ("Izpostavljenost", "Dolžina odseka", "ocena_dolzina"),
    ("Izpostavljenost", "Kategorija ceste", "ocena_kategorija"),
    ("Zgodovina nesreč", "EB indeks tveganja", "ocena_eb"), ("Zgodovina nesreč", "Delež hudih in smrtnih nesreč", "ocena_hude"),
    ("Zgodovina nesreč", "Trend nesreč", "ocena_trend"),
    ("Okoliščine", "Nočne nesreče", "ocena_noc"), ("Okoliščine", "Neugodno vozišče", "ocena_vozisce"),
    ("Okoliščine", "Neprilagojena hitrost", "ocena_hitrost"), ("Okoliščine", "Čelna trčenja", "ocena_celno"),
    ("Okoliščine", "Zleti s ceste", "ocena_zlet"),
    ("Udeleženci", "Alkohol", "ocena_alkohol"), ("Udeleženci", "Mladi", "ocena_mladi"), ("Udeleženci", "Starejši", "ocena_starejsi"),
    ("Udeleženci", "Ranljivi", "ocena_ranljivi"), ("Udeleženci", "Tovorna vozila", "ocena_tovorna"),
]
STOLPCI = [s for _, _, s in DREVO]
KAT = {"Avtoceste in hitre ceste": 1, "Glavne ceste": 3, "Regionalne ceste": 3, "Turistične ceste": 5}


def kvintil(x):
    return pd.qcut(x, 5, labels=[1, 2, 3, 4, 5]).astype(int)


def parametri(obdobje):
    """Surove vrednosti in ocene 1–5 vseh 16 parametrov za 964 odsekov iz nesreč v danem obdobju."""
    a, b = obdobje
    panel = panel_vse[panel_vse["leto"].between(a, b)]
    pov = pov_vse[pov_vse["leto"].between(a, b)]
    d = panel.groupby(KLJUC).agg(kat=("kat_osnovna", "first"), km_u=("km", "mean"), pldp_u=("pldp", "mean"),
                                 leta=("delez_leta", "sum"), nesrece=("nesrece", "sum")).reset_index()
    eb = smf.negativebinomial("nesrece ~ np.log(pldp_u) + np.log(km_u) + C(kat)", data=d, offset=np.log(d["leta"])).fit(disp=False, maxiter=300)
    mu = eb.predict()
    w = 1 / (1 + eb.params["alpha"] * mu)
    d["eb_indeks"] = (w * mu + (1 - w) * d["nesrece"]) / mu
    pol_leto = a + (b - a + 1) // 2 - 1
    pol = panel.assign(del_=np.where(panel["leto"] <= pol_leto, "1", "2")).pivot_table(
        index=KLJUC, columns="del_", values=["nesrece", "vozkm_leto"], aggfunc="sum")
    pol.columns = [f"{x}_{y}" for x, y in pol.columns]
    pol = pol.reset_index()
    ok = pol["vozkm_leto_1"].gt(0) & pol["vozkm_leto_2"].gt(0)
    pol["trend"] = np.where(ok, (pol["nesrece_2"] + K_TREND) / (pol["nesrece_1"] * pol["vozkm_leto_2"] / pol["vozkm_leto_1"].where(ok, 1) + K_TREND), 1.0)
    p = pov[["huda_ali_smrt"] + DELEZI].mean()
    n = pov.groupby(KLJUC).agg(n=("id_nesrece", "size"), hude=("huda_ali_smrt", "sum"), **{f"k_{c}": (c, "sum") for c in DELEZI}).reset_index()
    t = (odseki[KLJUC + ["ime", "skupina", "km", "pldp"]]
         .merge(d[KLJUC + ["km_u", "pldp_u", "eb_indeks"]], on=KLJUC, how="left")
         .merge(pol[KLJUC + ["trend"]], on=KLJUC, how="left").merge(n, on=KLJUC, how="left"))
    t[["n", "hude"] + [f"k_{c}" for c in DELEZI]] = t[["n", "hude"] + [f"k_{c}" for c in DELEZI]].fillna(0)
    t["pldp"] = t["pldp_u"].fillna(t["pldp"])
    t["dolzina_km"] = t["km_u"].fillna(t["km"])
    t["eb_indeks"] = t["eb_indeks"].fillna(1.0)
    t["trend"] = t["trend"].fillna(1.0)
    t["delez_hudih"] = (t["hude"] + M_GLAJENJE * p["huda_ali_smrt"]) / (t["n"] + M_GLAJENJE)
    for c in DELEZI:
        t[f"delez_{c}"] = (t[f"k_{c}"] + M_GLAJENJE * p[c]) / (t["n"] + M_GLAJENJE)
    for s, o in [("pldp", "ocena_pldp"), ("dolzina_km", "ocena_dolzina"), ("eb_indeks", "ocena_eb"),
                 ("delez_hudih", "ocena_hude"), ("trend", "ocena_trend")] + [(f"delez_{c}", f"ocena_{c}") for c in DELEZI]:
        t[o] = kvintil(t[s])
    t["ocena_kategorija"] = t["skupina"].map(KAT)
    assert len(t) == 964 and not t[STOLPCI].isna().any().any()
    return t, p


def hude_na_km(obdobje):
    pov = pov_vse[pov_vse["leto"].between(*obdobje)]
    h = pov.groupby(KLJUC)["huda_ali_smrt"].sum().rename("h").reset_index()
    t = odseki[KLJUC + ["km"]].merge(h, on=KLJUC, how="left").fillna({"h": 0})
    return t["h"].to_numpy() / t["km"].to_numpy(), int(t["h"].sum())


# ---------- 1. parametri učnega obdobja in kontrole
ucno, p_ucno = parametri(UCNO)
# ocene kolegov: kjer sta določila lastne intervale, prevzamemo njune ocene in iz njih meje (sredina med razredoma),
# da iste meje veljajo tudi za obdobje učenja uteži
LASTNE_MEJE = {}
for f in ["parametri_vollmeier.csv", "parametri_labas.csv"]:
    pot = os.path.join(REPO, "model", f)
    if not os.path.exists(pot):
        print("ni datoteke", f, "- ostanejo kvintili")
        continue
    k = pd.read_csv(pot, dtype={"cesta_key": str})
    m = ucno[KLJUC + [f"delez_{c}" for c in DELEZI] + STOLPCI].merge(k, on=KLJUC, suffixes=("", "_k"), validate="1:1")
    assert len(m) == 964
    for s in [c for c in k.columns if c.startswith("ocena_")]:
        p = s[len("ocena_"):]
        assert (m[f"delez_{p}"] - m[f"delez_{p}_k"]).abs().max() < 1e-9, p
        if (m[s] != m[s + "_k"]).any():
            g = m.groupby(s + "_k")[f"delez_{p}"].agg(["min", "max"]).sort_index()
            assert (g["max"].to_numpy()[:-1] < g["min"].to_numpy()[1:]).all(), p
            LASTNE_MEJE[s] = (f"delez_{p}", (g["max"].to_numpy()[:-1] + g["min"].to_numpy()[1:]) / 2)
            ucno[s] = m[s + "_k"].to_numpy()
print("lastni intervali kolegov:", {s: [round(x, 4) for x in v[1]] for s, v in LASTNE_MEJE.items()})


def uporabi_lastne_meje(t):
    for s, (stolpec, meje) in LASTNE_MEJE.items():
        t[s] = np.searchsorted(meje, t[stolpec].to_numpy(), side="right") + 1
    return t


assert all((np.searchsorted(meje, ucno[st].to_numpy(), side="right") + 1 == ucno[s]).all() for s, (st, meje) in LASTNE_MEJE.items())
assert int(ucno["n"].sum()) == 45059, ucno["n"].sum()
gus = pd.read_csv(os.path.join(REPO, "model", "parametri_gusel.csv"), dtype={"cesta_key": str})
primerjava = ucno[KLJUC + STOLPCI[:6]].merge(gus[KLJUC + STOLPCI[:6]], on=KLJUC, suffixes=("", "_g"))
razlike = {s: int((primerjava[s] != primerjava[s + "_g"]).sum()) for s in STOLPCI[:6]}
print("razlike z model/parametri_gusel.csv:", razlike)
assert sum(razlike.values()) == 0
print("SLO p 2014–2021:", {c: f"{p_ucno[c]:.2%}" for c in DELEZI})
r = ucno[(ucno["cesta_key"] == "105") & (ucno["odsek_key"] == 256)].iloc[0]
print("kontrola 105/256: n =", int(r["n"]), {c: f"{r['delez_' + c]:.2%}" for c in DELEZI})

# ---------- 2. uteži iz podatkov: ocene 2014–2018 -> hude in smrtne na km 2019–2021
ucenje = uporabi_lastne_meje(parametri(UCENJE_UTEZI)[0])
cilj_u, n_cilj = hude_na_km(CILJ_UTEZI)
X = ucenje[STOLPCI].to_numpy(float)
y = pd.Series(cilj_u).rank(pct=True).to_numpy()
beta, _ = nnls(X - X.mean(0), y - y.mean())
assert beta.sum() > 0
w = beta / beta.sum()
utezi = pd.DataFrame(DREVO, columns=["veja", "parameter", "stolpec"])
utezi["utez_globalna"] = w
veje = utezi.groupby("veja", sort=False)["utez_globalna"].sum()
utezi["utez_lokalna"] = np.where(utezi["veja"].map(veje) > 0, utezi["utez_globalna"] / utezi["veja"].map(veje).replace(0, 1), 0.0)
glavne = pd.DataFrame({"veja": "Glavne veje", "parameter": veje.index, "stolpec": "", "utez_lokalna": veje.values, "utez_globalna": veje.values})
utezi_izhod = pd.concat([glavne, utezi], ignore_index=True)[["veja", "parameter", "stolpec", "utez_lokalna", "utez_globalna"]]
utezi_izhod["cr"] = np.nan  # uteži iz podatkov nimajo primerjav po parih, zato CR ni definiran
osnova_u, _ = hude_na_km(UCENJE_UTEZI)
rho_model_u = spearmanr(X @ w, cilj_u)[0]
rho_osnova_u = spearmanr(osnova_u, cilj_u)[0]
print(f"\nuteži: ocene 2014–2018, cilj {n_cilj} hudih in smrtnih 2019–2021; Spearman model {rho_model_u:.3f}, osnova {rho_osnova_u:.3f}")
print(utezi_izhod.round(3).to_string(index=False))

# ---------- 3. napoved: ocene 2014–2021 z naučenimi utežmi, preverjanje na 2022–2024
ocena_modela = ucno[STOLPCI].to_numpy(float) @ w
osnova, _ = hude_na_km(UCNO)
test, n_test = hude_na_km(TEST)
napoved = ucno[KLJUC].assign(ocena_modela=ocena_modela, ocena_osnove=osnova, hude_test_na_km=test)
rm, ro = spearmanr(ocena_modela, test)[0], spearmanr(osnova, test)[0]
top = lambda v: set(np.argsort(-v, kind="stable")[:20])  # noqa: E731
print(f"\nnapoved 2022–2024 ({n_test} hudih in smrtnih): Spearman model {rm:.3f}, osnova {ro:.3f}; "
      f"od 20 napovedanih v dejanskih 20: model {len(top(ocena_modela) & top(test))}, osnova {len(top(osnova) & top(test))}")

# ---------- 4. zapis
ocene = ucno[KLJUC + ["ime"] + STOLPCI]
for ime, df in [("ocene.csv", ocene), ("utezi_podatki.csv", utezi_izhod), ("napoved.csv", napoved)]:
    df.to_csv(os.path.join(REPO, "model", ime), index=False, encoding="utf-8")
assert len(ocene) == 964 and not ocene.duplicated(KLJUC).any() and ocene[STOLPCI].isin([1, 2, 3, 4, 5]).all().all()
assert abs(utezi_izhod.loc[utezi_izhod["veja"] != "Glavne veje", "utez_globalna"].sum() - 1) < 1e-9
print("zapisano model/ocene.csv, model/utezi_podatki.csv, model/napoved.csv")
