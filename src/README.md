# Rozmyty system dawkowania soli drogowej (FIS Mamdani)

Projekt z przedmiotu *Inżynieria wiedzy i systemy ekspertowe* (AGH, 2026/2027).

**Problem.** Zimą służby drogowe muszą zdecydować, ile soli wysypać na jezdnię. Za mało soli oznacza gołoledź i wypadki. Za dużo to niepotrzebny koszt i szkody w środowisku: zasolenie gleby i wód, korozja pojazdów i mostów. Tylko na drogach GDDKiA zużywa się ok. 346 tys. ton soli w sezonie.
**Użytkownik.** Dyżurny zimowego utrzymania dróg (ZUD) albo sterownik rozsypywarki na piaskarce.
**Decyzja.** Dawka soli w g/m² ustawiana na rozsypywarce, plus rodzaj środka i działanie (prewencja, posypywanie, pług).
**Dlaczego logika rozmyta?** Wiedza ekspercka i przepisy mają postać przedziałów i pojęć językowych („lekki mróz”, „słaby opad”, „wilgotność > 85 %”). Ostre progi powodują skoki dawki, np. przy słabym opadzie: −2,4 °C → 8 g/m², a −2,6 °C → 15 g/m², choć fizycznie to ta sama sytuacja. Pomiary mają do tego niepewność (czujnik ±0,5 °C, temperatura zmienna wzdłuż drogi). Danych uczących z „idealnymi dawkami” nie ma, więc wiedzę kodujemy regułami, a nie uczymy modelu.

---

## 1. Szybki start (Windows + Anaconda)

```bash
cd "ścieżka\do\src"
pip install -r requirements.txt      # numpy, pandas, matplotlib, streamlit, (scikit-fuzzy)
python testy.py                      # 13 testów poprawności -> "13/13 testów zaliczonych"
python analiza.py                    # wszystkie wykresy i tabele do wyniki/ (ok. 20-30 s)
streamlit run app_streamlit.py       # DEMO w przeglądarce (http://localhost:8501)
python demo_konsola.py -4 0.8 92     # demo w konsoli (zapasowe, bez przeglądarki)
```

Wymagania: Python 3.9+ (sprawdzone na 3.10 i 3.13), biblioteki z `requirements.txt`. Bez internetu działa wszystko oprócz opcjonalnego `pobierz_dane_meteo.py`.

**Demo na obronie (ok. 1 minuta):**
1. `streamlit run app_streamlit.py`, zakładka **Wnioskowanie**.
2. W panelu bocznym wybierz scenariusz **S1 – Sucha, mroźna noc**: dawka 0. Potem **S3 – Mgła**: 15 g/m². Potem **S6 – Śnieżyca przy −8 °C**: 27 g/m² i polecenie „pług (jeśli pada śnieg), potem posypywanie”.
3. Przesuń suwak temperatury przez −2,5 °C. Dawka zmienia się płynnie, a „tabela ostra” w metrykach skacze.
4. Zakładka **Symulacja nocy**, scenariusz „Mroźna, sucha noc”. Stała dawka zużywa 18,9 t soli, FIS 0 t.

Jeśli Streamlit nie zadziała, to samo pokażesz w konsoli: `python demo_konsola.py --scenariusze` i `python demo_konsola.py -8 3.5 95`.

---

## 2. Struktura plików

