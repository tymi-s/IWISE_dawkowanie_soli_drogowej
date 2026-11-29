# -*- coding: utf-8 -*-
"""
BAZA WIEDZY - rozmyty system dawkowania soli drogowej w zimowym utrzymaniu dróg.

Typ systemu: MAMDANI, 3 wejścia, 1 wyjście, 25 reguł IF-THEN.
Operatory: AND = iloczyn (prod), implikacja = iloczyn (prod), agregacja = suma (sum),
defuzyfikacja = środek ciężkości (centroid). Przy tych operatorach wynik jest średnią ważoną
wartości z tabeli reguł (wagi = siły reguł), więc powierzchnia sterowania jest gładka
i monotoniczna. Klasyczne min/max dawało "garby" do 0,9 g/m² (patrz README, Strojenie).

WEJŚCIA (mierzone przez drogową stację meteorologiczną lub czujniki na piaskarce)
  temperatura - temperatura nawierzchni T_n [°C], zakres [-15, 5]
                (czujnik w jezdni albo czujnik podczerwieni na pojeździe)
  opad        - intensywność opadu (ekwiwalent wodny) P [mm/h], zakres [0, 5]
                (optyczny czujnik opadu stacji drogowej / radar)
  wilgotnosc  - wilgotność względna powietrza RH [%], zakres [20, 100]
                (higrometr stacji drogowej)
WYJŚCIE
  dawka       - dawka soli (środka chemicznego) D [g/m²], zakres [-5, 30]
                (część ujemna to tylko pomocnicze rozszerzenie dziedziny - zbiór "zero" jest
                symetryczny wokół 0, więc środek ciężkości może wynosić dokładnie 0; wynik
                nigdy nie jest ujemny) -> nastawa rozsypywarki na piaskarce (decyzja.py)

ŹRÓDŁA WIEDZY (pełne odnośniki: dane/zrodla.md)
 [R] Rozporządzenie Ministra Środowiska z 27.10.2005 r. w sprawie rodzajów i warunków
     stosowania środków, jakie mogą być używane na drogach publicznych (Dz.U. 2005 nr 230
     poz. 1960), Załącznik nr 1: dawki NaCl [g/m²] dla przedziałów temperatury:
                                       do -2 °C | -3…-6 °C | -7…-10 °C | < -10 °C
       zapobieganie śliskości pośniegowej  ≤ 10  |  10-15   |  15-20    | (mieszanina) 15-20
       zapobieganie gołoledzi/oblodzeniu   ≤ 15  |  15-20   |  20-30    | (mieszanina) 15-20
       likwidacja gołoledzi/oblodzenia     ≤ 20  |  20-25   |  25-30    | (mieszanina) 20-30
     Poniżej -10 °C sama NaCl nie jest stosowana (mieszanina NaCl + CaCl2).
 [G] GDDKiA, Wytyczne zimowego utrzymania dróg (zał. do Zarządzenia nr 18 GDDKiA, 2006):
     gołoledź powstaje, gdy nawierzchnia ma temperaturę ujemną, powietrze -6…+1 °C,
     a wilgotność względna przekracza 85 %; rozsypywarki dozują 5-30 g/m².
 [F] FHWA-RD-95-202 (1996), Manual of Practice for an Effective Anti-icing Program:
     NaCl wchłania wilgoć z powietrza dopiero od RH ≈ 76 %; brak działań, gdy nawierzchnia
     jest dodatnia i temperatura nie spada.
 [M] MoDOT EPG 133.5 (wg SHRP/FHWA): dawki w lb/lane-mile, np. 100 lb ≈ 7,7 g/m²
     (słaby śnieg ok. 0 °C), 200 lb ≈ 15,4 g/m² (intensywniejszy śnieg).
 [B] Bodnar (1993): temperatura zamarzania solanki NaCl - model fizyczny (model_fizyczny.py).

HISTORIA STROJENIA - patrz README.md, sekcja "Strojenie".
"""
from __future__ import annotations

from typing import Dict, List, Tuple

from silnik_mamdani import Regula, SystemMamdaniego, ZbiorRozmyty, ZmiennaLingwistyczna

