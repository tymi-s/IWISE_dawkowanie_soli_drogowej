# -*- coding: utf-8 -*-
"""
Silnik wnioskowania rozmytego typu MAMDANI - własna, przejrzysta implementacja (NumPy).

Silnik działa tak jak "mamfis" w MATLAB Fuzzy Logic Toolbox. Kolejne kroki wnioskowania:

  1. ROZMYWANIE (fuzzyfikacja) - dla każdej wartości wejściowej liczymy stopień
     przynależności do każdego zbioru rozmytego zmiennej, np. T = -4 °C ->
     "umiarkowany mróz" = 1.0, "około zera" = 0.0.
  2. SIŁA ODPALENIA REGUŁY - przesłanki reguły łączymy operatorem AND
     (domyślnie minimum), np. min(0.7, 0.4) = 0.4.
  3. IMPLIKACJA - zbiór z konkluzji reguły "przycinamy" na wysokości siły reguły
     (implikacja min) albo skalujemy (implikacja prod).
  4. AGREGACJA - zbiory wynikowe wszystkich reguł łączymy w jeden zbiór
     (maksimum, suma albo suma probabilistyczna).
  5. DEFUZYFIKACJA - zamieniamy zbiór wynikowy na jedną liczbę
     (domyślnie środek ciężkości / centroid).

Jedyna wymagana biblioteka: numpy.
Poprawność silnika jest sprawdzana w pliku testy.py przez porównanie z biblioteką
scikit-fuzzy (skfuzzy) - wyniki zgadzają się do drugiego miejsca po przecinku.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np


# =============================================================================
# 1. FUNKCJE PRZYNALEŻNOŚCI (definicje identyczne jak w MATLAB-ie)
# =============================================================================
def trimf(x, a: float, b: float, c: float) -> np.ndarray:
    """Trójkątna funkcja przynależności: 0 w a, 1 w b, 0 w c.

    Dopuszczalne a == b (lewe "ramię") lub b == c (prawe "ramię").
    """
    x = np.asarray(x, dtype=float)
    y = np.zeros_like(x)
    if b > a:                                     # zbocze narastające
        m = (x > a) & (x < b)
        y = np.where(m, (x - a) / (b - a), y)
    if c > b:                                     # zbocze opadające
        m = (x > b) & (x < c)
        y = np.where(m, (c - x) / (c - b), y)
    y = np.where(x == b, 1.0, y)                  # wierzchołek
    return y


def trapmf(x, a: float, b: float, c: float, d: float) -> np.ndarray:
    """Trapezowa funkcja przynależności: 0 w a, 1 na odcinku [b, c], 0 w d.

    Dopuszczalne a == b (zbiór "otwarty" z lewej) lub c == d (otwarty z prawej).
    """
    x = np.asarray(x, dtype=float)
    lewa = np.where(x >= b, 1.0, 0.0)
    if b > a:
        m = (x >= a) & (x < b)
        lewa = np.where(m, (x - a) / (b - a), lewa)
    prawa = np.where(x <= c, 1.0, 0.0)
    if d > c:
        m = (x > c) & (x <= d)
        prawa = np.where(m, (d - x) / (d - c), prawa)
    return np.minimum(lewa, prawa)


def gaussmf(x, sigma: float, c: float) -> np.ndarray:
    """Gaussowska funkcja przynależności (parametry jak w MATLAB-ie: [sigma c])."""
    x = np.asarray(x, dtype=float)
    return np.exp(-((x - c) ** 2) / (2.0 * sigma ** 2))


FUNKCJE_PRZYNALEZNOSCI = {"trimf": trimf, "trapmf": trapmf, "gaussmf": gaussmf}


# =============================================================================
# 2. ZBIORY ROZMYTE I ZMIENNE LINGWISTYCZNE
# =============================================================================
@dataclass
class ZbiorRozmyty:
    """Pojedynczy zbiór rozmyty (term lingwistyczny), np. 'umiarkowany mróz'."""

    nazwa: str                      # identyfikator ASCII, np. "umiarkowany_mroz"
    typ: str                        # "trimf" | "trapmf" | "gaussmf"
    parametry: Tuple[float, ...]    # parametry funkcji przynależności
    etykieta: str = ""              # nazwa do wyświetlania (z polskimi znakami)

    def __post_init__(self):
        if self.typ not in FUNKCJE_PRZYNALEZNOSCI:
            raise ValueError(f"Nieznany typ funkcji przynależności: {self.typ}")
        self.parametry = tuple(float(p) for p in self.parametry)
        if self.typ in ("trimf", "trapmf") and list(self.parametry) != sorted(self.parametry):
            raise ValueError(f"Parametry zbioru '{self.nazwa}' muszą być niemalejące: {self.parametry}")
        if not self.etykieta:
            self.etykieta = self.nazwa.replace("_", " ")

    def mu(self, x) -> np.ndarray:
        """Stopień przynależności wartości x (liczba lub tablica) do zbioru."""
        return FUNKCJE_PRZYNALEZNOSCI[self.typ](x, *self.parametry)

    def rdzen(self) -> Tuple[float, float]:
        """Przedział, na którym przynależność = 1 (rdzeń zbioru)."""
        p = self.parametry
        if self.typ == "trimf":
            return (p[1], p[1])
        if self.typ == "trapmf":
            return (p[1], p[2])
        return (p[1], p[1])


@dataclass
class ZmiennaLingwistyczna:
    """Zmienna lingwistyczna: nazwa, jednostka, zakres (uniwersum) i zbiory rozmyte."""

    nazwa: str                          # identyfikator ASCII, np. "temperatura"
    jednostka: str                      # np. "°C"
    zakres: Tuple[float, float]         # uniwersum [min, max]
    zbiory: List[ZbiorRozmyty]
    etykieta: str = ""                  # np. "Temperatura nawierzchni T_n"
    opis: str = ""                      # skąd pochodzi pomiar, po co jest zmienna

    def __post_init__(self):
        if not self.etykieta:
            self.etykieta = self.nazwa
        nazwy = [z.nazwa for z in self.zbiory]
        if len(nazwy) != len(set(nazwy)):
            raise ValueError(f"Powtórzone nazwy zbiorów w zmiennej '{self.nazwa}'")

    def zbior(self, nazwa: str) -> ZbiorRozmyty:
        for z in self.zbiory:
            if z.nazwa == nazwa:
                return z
        raise KeyError(f"Zmienna '{self.nazwa}' nie ma zbioru '{nazwa}'. "
                       f"Dostępne: {[z.nazwa for z in self.zbiory]}")

    def indeks(self, nazwa: str) -> int:
        """Numer zbioru (od 1) - potrzebny przy eksporcie do formatu MATLAB .fis."""
        return [z.nazwa for z in self.zbiory].index(nazwa) + 1

    def rozmyj(self, x: float) -> Dict[str, float]:
        """KROK 1: rozmywanie - stopnie przynależności x do wszystkich zbiorów."""
        return {z.nazwa: float(z.mu(x)) for z in self.zbiory}

    def siatka(self, punkty: int = 1001) -> np.ndarray:
        return np.linspace(self.zakres[0], self.zakres[1], punkty)


# =============================================================================
# 3. REGUŁY
# =============================================================================
@dataclass
class Regula:
    """Reguła IF-THEN. Przesłanki łączone operatorem AND.

    Zmienna wejściowa pominięta w przesłankach = "dowolna wartość" (w MATLAB-ie 0).
    """

    przeslanki: Dict[str, str]      # {nazwa_zmiennej: nazwa_zbioru}
    konkluzja: str                  # nazwa zbioru zmiennej wyjściowej
    waga: float = 1.0
    uzasadnienie: str = ""          # semantyczna interpretacja / źródło wiedzy
    numer: int = 0                  # nadawany automatycznie (R1, R2, ...)

    def tekst(self, system: "SystemMamdaniego") -> str:
        czesci = []
        for zm in system.wejscia:
            if zm.nazwa in self.przeslanki:
                czesci.append(f"{zm.etykieta} JEST {zm.zbior(self.przeslanki[zm.nazwa]).etykieta}")
        wyj = system.wyjscie
        return (f"R{self.numer}: JEŚLI " + " I ".join(czesci) +
                f" TO {wyj.etykieta} JEST {wyj.zbior(self.konkluzja).etykieta}")


# =============================================================================
# 4. WYNIK WNIOSKOWANIA (wszystkie kroki pośrednie - do wizualizacji i demo)
# =============================================================================
@dataclass
class WynikWnioskowania:
    wejscia: Dict[str, float]                       # wartości użyte (po przycięciu do zakresu)
    przynaleznosci: Dict[str, Dict[str, float]]     # krok 1: zmienna -> zbiór -> mu
    sily_regul: np.ndarray                          # krok 2: siła odpalenia każdej reguły
    zbiory_regul: np.ndarray                        # krok 3: (liczba reguł, punkty) po implikacji
    zbior_wynikowy: np.ndarray                      # krok 4: po agregacji
    y: np.ndarray                                   # dziedzina zmiennej wyjściowej
    wartosc: float                                  # krok 5: wynik ostry
    poza_zakresem: List[str] = field(default_factory=list)

    def aktywne_reguly(self, prog: float = 1e-9) -> List[Tuple[int, float]]:
        """Lista (indeks reguły, siła) dla reguł o sile > prog, malejąco."""
        idx = np.where(self.sily_regul > prog)[0]
        return sorted(((int(i), float(self.sily_regul[i])) for i in idx),
                      key=lambda t: -t[1])


# =============================================================================
# 5. DEFUZYFIKACJA
# =============================================================================
def defuzyfikuj(y: np.ndarray, mu: np.ndarray, metoda: str = "centroid") -> float:
    """KROK 5: zamiana zbioru rozmytego na liczbę.

    centroid - środek ciężkości (domyślnie; wynik ciągły i "gładki"),
    bisector - punkt dzielący pole pod wykresem na dwie równe części,
    mom/som/lom - średnie/najmniejsze/największe z maksimów (wynik "skokowy").
    """
    mu = np.asarray(mu, dtype=float)
    pole = mu.sum()
    if pole <= 0.0:
        return float("nan")                       # żadna reguła nie zadziałała
    if metoda == "centroid":
        return float((y * mu).sum() / pole)
    if metoda == "bisector":
        skum = np.cumsum(mu)
        return float(y[int(np.searchsorted(skum, pole / 2.0))])
    if metoda in ("mom", "som", "lom"):
        maks = mu.max()
        idx = np.where(np.isclose(mu, maks, rtol=0, atol=1e-12))[0]
        if metoda == "som":
            return float(y[idx[0]])
        if metoda == "lom":
            return float(y[idx[-1]])
        return float(y[idx].mean())
    raise ValueError(f"Nieznana metoda defuzyfikacji: {metoda}")


# =============================================================================
# 6. SYSTEM MAMDANIEGO
# =============================================================================
class SystemMamdaniego:
    """System wnioskowania rozmytego typu Mamdani (wiele wejść, jedno wyjście)."""

    OPERATORY_AND = ("min", "prod")
    IMPLIKACJE = ("min", "prod")
    AGREGACJE = ("max", "sum", "probor")
    DEFUZYFIKACJE = ("centroid", "bisector", "mom", "som", "lom")

    def __init__(self, nazwa: str, wejscia: Sequence[ZmiennaLingwistyczna],
                 wyjscie: ZmiennaLingwistyczna, reguly: Sequence[Regula],
                 operator_and: str = "min", implikacja: str = "min",
                 agregacja: str = "max", defuzyfikacja: str = "centroid",
                 punkty: int = 1001, opis: str = ""):
        self.nazwa = nazwa
        self.opis = opis
        self.wejscia = list(wejscia)
        self.wyjscie = wyjscie
        self.reguly = list(reguly)
        self.operator_and = operator_and
        self.implikacja = implikacja
        self.agregacja = agregacja
        self.defuzyfikacja = defuzyfikacja
        self.punkty = int(punkty)
        self._sprawdz()
        for i, r in enumerate(self.reguly, start=1):
            r.numer = i
        # dziedzina wyjścia i "gotowe" funkcje przynależności konkluzji
        self.y = self.wyjscie.siatka(self.punkty)
        self._mu_wyj = {z.nazwa: z.mu(self.y) for z in self.wyjscie.zbiory}

    # ------------------------------------------------------------------ walidacja
    def _sprawdz(self):
        if self.operator_and not in self.OPERATORY_AND:
            raise ValueError(f"operator_and musi być jednym z {self.OPERATORY_AND}")
        if self.implikacja not in self.IMPLIKACJE:
            raise ValueError(f"implikacja musi być jedną z {self.IMPLIKACJE}")
        if self.agregacja not in self.AGREGACJE:
            raise ValueError(f"agregacja musi być jedną z {self.AGREGACJE}")
        if self.defuzyfikacja not in self.DEFUZYFIKACJE:
            raise ValueError(f"defuzyfikacja musi być jedną z {self.DEFUZYFIKACJE}")
        nazwy_wej = {z.nazwa: z for z in self.wejscia}
        for r in self.reguly:
            if not r.przeslanki:
                raise ValueError("Reguła bez przesłanek")
            for zm, zb in r.przeslanki.items():
                if zm not in nazwy_wej:
                    raise ValueError(f"Reguła odwołuje się do nieznanej zmiennej '{zm}'")
                nazwy_wej[zm].zbior(zb)          # KeyError, jeśli zbiór nie istnieje
            self.wyjscie.zbior(r.konkluzja)
            if not 0.0 <= r.waga <= 1.0:
                raise ValueError("Waga reguły musi należeć do [0, 1]")

    # ------------------------------------------------------------------ pomocnicze
    def zmienna(self, nazwa: str) -> ZmiennaLingwistyczna:
        for z in self.wejscia + [self.wyjscie]:
            if z.nazwa == nazwa:
                return z
        raise KeyError(nazwa)

    def kopia(self, **zmiany) -> "SystemMamdaniego":
        """Kopia systemu z innymi operatorami, np. kopia(defuzyfikacja='mom')."""
        parametry = dict(nazwa=self.nazwa, wejscia=self.wejscia, wyjscie=self.wyjscie,
                         reguly=self.reguly, operator_and=self.operator_and,
                         implikacja=self.implikacja, agregacja=self.agregacja,
                         defuzyfikacja=self.defuzyfikacja, punkty=self.punkty, opis=self.opis)
        parametry.update(zmiany)
        return SystemMamdaniego(**parametry)

    # ------------------------------------------------------------------ wnioskowanie
    def wnioskuj(self, **wartosci: float) -> WynikWnioskowania:
        """Pełne wnioskowanie z zapamiętaniem wszystkich kroków pośrednich."""
        brakujace = [z.nazwa for z in self.wejscia if z.nazwa not in wartosci]
        if brakujace:
            raise ValueError(f"Brak wartości wejściowych: {brakujace}")

        # --- KROK 1: rozmywanie (wejścia spoza zakresu przycinamy, jak MATLAB)
        uzyte, poza, przyn = {}, [], {}
        for zm in self.wejscia:
            x = float(wartosci[zm.nazwa])
            lo, hi = zm.zakres
            if x < lo or x > hi:
                poza.append(zm.nazwa)
                x = min(max(x, lo), hi)
            uzyte[zm.nazwa] = x
            przyn[zm.nazwa] = zm.rozmyj(x)

        # --- KROK 2 i 3: siła odpalenia reguł + implikacja
        sily = np.zeros(len(self.reguly))
        zbiory = np.zeros((len(self.reguly), self.punkty))
        for i, r in enumerate(self.reguly):
            stopnie = [przyn[zm][zb] for zm, zb in r.przeslanki.items()]
            if self.operator_and == "min":
                s = min(stopnie)
            else:
                s = float(np.prod(stopnie))
            s *= r.waga
            sily[i] = s
            mu_k = self._mu_wyj[r.konkluzja]
            zbiory[i] = np.minimum(s, mu_k) if self.implikacja == "min" else s * mu_k

        # --- KROK 4: agregacja
        if self.agregacja == "max":
            wynik = zbiory.max(axis=0)
        elif self.agregacja == "sum":          # zwykła suma (jak "sum" w MATLAB-ie)
            wynik = zbiory.sum(axis=0)
        else:  # probor: a + b - a*b (suma probabilistyczna)
            wynik = np.zeros(self.punkty)
            for z in zbiory:
                wynik = wynik + z - wynik * z

        # --- KROK 5: defuzyfikacja
        wartosc = defuzyfikuj(self.y, wynik, self.defuzyfikacja)
        return WynikWnioskowania(uzyte, przyn, sily, zbiory, wynik, self.y, wartosc, poza)

    def oblicz(self, **wartosci: float) -> float:
        """Sam wynik ostry (np. dawka w g/m²)."""
        return self.wnioskuj(**wartosci).wartosc

    def oblicz_siatke(self, nazwa_x: str, wart_x: Sequence[float], nazwa_y: str,
                      wart_y: Sequence[float], stale: Dict[str, float]) -> np.ndarray:
        """Wyjście na siatce dwóch wejść (trzecie stałe) - do powierzchni 3D."""
        Z = np.zeros((len(wart_y), len(wart_x)))
        for i, vy in enumerate(wart_y):
            for j, vx in enumerate(wart_x):
                arg = dict(stale)
                arg[nazwa_x], arg[nazwa_y] = vx, vy
                Z[i, j] = self.oblicz(**arg)
        return Z

    # ------------------------------------------------------------------ opis
    def tekst_regul(self) -> List[str]:
        return [r.tekst(self) for r in self.reguly]

    def tabela_parametrow(self) -> List[Dict[str, object]]:
        """Wiersze tabeli parametrów funkcji przynależności (do CSV / slajdów)."""
        wiersze = []
        for rola, zmienne in (("wejście", self.wejscia), ("wyjście", [self.wyjscie])):
            for zm in zmienne:
                for z in zm.zbiory:
                    wiersze.append({
                        "rola": rola,
                        "zmienna": zm.etykieta,
                        "jednostka": zm.jednostka,
                        "zakres": f"[{zm.zakres[0]:g}, {zm.zakres[1]:g}]",
                        "zbiór": z.etykieta,
                        "typ MF": z.typ,
                        "parametry": "[" + " ".join(f"{p:g}" for p in z.parametry) + "]",
                    })
        return wiersze

    def __repr__(self):
        return (f"SystemMamdaniego('{self.nazwa}', wejścia={[z.nazwa for z in self.wejscia]}, "
                f"wyjście='{self.wyjscie.nazwa}', reguł={len(self.reguly)}, "
                f"AND={self.operator_and}, implikacja={self.implikacja}, "
                f"agregacja={self.agregacja}, defuzyfikacja={self.defuzyfikacja})")