| plik | rola |
|---|---|
| `silnik_mamdani.py` | **własny silnik FIS Mamdaniego** (NumPy): funkcje przynależności, zmienne lingwistyczne, reguły, rozmywanie → reguły → implikacja → agregacja → defuzyfikacja |
| `model_sol.py` | **baza wiedzy**: zmienne, zbiory, parametry, 25 reguł z uzasadnieniem i źródłem; model bazowy v1 (do porównania) |
| `decyzja.py` | warstwa decyzyjna: dawka z FIS → nastawa rozsypywarki (0 lub 5–30 g/m²), środek, działanie |
| `model_fizyczny.py` | model odniesienia: fizyka solanki NaCl (Bodnar 1993) i tabela dawek z rozporządzenia; służy tylko do **oceny** |
| `strategie.py` | strategie porównawcze: tabela z ostrymi progami (ta sama wiedza) i stała dawka |
| `symulacja.py` | symulacja w czasie: przejazdy piaskarki w kolejnych godzinach nocy |
| `analiza.py` | generuje wszystkie wykresy i tabele do prezentacji (`wyniki/`) oraz plik `fis/dawkowanie_soli.fis` |
| `app_streamlit.py` | demo graficzne (suwaki, wnioskowanie krok po kroku, powierzchnie, symulacje, baza wiedzy) |
| `demo_konsola.py` | demo tekstowe (zapasowe) |
| `testy.py` | testy poprawności (w tym porównanie z biblioteką scikit-fuzzy) |
| `eksport_fis.py` | zapis modelu w formacie MATLAB `.fis` |
| `pobierz_dane_meteo.py` | (opcjonalnie) pobranie rzeczywistych danych pogodowych z Open-Meteo do symulacji |
| `scenariusze_testowe.py`, `wykresy_styl.py` | scenariusze S1–S10, wspólny styl wykresów |
| `dane/` | scenariusze nocy zimowych (CSV) + `zrodla.md` (źródła wiedzy i danych z odnośnikami) |
| `fis/dawkowanie_soli.fis` | model dla MATLAB-a: `fis = readfis('fis/dawkowanie_soli.fis'); evalfis(fis, [-4 0.8 92])` |
| `wyniki/` | wygenerowane wykresy PNG i tabele CSV + `podsumowanie.md` |

---

## 3. Model FIS

**Typ: Mamdani.** Uzasadnienie:
- wiedza pochodzi od ekspertów i z przepisów, a nie z danych, więc ANFIS odpada (nie ma czego uczyć);
- konkluzje są zbiorami rozmytymi („dawka mała / średnia / duża”), więc reguły są zrozumiałe dla dyżurnego i łatwe do sprawdzenia z przepisami (Sugeno ma w konkluzjach funkcje).

### Zmienne

| zmienna | zakres | jednostka | zbiory (typ: parametry) | skąd dane |
|---|---|---|---|---|
| temperatura nawierzchni T_n | −15…5 | °C | bardzo silny mróz (trapmf: −15 −15 −11 −10), silny mróz (−11 −10 −7 −6), umiarkowany mróz (−7 −6 −3 −2), około zera (−3 −2 0 1), dodatnia (0 1 5 5) | czujnik w jezdni (stacja drogowa) lub czujnik podczerwieni na piaskarce |
| intensywność opadu P | 0…5 | mm/h (ekw. wodny) | brak (trapmf: 0 0 0,05 0,25), słaby (0,05 0,25 0,7 1,3), umiarkowany (0,7 1,3 2 3), silny (2 3 5 5) | optyczny czujnik opadu / radar |
| wilgotność względna RH | 20…100 | % | niska (trapmf: 20 20 72 80), podwyższona (trimf: 72 80 90), wysoka (trapmf: 80 90 100 100) | higrometr stacji drogowej |
| **dawka soli D** (wyjście) | −5…30 | g/m² | zero (trimf: −5 0 5), mała (3 8 13), średnia (10 15 20), duża (15 20 25), bardzo duża (trapmf: 22 27 30 30) | nastawa rozsypywarki |

