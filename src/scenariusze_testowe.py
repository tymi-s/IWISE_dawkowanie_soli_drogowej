# -*- coding: utf-8 -*-
"""Reprezentatywne scenariusze testowe (slajd "Scenariusze wnioskowania").

Każdy wiersz: (kod, opis, T_n [°C], opad [mm/h], RH [%], (min, max) oczekiwanej dawki [g/m²],
interpretacja). Oczekiwany przedział pochodzi z tabeli rozporządzenia albo z logiki problemu
(np. sucha jezdnia -> 0).
"""

SCENARIUSZE_TESTOWE = [
    ("S1", "Sucha, mroźna noc", -8.0, 0.0, 55, (0, 0), "brak soli – nie ma wody, sól zostałaby zwiana"),
    ("S2", "Szron przy lekkim mrozie", -1.5, 0.0, 92, (0, 15), "mała dawka prewencyjna (rozp.: ≤ 15)"),
    ("S3", "Mgła – warunki gołoledzi", -5.0, 0.0, 95, (15, 20), "zapobieganie gołoledzi (rozp.: 15–20)"),
    ("S4", "Początek opadu śniegu", -4.0, 0.4, 95, (10, 15), "zapob. śliskości pośniegowej (10–15)"),
    ("S5", "Marznący deszcz ok. 0 °C", -1.0, 1.5, 98, (0, 15), "zapobieganie gołoledzi (rozp.: ≤ 15)"),
    ("S6", "Śnieżyca przy −8 °C", -8.0, 3.5, 95, (25, 30), "likwidacja: pług + max dawka (25–30)"),
    ("S7", "Bardzo silny mróz, śnieg", -13.0, 1.5, 90, (15, 30), "mieszanina NaCl + CaCl₂ (15–30)"),
    ("S8", "Odwilż z deszczem", 2.5, 2.0, 97, (0, 0), "brak soli – nawierzchnia dodatnia"),
    ("S9", "Graniczny: T_n = −2,5 °C", -2.5, 0.4, 95, (8, 15), "płynnie między 8 a 15 (tabela: skok)"),
    ("S10", "Graniczny: RH = 76 %", -4.5, 0.0, 76, (0, 8), "początek posypywania prewencyjnego"),
]
