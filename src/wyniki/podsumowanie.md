# Podsumowanie analizy (wygenerowane przez analiza.py)

Model: SystemMamdaniego('dawkowanie_soli', wejścia=['temperatura', 'opad', 'wilgotnosc'], wyjście='dawka', reguł=25, AND=prod, implikacja=prod, agregacja=sum, defuzyfikacja=centroid)

Zgodność z tabelą rozporządzenia: 64/64 przypadków.

## Scenariusze testowe

| scenariusz | opis | T_n [°C] | opad [mm/h] | RH [%] | dawka FIS [g/m²] | nastawa [g/m²] | tabela ostra [g/m²] | oczekiwany przedział | zgodne | chroniona warstwa wody [mm] | środek | działanie | interpretacja |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S1 | Sucha, mroźna noc | -8 | 0 | 55 | 0 | 0 | 0 | 0–0 | TAK |  | - | Brak posypywania - sucha nawierzchnia i suche powietrze | brak soli – nie ma wody, sól zostałaby zwiana |
| S2 | Szron przy lekkim mrozie | -1.5 | 0 | 92 | 8 | 8 | 8 | 0–15 | TAK | 0.3 | sól zwilżona NaCl (70 % soli + 30 % solanki) | Posypywanie prewencyjne (szron / gołoledź) | mała dawka prewencyjna (rozp.: ≤ 15) |
| S3 | Mgła – warunki gołoledzi | -5 | 0 | 95 | 15 | 15 | 15 | 15–20 | TAK | 0.18 | sól zwilżona NaCl (70 % soli + 30 % solanki) | Posypywanie prewencyjne (szron / gołoledź) | zapobieganie gołoledzi (rozp.: 15–20) |
| S4 | Początek opadu śniegu | -4 | 0.4 | 95 | 15 | 15 | 15 | 10–15 | TAK | 0.22 | sól zwilżona NaCl (70 % soli + 30 % solanki) | Posypywanie w trakcie opadu | zapob. śliskości pośniegowej (10–15) |
| S5 | Marznący deszcz ok. 0 °C | -1 | 1.5 | 98 | 15 | 15 | 15 | 0–15 | TAK | 0.85 | sól zwilżona NaCl (70 % soli + 30 % solanki) | Pług (jeśli pada śnieg), potem posypywanie | zapobieganie gołoledzi (rozp.: ≤ 15) |
| S6 | Śnieżyca przy −8 °C | -8 | 3.5 | 95 | 27.1 | 27 | 27.1 | 25–30 | TAK | 0.2 | sól zwilżona NaCl (70 % soli + 30 % solanki) | Pług (jeśli pada śnieg), potem posypywanie | likwidacja: pług + max dawka (25–30) |
| S7 | Bardzo silny mróz, śnieg | -13 | 1.5 | 90 | 20 | 20 | 20 | 15–30 | TAK | 0.1 | mieszanina NaCl + CaCl₂ (2:1…3:1) | Pług (jeśli pada śnieg), potem posypywanie | mieszanina NaCl + CaCl₂ (15–30) |
| S8 | Odwilż z deszczem | 2.5 | 2 | 97 | 0 | 0 | 0 | 0–0 | TAK |  | - | Brak posypywania - nawierzchnia dodatnia, monitoring | brak soli – nawierzchnia dodatnia |
| S9 | Graniczny: T_n = −2,5 °C | -2.5 | 0.4 | 95 | 11.5 | 12 | 15 | 8–15 | TAK | 0.27 | sól zwilżona NaCl (70 % soli + 30 % solanki) | Posypywanie w trakcie opadu | płynnie między 8 a 15 (tabela: skok) |
| S10 | Graniczny: RH = 76 % | -4.5 | 0 | 76 | 4 | 5 | 8 | 0–8 | TAK | 0.06 | sól zwilżona NaCl (70 % soli + 30 % solanki) | Posypywanie prewencyjne (szron / gołoledź) | początek posypywania prewencyjnego |

## Strojenie

| wersja | zgodność z rozporządzeniem | śr. dawka na suchej jezdni [g/m²] | dawka przy +3 °C i deszczu [g/m²] | największy spadek dawki przy wzroście opadu [g/m²] |
|---|---|---|---|---|
| v1 – model bazowy (2 wejścia) | 32/64 | 15 | 8.23 | 0.21 |
| v2a – min/max, przejścia 2 °C, zero [0 0 4] | 55/64 | 1.36 | 1.32 | 0.36 |
| v2b – j.w., zero [−5 0 5] | 55/64 | 0 | 0 | 0.43 |
| v2c – j.w., operatory prod/sum | 57/64 | 0 | 0 | 0 |
| v2 – KOŃCOWY: przejścia 1 °C (luki tabeli) | 64/64 | 0 | 0 | 0 |

## Szerokość strefy przejścia

| szerokość przejścia [°C] | zgodność [%] | maks. zmiana dawki [g/m² na °C] |
|---|---|---|
| 0 | 100 | 300 |
| 0.5 | 100 | 30 |
| 1 | 100 | 15 |
| 1.5 | 89.06 | 10 |
| 2 | 89.06 | 7.5 |
| 2.5 | 87.5 | 6 |
| 3 | 85.94 | 5 |

## Symulacje (odcinek 10 km × 7 m)

| scenariusz | strategia | sól łącznie [t] | przejazdy z posypywaniem | dawka za mała (ryzyko) | dawka za duża / zbędna | największa zmiana nastawy [g/m²] |
|---|---|---|---|---|---|---|
| scenariusz_1_noc_gololedz_snieg | FIS Mamdani (nasz system) | 16.1 | 16 | 0 | 0 | 8 |
| scenariusz_1_noc_gololedz_snieg | Tabela ostra (ta sama wiedza, ostre progi) | 16.59 | 15 | 0 | 0 | 15 |
| scenariusz_1_noc_gololedz_snieg | Stała dawka 15 g/m² przy T_n ≤ +1 °C | 16.8 | 16 | 1 | 0 | 15 |
| scenariusz_2_noc_mrozna_sucha | FIS Mamdani (nasz system) | 0 | 0 | 0 | 0 | 0 |
| scenariusz_2_noc_mrozna_sucha | Tabela ostra (ta sama wiedza, ostre progi) | 0 | 0 | 0 | 0 | 0 |
| scenariusz_2_noc_mrozna_sucha | Stała dawka 15 g/m² przy T_n ≤ +1 °C | 18.9 | 18 | 0 | 18 | 15 |
| scenariusz_3_odwilz_marznacy_deszcz | FIS Mamdani (nasz system) | 6.58 | 8 | 0 | 0 | 9 |
| scenariusz_3_odwilz_marznacy_deszcz | Tabela ostra (ta sama wiedza, ostre progi) | 6.37 | 7 | 0 | 0 | 15 |
| scenariusz_3_odwilz_marznacy_deszcz | Stała dawka 15 g/m² przy T_n ≤ +1 °C | 8.4 | 8 | 0 | 0 | 15 |

Czas analizy: 23 s