# -*- coding: utf-8 -*-
"""
DEMO W KONSOLI - działa bez dodatkowych bibliotek graficznych (zapasowe demo na obronę).

Przykłady:
    python demo_konsola.py                          # tryb interaktywny (pyta o wartości)
    python demo_konsola.py -4 0.8 92                # T_n [°C], opad [mm/h], RH [%]
    python demo_konsola.py --scenariusze            # tabela scenariuszy testowych S1-S10
    python demo_konsola.py -4 0.8 92 --wykres       # dodatkowo zapis wykresu wnioskowania (PNG)
"""
from __future__ import annotations

import argparse
import sys

from decyzja import podejmij_decyzje
from model_fizyczny import chroniona_warstwa
from model_sol import zbuduj_model
from strategie import dawka_tabela_ostra

MODEL = zbuduj_model()


def pasek(wartosc: float, szer: int = 20) -> str:
    n = int(round(max(0.0, min(1.0, wartosc)) * szer))
    return "█" * n + "·" * (szer - n)


def raport(t: float, p: float, rh: float, dlugosc_km: float = 10.0, szerokosc_m: float = 7.0):
    w = MODEL.wnioskuj(temperatura=t, opad=p, wilgotnosc=rh)
    dec = podejmij_decyzje(w.wartosc, t, p, rh, dlugosc_km, szerokosc_m)
    linia = "─" * 78
    print(linia)
    print(" ROZMYTY SYSTEM DAWKOWANIA SOLI DROGOWEJ  (Mamdani, 3 wejścia, 25 reguł)")
    print(linia)
    print(f" Wejścia: temperatura nawierzchni = {t:g} °C | opad = {p:g} mm/h | wilgotność = {rh:g} %")
    if w.poza_zakresem:
        print(f" UWAGA: wartości spoza zakresu zostały przycięte: {', '.join(w.poza_zakresem)}")

    print("\n 1) ROZMYWANIE (stopnie przynależności)")
    for zm in MODEL.wejscia:
        print(f"    {zm.etykieta} [{zm.jednostka}]:")
        for z in zm.zbiory:
            m = w.przynaleznosci[zm.nazwa][z.nazwa]
            if m > 0:
                print(f"       {z.etykieta:<18s} {pasek(m)} {m:.2f}")

    print("\n 2-3) AKTYWNE REGUŁY (siła = iloczyn przynależności przesłanek)")
    for idx, s in w.aktywne_reguly():
        print(f"    [{s:.2f}] {MODEL.reguly[idx].tekst(MODEL)}")

    print("\n 4-5) AGREGACJA (suma) + DEFUZYFIKACJA (środek ciężkości)")
    print(f"    Dawka z FIS: {w.wartosc:.1f} g/m²   "
          f"(dla porównania tabela z ostrymi progami: {dawka_tabela_ostra(t, p, rh):.0f} g/m²)")

    print("\n DECYZJA DLA PIASKARKI")
    print(f"    Nastawa rozsypywarki: {dec.nastawa:.0f} g/m²")
    print(f"    Środek:               {dec.srodek}")
    print(f"    Działanie:            {dec.dzialanie}")
    if dec.nastawa > 0:
        print(f"    Zużycie soli:         {dec.zuzycie_kg:,.0f} kg na odcinek {dlugosc_km:g} km × {szerokosc_m:g} m"
              .replace(",", " "))
        if -10 <= t < 0:
            print(f"    Dawka utrzyma w stanie ciekłym ok. {float(chroniona_warstwa(dec.nastawa, t)):.2f} mm wody "
                  f"(model fizyczny solanki NaCl)")
    for u in dec.uwagi:
        print(f"    • {u}")
    print(linia)
    return w


def tabela_scenariuszy():
    from scenariusze_testowe import SCENARIUSZE_TESTOWE
    print(f"{'':4s}{'scenariusz':28s}{'T_n':>7s}{'opad':>7s}{'RH':>6s}{'FIS':>8s}{'nastawa':>9s}"
          f"{'oczekiwane':>12s}")
    for kod, nazwa, t, p, rh, (lo, hi), _ in SCENARIUSZE_TESTOWE:
        d = MODEL.oblicz(temperatura=t, opad=p, wilgotnosc=rh)
        n = podejmij_decyzje(d, t, p, rh).nastawa
        ok = "✓" if lo - 0.05 <= d <= hi + 0.05 else "✗"
        print(f"{kod:4s}{nazwa:28s}{t:7.1f}{p:7.1f}{rh:6.0f}{d:8.1f}{n:9.0f}{f'{lo}–{hi}':>10s} {ok}")


def pobierz_liczbe(pytanie: str, domyslna: float) -> float:
    tekst = input(f"{pytanie} [{domyslna:g}]: ").strip().replace(",", ".")
    return float(tekst) if tekst else domyslna


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Demo rozmytego systemu dawkowania soli drogowej")
    ap.add_argument("temperatura", nargs="?", type=float, help="temperatura nawierzchni [°C]")
    ap.add_argument("opad", nargs="?", type=float, help="intensywność opadu [mm/h]")
    ap.add_argument("wilgotnosc", nargs="?", type=float, help="wilgotność względna [%%]")
    ap.add_argument("--scenariusze", action="store_true", help="pokaż tabelę scenariuszy testowych")
    ap.add_argument("--wykres", action="store_true", help="zapisz wykres wnioskowania do wyniki/")
    a = ap.parse_args()

    if a.scenariusze:
        tabela_scenariuszy()
        return
    if a.temperatura is None:
        print("Tryb interaktywny (Enter = wartość domyślna, Ctrl+C = koniec)\n")
        try:
            while True:
                t = pobierz_liczbe("Temperatura nawierzchni [°C] (-15…5)", -4)
                p = pobierz_liczbe("Intensywność opadu [mm/h] (0…5)", 0.8)
                rh = pobierz_liczbe("Wilgotność względna [%] (20…100)", 92)
                raport(t, p, rh)
                print()
        except (KeyboardInterrupt, EOFError):
            print("\nKoniec.")
        return
    if a.opad is None or a.wilgotnosc is None:
        ap.error("podaj trzy liczby: temperatura opad wilgotność, np. -4 0.8 92")
    raport(a.temperatura, a.opad, a.wilgotnosc)
    if a.wykres:
        import matplotlib
        matplotlib.use("Agg")
        from analiza import wykres_wnioskowanie
        from wykresy_styl import ustaw_styl
        ustaw_styl()
        wykres_wnioskowanie(a.temperatura, a.opad, a.wilgotnosc, nazwa="demo_wnioskowanie.png")


if __name__ == "__main__":
    main()
