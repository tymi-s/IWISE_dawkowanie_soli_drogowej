# -*- coding: utf-8 -*-
"""Wspólny styl wykresów (paleta sprawdzona pod kątem daltonizmu, cienkie linie, jasna siatka)."""
from __future__ import annotations

import matplotlib
from matplotlib.colors import LinearSegmentedColormap

# Paleta kategorialna - zawsze w tej kolejności (nie mieszać między wykresami)
KOLORY = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TUSZ = "#191919"          # tekst główny
TUSZ_2 = "#666666"        # osie, opisy, legenda
SIATKA = "#e7e7e7"
OS = "#c2c2c2"
SZARY_TLO = "#efefef"
SZARY_REF = "#8a8a8a"     # linie odniesienia (fizyka, progi)

# Skala sekwencyjna (jeden odcień, jasny -> ciemny) - do powierzchni i map ciepła
NIEBIESKI_RAMP = ["#cce3fd", "#b6d5f8", "#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced",
                  "#257de0", "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"]
CMAP_DAWKA = LinearSegmentedColormap.from_list("dawka", NIEBIESKI_RAMP)

# Kolory strategii (stałe w całym projekcie)
KOLOR_STRATEGII = {"FIS": KOLORY[0], "Tabela ostra": KOLORY[1], "Stała dawka": KOLORY[2]}


def ustaw_styl():
    matplotlib.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10.5,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.titlecolor": TUSZ,
        "axes.labelcolor": TUSZ_2,
        "axes.edgecolor": OS,
        "axes.linewidth": 0.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": SIATKA,
        "grid.linewidth": 0.8,
        "grid.linestyle": "-",
        "xtick.color": TUSZ_2,
        "ytick.color": TUSZ_2,
        "legend.frameon": False,
        "legend.fontsize": 9.5,
        "figure.dpi": 100,
        "savefig.dpi": 200,
        "savefig.bbox": "tight",
        "savefig.facecolor": "white",
        "lines.linewidth": 2.0,
        "lines.solid_capstyle": "round",
    })