Skąd te parametry:
- **Temperatura.** Rdzenie zbiorów to dokładnie pasma z rozporządzenia: do −2, −3…−6, −7…−10, < −10 °C. Zbocza o szerokości 1 °C wypełniają luki między pasmami tabeli (−2…−3, −6…−7, −10…−11 °C), a 1 °C odpowiada też niepewności czujnika (±0,5 °C). Zbiory tworzą podział Ruspiniego, czyli suma przynależności wynosi 1.
- **Wilgotność.** Przejście 76 % to próg, od którego NaCl wchłania wilgoć (FHWA). Przejście 85 % to próg gołoledzi według GDDKiA.
- **Opad.** Przejścia: 0,15 mm/h (czułość czujnika), 1 mm/h (≈ 1 cm śniegu na godzinę), 2,5 mm/h (opad silny).
- **Dawka.** Środki zbiorów (8, 15, 20, 27 g/m²) to wartości z tabeli rozporządzenia, maksimum NaCl wynosi 30 g/m². Zbiór „zero” jest symetryczny, dlatego dziedzina sięga −5. Dzięki temu środek ciężkości może wynosić dokładnie 0, a wynik nigdy nie jest ujemny.

### Baza reguł (25 reguł, rys. `wyniki/02_baza_regul.png`)

- **R1:** JEŚLI T_n jest dodatnia TO dawka = zero.
- **Bez opadu (R2–R13)** decyduje wilgotność, czyli ryzyko szronu i gołoledzi z mgły:

| T_n \ RH | niska | podwyższona | wysoka |
|---|---|---|---|
| około zera | zero | mała | mała |
| umiarkowany mróz | zero | mała | średnia |
| silny mróz | zero | średnia | duża |
| bardzo silny mróz | zero | średnia | średnia |

- **Z opadem (R14–R25)** wilgotność nie ma znaczenia, bo przy opadzie powietrze jest prawie nasycone. Każda kolumna to jeden wiersz tabeli z rozporządzenia: słaby opad = zapobieganie śliskości pośniegowej, umiarkowany = zapobieganie gołoledzi, silny = likwidacja.

| T_n \ opad | słaby | umiarkowany | silny |
|---|---|---|---|
| około zera | mała | średnia | duża |
| umiarkowany mróz | średnia | duża | duża |
| silny mróz | duża | bardzo duża | bardzo duża |
| bardzo silny mróz | średnia | duża | bardzo duża |

Każda reguła ma w kodzie (`model_sol.py`) uzasadnienie i źródło. Spadek dawki poniżej −10 °C jest **zamierzony**. Rozporządzenie nie przewiduje tam samej NaCl, tylko mieszaniny z CaCl₂ w mniejszych dawkach, a suchy śnieg słabo przymarza, więc podstawą jest pług.

### Operatory

AND = **iloczyn**, implikacja = **iloczyn**, agregacja = **suma**, defuzyfikacja = **środek ciężkości**.
Przy tych operatorach dawka jest średnią ważoną wartości z tabeli reguł (wagi = siły reguł), więc system **płynnie interpoluje tabelę z rozporządzenia** i jest monotoniczny. Więcej opadu, wilgoci albo mrozu nigdy nie daje mniej soli (z zamierzonym wyjątkiem poniżej −10 °C). Klasyczne min/max dawało „garby”: dawka malała mimo wzrostu opadu (rys. `10_strojenie_przed_po.png` c). Środek ciężkości daje wynik ciągły. Metody MOM, SOM i LOM dają skoki (rys. `12_defuzyfikacja.png`).

### Warstwa decyzyjna (`decyzja.py`)

To ostre ograniczenia techniczne i prawne nałożone na wynik FIS, a nie część wnioskowania:
- wynik < 2,5 g/m² → nie posypujemy, w przeciwnym razie nastawa = wynik zaokrąglony i ograniczony do 5–30 g/m² (zakres pracy rozsypywarki);
- T_n < −10 °C → mieszanina NaCl + CaCl₂ zamiast samej NaCl;
- opad ≥ 1 mm/h przy T_n ≤ +0,5 °C → najpierw pług, bo rozporządzenie każe stosować środki chemiczne po mechanicznym usunięciu śniegu.

---

## 4. Weryfikacja i wyniki (`python testy.py`, `python analiza.py`)

