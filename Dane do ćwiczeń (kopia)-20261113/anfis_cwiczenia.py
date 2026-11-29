# -*- coding: utf-8 -*-
"""
ANFIS – Część II (podział na zbiory train / check / test)
Rozwiązanie ćwiczeń 4.1, 4.2, 4.3 w Pythonie (odpowiednik Fuzzy Logic Toolbox).

Wymagane biblioteki:  numpy, pandas, matplotlib
    pip install numpy pandas matplotlib

Uruchomienie: wrzuć ten plik do folderu "Dane do ćwiczeń" (tam gdzie są podfoldery
'kucie matrycowe', 'krzywe-umocnienia', 'uberki') i uruchom:
    python anfis_cwiczenia.py            # wszystkie ćwiczenia
    python anfis_cwiczenia.py 4.1        # tylko wybrane ćwiczenie (4.1 / 4.2 / 4.3)

Wyniki trafiają do podfolderu 'wyniki_anfis':
    - tabele błędów (CSV + wypisane na ekranie),
    - wykresy Surface (PNG) dla każdego modelu,
    - krzywe uczenia (błąd train/check w kolejnych epokach).

Implementacja odwzorowuje algorytm MATLAB-a:
    - model Sugeno, MF typu gaussmf, iloczyn (prod) jako AND,
    - GRID partitioning (jak genfis1 / genfis z GridPartition),
    - Subtractive Clustering (jak subclust / genfis2: range of influence, squash factor,
      accept ratio, reject ratio),
    - uczenie hybrydowe: parametry konkluzji metodą najmniejszych kwadratów (LSE),
      parametry MF metodą gradientową z adaptacyjnym krokiem (initial step 0.01,
      +10% po 4 spadkach błędu z rzędu, -10% po 2 oscylacjach),
    - zwracany jest model z epoki o najmniejszym błędzie walidacyjnym (check),
      tak jak chkFIS w MATLAB-ie.
Błędy liczone są jako RMSE (tak jak w neuroFuzzyDesigner).
Liczby nie będą identyczne jak w MATLAB-ie (inny generator losowy przy podziale
danych, drobne różnice numeryczne), ale trendy i wnioski powinny być takie same.
"""

import os
import sys
import itertools
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "wyniki_anfis")
SEED = 0          # odpowiednik rng(0)
EPOCHS = 100