# Kolejność wejść (używana w demo, analizie i eksporcie .fis)
WEJSCIA: Tuple[str, str, str] = ("temperatura", "opad", "wilgotnosc")

# Środki stref przejścia między pasmami temperatury z rozporządzenia [R]:
#   +0,5 °C  (dodatnia | do -2 °C)
#   -2,5 °C  (do -2 °C | -3…-6 °C)
#   -6,5 °C  (-3…-6 °C | -7…-10 °C)
#   -10,5 °C (-7…-10 °C | < -10 °C)
GRANICE_TEMPERATURY: Tuple[float, float, float, float] = (-10.5, -6.5, -2.5, 0.5)

# Szerokość strefy przejścia [°C]. 1 °C = dokładnie luki między pasmami tabeli rozporządzenia
# (-2…-3, -6…-7, -10…-11 °C) oraz niepewność czujnika temperatury (±0,5 °C).
# Rdzenie zbiorów pokrywają się więc z pasmami tabeli: [-2, 0], [-6, -3], [-10, -7], ≤ -11.
# (Pierwotnie 2 °C - zgodność z tabelą tylko 56/64 przypadków; patrz README, Strojenie.)
SZEROKOSC_PRZEJSCIA_T = 1.0


# =============================================================================
# ZMIENNE LINGWISTYCZNE (model końcowy)
# =============================================================================
def zmienna_temperatura(szer_przejscia: float = SZEROKOSC_PRZEJSCIA_T) -> ZmiennaLingwistyczna:
    """Temperatura nawierzchni: 5 zbiorów trapezowych tworzących podział Ruspiniego
    (suma przynależności = 1). Rdzenie zbiorów = pasma z rozporządzenia [R], zbocza = luki
    między pasmami. Przy szerokości 1 °C: bardzo silny mróz [-15 -15 -11 -10],
    silny mróz [-11 -10 -7 -6], umiarkowany mróz [-7 -6 -3 -2], około zera [-3 -2 0 1],
    dodatnia [0 1 5 5]."""
    if not 0.0 <= szer_przejscia <= 3.0:
        raise ValueError("Szerokość strefy przejścia musi należeć do [0, 3] °C")
    g1, g2, g3, g4 = GRANICE_TEMPERATURY
    h = szer_przejscia / 2.0
    return ZmiennaLingwistyczna(
        nazwa="temperatura", jednostka="°C", zakres=(-15.0, 5.0),
        etykieta="temperatura nawierzchni",
        opis="Temperatura nawierzchni T_n - czujnik wbudowany w jezdnię (stacja drogowa) "
             "lub czujnik podczerwieni na piaskarce. To temperatura nawierzchni, a nie "
             "powietrza, decyduje o zamarzaniu wody na jezdni.",
        zbiory=[
            ZbiorRozmyty("bardzo_silny_mroz", "trapmf", (-15, -15, g1 - h, g1 + h), "bardzo silny mróz"),
            ZbiorRozmyty("silny_mroz", "trapmf", (g1 - h, g1 + h, g2 - h, g2 + h), "silny mróz"),
            ZbiorRozmyty("umiarkowany_mroz", "trapmf", (g2 - h, g2 + h, g3 - h, g3 + h), "umiarkowany mróz"),
            ZbiorRozmyty("okolo_zera", "trapmf", (g3 - h, g3 + h, g4 - h, g4 + h), "około zera"),
            ZbiorRozmyty("dodatnia", "trapmf", (g4 - h, g4 + h, 5, 5), "dodatnia"),
        ])


def zmienna_opad() -> ZmiennaLingwistyczna:
    """Intensywność opadu (ekwiwalent wodny). Przejścia: 0,15 mm/h (próg czułości
    czujnika), 1,0 mm/h (≈ 1 cm śniegu na godzinę), 2,5 mm/h (opad silny)."""
    return ZmiennaLingwistyczna(
        nazwa="opad", jednostka="mm/h", zakres=(0.0, 5.0),
        etykieta="intensywność opadu",
        opis="Intensywność opadu jako ekwiwalent wodny (1 mm/h ≈ 1 cm świeżego śniegu "
             "na godzinę) - optyczny czujnik opadu stacji drogowej lub radar meteorologiczny.",
        zbiory=[
            ZbiorRozmyty("brak", "trapmf", (0, 0, 0.05, 0.25), "brak"),
            ZbiorRozmyty("slaby", "trapmf", (0.05, 0.25, 0.7, 1.3), "słaby"),
            ZbiorRozmyty("umiarkowany", "trapmf", (0.7, 1.3, 2.0, 3.0), "umiarkowany"),
            ZbiorRozmyty("silny", "trapmf", (2.0, 3.0, 5, 5), "silny"),
        ])