| test | wynik |
|---|---|
| zgodność silnika z biblioteką **scikit-fuzzy** (min/max, 300 losowych punktów) | maks. różnica 0,008 g/m² |
| zgodność z **wzorem analitycznym** dla prod/sum | maks. różnica 0,008 g/m² |
| kompletność i spójność bazy reguł (60 kombinacji zbiorów) | każda pokryta, brak sprzeczności |
| monotoniczność (opad, wilgotność, temperatura do −10 °C) | spełniona |
| **zgodność z tabelą rozporządzenia** (temperatury 0…−15 °C × 4 sytuacje) | **64/64** |
| scenariusze testowe S1–S10 (`wyniki/scenariusze_testowe.csv`) | 10/10 zgodne z oczekiwaniami |

**Symulacje nocy** (odcinek 10 km × 7 m, przejazd co godzinę; `wyniki/podsumowanie_symulacji.csv`):

| scenariusz | FIS | tabela ostra | stała dawka 15 g/m² |
|---|---|---|---|
| noc z gołoledzią i śniegiem | 16,1 t, 0 odstępstw, maks. zmiana nastawy 8 g/m² | 16,6 t, 0 odstępstw, skoki do 15 g/m² | 16,8 t, 1× za mało soli (silny śnieg przy −5 °C: 15 zamiast 20–25 g/m²) |
| mroźna, sucha noc | **0 t** | 0 t | **18,9 t** (18 zbędnych przejazdów) |
| odwilż z marznącym deszczem | 6,6 t, maks. zmiana 9 g/m² | 6,4 t, skoki do 15 g/m² | 8,4 t |

Odstępstwa liczono względem przedziałów z rozporządzenia z uwzględnieniem dokładności pomiarów: T ±0,5 °C, RH ±3 %, opad ±25 %.

**Wnioski.** FIS respektuje przepisy tak samo jak tabela, ale dawka zmienia się płynnie, bez skoków o 7–15 g/m² przy minimalnej zmianie temperatury. W porównaniu ze stałą dawką nie sypie soli na suchą jezdnię i nie zaniża dawki w czasie śnieżycy.

---

## 5. Strojenie – co zmieniliśmy i jaki był efekt

Liczby pochodzą z `wyniki/strojenie.csv` i `wyniki/szerokosc_przejscia.csv`.

| # | problem (przed) | zmiana | efekt (po) |
|---|---|---|---|
| 1 | v1: 2 wejścia (T, opad), zbiory równomierne. Sypie sól na suchą jezdnię (śr. 15 g/m²), przy +3 °C daje 8 g/m², zgodność z rozporządzeniem 32/64 | dodano wejście **wilgotność** (progi 76 % i 85 %), zbiory dopasowano do pasm rozporządzenia, 5 zbiorów wyjściowych | sucha jezdnia: 0 g/m²; zgodność 55/64 |
| 2 | zbiór „zero” = [0 0 4]: wynik nigdy nie spada do 0 (min. 1,3 g/m²), a słaba aktywacja innej reguły zawyża dawkę (przy RH 73 % ok. 3–4 g/m², posypywanie już od RH ≈ 72,5 %) | „zero” = [−5 0 5], dziedzina od −5 | 0 g/m², gdy działa tylko „zero”; posypywanie od RH ≈ 74,6 % (próg NaCl: 76 %) |
| 3 | R13 („bardzo silny mróz, brak opadu, wysoka RH”) = duża: dawka spadała 20 → 15 g/m², gdy zaczynał padać śnieg | konkluzja R13 = średnia | monotoniczność względem opadu |
| 4 | operatory min/max: „garby” (dawka maleje mimo wzrostu opadu, do ok. 0,4–0,9 g/m²) | AND = prod, implikacja = prod, agregacja = sum | pełna monotoniczność; zgodność 57/64 |
| 5 | strefy przejścia temperatury 2 °C: przy −3 °C, −6 °C itd. dawka wychodziła poza przedział z tabeli | szerokość 1 °C = luki między pasmami tabeli | zgodność **64/64** (rys. `11_szerokosc_przejscia.png`) |
| 6 | kolumny „umiarkowany” i „silny” opad dawały identyczne dawki (zbędny zbiór) | kolumny powiązane z wierszami tabeli (silny opad = likwidacja) | silny opad przy ok. 0 °C: 20 g/m², poniżej −10 °C: 27 g/m² |

