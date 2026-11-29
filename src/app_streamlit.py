# -*- coding: utf-8 -*-
"""
DEMO GRAFICZNE (Streamlit) - interaktywny pokaz działania systemu.

Uruchomienie (z katalogu src):
    streamlit run app_streamlit.py
Aplikacja otworzy się w przeglądarce (domyślnie http://localhost:8501).
"""
from __future__ import annotations

import io
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from analiza import (ramka_scenariuszy, rysuj_baze_regul, rysuj_funkcje_przynaleznosci,  # noqa: E402
                     rysuj_powierzchnie, rysuj_symulacje, rysuj_wnioskowanie)
from decyzja import podejmij_decyzje  # noqa: E402
from model_fizyczny import chroniona_warstwa  # noqa: E402
from model_sol import zbuduj_model  # noqa: E402
from scenariusze_testowe import SCENARIUSZE_TESTOWE  # noqa: E402
from strategie import dawka_tabela_ostra  # noqa: E402
from symulacja import (WYMAGANE_KOLUMNY, lista_scenariuszy, nazwa_scenariusza,  # noqa: E402
                       podsumuj, symuluj, wczytaj_scenariusz)
from wykresy_styl import ustaw_styl  # noqa: E402

st.set_page_config(page_title="FIS – dawkowanie soli drogowej", page_icon="❄️", layout="wide")
ustaw_styl()


# -----------------------------------------------------------------------------
# pomocnicze
# -----------------------------------------------------------------------------
@st.cache_resource
def model_fis():
    return zbuduj_model()


def pokaz_tabele(df: pd.DataFrame):
    """st.dataframe na całą szerokość - zgodnie ze starszymi i nowszymi wersjami Streamlit."""
    try:
        st.dataframe(df, width="stretch", hide_index=True)
    except Exception:
        st.dataframe(df, use_container_width=True, hide_index=True)


def pokaz_wykres(fig):
    st.pyplot(fig)
    plt.close(fig)


