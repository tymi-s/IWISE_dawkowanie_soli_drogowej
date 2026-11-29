# -*- coding: utf-8 -*-
"""
EKSPORT DO MATLAB-a: zapis systemu w formacie .fis (Fuzzy Logic Toolbox).

Plik można otworzyć w MATLAB-ie:
    fis = readfis('fis/dawkowanie_soli.fis');
    fuzzyLogicDesigner(fis)            % edytor (dawniej: fuzzy)
    evalfis(fis, [-4 0.8 92])          % -> ok. 15 g/m² (MATLAB liczy na 101 punktach,
                                       %    więc wynik może różnić się o ułamek g/m²)
    gensurf(fis, [1 2])                % powierzchnia temperatura × opad
"""
from __future__ import annotations

from pathlib import Path

from silnik_mamdani import SystemMamdaniego


def _liczby(parametry) -> str:
    return "[" + " ".join(f"{p:g}" for p in parametry) + "]"


def do_formatu_fis(system: SystemMamdaniego) -> str:
    linie = [
        "[System]",
        f"Name='{system.nazwa}'",
        "Type='mamdani'",
        "Version=2.0",
        f"NumInputs={len(system.wejscia)}",
        "NumOutputs=1",
        f"NumRules={len(system.reguly)}",
        f"AndMethod='{system.operator_and}'",
        "OrMethod='max'",
        f"ImpMethod='{system.implikacja}'",
        f"AggMethod='{system.agregacja}'",
        f"DefuzzMethod='{system.defuzyfikacja}'",
        "",
    ]
    for i, zm in enumerate(system.wejscia, start=1):
        linie += [f"[Input{i}]", f"Name='{zm.nazwa}'", f"Range={_liczby(zm.zakres)}",
                  f"NumMFs={len(zm.zbiory)}"]
        linie += [f"MF{k}='{z.nazwa}':'{z.typ}',{_liczby(z.parametry)}"
                  for k, z in enumerate(zm.zbiory, start=1)]
        linie.append("")
    wy = system.wyjscie
    linie += ["[Output1]", f"Name='{wy.nazwa}'", f"Range={_liczby(wy.zakres)}",
              f"NumMFs={len(wy.zbiory)}"]
    linie += [f"MF{k}='{z.nazwa}':'{z.typ}',{_liczby(z.parametry)}"
              for k, z in enumerate(wy.zbiory, start=1)]
    linie += ["", "[Rules]"]
    for r in system.reguly:
        # indeks zbioru dla każdego wejścia; 0 = "dowolna wartość" (don't care)
        idx = [str(zm.indeks(r.przeslanki[zm.nazwa])) if zm.nazwa in r.przeslanki else "0"
               for zm in system.wejscia]
        linie.append(f"{' '.join(idx)}, {wy.indeks(r.konkluzja)} ({r.waga:g}) : 1")
    return "\n".join(linie) + "\n"


def zapisz_fis(system: SystemMamdaniego, sciezka) -> Path:
    sciezka = Path(sciezka)
    sciezka.parent.mkdir(parents=True, exist_ok=True)
    sciezka.write_text(do_formatu_fis(system), encoding="utf-8")
    return sciezka


if __name__ == "__main__":
    from model_sol import zbuduj_model
    p = zapisz_fis(zbuduj_model(), Path(__file__).resolve().parent / "fis" / "dawkowanie_soli.fis")
    print(f"Zapisano: {p}")