---

## 6. Ograniczenia i możliwe ulepszenia

- **Brak trendu temperatury.** Przy odwilży (+0,6 °C, temperatura rośnie) system jeszcze posypuje 6 g/m². Przepisy na to pozwalają (prewencja od +1 °C), ale nie jest to potrzebne. Ulepszenie: wejście „trend T_n” albo prognoza T_n na +2 h.
- **Rodzaj opadu** (śnieg czy marznący deszcz) nie jest rozróżniany wprost, tylko przez intensywność i temperaturę.
- **Resztkowa sól** na jezdni nie jest mierzona. Stacje drogowe mogą mierzyć temperaturę zamarzania roztworu i to byłoby dobre czwarte wejście.
- Pominięto ruch pojazdów, zacienienie i obiekty mostowe (mosty zamarzają wcześniej).
- **Scenariusze są syntetyczne.** Następny krok to walidacja na danych ze stacji GDDKiA, a skrypt `pobierz_dane_meteo.py` pozwala już użyć danych Open-Meteo.
- Model fizyczny dotyczy samej NaCl i stanu równowagi (bez czasu rozpuszczania). Służy tylko do oceny.

---

## 7. Pytania, które mogą paść (ściąga)

- **Dlaczego Mamdani, a nie Sugeno lub ANFIS?** Wiedza pochodzi z przepisów i od ekspertów, danych uczących nie ma (ANFIS odpada). Rozmyte konkluzje są czytelne dla człowieka.
- **Skąd parametry zbiorów?** Z tabeli rozporządzenia (pasma temperatury, dawki), z GDDKiA (RH 85 %), z FHWA (RH 76 %) i z dokładności czujników (strefy przejścia 1 °C). Patrz `dane/zrodla.md`.
- **Dlaczego wilgotność liczy się tylko bez opadu?** Przy opadzie powietrze jest prawie nasycone i o zagrożeniu decyduje ilość wody z opadu. Bez opadu wilgotność decyduje, czy powstanie szron lub gołoledź.
- **Dlaczego dawka spada poniżej −10 °C?** Rozporządzenie nie przewiduje tam samej NaCl, tylko mieszaniny z CaCl₂ (skuteczniejsze, mniejsze dawki). Suchy śnieg słabo przymarza, więc podstawą jest pług.
- **Dlaczego iloczyn i suma zamiast min i max?** Wynik jest średnią ważoną z tabeli reguł, gładką i monotoniczną. Min/max dawało nielogiczne spadki dawki przy wzroście opadu (strojenie, punkt 4).
- **Po co dziedzina wyjścia od −5?** Żeby zbiór „zero” był symetryczny. Wtedy środek ciężkości może być dokładnie 0, a „zero” waży tyle samo co inne zbiory (strojenie, punkt 2).
- **Jak sprawdziliście poprawność?** Mamy 13 testów: zgodność z biblioteką scikit-fuzzy i wzorem analitycznym, tabelą rozporządzenia (64/64) i modelem fizycznym solanki, scenariusze S1–S10 oraz symulacje nocy w porównaniu z dwiema strategiami.

---

## 8. Wykorzystanie narzędzi generatywnych

*Uzupełnijcie zgodnie z prawdą.* Przykład: „Asystent AI (Claude) pomógł w przygotowaniu kodu (silnik, wizualizacje, demo), w wyszukaniu źródeł i redakcji opisu. Model, reguły, parametry i wyniki zespół zweryfikował samodzielnie (testy, porównanie z rozporządzeniem).”