def do_png(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()


@st.cache_data(max_entries=60, show_spinner=False)
def png_powierzchni(para: str, t: float, p: float, rh: float) -> bytes:
    m = model_fis()
    T = np.linspace(-15, 5, 41)
    P = np.linspace(0, 5, 41)
    RH = np.linspace(20, 100, 41)
    punkt = {"temperatura": t, "opad": p, "wilgotnosc": rh}
    if para == "temperatura × opad":
        fig, _ = rysuj_powierzchnie("temperatura", T, "opad", P, {"wilgotnosc": rh},
                                    f"Dawka = f(temperatura, opad), RH = {rh:g} %", model=m, punkt=punkt)
    elif para == "temperatura × wilgotność":
        fig, _ = rysuj_powierzchnie("temperatura", T, "wilgotnosc", RH, {"opad": p},
                                    f"Dawka = f(temperatura, wilgotność), opad = {p:g} mm/h",
                                    katy=(28, -60), model=m, punkt=punkt)
    else:
        fig, _ = rysuj_powierzchnie("opad", P, "wilgotnosc", RH, {"temperatura": t},
                                    f"Dawka = f(opad, wilgotność), T_n = {t:g} °C",
                                    katy=(28, -50), model=m, punkt=punkt)
    return do_png(fig)


# -----------------------------------------------------------------------------
# panel boczny: wejścia
# -----------------------------------------------------------------------------
WLASNE = "(własne wartości)"
PRESETY = {WLASNE: None}
PRESETY.update({f"{kod} – {nazwa}": (t, p, rh) for kod, nazwa, t, p, rh, _, _ in SCENARIUSZE_TESTOWE})

for klucz, wartosc in (("T", -4.0), ("P", 0.8), ("RH", 92.0), ("preset", WLASNE)):
    if klucz not in st.session_state:
        st.session_state[klucz] = wartosc


def zastosuj_preset():
    v = PRESETY.get(st.session_state.preset)
    if v:
        st.session_state.T, st.session_state.P, st.session_state.RH = float(v[0]), float(v[1]), float(v[2])


def recznie():
    st.session_state.preset = WLASNE


with st.sidebar:
    st.header("Pomiary ze stacji drogowej")
    st.selectbox("Gotowy scenariusz testowy", list(PRESETY), key="preset", on_change=zastosuj_preset)
    st.slider("Temperatura nawierzchni T_n [°C]", -15.0, 5.0, step=0.1, key="T", on_change=recznie)
    st.slider("Intensywność opadu [mm/h]", 0.0, 5.0, step=0.05, key="P", on_change=recznie)
    st.slider("Wilgotność względna RH [%]", 20.0, 100.0, step=1.0, key="RH", on_change=recznie)
    st.divider()
    st.subheader("Odcinek drogi")
    dlugosc = st.number_input("Długość [km]", min_value=1.0, max_value=500.0, value=10.0, step=1.0)
    szerokosc = st.number_input("Szerokość jezdni [m]", min_value=3.0, max_value=30.0, value=7.0, step=0.5)
    st.caption("1 mm/h opadu ≈ 1 cm świeżego śniegu na godzinę.")

T, P, RH = float(st.session_state.T), float(st.session_state.P), float(st.session_state.RH)
model = model_fis()
wynik = model.wnioskuj(temperatura=T, opad=P, wilgotnosc=RH)
dec = podejmij_decyzje(wynik.wartosc, T, P, RH, dlugosc, szerokosc)

st.title("Rozmyty system dawkowania soli drogowej")
st.caption("FIS typu Mamdani · 3 wejścia · 25 reguł · wiedza: Rozporządzenie MŚ z 27.10.2005 "
           "(Dz.U. nr 230 poz. 1960), Wytyczne ZUD GDDKiA, FHWA Anti-icing Manual")

zakl = st.tabs(["Wnioskowanie", "Powierzchnie sterowania", "Symulacja nocy", "Baza wiedzy",
                "Scenariusze testowe"])

# -----------------------------------------------------------------------------
# 1. wnioskowanie
# -----------------------------------------------------------------------------
with zakl[0]:
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Dawka z FIS", f"{wynik.wartosc:.1f} g/m²")
    k2.metric("Nastawa rozsypywarki", f"{dec.nastawa:.0f} g/m²")
    k3.metric("Sól na odcinek", f"{dec.zuzycie_kg / 1000:.2f} t")
    k4.metric("Tabela ostra (porównanie)", f"{dawka_tabela_ostra(T, P, RH):.0f} g/m²")
    opis = f"**{dec.dzialanie}**"
    if dec.nastawa > 0:
        opis += f" — środek: {dec.srodek}"
        if -10 <= T < 0:
            opis += (f". Dawka utrzyma w stanie ciekłym ok. "
                     f"{float(chroniona_warstwa(dec.nastawa, T)):.2f} mm wody.")
    (st.success if dec.nastawa == 0 else st.info)(opis)
    for u in dec.uwagi:
        st.warning(u)
    if wynik.poza_zakresem:
        st.error(f"Wartości spoza zakresu zostały przycięte: {', '.join(wynik.poza_zakresem)}")

    fig, _ = rysuj_wnioskowanie(T, P, RH, model)
    pokaz_wykres(fig)

    st.subheader("Aktywne reguły")
    pokaz_tabele(pd.DataFrame([{
        "siła reguły": round(s, 3),
        "reguła": model.reguly[i].tekst(model),
        "uzasadnienie / źródło wiedzy": model.reguly[i].uzasadnienie,
    } for i, s in wynik.aktywne_reguly()]))

# -----------------------------------------------------------------------------
# 2. powierzchnie
# -----------------------------------------------------------------------------
with zakl[1]:
    para = st.radio("Para wejść (trzecie wejście = wartość z panelu bocznego)",
                    ["temperatura × opad", "temperatura × wilgotność", "opad × wilgotność"],
                    horizontal=True)
    st.image(png_powierzchni(para, round(T, 1), round(P, 2), round(RH, 0)))
    st.caption("Pomarańczowy punkt = bieżące wartości wejść. Spadek dawki poniżej −10 °C jest zamierzony: "
               "rozporządzenie przewiduje tam mieszaninę NaCl + CaCl₂ w mniejszych dawkach.")

# -----------------------------------------------------------------------------
# 3. symulacja
# -----------------------------------------------------------------------------
with zakl[2]:
    scen = lista_scenariuszy()
    c1, c2, c3 = st.columns([2, 1, 1])
    wybor = c1.selectbox("Scenariusz", list(scen), format_func=nazwa_scenariusza)
    cykl = c2.selectbox("Przejazd piaskarki co", [1, 2, 3], format_func=lambda h: f"{h} h")
    stala = c3.number_input("Stała dawka (porównanie) [g/m²]", 5.0, 30.0, 15.0, step=1.0)
    plik = st.file_uploader("…albo własny plik CSV (kolumny: " + ", ".join(WYMAGANE_KOLUMNY) + ")",
                            type=["csv"])
    try:
        if plik is not None:
            df_wej = wczytaj_scenariusz(io.StringIO(plik.getvalue().decode("utf-8-sig")))
            tytul = f"Symulacja: {plik.name}"
        else:
            df_wej = wczytaj_scenariusz(scen[wybor])
            tytul = f"Symulacja: {nazwa_scenariusza(wybor)}"
        w = symuluj(df_wej, model, cykl_h=cykl, dlugosc_km=dlugosc, szerokosc_m=szerokosc,
                    dawka_stala_g_m2=stala)
        st.subheader("Podsumowanie strategii")
        pokaz_tabele(podsumuj(w))
        pokaz_wykres(rysuj_symulacje(w, tytul, f"odcinek {dlugosc:g} km × {szerokosc:g} m"))
        st.subheader("Przejazdy")
        pokaz_tabele(w[["czas", "T_nawierzchni_C", "opad_mm_h", "wilgotnosc_proc", "opis",
                        "dawka_FIS_ciagla", "nastawa_FIS", "ocena_FIS", "srodek_FIS", "dzialanie_FIS",
                        "nastawa_Tabela ostra", "nastawa_Stała dawka"]])
    except Exception as e:  # błędny plik użytkownika
        st.error(f"Nie udało się wczytać lub przeliczyć scenariusza: {e}")

# -----------------------------------------------------------------------------
# 4. baza wiedzy
# -----------------------------------------------------------------------------
with zakl[3]:
    st.subheader("Zmienne lingwistyczne i funkcje przynależności")
    pokaz_wykres(rysuj_funkcje_przynaleznosci(model))
    pokaz_tabele(pd.DataFrame(model.tabela_parametrow()))
    st.subheader("Baza reguł (tablice relacji)")
    pokaz_wykres(rysuj_baze_regul(model))
    pokaz_tabele(pd.DataFrame([{"nr": f"R{r.numer}", "reguła": r.tekst(model).split(': ', 1)[1],
                                "uzasadnienie / źródło": r.uzasadnienie} for r in model.reguly]))
    st.subheader("Operatory")
    st.markdown("AND = **iloczyn**, implikacja = **iloczyn**, agregacja = **suma**, "
                "defuzyfikacja = **środek ciężkości**. Przy tych operatorach dawka jest średnią ważoną "
                "wartości z tabeli reguł (wagi = siły reguł), więc zmienia się płynnie i monotonicznie.")
    zrodla = Path(__file__).resolve().parent / "dane" / "zrodla.md"
    if zrodla.exists():
        with st.expander("Źródła wiedzy i danych"):
            st.markdown(zrodla.read_text(encoding="utf-8"))

# -----------------------------------------------------------------------------
# 5. scenariusze testowe
# -----------------------------------------------------------------------------
with zakl[4]:
    st.markdown("Reprezentatywne zestawy wejść, wynik FIS i oczekiwany przedział "
                "(z rozporządzenia albo z logiki problemu).")
    pokaz_tabele(ramka_scenariuszy(model))
