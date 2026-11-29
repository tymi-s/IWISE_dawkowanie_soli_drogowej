# -*- coding: utf-8 -*-
"""
SYMULACJA W CZASIE - przejazdy piaskarki w kolejnych godzinach nocy zimowej.

Dla każdego przejazdu (domyślnie co 1 h) system dostaje aktualne pomiary ze stacji drogowej
(temperatura nawierzchni, opad, wilgotność) i ustala nastawę rozsypywarki. Porównujemy trzy
strategie: FIS, tabelę ostrą (ta sama wiedza bez rozmycia) i stałą dawkę.

Format pliku scenariusza (CSV, UTF-8):
    czas, T_powietrza_C, T_nawierzchni_C, wilgotnosc_proc, opad_mm_h, opis
(T_powietrza_C i opis są tylko informacyjne).

Uruchomienie samodzielne:  python symulacja.py [ścieżka_do_scenariusza.csv]
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd

from decyzja import PROG_OPADU, podejmij_decyzje
from model_fizyczny import chroniona_warstwa, przedzial_akceptowalny
from model_sol import zbuduj_model
from silnik_mamdani import SystemMamdaniego
from strategie import dawka_stala, dawka_tabela_ostra

KATALOG = Path(__file__).resolve().parent
KATALOG_DANYCH = KATALOG / "dane"

WYMAGANE_KOLUMNY = ("czas", "T_nawierzchni_C", "wilgotnosc_proc", "opad_mm_h")

NAZWY_SCENARIUSZY = {
    "scenariusz_1_noc_gololedz_snieg": "Noc z gołoledzią i śniegiem",
    "scenariusz_2_noc_mrozna_sucha": "Mroźna, sucha noc",
    "scenariusz_3_odwilz_marznacy_deszcz": "Odwilż z marznącym deszczem",
}


def nazwa_scenariusza(klucz: str) -> str:
    """Czytelna nazwa scenariusza (dla plików pobranych z Open-Meteo - nazwa pliku)."""
    return NAZWY_SCENARIUSZY.get(klucz, klucz.replace("_", " "))


STRATEGIE = ("FIS", "Tabela ostra", "Stała dawka")
OPIS_STRATEGII = {
    "FIS": "FIS Mamdani (nasz system)",
    "Tabela ostra": "Tabela ostra (ta sama wiedza, ostre progi)",
    "Stała dawka": "Stała dawka 15 g/m² przy T_n ≤ +1 °C",
}


def lista_scenariuszy() -> Dict[str, Path]:
    """Scenariusze w katalogu dane/ (pliki scenariusz_*.csv i dane pobrane z Open-Meteo)."""
    pliki = sorted(KATALOG_DANYCH.glob("scenariusz_*.csv")) + sorted(KATALOG_DANYCH.glob("openmeteo_*.csv"))
    return {p.stem: p for p in pliki}


def wczytaj_scenariusz(sciezka) -> pd.DataFrame:
    df = pd.read_csv(sciezka, encoding="utf-8")
    brak = [k for k in WYMAGANE_KOLUMNY if k not in df.columns]
    if brak:
        raise ValueError(f"W pliku {sciezka} brakuje kolumn: {brak}")
    if "opis" not in df.columns:
        df["opis"] = ""
    df["opis"] = df["opis"].fillna("")
    return df


def symuluj(df: pd.DataFrame, model: Optional[SystemMamdaniego] = None, cykl_h: int = 1,
            dlugosc_km: float = 10.0, szerokosc_m: float = 7.0,
            dawka_stala_g_m2: float = 15.0) -> pd.DataFrame:
    """Zwraca tabelę przejazdów z nastawami i zużyciem soli dla każdej strategii."""
    model = model or zbuduj_model()
    powierzchnia_m2 = dlugosc_km * 1000.0 * szerokosc_m
    wiersze = []
    for i in range(0, len(df), max(1, int(cykl_h))):
        r = df.iloc[i]
        t, p, rh = float(r["T_nawierzchni_C"]), float(r["opad_mm_h"]), float(r["wilgotnosc_proc"])
        wynik = model.wnioskuj(temperatura=t, opad=p, wilgotnosc=rh)
        dec = podejmij_decyzje(wynik.wartosc, t, p, rh, dlugosc_km, szerokosc_m)
        nast_tab = podejmij_decyzje(dawka_tabela_ostra(t, p, rh), t, p, rh).nastawa
        nast_st = dawka_stala(t, p, rh, dawka=dawka_stala_g_m2)
        sucho = (p < PROG_OPADU) and (rh < 76)
        lo, hi = przedzial_akceptowalny(t, p, rh)
        wiersz = {
            "czas": r["czas"], "T_nawierzchni_C": t, "opad_mm_h": p, "wilgotnosc_proc": rh,
            "opis": r["opis"],
            "dawka_FIS_ciagla": round(wynik.wartosc, 2),
            "nastawa_FIS": dec.nastawa, "nastawa_Tabela ostra": nast_tab, "nastawa_Stała dawka": nast_st,
            "srodek_FIS": dec.srodek, "dzialanie_FIS": dec.dzialanie,
            "chroniona_woda_mm_FIS": (round(float(chroniona_warstwa(dec.nastawa, t)), 3)
                                      if dec.nastawa > 0 and t < 0 else np.nan),
            "sucha_nawierzchnia": sucho,
            "rozporzadzenie_min": lo, "rozporzadzenie_max": hi,
        }
        if "T_powietrza_C" in df.columns:
            wiersz["T_powietrza_C"] = float(r["T_powietrza_C"])
        for s in STRATEGIE:
            n = wiersz[f"nastawa_{s}"]
            wiersz[f"sol_kg_{s}"] = n * powierzchnia_m2 / 1000.0
            # ocena przejazdu względem rozporządzenia (tolerancja 0,5 g/m² na zaokrąglenie nastawy)
            wiersz[f"ocena_{s}"] = ("za mało" if n < lo - 0.5 else "za dużo" if n > hi + 0.5 else "OK")
        wiersze.append(wiersz)
    return pd.DataFrame(wiersze)


def podsumuj(wyniki: pd.DataFrame) -> pd.DataFrame:
    """Zestawienie strategii: zużycie soli, ocena względem rozporządzenia, skoki nastawy."""
    wiersze = []
    for s in STRATEGIE:
        n = wyniki[f"nastawa_{s}"].to_numpy()
        skoki = np.abs(np.diff(n)) if len(n) > 1 else np.array([0.0])
        wiersze.append({
            "strategia": OPIS_STRATEGII[s],
            "sól łącznie [t]": round(wyniki[f"sol_kg_{s}"].sum() / 1000.0, 2),
            "przejazdy z posypywaniem": int((n > 0).sum()),
            "dawka za mała (ryzyko)": int((wyniki[f"ocena_{s}"] == "za mało").sum()),
            "dawka za duża / zbędna": int((wyniki[f"ocena_{s}"] == "za dużo").sum()),
            "największa zmiana nastawy [g/m²]": float(skoki.max()),
        })
    return pd.DataFrame(wiersze)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sciezka = Path(sys.argv[1]) if len(sys.argv) > 1 else KATALOG_DANYCH / "scenariusz_1_noc_gololedz_snieg.csv"
    df = wczytaj_scenariusz(sciezka)
    w = symuluj(df)
    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", 20)
    print(f"Scenariusz: {sciezka.name}\n")
    print(w[["czas", "T_nawierzchni_C", "opad_mm_h", "wilgotnosc_proc", "nastawa_FIS",
             "nastawa_Tabela ostra", "nastawa_Stała dawka", "dzialanie_FIS"]].to_string(index=False))
    print("\nPodsumowanie (odcinek 10 km × 7 m):")
    print(podsumuj(w).to_string(index=False))
