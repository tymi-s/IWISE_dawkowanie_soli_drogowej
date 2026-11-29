# Źródła wiedzy i danych

## Wiedza ekspercka (baza reguł i parametry zbiorów)

**[R] Rozporządzenie Ministra Środowiska z dnia 27 października 2005 r. w sprawie rodzajów i warunków stosowania środków, jakie mogą być używane na drogach publicznych oraz ulicach i placach** (Dz.U. 2005 nr 230 poz. 1960), akt obowiązujący.
https://eli.gov.pl/eli/DU/2005/1960/ogl

Główne źródło wiedzy. Załącznik nr 1 podaje dawki NaCl w g/m²:

| czynność | do −2 °C | −3…−6 °C | −7…−10 °C | poniżej −10 °C (mieszaniny NaCl + CaCl₂) |
|---|---|---|---|---|
| zapobieganie śliskości pośniegowej | do 10 | 10–15 | 15–20 | 15–20 |
| zapobieganie gołoledzi / oblodzeniu | do 15 | 15–20 | 20–30 | 15–20 |
| likwidacja gołoledzi / oblodzenia | do 20 | 20–25 | 25–30 | 20–30 |

Z rozporządzenia wzięliśmy: pasma temperatury (rdzenie zbiorów temperatury), wartości dawek (środki zbiorów wyjściowych 8 / 15 / 20 / 27 g/m²), maksimum 30 g/m², zasadę, że poniżej −10 °C stosuje się mieszaniny z CaCl₂, oraz zasadę, że środki chemiczne stosuje się po mechanicznym usunięciu śniegu.
*Wartości odczytano z tekstu Załącznika nr 1 i porównano z Tablicą 2 Wytycznych GDDKiA (2006), która je powtarza. Przed obroną warto otworzyć oryginał PDF pod podanym adresem.*

**[G] GDDKiA, Wytyczne zimowego utrzymania dróg** – załącznik do Zarządzenia nr 18 Generalnego Dyrektora Dróg Krajowych i Autostrad z 30.06.2006, IBDiM, Warszawa 2006.
https://www.archiwum.gddkia.gov.pl/userfiles/articles/z/zarzadzeni_4407/documents/wytyczne_zud.pdf

Definicja gołoledzi: nawierzchnia ma temperaturę ujemną, powietrze od −6 do +1 °C, a wilgotność względna przekracza 85 %. Z niej pochodzi próg 85 % w zbiorach wilgotności. Dalej: zapobieganie lodowicy zaczyna się przy +1 °C, rozsypywarki pracują w zakresie 5–30 g/m², sól zwilżona to 70 % soli i 30 % solanki, a warstw lodu grubszych niż 4 mm nie usuwa się chemicznie.

**[F] FHWA-RD-95-202 (1996), Manual of Practice for an Effective Anti-icing Program** (Ketcham, Minsk, Blackburn, Fleege), U.S. Federal Highway Administration.
https://www.fhwa.dot.gov/publications/research/safety/95202/

NaCl zaczyna wchłaniać wilgoć z powietrza dopiero przy RH ≥ 76 %. Stąd próg 76 % w zbiorach wilgotności i reguła „sucho → nie sypać”. Eutektyka NaCl–woda wynosi ok. 23 % NaCl przy ok. −21 °C. Przy dodatniej, niespadającej temperaturze nawierzchni nie podejmuje się działań. Podręcznik opisuje też zasadę prewencji (anti-icing).

**[M] Missouri DOT, Engineering Policy Guide 133.5 – Operator's Guide for Anti-Icing** (dawki z programu SHRP/FHWA).
https://epg.modot.org/index.php/133.5_Operator%E2%80%99s_Guide_for_Anti-Icing

Służy do porównania z praktyką USA: 100 lb/lane-mile ≈ 7,7 g/m² przy słabym śniegu w pobliżu 0 °C, 200 lb ≈ 15,4 g/m² przy intensywniejszym śniegu.

**[B] Bodnar R.J. (1993), Revised equation and table for determining the freezing point depression of H₂O–NaCl solutions.** Geochimica et Cosmochimica Acta 57(3), 683–684. doi:10.1016/0016-7037(93)90378-A

Równanie c = 1,78·θ − 0,0442·θ² + 0,000557·θ³ (c – % mas. NaCl, θ – obniżenie temperatury zamarzania) jest podstawą modelu fizycznego. Używamy go tylko do oceny poprawności (model_fizyczny.py).

Kontekst (motywacja): w sezonie 2021/2022 na drogach zarządzanych przez GDDKiA zużyto ok. 346 tys. ton soli – https://www.gov.pl/web/gddkia/magazyny-gddkia-wypelnione-sola

## Dane

* `scenariusz_1_noc_gololedz_snieg.csv`, `scenariusz_2_noc_mrozna_sucha.csv`, `scenariusz_3_odwilz_marznacy_deszcz.csv` to **scenariusze syntetyczne** (przebiegi typowe, a nie pomiary). Opracowano je na podstawie definicji zjawisk z Wytycznych GDDKiA: gołoledź z mgły i mżawki, przejście w śnieg, wypromieniowanie, odwilż z marznącym deszczem. W scenariuszu 2 wilgotność wyliczono wzorem Magnusa dla stałego punktu rosy −16 °C (suche powietrze arktyczne).
* `openmeteo_*.csv` (opcjonalnie) to rzeczywiste dane godzinowe z Open-Meteo (https://open-meteo.com, licencja CC BY 4.0) pobrane skryptem `pobierz_dane_meteo.py`. Temperatura nawierzchni jest tam przybliżona temperaturą powierzchni gruntu z modelu pogodowego.
* W docelowym wdrożeniu dane pochodziłyby z drogowych stacji meteorologicznych (czujnik temperatury w jezdni, higrometr, optyczny czujnik opadu) albo z czujników na piaskarce.