# =============================================================================
#  MODEL ANFIS (Sugeno)
# =============================================================================
class ANFIS:
    """
    centers[i], sigmas[i] – parametry MF gaussmf dla wejścia i (tablice długości M_i)
    rules – macierz R x n: indeks MF każdego wejścia w danej regule
    out_type – 'constant' albo 'linear'
    """

    def __init__(self, centers, sigmas, rules, out_type="linear", names=None):
        self.centers = [np.asarray(c, float).copy() for c in centers]
        self.sigmas = [np.asarray(s, float).copy() for s in sigmas]
        self.rules = np.asarray(rules, int)
        self.out_type = out_type
        self.n_in = len(centers)
        self.n_rules = self.rules.shape[0]
        k = self.n_in + 1 if out_type == "linear" else 1
        self.conseq = np.zeros((self.n_rules, k))
        self.names = names or [f"x{i+1}" for i in range(self.n_in)]

    # ---------- inicjalizacja: GRID ----------
    @classmethod
    def grid(cls, X, n_mfs, out_type="constant", names=None):
        centers, sigmas = [], []
        for i, m in enumerate(n_mfs):
            lo, hi = X[:, i].min(), X[:, i].max()
            c = np.linspace(lo, hi, m)
            # sąsiednie MF przecinają się na poziomie 0.5 (jak w genfis1)
            width = (hi - lo) / (m - 1) if m > 1 else (hi - lo)
            s = max(width / (2 * np.sqrt(2 * np.log(2))), 1e-6)
            centers.append(c)
            sigmas.append(np.full(m, s))
        rules = np.array(list(itertools.product(*[range(m) for m in n_mfs])))
        return cls(centers, sigmas, rules, out_type, names)

    # ---------- inicjalizacja: SUBTRACTIVE CLUSTERING ----------
    @classmethod
    def cluster(cls, X, y, radius=0.5, squash=1.25, accept=0.5, reject=0.15,
                out_type="linear", names=None):
        data = np.column_stack([X, y])
        lo, hi = data.min(0), data.max(0)
        rng_ = np.where(hi - lo == 0, 1, hi - lo)
        Z = (data - lo) / rng_                      # normalizacja do [0,1]
        ra, rb = radius, radius * squash
        alpha, beta = 4.0 / ra ** 2, 4.0 / rb ** 2
        D2 = ((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1)
        P = np.exp(-alpha * D2).sum(1)              # potencjał każdego punktu
        P1 = P.max()
        chosen = []
        while True:
            k = int(np.argmax(P))
            Pk = P[k]
            if Pk <= 0:
                break
            if Pk > accept * P1:
                ok = True
            elif Pk < reject * P1:
                break
            else:
                dmin = min(np.sqrt(((Z[k] - Z[j]) ** 2).sum()) for j in chosen) if chosen else np.inf
                ok = dmin / ra + Pk / P1 >= 1
                if not ok:
                    P[k] = 0
                    continue
            chosen.append(k)
            P = P - Pk * np.exp(-beta * ((Z - Z[k]) ** 2).sum(1))
            P[P < 0] = 0
        C = data[chosen, :X.shape[1]]               # centra klastrów (wejścia)
        sig = radius * rng_[:X.shape[1]] / np.sqrt(8.0)
        R = len(chosen)
        centers = [C[:, i] for i in range(X.shape[1])]
        sigmas = [np.full(R, max(sig[i], 1e-6)) for i in range(X.shape[1])]
        rules = np.tile(np.arange(R)[:, None], (1, X.shape[1]))  # każda reguła ma własne MF
        return cls(centers, sigmas, rules, out_type, names)

    # ---------- obliczenia ----------
    def _firing(self, X):
        logw = np.zeros((X.shape[0], self.n_rules))
        for i in range(self.n_in):
            c, s = self.centers[i], self.sigmas[i]
            logmu = -((X[:, [i]] - c) ** 2) / (2 * s ** 2)          # N x M_i
            logw += logmu[:, self.rules[:, i]]
        logw -= logw.max(1, keepdims=True)                           # stabilność numeryczna
        w = np.exp(logw)
        return w / w.sum(1, keepdims=True)                           # wagi znormalizowane

    def _design(self, X, wbar):
        if self.out_type == "constant":
            return wbar
        Xe = np.column_stack([X, np.ones(len(X))])                   # [x1..xn, 1]
        return (wbar[:, :, None] * Xe[:, None, :]).reshape(len(X), -1)

    def _rule_out(self, X):
        if self.out_type == "constant":
            return np.tile(self.conseq[:, 0], (len(X), 1))
        Xe = np.column_stack([X, np.ones(len(X))])
        return Xe @ self.conseq.T                                    # N x R

    def predict(self, X):
        wbar = self._firing(X)
        return (wbar * self._rule_out(X)).sum(1)

    def _lse(self, X, y):
        A = self._design(X, self._firing(X))
        theta, *_ = np.linalg.lstsq(A, y, rcond=None)
        self.conseq = theta.reshape(self.n_rules, -1)

    def _grad(self, X, y):
        wbar = self._firing(X)
        f = self._rule_out(X)
        yhat = (wbar * f).sum(1)
        dEdy = 2 * (yhat - y)
        G = dEdy[:, None] * wbar * (f - yhat[:, None])               # dE/dlog(w_r)
        gc, gs = [], []
        for i in range(self.n_in):
            c, s = self.centers[i], self.sigmas[i]
            onehot = np.zeros((self.n_rules, len(c)))
            onehot[np.arange(self.n_rules), self.rules[:, i]] = 1
            H = G @ onehot                                           # N x M_i
            d = X[:, [i]] - c
            gc.append((H * d / s ** 2).sum(0))
            gs.append((H * d ** 2 / s ** 3).sum(0))
        return gc, gs

    def _get_state(self):
        return ([c.copy() for c in self.centers], [s.copy() for s in self.sigmas], self.conseq.copy())

    def _set_state(self, st):
        self.centers = [c.copy() for c in st[0]]
        self.sigmas = [s.copy() for s in st[1]]
        self.conseq = st[2].copy()

    # ---------- uczenie hybrydowe ----------
    def fit(self, Xtr, ytr, Xchk=None, ychk=None, epochs=100, step=0.01,
            step_dec=0.9, step_inc=1.1):
        self.hist_trn, self.hist_chk = [], []
        best, best_err, self.best_epoch = None, np.inf, 0
        for ep in range(1, epochs + 1):
            self._lse(Xtr, ytr)                                      # krok w przód: LSE
            e_trn = rmse(ytr, self.predict(Xtr))
            self.hist_trn.append(e_trn)
            if Xchk is not None:
                e_chk = rmse(ychk, self.predict(Xchk))
                self.hist_chk.append(e_chk)
                if e_chk < best_err:
                    best_err, best, self.best_epoch = e_chk, self._get_state(), ep
            # krok wstecz: gradient po parametrach MF (znormalizowany, jak w MATLAB)
            gc, gs = self._grad(Xtr, ytr)
            gnorm = np.sqrt(sum((g ** 2).sum() for g in gc + gs))
            if gnorm > 0:
                for i in range(self.n_in):
                    self.centers[i] -= step * gc[i] / gnorm
                    self.sigmas[i] = np.maximum(self.sigmas[i] - step * gs[i] / gnorm, 1e-6)
            # adaptacja kroku
            h = self.hist_trn
            if len(h) >= 5 and all(h[-k] < h[-k - 1] for k in range(1, 5)):
                step *= step_inc
            if len(h) >= 5:
                d = np.sign(np.diff(h[-5:]))
                if np.all(d[1:] * d[:-1] < 0):
                    step *= step_dec
        if best is not None:
            self._set_state(best)                                    # model z minimum błędu check
        return self


def rmse(y, yhat):
    return float(np.sqrt(np.mean((np.asarray(y) - np.asarray(yhat)) ** 2)))


def split_70_15_15(data, seed=SEED):
    """Odpowiednik kodu z instrukcji: tasowanie + podział 70/15/15."""
    rng = np.random.default_rng(seed)
    data = data[rng.permutation(len(data))]
    n = len(data)
    a, b = int(round(0.7 * n)), int(round(0.85 * n))
    return data[:a], data[a:b], data[b:]


def evaluate(model, trn, chk, tst):
    X = lambda d: d[:, :-1]
    Y = lambda d: d[:, -1]
    model.fit(X(trn), Y(trn), X(chk), Y(chk), epochs=EPOCHS)
    return {
        "Liczba reguł": model.n_rules,
        "Najlepsza epoka": model.best_epoch,
        "Error train": rmse(Y(trn), model.predict(X(trn))),
        "Error check": rmse(Y(chk), model.predict(X(chk))),
        "Error test": rmse(Y(tst), model.predict(X(tst))),
    }


def diagnoza(r):
    """Automatyczna interpretacja wg Tab. 1 z instrukcji."""
    tr, ch, te = r["Error train"], r["Error check"], r["Error test"]
    ratio = te / tr if tr > 0 else np.inf
    if ratio >= 2:
        return f"przeuczenie (test {ratio:.1f}x train)"
    if ratio > 1.3:
        return f"lekkie przeuczenie (test {ratio:.1f}x train)"
    if ratio < 0.8:
        return "train > test (możliwe niedouczenie / łatwy zbiór testowy)"
    return "train ≈ check ≈ test – dobra generalizacja"


# =============================================================================
#  WYKRESY
# =============================================================================
def plot_learning(model, title, fname):
    plt.figure(figsize=(6, 4))
    plt.plot(model.hist_trn, label="train")
    if model.hist_chk:
        plt.plot(model.hist_chk, label="check")
        plt.axvline(model.best_epoch - 1, ls="--", c="gray", lw=0.8, label="min check")
    plt.xlabel("epoka"); plt.ylabel("RMSE"); plt.title(title, fontsize=9)
    plt.legend(); plt.tight_layout()
    plt.savefig(fname, dpi=110); plt.close()


def plot_surfaces(model, data, names, title, fname, pairs=None, fixed=None, n=30):
    """Surface dla par wejść; pozostałe wejścia ustalone na medianie (lub wartości z 'fixed')."""
    X = data[:, :-1]
    if pairs is None:
        pairs = list(itertools.combinations(range(X.shape[1]), 2))
    base = np.median(X, 0)
    if fixed:
        for k, v in fixed.items():
            base[k] = v
    cols = min(3, len(pairs)); rows = int(np.ceil(len(pairs) / cols))
    fig = plt.figure(figsize=(5 * cols, 4.2 * rows))
    for p, (i, j) in enumerate(pairs):
        ax = fig.add_subplot(rows, cols, p + 1, projection="3d")
        gi = np.linspace(X[:, i].min(), X[:, i].max(), n)
        gj = np.linspace(X[:, j].min(), X[:, j].max(), n)
        A, B = np.meshgrid(gi, gj)
        Q = np.tile(base, (A.size, 1))
        Q[:, i], Q[:, j] = A.ravel(), B.ravel()
        Z = model.predict(Q).reshape(A.shape)
        ax.plot_surface(A, B, Z, cmap="viridis", edgecolor="none", alpha=0.9)
        ax.set_xlabel(names[i], fontsize=8); ax.set_ylabel(names[j], fontsize=8)
        ax.set_zlabel(names[-1], fontsize=8); ax.tick_params(labelsize=6)
    fig.suptitle(title, fontsize=10)
    fig.tight_layout(); fig.savefig(fname, dpi=110); plt.close(fig)


def save_table(rows, name, title):
    df = pd.DataFrame(rows)
    df["Diagnoza"] = [diagnoza(r) for r in rows]
    path = os.path.join(OUT, name + ".csv")
    df.to_csv(path, index=False, sep=";", decimal=",", encoding="utf-8-sig")
    print("\n" + "=" * 100 + f"\n{title}\n" + "=" * 100)
    with pd.option_context("display.width", 200, "display.max_columns", 20,
                           "display.float_format", "{:.4f}".format):
        print(df.to_string(index=False))
    print(f"-> zapisano: {path}")
    best = df.loc[df["Error test"].idxmin()]
    print(f"Najniższy błąd testowy: {best.iloc[0]}  (test RMSE = {best['Error test']:.4f})")
    return df


def slug(s):
    return "".join(ch if ch.isalnum() else "_" for ch in s).strip("_")


# =============================================================================
#  4.1 KUCIE MATRYCOWE
# =============================================================================
def cw_4_1():
    names = ["Liczba odkuwek", "Temperatura", "Nacisk [MPa]", "Droga tarcia", "Zużycie [mm]"]
    data = np.loadtxt(os.path.join(BASE, "kucie matrycowe", "doANFIS.txt"))
    trn, chk, tst = split_70_15_15(data)
    print(f"\n[4.1] Kucie matrycowe: {len(data)} rekordów -> train {len(trn)}, check {len(chk)}, test {len(tst)}")
    Xtr, ytr = trn[:, :-1], trn[:, -1]
    d = os.path.join(OUT, "4_1_kucie"); os.makedirs(d, exist_ok=True)

    variants = []
    for mfs in ([3, 3, 3, 3], [2, 2, 2, 2]):
        for otype in ("constant", "linear"):
            lab = f"GRID {''.join(map(str, mfs))} gaussmf {otype}"
            variants.append((lab, lambda m=mfs, o=otype: ANFIS.grid(Xtr, m, o, names)))
    for ra, sq, acc, rej in [(0.8, 2, 0.5, 0.15), (1.0, 1.25, 0.5, 0.15), (0.7, 1.5, 0.6, 0.4)]:
        lab = f"CLUSTER r={ra} sq={sq} acc={acc} rej={rej}"
        variants.append((lab, lambda a=ra, b=sq, c=acc, e=rej:
                         ANFIS.cluster(Xtr, ytr, a, b, c, e, "linear", names)))

    rows = []
    for lab, make in variants:
        m = make()
        r = {"Wariant": lab, **evaluate(m, trn, chk, tst)}
        rows.append(r)
        plot_learning(m, f"4.1 {lab}", os.path.join(d, f"uczenie_{slug(lab)}.png"))
        plot_surfaces(m, data, names, f"4.1 Kucie – Surface – {lab}\n(pozostałe wejścia = mediana)",
                      os.path.join(d, f"surface_{slug(lab)}.png"))
    save_table(rows, "4_1_kucie_tabela_bledow", "4.1 KUCIE MATRYCOWE – tabela błędów (RMSE)")


# =============================================================================
#  4.2 KRZYWE UMOCNIENIA
# =============================================================================
def cw_4_2():
    names = ["Temperatura [°C]", "Prędkość odkształcenia [1/s]", "Odkształcenie", "Naprężenie [MPa]"]
    folder = os.path.join(BASE, "krzywe-umocnienia")
    d = os.path.join(OUT, "4_2_krzywe"); os.makedirs(d, exist_ok=True)
    rows = []
    # dane są już podzielone na train / chck / test – dwa warianty podziału (1_ i 2_)
    for zestaw in ("1", "2"):
        ld = lambda s: np.loadtxt(os.path.join(folder, f"{zestaw}_df_{s}.csv"), delimiter=",")
        trn, chk, tst = ld("train"), ld("chck"), ld("test")
        allD = np.vstack([trn, chk, tst])
        print(f"\n[4.2] Krzywe umocnienia – zestaw {zestaw}: train {len(trn)}, check {len(chk)}, test {len(tst)}")
        # 3 wejścia -> "3333" z instrukcji odpowiada tu 3 MF na każde wejście (333)
        for otype in ("constant", "linear"):
            lab = f"Zestaw {zestaw}: GRID 333 gaussmf {otype}"
            m = ANFIS.grid(trn[:, :-1], [3, 3, 3], otype, names)
            r = {"Wariant": lab, **evaluate(m, trn, chk, tst)}
            rows.append(r)
            s = slug(lab)
            plot_learning(m, f"4.2 {lab}", os.path.join(d, f"uczenie_{s}.png"))
            plot_krzywe(m, allD, names, lab, d, s)
    save_table(rows, "4_2_krzywe_tabela_bledow", "4.2 KRZYWE UMOCNIENIA – tabela błędów (RMSE)")


def plot_krzywe(m, data, names, lab, d, s):
    # Rys. 3: T = 1000, prędkość = 10 -> krzywa naprężenie(odkształcenie) + punkty pomiarowe
    eps = np.linspace(data[:, 2].min(), data[:, 2].max(), 100)
    plt.figure(figsize=(6, 4))
    for T in (900, 1000, 1100):
        Q = np.column_stack([np.full_like(eps, T), np.full_like(eps, 10.0), eps])
        plt.plot(eps, m.predict(Q), label=f"model T={T}")
        sel = (data[:, 0] == T) & (data[:, 1] == 10)
        plt.scatter(data[sel, 2], data[sel, 3], s=12)
    plt.xlabel(names[2]); plt.ylabel(names[3])
    plt.title(f"4.2 {lab}\nprędkość odkształcenia = 10 (punkty = dane)", fontsize=9)
    plt.legend(fontsize=8); plt.tight_layout()
    plt.savefig(os.path.join(d, f"krzywe_rate10_{s}.png"), dpi=110); plt.close()

    # Rys. 4: Surface (temperatura, odkształcenie) dla prędkości 0.01, 1, 10, 100
    fig = plt.figure(figsize=(11, 9))
    Tg = np.linspace(data[:, 0].min(), data[:, 0].max(), 30)
    Eg = np.linspace(data[:, 2].min(), data[:, 2].max(), 30)
    A, B = np.meshgrid(Tg, Eg)
    for k, rate in enumerate((0.01, 1, 10, 100)):
        ax = fig.add_subplot(2, 2, k + 1, projection="3d")
        Q = np.column_stack([A.ravel(), np.full(A.size, rate), B.ravel()])
        Z = m.predict(Q).reshape(A.shape)
        ax.plot_surface(A, B, Z, cmap="viridis", edgecolor="none", alpha=0.85)
        sel = data[:, 1] == rate
        ax.scatter(data[sel, 0], data[sel, 2], data[sel, 3], c="r", s=5)
        ax.set_title(f"{'abcd'[k]}) prędkość odkształcenia = {rate}", fontsize=9)
        ax.set_xlabel("T", fontsize=8); ax.set_ylabel("odkształcenie", fontsize=8)
        ax.set_zlabel("naprężenie", fontsize=8); ax.tick_params(labelsize=6)
    fig.suptitle(f"4.2 {lab} – Surface (czerwone punkty = dane)", fontsize=10)
    fig.tight_layout(); fig.savefig(os.path.join(d, f"surface_{s}.png"), dpi=110); plt.close(fig)


# =============================================================================
#  4.3 UBERKI
# =============================================================================
def cw_4_3():
    names = ["Number_of_Riders", "Number_of_Drivers", "Location_Category",
             "Number_of_Past_Rides", "Expected_Ride_Duration", "Historical_Cost_of_Ride"]
    data = np.loadtxt(os.path.join(BASE, "uberki", "uberki.txt"))
    trn, chk, tst = split_70_15_15(data)
    print(f"\n[4.3] Uberki: {len(data)} rekordów -> train {len(trn)}, check {len(chk)}, test {len(tst)}")
    Xtr, ytr = trn[:, :-1], trn[:, -1]
    d = os.path.join(OUT, "4_3_uberki"); os.makedirs(d, exist_ok=True)

    # Wybrane warianty – przy 5 wejściach GRID szybko "wybucha" (3 MF -> 243 reguły),
    # dlatego testujemy mały GRID i kilka ustawień CLUSTER. Możesz dopisać własne.
    variants = [
        ("GRID 22222 gaussmf constant", lambda: ANFIS.grid(Xtr, [2] * 5, "constant", names)),
        ("GRID 22222 gaussmf linear",   lambda: ANFIS.grid(Xtr, [2] * 5, "linear", names)),
    ]
    for ra, sq, acc, rej in [(0.5, 1.25, 0.5, 0.15), (0.7, 1.25, 0.5, 0.15),
                             (0.9, 1.25, 0.5, 0.15), (1.0, 1.5, 0.6, 0.4)]:
        lab = f"CLUSTER r={ra} sq={sq} acc={acc} rej={rej}"
        variants.append((lab, lambda a=ra, b=sq, c=acc, e=rej:
                         ANFIS.cluster(Xtr, ytr, a, b, c, e, "linear", names)))

    rows = []
    for lab, make in variants:
        m = make()
        r = {"Wariant": lab, **evaluate(m, trn, chk, tst)}
        rows.append(r)
        plot_learning(m, f"4.3 {lab}", os.path.join(d, f"uczenie_{slug(lab)}.png"))
        # najciekawsze pary: czas przejazdu z pozostałymi zmiennymi
        plot_surfaces(m, data, names, f"4.3 Uberki – Surface – {lab}\n(pozostałe wejścia = mediana)",
                      os.path.join(d, f"surface_{slug(lab)}.png"),
                      pairs=[(4, 0), (4, 1), (4, 2), (4, 3), (0, 1), (2, 3)])
    save_table(rows, "4_3_uberki_tabela_bledow", "4.3 UBERKI – tabela błędów (RMSE)")


# =============================================================================
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    wybor = sys.argv[1:] or ["4.1", "4.2", "4.3"]
    zadania = {"4.1": cw_4_1, "4.2": cw_4_2, "4.3": cw_4_3}
    for z in wybor:
        zadania[z]()
    print(f"\nGotowe. Wszystkie wyniki w folderze: {OUT}")