def zmienna_wilgotnosc() -> ZmiennaLingwistyczna:
    """Wilgotność względna. Przejścia: 76 % (NaCl zaczyna wchłaniać wilgoć [F]),
    85 % (próg powstawania gołoledzi wg GDDKiA [G])."""
    return ZmiennaLingwistyczna(
        nazwa="wilgotnosc", jednostka="%", zakres=(20.0, 100.0),
        etykieta="wilgotność względna",
        opis="Wilgotność względna powietrza - higrometr stacji drogowej. Bez opadu "
             "decyduje, czy na zimnej nawierzchni osadzi się szron lub powstanie gołoledź.",
        zbiory=[
            ZbiorRozmyty("niska", "trapmf", (20, 20, 72, 80), "niska"),
            ZbiorRozmyty("podwyzszona", "trimf", (72, 80, 90), "podwyższona"),
            ZbiorRozmyty("wysoka", "trapmf", (80, 90, 100, 100), "wysoka"),
        ])


def zmienna_dawka() -> ZmiennaLingwistyczna:
    """Dawka soli. Środki zbiorów (0, 8, 15, 20, 27 g/m²) odpowiadają wartościom z tabeli
    rozporządzenia [R]; maksimum 30 g/m² = najwyższa dawka NaCl w rozporządzeniu.

    Zbiór "zero" jest symetryczny [-5 0 5] (dziedzina rozszerzona do -5 g/m²):
    - gdy działa tylko reguła "zero", środek ciężkości = dokładnie 0 g/m²,
    - "zero" ma taką samą szerokość (wagę w środku ciężkości) jak pozostałe zbiory.
    Wcześniejsza wersja [0 0 4] dawała minimum 1,3 g/m² i zawyżała dawki przy słabej
    aktywacji innych reguł (np. RH = 73 % -> ok. 3-4 g/m², choć NaCl nie wchłania wilgoci < 76 %).
    """
    return ZmiennaLingwistyczna(
        nazwa="dawka", jednostka="g/m²", zakres=(-5.0, 30.0),
        etykieta="dawka soli",
        opis="Dawka soli (NaCl, a poniżej -10 °C mieszaniny NaCl + CaCl₂) w gramach na m² "
             "jezdni - ustawiana na rozsypywarce piaskarki.",
        zbiory=[
            ZbiorRozmyty("zero", "trimf", (-5, 0, 5), "zero"),
            ZbiorRozmyty("mala", "trimf", (3, 8, 13), "mała"),
            ZbiorRozmyty("srednia", "trimf", (10, 15, 20), "średnia"),
            ZbiorRozmyty("duza", "trimf", (15, 20, 25), "duża"),
            ZbiorRozmyty("bardzo_duza", "trapmf", (22, 27, 30, 30), "bardzo duża"),
        ])


# =============================================================================
# BAZA REGUŁ (model końcowy) - 25 reguł
# =============================================================================
# Skróty zbiorów temperatury używane w tabelach reguł
T_ZBIORY = ("okolo_zera", "umiarkowany_mroz", "silny_mroz", "bardzo_silny_mroz")

# (a) BEZ OPADU: o zagrożeniu decyduje wilgotność (szron / gołoledź z mgły i mżawki)
#     wiersze: temperatura, kolumny: wilgotność niska / podwyższona / wysoka
TABELA_BEZ_OPADU: Dict[str, Tuple[str, str, str]] = {
    "okolo_zera":        ("zero", "mala", "mala"),
    "umiarkowany_mroz":  ("zero", "mala", "srednia"),
    "silny_mroz":        ("zero", "srednia", "duza"),
    "bardzo_silny_mroz": ("zero", "srednia", "srednia"),
}

