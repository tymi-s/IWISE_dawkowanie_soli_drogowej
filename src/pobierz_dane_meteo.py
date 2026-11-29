# -*- coding: utf-8 -*-
"""
(OPCJONALNIE) POBRANIE RZECZYWISTYCH DANYCH POGODOWYCH z Open-Meteo (bez klucza API)
i zapis w formacie scenariusza do symulacji (dane/openmeteo_*.csv).

Przykłady:
    python pobierz_dane_meteo.py --miasto Kraków --od 2024-01-03 --do 2024-01-05
    python pobierz_dane_meteo.py --lat 49.30 --lon 19.95 --od 2025-01-10 --do 2025-01-11

Źródła danych:
  * Historical Forecast API (od 2022 r.): https://historical-forecast-api.open-meteo.com/v1/forecast
    zmienne: temperature_2m, relative_humidity_2m, precipitation, snowfall, rain, soil_temperature_0cm
  * (zapasowo) Archive API / ERA5: https://archive-api.open-meteo.com/v1/archive
    tam zamiast temperatury powierzchni jest soil_temperature_0_to_7cm.

UWAGA: temperatura powierzchni gruntu z modelu pogodowego to PRZYBLIŻENIE temperatury
nawierzchni drogi (asfalt nagrzewa się i wychładza inaczej). W docelowym systemie dane
pochodziłyby z drogowych stacji meteorologicznych (czujnik w jezdni).
Po pobraniu plik pojawi się w aplikacji (zakładka "Symulacja nocy") i w analiza.py.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

KATALOG_DANYCH = Path(__file__).resolve().parent / "dane"

MIASTA = {
    "Kraków": (50.06, 19.94), "Warszawa": (52.23, 21.01), "Gdańsk": (54.35, 18.65),
    "Wrocław": (51.11, 17.03), "Poznań": (52.41, 16.93), "Katowice": (50.26, 19.02),
    "Zakopane": (49.30, 19.95), "Białystok": (53.13, 23.16), "Rzeszów": (50.04, 22.00),
    "Lublin": (51.25, 22.57), "Suwałki": (54.10, 22.93),
}

API_HISTORYCZNE = "https://historical-forecast-api.open-meteo.com/v1/forecast"
API_ARCHIWUM = "https://archive-api.open-meteo.com/v1/archive"


def pobierz_json(url: str, parametry: dict, timeout: float = 30.0) -> dict:
    adres = url + "?" + urllib.parse.urlencode(parametry)
    with urllib.request.urlopen(adres, timeout=timeout) as odp:
        return json.loads(odp.read().decode("utf-8"))


def pobierz(lat: float, lon: float, od: str, do: str) -> tuple:
    """Zwraca (słownik 'hourly', nazwa zmiennej temperatury powierzchni, użyte API)."""
    wspolne = {"latitude": lat, "longitude": lon, "start_date": od, "end_date": do,
               "timezone": "Europe/Warsaw"}
    proby = [
        (API_HISTORYCZNE, "soil_temperature_0cm"),
        (API_ARCHIWUM, "soil_temperature_0_to_7cm"),
    ]
    ostatni_blad = None
    for url, zm_pow in proby:
        zmienne = ["temperature_2m", "relative_humidity_2m", "precipitation", "snowfall", "rain", zm_pow]
        try:
            dane = pobierz_json(url, dict(wspolne, hourly=",".join(zmienne)))
            if "hourly" in dane and dane["hourly"].get("time"):
                return dane["hourly"], zm_pow, url
            ostatni_blad = dane.get("reason", "brak danych godzinowych")
        except Exception as e:  # brak sieci, błąd API itp.
            ostatni_blad = e
    raise RuntimeError(f"Nie udało się pobrać danych z Open-Meteo: {ostatni_blad}")


def na_scenariusz(godzinowe: dict, zm_pow: str) -> list:
    """Zamiana odpowiedzi API na wiersze scenariusza (format jak dane/scenariusz_*.csv)."""
    wiersze = []
    n = len(godzinowe["time"])
    for i in range(n):
        t_pow = godzinowe["temperature_2m"][i]
        t_n = (godzinowe.get(zm_pow) or [None] * n)[i]
        if t_n is None and t_pow is not None:
            t_n = t_pow - 1.0                       # awaryjnie: nawierzchnia ok. 1 °C chłodniejsza
        rh = godzinowe["relative_humidity_2m"][i]
        opad = godzinowe["precipitation"][i]
        if None in (t_pow, t_n, rh, opad):
            continue
        snieg = (godzinowe.get("snowfall") or [0] * n)[i] or 0.0
        deszcz = (godzinowe.get("rain") or [0] * n)[i] or 0.0
        if snieg > 0 and deszcz > 0:
            opis = "śnieg z deszczem"
        elif snieg > 0:
            opis = "śnieg"
        elif deszcz > 0:
            opis = "deszcz" + (" (możliwa gołoledź)" if t_n < 0 else "")
        else:
            opis = "bez opadu"
        wiersze.append({
            "czas": godzinowe["time"][i].replace("T", " "),
            "T_powietrza_C": round(float(t_pow), 1),
            "T_nawierzchni_C": round(float(t_n), 1),
            "wilgotnosc_proc": round(float(rh)),
            "opad_mm_h": round(float(opad), 2),
            "opis": opis,
        })
    return wiersze


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Pobranie danych pogodowych z Open-Meteo do symulacji")
    ap.add_argument("--miasto", default="Kraków", help=f"jedno z: {', '.join(MIASTA)}")
    ap.add_argument("--lat", type=float, help="szerokość geograficzna (zamiast --miasto)")
    ap.add_argument("--lon", type=float, help="długość geograficzna (zamiast --miasto)")
    ap.add_argument("--od", required=True, help="data początkowa RRRR-MM-DD")
    ap.add_argument("--do", required=True, help="data końcowa RRRR-MM-DD")
    a = ap.parse_args()

    if a.lat is not None and a.lon is not None:
        lat, lon, nazwa = a.lat, a.lon, f"{a.lat:.2f}_{a.lon:.2f}"
    else:
        if a.miasto not in MIASTA:
            ap.error(f"nieznane miasto '{a.miasto}'; podaj --lat i --lon")
        (lat, lon), nazwa = MIASTA[a.miasto], a.miasto
    print(f"Pobieranie danych: {nazwa} ({lat}, {lon}), {a.od} – {a.do} ...")
    godzinowe, zm_pow, url = pobierz(lat, lon, a.od, a.do)
    wiersze = na_scenariusz(godzinowe, zm_pow)
    if not wiersze:
        sys.exit("API zwróciło puste dane - sprawdź daty (Historical Forecast API: od 2022 r.).")

    KATALOG_DANYCH.mkdir(exist_ok=True)
    bez_pl = nazwa.translate(str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ ", "acelnoszzACELNOSZZ_"))
    plik = KATALOG_DANYCH / f"openmeteo_{bez_pl}_{a.od}_{a.do}.csv"
    with open(plik, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(wiersze[0]))
        w.writeheader()
        w.writerows(wiersze)
    print(f"Zapisano {len(wiersze)} godzin do: {plik}")
    print(f"Źródło: {url} (temperatura nawierzchni ≈ {zm_pow})")
    print(f"Symulacja: python symulacja.py \"{plik}\"   albo zakładka 'Symulacja nocy' w aplikacji.")


if __name__ == "__main__":
    main()
