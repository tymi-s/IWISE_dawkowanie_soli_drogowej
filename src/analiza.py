# -*- coding: utf-8 -*-
"""
ANALIZA - generuje wszystkie wykresy i tabele do prezentacji (katalog wyniki/)
oraz plik modelu dla MATLAB-a (fis/dawkowanie_soli.fis).

Uruchomienie:   python analiza.py          (ok. 1-2 minuty)

Wyniki:
  01_funkcje_przynaleznosci.png (+ 01a…01d osobno)   - zbiory rozmyte wszystkich zmiennych
  02_baza_regul.png                                  - tablice relacji (25 reguł)
  03_wnioskowanie_krok_po_kroku.png                  - jak FIS liczy dawkę dla przykładu
  04_powierzchnia_T_opad.png, 05_powierzchnia_T_wilgotnosc.png, 06_powierzchnia_opad_wilgotnosc.png
  07_trendy_2D.png                                   - przekroje: dawka vs T / opad / RH
  08_fizyka_i_przepisy.png                           - porównanie z rozporządzeniem i fizyką solanki
  09_fis_vs_tabela_ostra.png                         - rozmycie vs ostre progi
  10_strojenie_przed_po.png                          - efekty strojenia (v1 -> v2, zbiór zero, operatory)
  11_szerokosc_przejscia.png                         - wpływ szerokości stref przejścia
  12_defuzyfikacja.png                               - porównanie metod defuzyfikacji
  13…15_symulacja_*.png, 16_zuzycie_soli.png         - symulacje nocy zimowych
  *.csv, podsumowanie.md                             - tabele z liczbami do slajdów
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

import model_sol  # noqa: E402
from decyzja import podejmij_decyzje  # noqa: E402
from eksport_fis import zapisz_fis  # noqa: E402
from model_fizyczny import (PASMA, ROZPORZADZENIE, SYTUACJE_TESTOWE, chroniona_warstwa,  # noqa: E402
                            potrzebna_dawka, przedzial_dawki)
from model_sol import (KOLUMNY_P, KOLUMNY_RH, T_ZBIORY, TABELA_BEZ_OPADU, TABELA_Z_OPADEM,  # noqa: E402
                       zbuduj_model, zbuduj_model_bazowy)
from silnik_mamdani import ZbiorRozmyty  # noqa: E402
from strategie import dawka_stala, dawka_tabela_ostra, wartosci_reprezentatywne  # noqa: E402
from symulacja import (OPIS_STRATEGII, STRATEGIE, lista_scenariuszy, nazwa_scenariusza,  # noqa: E402
                       podsumuj, symuluj, wczytaj_scenariusz)
from scenariusze_testowe import SCENARIUSZE_TESTOWE  # noqa: E402
from wykresy_styl import (CMAP_DAWKA, KOLOR_STRATEGII, KOLORY, SIATKA, SZARY_REF, SZARY_TLO, TUSZ,  # noqa: E402
                          TUSZ_2, ustaw_styl)

KATALOG = Path(__file__).resolve().parent
WYNIKI = KATALOG / "wyniki"
MODEL = zbuduj_model()


# =============================================================================
# pomocnicze
# =============================================================================
def zapisz(fig, nazwa: str):
    WYNIKI.mkdir(exist_ok=True)
    fig.savefig(WYNIKI / nazwa)
    plt.close(fig)
    print(f"  zapisano wyniki/{nazwa}")


def zapisz_csv(df: pd.DataFrame, nazwa: str):
    WYNIKI.mkdir(exist_ok=True)
    df.to_csv(WYNIKI / nazwa, index=False, encoding="utf-8-sig", float_format="%.2f")
    print(f"  zapisano wyniki/{nazwa}")


def dawka(t, p, rh, model=MODEL):
    return model.oblicz(temperatura=t, opad=p, wilgotnosc=rh)


def _zawin(tekst: str, max_znakow: int = 9) -> str:
    """Długie nazwy zbiorów łamiemy w dwóch liniach (np. 'bardzo silny\nmróz')."""
    if len(tekst) <= max_znakow or " " not in tekst:
        return tekst
    i = tekst.rfind(" ")
    return tekst[:i] + "\n" + tekst[i + 1:]


def rysuj_zmienna(ax, zm, zakres_x=None, tytul=None, podpisy=True):
    """Funkcje przynależności jednej zmiennej + podpisy zbiorów bezpośrednio na wykresie.
    Podpisy, które by na siebie nachodziły, są przesuwane wyżej (szerokość liczona w calach)."""
    x = np.linspace(*(zakres_x or zm.zakres), 1201)
    rozpietosc = x[-1] - x[0]
    fig = ax.figure
    szer_osi_cale = ax.get_position().width * fig.get_figwidth()
    znak_w_danych = (9.5 * 0.58 / 72.0) / szer_osi_cale * rozpietosc   # szerokość 1 znaku
    poprzedni = None                                                    # (x_prawy, poziom)
    for i, z in enumerate(zm.zbiory):
        mu = z.mu(x)
        ax.plot(x, mu, color=KOLORY[i], lw=2.2)
        ax.fill_between(x, mu, color=KOLORY[i], alpha=0.07, lw=0)
        if not podpisy:
            continue
        tekst = _zawin(z.etykieta)
        pol = max(len(l) for l in tekst.split("\n")) * znak_w_danych / 2.0
        lo, hi = z.rdzen()
        xc = (max(lo, x[0]) + min(hi, x[-1])) / 2.0
        xc = min(max(xc, x[0] + pol), x[-1] - pol)          # nie wychodź poza oś
        poziom = 0
        if poprzedni is not None and xc - pol < poprzedni[0] + 0.3 * znak_w_danych and poprzedni[1] == 0:
            poziom = 1
        linie = tekst.count("\n") + 1
        ax.text(xc, 1.04 + 0.13 * poziom * linie, tekst, ha="center", va="bottom", fontsize=9.5,
                color=TUSZ, linespacing=0.95)
        poprzedni = (xc + pol, poziom)
    ax.set_ylim(0, 1.42 if podpisy else 1.12)
    ax.set_yticks([0, 0.5, 1])
    ax.set_xlim(x[0], x[-1])
    ax.set_xlabel(f"{zm.etykieta} [{zm.jednostka}]")
    ax.set_ylabel("stopień przynależności μ")
    ax.set_title(tytul or zm.etykieta.capitalize(), loc="left")


# =============================================================================
# 01. funkcje przynależności
# =============================================================================
TYTULY_ZMIENNYCH = {
    "temperatura": "Temperatura nawierzchni T_n [°C]  (rdzenie = pasma z rozporządzenia)",
    "opad": "Intensywność opadu P [mm/h] (ekwiwalent wodny)",
    "wilgotnosc": "Wilgotność względna powietrza RH [%]",
    "dawka": "WYJŚCIE: dawka soli D [g/m²]",
}


def dodatki_zmiennej(ax, nazwa):
    if nazwa == "temperatura":
        for xg in (-11, -10, -7, -6, -3, -2, 0, 1):
            ax.axvline(xg, color=SIATKA, lw=0.8, zorder=0)
        for xc, txt in ((-13, "< −10 °C"), (-8.5, "−7…−10 °C"), (-4.5, "−3…−6 °C"),
                        (-1.0, "do −2 °C"), (3.0, "> 0 °C")):
            ax.text(xc, 0.55, txt, ha="center", va="center", fontsize=8.5, color=TUSZ_2)
    if nazwa == "wilgotnosc":
        for xg, ytxt, txt in ((76, 0.66, "76 % – NaCl zaczyna wchłaniać wilgoć [FHWA]"),
                              (85, 0.36, "85 % – próg powstawania gołoledzi [GDDKiA]")):
            ax.axvline(xg, color=SZARY_REF, lw=1, ls=(0, (4, 3)))
            ax.annotate(txt, xy=(xg, ytxt), xytext=(23, ytxt), fontsize=8.2, color=TUSZ_2,
                        va="center", ha="left",
                        arrowprops=dict(arrowstyle="-", color=SZARY_REF, lw=0.8))
    if nazwa == "dawka":
        ax.axvspan(-5, 0, color=SZARY_TLO, zorder=0)
        ax.set_xlabel("dawka soli [g/m²]   (przedział −5…0 tylko pomocniczy – wynik zawsze ≥ 0)")


def rysuj_funkcje_przynaleznosci(model=None):
    """Funkcje przynależności wszystkich zmiennych (siatka 2 × 2)."""
    model = model or MODEL
    zm = {z.nazwa: z for z in model.wejscia + [model.wyjscie]}
    fig, axs = plt.subplots(2, 2, figsize=(13, 7.6))
    for ax, nazwa in zip(axs.ravel(), ("temperatura", "opad", "wilgotnosc", "dawka")):
        rysuj_zmienna(ax, zm[nazwa], tytul=TYTULY_ZMIENNYCH[nazwa])
        dodatki_zmiennej(ax, nazwa)
    fig.tight_layout(h_pad=3.0)
    return fig


def wykres_funkcje_przynaleznosci():
    zapisz(rysuj_funkcje_przynaleznosci(), "01_funkcje_przynaleznosci.png")
    zm = {z.nazwa: z for z in MODEL.wejscia + [MODEL.wyjscie]}
    for litera, nazwa in zip("abcd", ("temperatura", "opad", "wilgotnosc", "dawka")):
        fig, ax = plt.subplots(figsize=(6.6, 3.5))
        rysuj_zmienna(ax, zm[nazwa], tytul=TYTULY_ZMIENNYCH[nazwa])
        dodatki_zmiennej(ax, nazwa)
        zapisz(fig, f"01{litera}_{nazwa}.png")

    zapisz_csv(pd.DataFrame(MODEL.tabela_parametrow()), "tabela_parametrow_mf.csv")


# =============================================================================
# 02. baza reguł jako tablice relacji
# =============================================================================
def rysuj_baze_regul(model=None):
    """Tablice relacji (25 reguł) jako dwie mapy."""
    model = model or MODEL
    rep = wartosci_reprezentatywne()
    etyk = {z.nazwa: z.etykieta for z in model.wyjscie.zbiory}
    t_etyk = {z.nazwa: z.etykieta for z in model.zmienna("temperatura").zbiory}
    numery = {}
    for r in model.reguly:
        numery[tuple(sorted(r.przeslanki.items()))] = r.numer

    fig, axs = plt.subplots(1, 2, figsize=(13, 4.6))
    konfig = [
        (axs[0], TABELA_BEZ_OPADU, KOLUMNY_RH, "wilgotnosc",
         "BEZ OPADU (P = brak): decyduje wilgotność", ["niska", "podwyższona", "wysoka"]),
        (axs[1], TABELA_Z_OPADEM, KOLUMNY_P, "opad",
         "Z OPADEM: wilgotność bez znaczenia", ["słaby", "umiarkowany", "silny"]),
    ]
    for ax, tabela, kolumny, zm_kol, tytul, kol_etyk in konfig:
        ax.grid(False)
        for i, t in enumerate(T_ZBIORY):
            for j, k in enumerate(kolumny):
                konkl = tabela[t][j]
                v = rep[konkl]
                kolor = CMAP_DAWKA(v / 30.0)
                ax.add_patch(Rectangle((j + 0.03, i + 0.03), 0.94, 0.94, color=kolor, lw=0))
                przes = {"temperatura": t, zm_kol: k}
                if zm_kol == "wilgotnosc":
                    przes["opad"] = "brak"
                nr = numery[tuple(sorted(przes.items()))]
                tk = "white" if v >= 14 else TUSZ
                ax.text(j + 0.5, i + 0.42, etyk[konkl], ha="center", va="center", fontsize=11,
                        fontweight="bold", color=tk)
                ax.text(j + 0.5, i + 0.72, f"≈ {v:.0f} g/m²   ·   R{nr}", ha="center", va="center",
                        fontsize=8.5, color=tk)
        ax.set_xlim(0, 3)
        ax.set_ylim(len(T_ZBIORY), 0)
        ax.set_xticks([0.5, 1.5, 2.5])
        ax.set_xticklabels(kol_etyk)
        ax.set_yticks([i + 0.5 for i in range(len(T_ZBIORY))])
        ax.set_yticklabels([t_etyk[t] for t in T_ZBIORY])
        ax.set_xlabel("wilgotność względna" if zm_kol == "wilgotnosc" else "intensywność opadu")
        ax.set_title(tytul, loc="left")
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(length=0)
    fig.text(0.01, -0.03, "R1: JEŚLI temperatura nawierzchni JEST dodatnia TO dawka JEST zero "
             "(niezależnie od opadu i wilgotności).   Kolor = dawka (jaśniej – mniej soli).",
             fontsize=9.5, color=TUSZ_2)
    fig.tight_layout(w_pad=4)
    return fig


def wykres_baza_regul():
    zapisz(rysuj_baze_regul(), "02_baza_regul.png")

    wiersze = [{"nr": f"R{r.numer}", "reguła": r.tekst(MODEL).split(": ", 1)[1],
                "konkluzja": MODEL.wyjscie.zbior(r.konkluzja).etykieta,
                "uzasadnienie / źródło": r.uzasadnienie} for r in MODEL.reguly]
    zapisz_csv(pd.DataFrame(wiersze), "baza_regul.csv")


# =============================================================================
# 03. wnioskowanie krok po kroku (odpowiednik Rule Viewer w MATLAB-ie)
# =============================================================================
def rysuj_wnioskowanie(t, p, rh, model=None):
    """Rysunek "krok po kroku" (jak Rule Viewer w MATLAB-ie). Zwraca (figura, wynik)."""
    model = model or MODEL
    w = model.wnioskuj(temperatura=t, opad=p, wilgotnosc=rh)
    fig = plt.figure(figsize=(13, 7.4))
    gs = fig.add_gridspec(2, 3, height_ratios=[1, 1.15], hspace=0.55, wspace=0.28)
    wart = {"temperatura": t, "opad": p, "wilgotnosc": rh}
    krotkie = {"temperatura": "T_n", "opad": "opad", "wilgotnosc": "RH"}
    for k, zm in enumerate(model.wejscia):
        ax = fig.add_subplot(gs[0, k])
        rysuj_zmienna(ax, zm, tytul=f"1. Rozmywanie: {krotkie[zm.nazwa]}", podpisy=False)
        x0 = wart[zm.nazwa]
        ax.axvline(x0, color=TUSZ, lw=1.4)
        lo, hi = zm.zakres
        po_prawej = (x0 - lo) < 0.62 * (hi - lo)
        for i, z in enumerate(zm.zbiory):
            m = w.przynaleznosci[zm.nazwa][z.nazwa]
            if m > 1e-9:
                ax.plot([x0], [m], "o", ms=8, color=KOLORY[i], mec="white", mew=2, zorder=5)
                ax.text(x0 + (0.02 if po_prawej else -0.02) * (hi - lo), min(m, 0.97) - 0.08,
                        f"{z.etykieta}: μ = {m:.2f}", fontsize=9, color=TUSZ,
                        ha="left" if po_prawej else "right", va="center",
                        bbox=dict(facecolor="white", edgecolor="none", alpha=0.9, pad=1.5))
        ax.set_xlabel(f"{zm.etykieta} = {x0:g} {zm.jednostka}")

    ax = fig.add_subplot(gs[1, 0:2])
    y = w.y
    for idx, s in w.aktywne_reguly():
        r = model.reguly[idx]
        ax.plot(y, w.zbiory_regul[idx], color=SZARY_REF, lw=1.1)
        k = [z.nazwa for z in model.wyjscie.zbiory].index(r.konkluzja)
        szczyt = model.wyjscie.zbiory[k].rdzen()
        ax.text(np.mean(szczyt), s + 0.03, f"R{r.numer}", ha="center", fontsize=8.5, color=TUSZ_2)
    ax.fill_between(y, w.zbior_wynikowy, color=KOLORY[0], alpha=0.25, lw=0)
    ax.plot(y, w.zbior_wynikowy, color=KOLORY[0], lw=2.2, label="zbiór wynikowy (suma)")
    ymax = max(1.05, w.zbior_wynikowy.max() * 1.25)
    ax.set_xlim(-5, 30)
    ax.set_ylim(0, ymax)
    ax.axvline(w.wartosc, color=TUSZ, lw=1.6)
    ax.text(w.wartosc + 0.4, ymax * 0.95, f"środek ciężkości\nD = {w.wartosc:.1f} g/m²",
            fontsize=10.5, color=TUSZ, va="top")
    ax.set_xlabel("dawka soli [g/m²]")
    ax.set_ylabel("przynależność")
    ax.set_title("2–4. Reguły (szare: konkluzje × siła reguły) → suma → 5. środek ciężkości", loc="left")

    ax2 = fig.add_subplot(gs[1, 2])
    ax2.axis("off")
    dec = podejmij_decyzje(w.wartosc, t, p, rh)
    linie = ["Aktywne reguły (siła = iloczyn μ):"]
    for idx, s in w.aktywne_reguly():
        r = model.reguly[idx]
        przes = " ∧ ".join(model.zmienna(zm).zbior(zb).etykieta for zm, zb in r.przeslanki.items())
        linie.append(f"R{r.numer}: {przes}")
        linie.append(f"      → {model.wyjscie.zbior(r.konkluzja).etykieta}   (siła {s:.2f})")
    linie += ["", f"Wynik FIS: {w.wartosc:.1f} g/m²", f"Nastawa rozsypywarki: {dec.nastawa:.0f} g/m²",
              f"Środek: {dec.srodek}", f"Działanie: {dec.dzialanie}"]
    ax2.text(0, 1, "\n".join(linie), va="top", ha="left", fontsize=9.2, color=TUSZ, family="DejaVu Sans")
    return fig, w


def wykres_wnioskowanie(t=-4.0, p=0.8, rh=92.0, nazwa="03_wnioskowanie_krok_po_kroku.png"):
    fig, w = rysuj_wnioskowanie(t, p, rh)
    zapisz(fig, nazwa)
    return w


# =============================================================================
# 04-06. powierzchnie sterowania
# =============================================================================
def rysuj_powierzchnie(nazwa_x, X, nazwa_y, Y, stale, tytul, katy=(28, -128), model=None, punkt=None):
    """Powierzchnia sterowania (jak Surface Viewer). punkt = {zmienna: wartość} - zaznaczenie bieżących wejść."""
    model = model or MODEL
    Z = model.oblicz_siatke(nazwa_x, X, nazwa_y, Y, stale)
    XX, YY = np.meshgrid(X, Y)
    fig = plt.figure(figsize=(8.6, 6.2))
    ax = fig.add_subplot(111, projection="3d")
    ax.plot_surface(XX, YY, Z, cmap=CMAP_DAWKA, vmin=0, vmax=30, linewidth=0.15,
                    edgecolor="white", antialiased=True, rcount=len(Y), ccount=len(X))
    ax.set_xlabel(f"{model.zmienna(nazwa_x).etykieta} [{model.zmienna(nazwa_x).jednostka}]", labelpad=8)
    ax.set_ylabel(f"{model.zmienna(nazwa_y).etykieta} [{model.zmienna(nazwa_y).jednostka}]", labelpad=8)
    ax.set_zlabel("dawka soli [g/m²]", labelpad=6)
    ax.set_zlim(0, 30)
    if nazwa_x == "temperatura":
        ax.set_xticks([-15, -10, -5, 0, 5])
    ax.view_init(*katy)
    for os_ in (ax.xaxis, ax.yaxis, ax.zaxis):
        os_.pane.set_facecolor((1, 1, 1, 0))
        os_.pane.set_edgecolor("#dddddd")
        os_._axinfo["grid"]["color"] = "#e7e7e7"
    if punkt is not None:
        z0 = model.oblicz(**punkt)
        ax.scatter([punkt[nazwa_x]], [punkt[nazwa_y]], [z0], s=60, color=KOLORY[1], edgecolor="white",
                   linewidth=1.5, depthshade=False, zorder=10)
    ax.set_title(tytul, loc="left", pad=6)
    return fig, Z


def powierzchnia(nazwa_x, X, nazwa_y, Y, stale, tytul, plik, katy=(28, -128)):
    fig, Z = rysuj_powierzchnie(nazwa_x, X, nazwa_y, Y, stale, tytul, katy)
    zapisz(fig, plik)
    return Z



def wykresy_powierzchnie():
    T = np.linspace(-15, 5, 61)
    P = np.linspace(0, 5, 51)
    RH = np.linspace(20, 100, 49)
    powierzchnia("temperatura", T, "opad", P, {"wilgotnosc": 95.0},
                 "Dawka = f(temperatura, opad), RH = 95 %", "04_powierzchnia_T_opad.png")
    powierzchnia("temperatura", T, "wilgotnosc", RH, {"opad": 0.0},
                 "Dawka = f(temperatura, wilgotność), bez opadu", "05_powierzchnia_T_wilgotnosc.png",
                 katy=(28, -60))
    powierzchnia("opad", P, "wilgotnosc", RH, {"temperatura": -4.0},
                 "Dawka = f(opad, wilgotność), T_n = −4 °C", "06_powierzchnia_opad_wilgotnosc.png",
                 katy=(28, -50))


# =============================================================================
# 07. trendy 2D
# =============================================================================
def wykres_trendy():
    fig, axs = plt.subplots(1, 3, figsize=(15, 4.6))
    T = np.linspace(-15, 5, 401)
    ax = axs[0]
    przypadki = [(0.0, 82, "bez opadu, RH 82 %"), (0.4, 95, "opad słaby 0,4 mm/h"),
                 (1.5, 95, "opad umiark. 1,5 mm/h"), (4.0, 95, "opad silny 4 mm/h")]
    for i, (p, rh, et) in enumerate(przypadki):
        d = [dawka(t, p, rh) for t in T]
        ax.plot(T, d, color=KOLORY[i], label=et)
    ax.axvspan(-15, -10, color=SZARY_TLO, zorder=0)
    ax.text(-12.5, 24.8, "mieszanina\nNaCl + CaCl₂", ha="center", va="top", fontsize=8.5, color=TUSZ_2)
    ax.set_xlabel("temperatura nawierzchni [°C]")
    ax.set_ylabel("dawka soli [g/m²]")
    ax.set_title("Dawka vs temperatura", loc="left")
    ax.set_ylim(0, 30)
    ax.legend(loc="lower left", fontsize=9)

    ax = axs[1]
    P = np.linspace(0, 5, 251)
    for i, t in enumerate((-1.0, -4.5, -8.5, -13.0)):
        ax.plot(P, [dawka(t, p, 95) for p in P], color=KOLORY[i], label=f"T_n = {t:g} °C")
    ax.set_xlabel("intensywność opadu [mm/h]")
    ax.set_title("Dawka vs opad (RH = 95 %)", loc="left")
    ax.set_ylim(0, 30)
    ax.legend(loc="lower right")

    ax = axs[2]
    RH = np.linspace(20, 100, 321)
    for i, t in enumerate((-1.0, -4.5, -8.5, -13.0)):
        ax.plot(RH, [dawka(t, 0.0, rh) for rh in RH], color=KOLORY[i], label=f"T_n = {t:g} °C")
    ax.axvline(76, color=SZARY_REF, lw=1, ls=(0, (4, 3)))
    ax.axvline(85, color=SZARY_REF, lw=1, ls=(0, (4, 3)))
    ax.text(75, 27, "76 %", ha="right", fontsize=8.5, color=TUSZ_2)
    ax.text(86, 27, "85 %", ha="left", fontsize=8.5, color=TUSZ_2)
    ax.set_xlabel("wilgotność względna [%]")
    ax.set_title("Dawka vs wilgotność (bez opadu)", loc="left")
    ax.set_ylim(0, 30)
    ax.legend(loc="upper left")
    fig.tight_layout(w_pad=2.5)
    zapisz(fig, "07_trendy_2D.png")


# =============================================================================
# 08. porównanie z rozporządzeniem i fizyką solanki
# =============================================================================
def wykres_fizyka_i_przepisy():
    fig, axs = plt.subplots(1, 2, figsize=(14, 5.2), sharey=True)
    T = np.linspace(-15, 2, 341)
    panele = [
        (axs[0], "zapobieganie gołoledzi / oblodzeniu", [(0.0, 95, "mgła / szron (bez opadu)"),
                                                          (1.5, 95, "umiarkowany opad marznący")]),
        (axs[1], "likwidacja gołoledzi / oblodzenia", [(4.0, 95, "silny opad")]),
    ]
    for ax, sytuacja, przypadki in panele:
        for k, (_, gora, dol) in enumerate(PASMA):
            lo, hi = ROZPORZADZENIE[sytuacja][k]
            ax.add_patch(Rectangle((dol, lo), gora - dol, hi - lo, color="#dfe9f6" if k < 3 else "#ececec",
                                   lw=0, zorder=0))
        for h, ls in ((0.1, (0, (1, 2))), (0.2, (0, (4, 3))), (0.3, (0, (7, 3)))):
            fiz = potrzebna_dawka(T, h)
            ax.plot(T, np.where(fiz <= 31, fiz, np.nan), color=SZARY_REF, lw=1.2, ls=ls)
            if fiz[0] <= 30:                       # krzywa nie wychodzi poza wykres
                xl, yl = T[0] + 0.1, fiz[0] + 0.6
            else:                                  # podpis tam, gdzie krzywa przecina 30 g/m²
                k = int(np.argmax(fiz <= 30))
                xl, yl = T[k] + 0.2, 29.0
            ax.text(xl, yl, f"{h:g} mm wody", fontsize=8, color=TUSZ_2, ha="left")
        for i, (p, rh, et) in enumerate(przypadki):
            ax.plot(T, [dawka(t, p, rh) for t in T], color=KOLORY[i], lw=2.4, label=f"FIS: {et}")
        ax.axvline(-10, color=SZARY_REF, lw=0.8)
        ax.text(-12.5, 1.2, "NaCl + CaCl₂", ha="center", fontsize=8.5, color=TUSZ_2)
        ax.set_xlim(-15, 2)
        ax.set_ylim(0, 31)
        ax.set_xlabel("temperatura nawierzchni [°C]")
        ax.set_title(sytuacja.capitalize(), loc="left")
        uchwyty, opisy = ax.get_legend_handles_labels()
        uchwyty.append(Rectangle((0, 0), 1, 1, color="#dfe9f6", lw=0))
        opisy.append("przedział dawek z rozporządzenia")
        ax.legend(uchwyty, opisy, loc="upper right", bbox_to_anchor=(1.0, 0.92), fontsize=9)
    axs[0].set_ylabel("dawka soli [g/m²]")
    fig.text(0.01, -0.04, "Prostokąty: przedziały dawek NaCl z Rozporządzenia MŚ z 27.10.2005 (Dz.U. nr 230 "
             "poz. 1960); szare – mieszaniny poniżej −10 °C.  Linie przerywane: ilość NaCl, która "
             "utrzymuje 0,1 / 0,2 / 0,3 mm wody w stanie ciekłym (równanie Bodnara 1993).",
             fontsize=9, color=TUSZ_2)
    fig.tight_layout(w_pad=2)
    zapisz(fig, "08_fizyka_i_przepisy.png")


# =============================================================================
# 09. FIS vs tabela ostra
# =============================================================================
def wykres_fis_vs_ostra():
    fig, axs = plt.subplots(1, 2, figsize=(14, 4.8))
    T = np.linspace(-15, 3, 721)
    ax = axs[0]
    for p, rh, et, styl in ((0.4, 95, "opad słaby 0,4 mm/h", "-"),):
        ax.plot(T, [dawka(t, p, rh) for t in T], color=KOLOR_STRATEGII["FIS"], label=f"FIS – {et}")
        ax.plot(T, [dawka_tabela_ostra(t, p, rh) for t in T], color=KOLOR_STRATEGII["Tabela ostra"],
                lw=1.8, drawstyle="steps-mid", label=f"tabela ostra – {et}")
    ax.annotate("skok o 7 g/m²\nprzy zmianie T_n o 0,1 °C", xy=(-2.5, 11.5), xytext=(-0.5, 22),
                fontsize=9, color=TUSZ, arrowprops=dict(arrowstyle="->", color=TUSZ_2, lw=1))
    ax.set_xlabel("temperatura nawierzchni [°C]")
    ax.set_ylabel("dawka soli [g/m²]")
    ax.set_title("Ta sama wiedza: rozmyte przejścia vs ostre progi", loc="left")
    ax.set_ylim(0, 30)
    ax.legend(loc="upper right", bbox_to_anchor=(1.0, 1.0))

    ax = axs[1]
    RH = np.linspace(20, 100, 641)
    ax.plot(RH, [dawka(-4.5, 0, rh) for rh in RH], color=KOLOR_STRATEGII["FIS"], label="FIS")
    ax.plot(RH, [dawka_tabela_ostra(-4.5, 0, rh) for rh in RH], color=KOLOR_STRATEGII["Tabela ostra"],
            lw=1.8, drawstyle="steps-mid", label="tabela ostra")
    ax.set_xlabel("wilgotność względna [%]")
    ax.set_title("Bez opadu, T_n = −4,5 °C", loc="left")
    ax.set_ylim(0, 30)
    ax.legend(loc="upper left")
    fig.tight_layout(w_pad=2.5)
    zapisz(fig, "09_fis_vs_tabela_ostra.png")


# =============================================================================
# 10-11. strojenie
# =============================================================================
def metryki_modelu(model, z_wilgotnoscia=True):
    """Zgodność z rozporządzeniem, sypanie suchej jezdni, monotoniczność, dawka przy +3 °C."""
    def d(t, p, rh):
        return model.oblicz(temperatura=t, opad=p, wilgotnosc=rh) if z_wilgotnoscia \
            else model.oblicz(temperatura=t, opad=p)
    ok = n = 0
    for t in range(0, -16, -1):
        for sytuacja, _, p, rh in SYTUACJE_TESTOWE:
            lo, hi = przedzial_dawki(sytuacja, t)
            n += 1
            ok += lo - 1e-6 <= d(t, p, rh) <= hi + 1e-6
    sucho = [d(t, 0.0, 50.0) for t in np.linspace(-15, 0, 31)]
    P = np.linspace(0, 5, 51)
    spadek = min(np.diff([d(t, p, rh) for p in P]).min()
                 for t in np.linspace(-15, 5, 41) for rh in (50, 78, 85, 95))
    return {"zgodność z rozporządzeniem": f"{ok}/{n}",
            "śr. dawka na suchej jezdni [g/m²]": round(float(np.mean(sucho)), 2),
            "dawka przy +3 °C i deszczu [g/m²]": round(float(d(3.0, 2.0, 95.0)), 2),
            "największy spadek dawki przy wzroście opadu [g/m²]": round(float(-min(spadek, 0.0)), 2)}


def wykres_strojenie():
    v1 = zbuduj_model_bazowy()
    # wariant ze starym zbiorem "zero" [0 0 4] (przed poprawką)
    wyj = model_sol.zmienna_dawka()
    wyj.zakres = (0.0, 30.0)
    wyj.zbiory[0] = ZbiorRozmyty("zero", "trimf", (0, 0, 4), "zero")
    stary_zero = MODEL.kopia(wyjscie=wyj, punkty=1201)
    minmax = MODEL.kopia(operator_and="min", implikacja="min", agregacja="max")
    szer2 = zbuduj_model(szer_przejscia_T=2.0)

    fig, axs = plt.subplots(1, 3, figsize=(16, 4.7))
    # (a) v1 -> v2: sucha mroźna jezdnia
    ax = axs[0]
    T = np.linspace(-15, 5, 401)
    ax.plot(T, [v1.oblicz(temperatura=t, opad=0.0) for t in T], color=KOLORY[1],
            label="v1: 2 wejścia, podział równomierny")
    ax.plot(T, [dawka(t, 0.0, 50.0) for t in T], color=KOLORY[0], label="v2: + wilgotność (RH 50 %)")
    ax.set_title("(a) Sucha jezdnia, brak opadu", loc="left")
    ax.set_xlabel("temperatura nawierzchni [°C]")
    ax.set_ylabel("dawka soli [g/m²]")
    ax.set_ylim(0, 30)
    ax.legend(loc="upper right")
    ax.text(-14.5, 1.5, "v2: 0 g/m² – nie ma wody, która mogłaby zamarznąć", fontsize=8.5, color=TUSZ_2)

    # (b) zbiór "zero"
    ax = axs[1]
    RH = np.linspace(60, 95, 351)
    ax.plot(RH, [stary_zero.oblicz(temperatura=-4.5, opad=0.0, wilgotnosc=rh) for rh in RH],
            color=KOLORY[1], label="przed: zero = [0 0 4]")
    ax.plot(RH, [dawka(-4.5, 0.0, rh) for rh in RH], color=KOLORY[0], label="po: zero = [−5 0 5]")
    ax.axhline(2.5, color=SZARY_REF, lw=1, ls=(0, (4, 3)))
    ax.text(60.5, 3.0, "próg posypywania 2,5 g/m²", fontsize=8.5, color=TUSZ_2)
    ax.axvline(76, color=SZARY_REF, lw=0.8)
    ax.text(76.4, 17, "76 %", fontsize=8.5, color=TUSZ_2)
    ax.set_title("(b) Zbiór „zero”: T_n = −4,5 °C, bez opadu", loc="left")
    ax.set_xlabel("wilgotność względna [%]")
    ax.set_ylim(0, 20)
    ax.legend(loc="upper left")

    # (c) operatory min/max vs prod/sum - przekrój z największym "garbem"
    ax = axs[2]
    P = np.linspace(0, 5, 501)
    najgorszy, t_najg = 0.0, -10.5
    for t in np.linspace(-15, 5, 81):
        dm = np.diff([minmax.oblicz(temperatura=t, opad=p, wilgotnosc=95) for p in P[::5]])
        if -dm.min() > najgorszy:
            najgorszy, t_najg = -dm.min(), t
    ax.plot(P, [minmax.oblicz(temperatura=t_najg, opad=p, wilgotnosc=95) for p in P], color=KOLORY[1],
            label="przed: AND=min, implikacja=min, agregacja=max")
    ax.plot(P, [dawka(t_najg, p, 95) for p in P], color=KOLORY[0],
            label="po: AND=prod, implikacja=prod, agregacja=sum")
    d_mm = np.array([minmax.oblicz(temperatura=t_najg, opad=p, wilgotnosc=95) for p in P])
    k = int(np.argmin(np.diff(d_mm)))
    y_gora = ax.get_ylim()[1]
    ax.annotate(f"„garb”: dawka maleje o {najgorszy:.2f} g/m²\nmimo wzrostu opadu (max nie sumuje reguł)",
                xy=(P[k + 1], d_mm[k + 1]), xytext=(0.05, y_gora - 0.3),
                fontsize=8.5, color=TUSZ, va="top",
                arrowprops=dict(arrowstyle="->", color=TUSZ_2, lw=1))
    ax.set_title(f"(c) Operatory: T_n = {t_najg:g} °C, RH 95 %", loc="left")
    ax.set_xlabel("intensywność opadu [mm/h]")
    ax.legend(loc="lower right", fontsize=8.5)
    fig.tight_layout(w_pad=2.5)
    zapisz(fig, "10_strojenie_przed_po.png")

    wiersze = []
    for nazwa, m, zw in (("v1 – model bazowy (2 wejścia)", v1, False),
                         ("v2a – min/max, przejścia 2 °C, zero [0 0 4]",
                          MODEL.kopia(wyjscie=wyj, punkty=1201, operator_and="min", implikacja="min",
                                      agregacja="max", wejscia=szer2.wejscia), True),
                         ("v2b – j.w., zero [−5 0 5]", szer2.kopia(operator_and="min", implikacja="min",
                                                                   agregacja="max"), True),
                         ("v2c – j.w., operatory prod/sum", szer2, True),
                         ("v2 – KOŃCOWY: przejścia 1 °C (luki tabeli)", MODEL, True)):
        r = {"wersja": nazwa}
        r.update(metryki_modelu(m, zw))
        wiersze.append(r)
    df = pd.DataFrame(wiersze)
    zapisz_csv(df, "strojenie.csv")
    return df


def wykres_szerokosc_przejscia():
    szer = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0]
    zgodnosc, nachylenie = [], []
    T = np.linspace(-12, 1.5, 541)
    for w in szer:
        m = zbuduj_model(szer_przejscia_T=w)
        ok = n = 0
        for t in range(0, -16, -1):
            for sytuacja, _, p, rh in SYTUACJE_TESTOWE:
                lo, hi = przedzial_dawki(sytuacja, t)
                n += 1
                ok += lo - 1e-6 <= m.oblicz(temperatura=t, opad=p, wilgotnosc=rh) <= hi + 1e-6
        zgodnosc.append(100.0 * ok / n)
        d = np.array([m.oblicz(temperatura=t, opad=1.5, wilgotnosc=95) for t in T])
        nachylenie.append(np.max(np.abs(np.diff(d))) / (T[1] - T[0]))
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.2))
    axs[0].plot(szer, zgodnosc, "o-", color=KOLORY[0], ms=8, mec="white", mew=2)
    axs[0].set_title("Zgodność z tabelą rozporządzenia", loc="left")
    axs[0].set_xlabel("szerokość strefy przejścia [°C]")
    axs[0].set_ylabel("% przypadków (64 testy)")
    axs[0].set_ylim(0, 105)
    axs[1].plot(szer, nachylenie, "o-", color=KOLORY[0], ms=8, mec="white", mew=2)
    axs[1].set_yscale("log")
    axs[1].set_title("Największa zmiana dawki na 1 °C (opad 1,5 mm/h)", loc="left")
    axs[1].set_xlabel("szerokość strefy przejścia [°C]")
    axs[1].set_ylabel("g/m² na °C (skala log.)")
    for ax in axs:
        ax.axvline(1.0, color=SZARY_REF, lw=1, ls=(0, (4, 3)))
        ax.text(1.06, ax.get_ylim()[0] * 1.15 if ax.get_yscale() == "log" else 8, "wybrano 1 °C",
                fontsize=8.5, color=TUSZ_2)
    fig.tight_layout(w_pad=3)
    zapisz(fig, "11_szerokosc_przejscia.png")
    df = pd.DataFrame({"szerokość przejścia [°C]": szer, "zgodność [%]": zgodnosc,
                       "maks. zmiana dawki [g/m² na °C]": nachylenie})
    zapisz_csv(df, "szerokosc_przejscia.csv")
    return df


# =============================================================================
# 12. metody defuzyfikacji
# =============================================================================
def wykres_defuzyfikacja():
    T = np.linspace(-12, 2, 281)
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    for i, met in enumerate(("centroid", "bisector", "mom", "som", "lom")):
        m = MODEL.kopia(defuzyfikacja=met)
        ax.plot(T, [m.oblicz(temperatura=t, opad=1.5, wilgotnosc=95) for t in T], color=KOLORY[i],
                lw=2.4 if met == "centroid" else 1.5, label=met + (" (wybrana)" if met == "centroid" else ""))
    ax.set_xlabel("temperatura nawierzchni [°C]")
    ax.set_ylabel("dawka soli [g/m²]")
    ax.set_title("Metody defuzyfikacji (opad 1,5 mm/h)", loc="left")
    ax.legend(loc="upper right")
    zapisz(fig, "12_defuzyfikacja.png")


# =============================================================================
# scenariusze testowe (slajd "Scenariusze wnioskowania")
# =============================================================================


def ramka_scenariuszy(model=None) -> pd.DataFrame:
    """Tabela scenariuszy testowych S1-S10 z wynikami FIS i oceną zgodności."""
    model = model or MODEL
    wiersze = []
    for kod, nazwa, t, p, rh, (lo, hi), oczek in SCENARIUSZE_TESTOWE:
        d = dawka(t, p, rh, model)
        dec = podejmij_decyzje(d, t, p, rh)
        h = chroniona_warstwa(dec.nastawa, t) if dec.nastawa > 0 and t < 0 else np.nan
        wiersze.append({
            "scenariusz": kod, "opis": nazwa, "T_n [°C]": t, "opad [mm/h]": p, "RH [%]": rh,
            "dawka FIS [g/m²]": round(d, 1), "nastawa [g/m²]": dec.nastawa,
            "tabela ostra [g/m²]": round(dawka_tabela_ostra(t, p, rh), 1),
            "oczekiwany przedział": f"{lo}–{hi}", "zgodne": "TAK" if lo - 0.05 <= d <= hi + 0.05 else "NIE",
            "chroniona warstwa wody [mm]": None if np.isnan(h) or np.isinf(h) else round(float(h), 2),
            "środek": dec.srodek, "działanie": dec.dzialanie, "interpretacja": oczek,
        })
    return pd.DataFrame(wiersze)


def tabela_scenariuszy():
    df = ramka_scenariuszy()
    zapisz_csv(df, "scenariusze_testowe.csv")
    return df


def tabela_zgodnosci():
    wiersze = []
    for t in range(0, -16, -1):
        for sytuacja, opis, p, rh in SYTUACJE_TESTOWE:
            lo, hi = przedzial_dawki(sytuacja, t)
            d = dawka(t, p, rh)
            wiersze.append({"T_n [°C]": t, "sytuacja (rozporządzenie)": sytuacja, "wejście FIS": opis,
                            "opad [mm/h]": p, "RH [%]": rh, "dawka FIS [g/m²]": round(d, 2),
                            "przedział z rozporządzenia": f"{lo:g}–{hi:g}",
                            "zgodne": "TAK" if lo - 1e-6 <= d <= hi + 1e-6 else "NIE"})
    df = pd.DataFrame(wiersze)
    zapisz_csv(df, "zgodnosc_z_rozporzadzeniem.csv")
    return df


# =============================================================================
# 13-16. symulacje nocy zimowych
# =============================================================================
def rysuj_symulacje(w: pd.DataFrame, tytul: str, opis_odcinka: str = "odcinek 10 km × 7 m"):
    """Przebiegi w czasie: wejścia, nastawy trzech strategii i zużycie soli."""
    x = np.arange(len(w))
    etyk = list(w["czas"])
    fig, axs = plt.subplots(5, 1, figsize=(12, 11), sharex=True,
                            gridspec_kw={"height_ratios": [1.1, 0.8, 0.8, 1.4, 1.0]})
    fig.suptitle(tytul, x=0.01, ha="left", fontsize=14,
                 fontweight="bold", color=TUSZ)
    ax = axs[0]
    if "T_powietrza_C" in w.columns:
        ax.plot(x, w["T_powietrza_C"], color=KOLORY[2], lw=1.6, label="powietrze")
    ax.plot(x, w["T_nawierzchni_C"], color=KOLORY[0], marker="o", ms=4, label="nawierzchnia (wejście FIS)")
    ax.axhline(0, color=SZARY_REF, lw=0.9)
    ax.set_ylabel("°C")
    ax.set_title("Temperatura", loc="left")
    ax.legend(loc="best", ncol=2)
    ax = axs[1]
    ax.plot(x, w["wilgotnosc_proc"], color=KOLORY[0], marker="o", ms=4)
    ax.axhline(85, color=SZARY_REF, lw=0.9, ls=(0, (4, 3)))
    ax.axhline(76, color=SZARY_REF, lw=0.9, ls=(0, (1, 2)))
    ax.set_ylabel("%")
    ax.set_ylim(20, 100)
    ax.set_title("Wilgotność względna (linie: 76 % i 85 %)", loc="left")
    ax = axs[2]
    ax.set_axisbelow(True)
    ax.bar(x, w["opad_mm_h"], color=KOLORY[0], width=0.6)
    ax.set_ylabel("mm/h")
    ax.set_ylim(0, max(1.0, w["opad_mm_h"].max() * 1.2))
    ax.set_title("Intensywność opadu", loc="left")
    ax = axs[3]
    ax.fill_between(x, w["rozporzadzenie_min"], w["rozporzadzenie_max"], step="mid", color="#dfe9f6",
                    lw=0, label="przedział dopuszczalny (rozporządzenie)")
    for s in STRATEGIE:
        ax.step(x, w[f"nastawa_{s}"], where="mid", color=KOLOR_STRATEGII[s],
                lw=2.6 if s == "FIS" else 1.6, label=OPIS_STRATEGII[s])
        zle = w[f"ocena_{s}"] != "OK"
        if zle.any():
            ax.plot(x[zle.to_numpy()], w.loc[zle, f"nastawa_{s}"], "x", color=KOLOR_STRATEGII[s],
                    ms=10, mew=2.4)
    ax.set_ylabel("g/m²")
    ax.set_ylim(-1, 31)
    ax.set_title("Nastawa rozsypywarki (× = poza przedziałem z rozporządzenia)", loc="left")
    ax.legend(loc="upper left", fontsize=8.5, ncol=2)
    ax = axs[4]
    koncowe = {}
    for s in STRATEGIE:
        sk = np.cumsum(w[f"sol_kg_{s}"]) / 1000.0
        ax.plot(x, sk, color=KOLOR_STRATEGII[s], lw=2.4 if s == "FIS" else 1.6)
        koncowe[s] = float(sk.iloc[-1])
    # podpisy końcowych wartości bez nakładania się (rozsuwamy w pionie)
    maks = max(max(koncowe.values()), 1.0)
    odstep = 0.11 * maks
    poz_y = []
    for s, v in sorted(koncowe.items(), key=lambda kv: kv[1]):
        y = v if not poz_y or v - poz_y[-1] >= odstep else poz_y[-1] + odstep
        poz_y.append(y)
        ax.text(x[-1] + 0.25, y, f"{v:.1f} t", va="center", fontsize=9, color=TUSZ)
        ax.plot([x[-1] + 0.05, x[-1] + 0.22], [v, y], color=KOLOR_STRATEGII[s], lw=1.2)
    ax.set_ylim(-0.05 * maks, max(poz_y) + 0.12 * maks)
    ax.set_ylabel("t")
    ax.set_title(f"Zużycie soli narastająco ({opis_odcinka})", loc="left")
    krok = max(1, int(np.ceil(len(x) / 24)))           # przy długich seriach co k-ta etykieta
    ax.set_xticks(x[::krok])
    ax.set_xticklabels(etyk[::krok], rotation=0 if krok == 1 and len(etyk[0]) <= 5 else 45,
                       fontsize=8.5, ha="center" if krok == 1 and len(etyk[0]) <= 5 else "right")
    ax.set_xlim(-0.5, len(x) + 0.4)
    fig.tight_layout(h_pad=1.2)
    return fig


def wykres_symulacji(nazwa: str, sciezka: Path, numer: int):
    w = symuluj(wczytaj_scenariusz(sciezka))
    fig = rysuj_symulacje(w, f"Symulacja: {nazwa_scenariusza(nazwa)}")
    plik = f"{numer}_symulacja_{nazwa.replace('scenariusz_', '')}.png"
    zapisz(fig, plik)
    zapisz_csv(w, f"symulacja_{nazwa}.csv")
    return w


def wykresy_symulacji():
    podsum = []
    for numer, (nazwa, sciezka) in enumerate(lista_scenariuszy().items(), start=13):
        w = wykres_symulacji(nazwa, sciezka, numer)
        p = podsumuj(w)
        p.insert(0, "scenariusz", nazwa)
        podsum.append(p)
    df = pd.concat(podsum, ignore_index=True)
    zapisz_csv(df, "podsumowanie_symulacji.csv")

    scen = list(dict.fromkeys(df["scenariusz"]))
    fig, ax = plt.subplots(figsize=(10, 4.4))
    szer = 0.26
    for k, s in enumerate(STRATEGIE):
        vals = [df[(df["scenariusz"] == sc) & (df["strategia"] == OPIS_STRATEGII[s])]["sól łącznie [t]"].iloc[0]
                for sc in scen]
        xs = np.arange(len(scen)) + (k - 1) * (szer + 0.02)
        ax.bar(xs, vals, width=szer, color=KOLOR_STRATEGII[s], label=OPIS_STRATEGII[s])
        for xx, v in zip(xs, vals):
            ax.text(xx, v + 0.15, f"{v:.1f}", ha="center", fontsize=8.5, color=TUSZ)
    ax.set_xticks(np.arange(len(scen)))
    ax.set_xticklabels([nazwa_scenariusza(sc) for sc in scen], fontsize=10)
    ax.set_ylabel("sól na odcinku 10 km [t]")
    ax.set_title("Zużycie soli w scenariuszach (odcinek 10 km × 7 m)", loc="left")
    ax.set_ylim(0, df["sól łącznie [t]"].max() * 1.32)
    ax.legend(loc="upper center", fontsize=9, ncol=3, bbox_to_anchor=(0.5, 1.0))
    ax.grid(axis="x", visible=False)
    zapisz(fig, "16_zuzycie_soli.png")
    return df


# =============================================================================
# podsumowanie
# =============================================================================
def tabela_md(df: pd.DataFrame) -> str:
    """Tabela Markdown bez dodatkowych bibliotek."""
    def f(v):
        if isinstance(v, float):
            return "" if np.isnan(v) else f"{v:.2f}".rstrip("0").rstrip(".")
        return str(v)
    linie = ["| " + " | ".join(map(str, df.columns)) + " |",
             "|" + "|".join("---" for _ in df.columns) + "|"]
    linie += ["| " + " | ".join(f(v) for v in wiersz) + " |" for wiersz in df.itertuples(index=False)]
    return "\n".join(linie)


def podsumowanie_md(scen, zgod, strojenie, szer, sym, czas):
    linie = ["# Podsumowanie analizy (wygenerowane przez analiza.py)", "",
             f"Model: {MODEL}", "",
             f"Zgodność z tabelą rozporządzenia: {(zgod['zgodne'] == 'TAK').sum()}/{len(zgod)} przypadków.",
             "", "## Scenariusze testowe", "", tabela_md(scen),
             "", "## Strojenie", "", tabela_md(strojenie),
             "", "## Szerokość strefy przejścia", "", tabela_md(szer),
             "", "## Symulacje (odcinek 10 km × 7 m)", "", tabela_md(sym), "",
             f"Czas analizy: {czas:.0f} s"]
    (WYNIKI / "podsumowanie.md").write_text("\n".join(linie), encoding="utf-8")
    print("  zapisano wyniki/podsumowanie.md")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    t0 = time.time()
    ustaw_styl()
    print(f"Model: {MODEL}")
    print("Generowanie wykresów i tabel do katalogu wyniki/ ...")
    print(f"  zapisano {zapisz_fis(MODEL, KATALOG / 'fis' / 'dawkowanie_soli.fis').relative_to(KATALOG)}")
    wykres_funkcje_przynaleznosci()
    wykres_baza_regul()
    wykres_wnioskowanie()
    wykresy_powierzchnie()
    wykres_trendy()
    wykres_fizyka_i_przepisy()
    wykres_fis_vs_ostra()
    strojenie = wykres_strojenie()
    szer = wykres_szerokosc_przejscia()
    wykres_defuzyfikacja()
    scen = tabela_scenariuszy()
    zgod = tabela_zgodnosci()
    sym = wykresy_symulacji()
    podsumowanie_md(scen, zgod, strojenie, szer, sym, time.time() - t0)

    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 20)
    print("\n=== Scenariusze testowe ===")
    print(scen[["scenariusz", "opis", "T_n [°C]", "opad [mm/h]", "RH [%]", "dawka FIS [g/m²]",
                "nastawa [g/m²]", "tabela ostra [g/m²]", "oczekiwany przedział", "zgodne"]].to_string(index=False))
    print(f"\nZgodność z rozporządzeniem: {(zgod['zgodne'] == 'TAK').sum()}/{len(zgod)}")
    print("\n=== Strojenie ===")
    print(strojenie.to_string(index=False))
    print("\n=== Symulacje (odcinek 10 km × 7 m) ===")
    print(sym.to_string(index=False))
    print(f"\nGotowe w {time.time() - t0:.0f} s.")


if __name__ == "__main__":
    main()