# (b) Z OPADEM: wilgotność nie ma znaczenia (powietrze przy opadzie jest prawie nasycone)
#     wiersze: temperatura, kolumny: opad słaby / umiarkowany / silny
#     Każda kolumna odpowiada jednemu wierszowi tabeli rozporządzenia [R]:
#       słaby       -> zapobieganie śliskości pośniegowej (początek opadu śniegu)
#       umiarkowany -> zapobieganie gołoledzi / oblodzeniu
#       silny       -> likwidacja gołoledzi / oblodzenia (lód i śnieg narastają szybciej)
#     W każdej komórce: zbiór, którego środek leży najbliżej środka przedziału z tabeli.
TABELA_Z_OPADEM: Dict[str, Tuple[str, str, str]] = {
    "okolo_zera":        ("mala", "srednia", "duza"),
    "umiarkowany_mroz":  ("srednia", "duza", "duza"),
    "silny_mroz":        ("duza", "bardzo_duza", "bardzo_duza"),
    "bardzo_silny_mroz": ("srednia", "duza", "bardzo_duza"),
}

UZASADNIENIA_BEZ_OPADU: Dict[Tuple[str, str], str] = {
    ("okolo_zera", "zero"): "Sucha nawierzchnia, suche powietrze (RH < 76 %) - nie ma wody, która "
                            "mogłaby zamarznąć; NaCl się nie rozpuszcza i zwiewa ją ruch [F].",
    ("okolo_zera", "podwyzszona"): "Wilgotne powietrze przy ok. 0 °C - ryzyko szronu; mała dawka "
                                   "prewencyjna [R: do 15 g/m² przy T do -2 °C].",
    ("okolo_zera", "wysoka"): "RH > 85 % i nawierzchnia ≤ 0 °C = warunki gołoledzi [G]; przy lekkim "
                              "mrozie wystarcza mała dawka (fizycznie 0,2 mm wody przy -2 °C "
                              "wymaga ok. 7 g/m²) [R: do 15 g/m²].",
    ("umiarkowany_mroz", "zero"): "Mróz, ale sucho (RH < 76 %) - sól na suchej jezdni nie działa "
                                  "i jest marnowana [F].",
    ("umiarkowany_mroz", "podwyzszona"): "Możliwy szron przy -3…-6 °C; mała dawka (fizycznie 0,1 mm "
                                         "wody przy -4,5 °C wymaga ok. 8 g/m²).",
    ("umiarkowany_mroz", "wysoka"): "Warunki gołoledzi [G] przy -3…-6 °C: rozporządzenie 15-20 g/m² "
                                    "[R]; bez opadu - dolna granica.",
    ("silny_mroz", "zero"): "Silny mróz, ale sucho - nie ma czego roztapiać, sól byłaby zwiana [F].",
    ("silny_mroz", "podwyzszona"): "Możliwy szron przy -7…-10 °C; dawka średnia (fizycznie 0,1 mm "
                                   "wody przy -8,5 °C wymaga ok. 14 g/m²).",
    ("silny_mroz", "wysoka"): "Warunki gołoledzi przy -7…-10 °C: [R] 20-30 g/m²; bez opadu - "
                              "dolna granica.",
    ("bardzo_silny_mroz", "zero"): "Bardzo silny mróz i sucho - nawierzchnia sucha, bez działań.",
    ("bardzo_silny_mroz", "podwyzszona"): "Poniżej -10 °C sama NaCl nie jest stosowana [R] - "
                                          "mieszanina NaCl + CaCl₂, zapobieganie 15-20 g/m².",
    ("bardzo_silny_mroz", "wysoka"): "Jak wyżej; bardzo zimne powietrze zawiera mało pary wodnej, "
                                     "więc osad szronu jest niewielki - 15 g/m² mieszaniny [R]. "
                                     "(Strojenie: pierwotnie 'duża' - test monotoniczności wykazał "
                                     "spadek dawki 20 -> 15 g/m², gdy zaczyna padać śnieg.)",
}

UZASADNIENIA_Z_OPADEM: Dict[Tuple[str, str], str] = {
    ("okolo_zera", "slaby"): "Początek słabego opadu przy ok. 0 °C - zapobieganie śliskości "
                             "pośniegowej [R: do 10 g/m²]; [M] 100 lb/lane-mile ≈ 7,7 g/m².",
    ("okolo_zera", "umiarkowany"): "Umiarkowany opad (śnieg lub marznąca mżawka) - zapobieganie "
                                   "gołoledzi [R: do 15 g/m²].",
    ("okolo_zera", "silny"): "Silny opad przy ok. 0 °C (mokry śnieg, marznący deszcz) - pług, potem "
                             "likwidacja oblodzenia [R: do 20 g/m²].",
    ("umiarkowany_mroz", "slaby"): "Słaby śnieg przy -3…-6 °C - zapobieganie śliskości "
                                   "pośniegowej [R: 10-15 g/m²].",
    ("umiarkowany_mroz", "umiarkowany"): "Umiarkowany opad przy -3…-6 °C - zapobieganie "
                                         "gołoledzi/oblodzeniu [R: 15-20 g/m²].",
    ("umiarkowany_mroz", "silny"): "Silny opad przy -3…-6 °C - pług + sól; likwidacja "
                                   "[R: 20-25 g/m²] - dolna granica (najbliższy zbiór: duża).",
    ("silny_mroz", "slaby"): "Słaby śnieg przy -7…-10 °C - zapobieganie śliskości pośniegowej "
                             "[R: 15-20 g/m²].",
    ("silny_mroz", "umiarkowany"): "Umiarkowany opad przy -7…-10 °C - zapobieganie gołoledzi "
                                   "[R: 20-30 g/m²].",
    ("silny_mroz", "silny"): "Silny opad przy -7…-10 °C - likwidacja [R: 25-30 g/m²], "
                             "maksimum dopuszczalne dla NaCl.",
    ("bardzo_silny_mroz", "slaby"): "Poniżej -10 °C mieszanina NaCl + CaCl₂ [R: 15-20 g/m²]; suchy "
                                    "śnieg słabo przymarza - podstawą jest pług.",
    ("bardzo_silny_mroz", "umiarkowany"): "Poniżej -10 °C, umiarkowany opad - 20 g/m² mieszaniny "
                                          "[R: 15-30 g/m²].",
    ("bardzo_silny_mroz", "silny"): "Poniżej -10 °C, silny opad - pług + mieszanina NaCl + CaCl₂ "
                                    "w dawce likwidacyjnej [R: 20-30 g/m²]; rozważyć materiały "
                                    "uszorstniające (sama NaCl działa tu słabo).",
}

KOLUMNY_RH = ("niska", "podwyzszona", "wysoka")
KOLUMNY_P = ("slaby", "umiarkowany", "silny")


def reguly_modelu() -> List[Regula]:
    reguly = [Regula({"temperatura": "dodatnia"}, "zero",
                     uzasadnienie="Nawierzchnia wyraźnie dodatnia - woda nie zamarza, sól zostałaby "
                                  "spłukana; brak działań, monitoring [F].")]
    # (a) bez opadu - reguły z trzema przesłankami
    for t in T_ZBIORY:
        for rh, konkl in zip(KOLUMNY_RH, TABELA_BEZ_OPADU[t]):
            klucz = (t, "zero") if konkl == "zero" else (t, rh)
            reguly.append(Regula({"temperatura": t, "opad": "brak", "wilgotnosc": rh}, konkl,
                                 uzasadnienie=UZASADNIENIA_BEZ_OPADU[klucz]))
    # (b) z opadem - reguły z dwiema przesłankami (wilgotność dowolna)
    for t in T_ZBIORY:
        for p, konkl in zip(KOLUMNY_P, TABELA_Z_OPADEM[t]):
            reguly.append(Regula({"temperatura": t, "opad": p}, konkl,
                                 uzasadnienie=UZASADNIENIA_Z_OPADEM[(t, p)]))
    return reguly


def zbuduj_model(szer_przejscia_T: float = SZEROKOSC_PRZEJSCIA_T,
                 defuzyfikacja: str = "centroid") -> SystemMamdaniego:
    """Model końcowy (v2): 3 wejścia, 25 reguł, operatory prod / prod / sum / centroid."""
    return SystemMamdaniego(
        nazwa="dawkowanie_soli",
        wejscia=[zmienna_temperatura(szer_przejscia_T), zmienna_opad(), zmienna_wilgotnosc()],
        wyjscie=zmienna_dawka(),
        reguly=reguly_modelu(),
        operator_and="prod", implikacja="prod", agregacja="sum", defuzyfikacja=defuzyfikacja,
        punkty=1401,   # krok 0,025 g/m² - wszystkie wierzchołki zbiorów leżą na siatce
        opis="Rozmyty dobór dawki soli drogowej na podstawie temperatury nawierzchni, "
             "intensywności opadu i wilgotności powietrza.")


# =============================================================================
# MODEL BAZOWY (v1) - pierwsza, uproszczona wersja do porównania "przed / po"
# =============================================================================
def zbuduj_model_bazowy() -> SystemMamdaniego:
    """Wersja v1: tylko 2 wejścia (bez wilgotności), równomierny podział trójkątami,
    4 zbiory wyjściowe rozłożone równo na [0, 30]. Służy do pokazania efektu strojenia."""
    temperatura = ZmiennaLingwistyczna(
        "temperatura", "°C", (-15.0, 5.0), etykieta="temperatura nawierzchni",
        zbiory=[
            ZbiorRozmyty("bardzo_silny_mroz", "trimf", (-15, -15, -10), "bardzo silny mróz"),
            ZbiorRozmyty("silny_mroz", "trimf", (-15, -10, -5), "silny mróz"),
            ZbiorRozmyty("mroz", "trimf", (-10, -5, 0), "mróz"),
            ZbiorRozmyty("okolo_zera", "trimf", (-5, 0, 5), "około zera"),
            ZbiorRozmyty("dodatnia", "trimf", (0, 5, 5), "dodatnia"),
        ])
    opad = ZmiennaLingwistyczna(
        "opad", "mm/h", (0.0, 5.0), etykieta="intensywność opadu",
        zbiory=[
            ZbiorRozmyty("brak", "trimf", (0, 0, 2.5), "brak"),
            ZbiorRozmyty("umiarkowany", "trimf", (0, 2.5, 5), "umiarkowany"),
            ZbiorRozmyty("silny", "trimf", (2.5, 5, 5), "silny"),
        ])
    dawka = ZmiennaLingwistyczna(
        "dawka", "g/m²", (0.0, 30.0), etykieta="dawka soli",
        zbiory=[
            ZbiorRozmyty("zero", "trimf", (0, 0, 10), "zero"),
            ZbiorRozmyty("mala", "trimf", (0, 10, 20), "mała"),
            ZbiorRozmyty("duza", "trimf", (10, 20, 30), "duża"),
            ZbiorRozmyty("bardzo_duza", "trimf", (20, 30, 30), "bardzo duża"),
        ])
    tabela = {  # temperatura -> (brak, umiarkowany, silny)
        "dodatnia": ("zero", "zero", "zero"),
        "okolo_zera": ("mala", "mala", "duza"),
        "mroz": ("mala", "duza", "duza"),
        "silny_mroz": ("duza", "bardzo_duza", "bardzo_duza"),
        "bardzo_silny_mroz": ("duza", "bardzo_duza", "bardzo_duza"),
    }
    reguly = [Regula({"temperatura": t, "opad": p}, k)
              for t, konkl in tabela.items() for p, k in zip(("brak", "umiarkowany", "silny"), konkl)]
    return SystemMamdaniego("dawkowanie_soli_v1", [temperatura, opad], dawka, reguly,
                            opis="Model bazowy (v1) - bez wilgotności, podział równomierny.")


def oblicz_v1(model_v1: SystemMamdaniego, temperatura: float, opad: float, wilgotnosc: float) -> float:
    """Model v1 ignoruje wilgotność (nie miał takiego wejścia)."""
    return model_v1.oblicz(temperatura=temperatura, opad=opad)


if __name__ == "__main__":
    m = zbuduj_model()
    print(m)
    for linia in m.tekst_regul():
        print(" ", linia)
