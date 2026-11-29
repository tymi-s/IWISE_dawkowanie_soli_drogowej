# Co to jest ten projekt (dla Mikołaja)

## O co chodzi w całym projekcie

Zimą trzeba posypać drogę solą, ale ile soli wsypać, zależy od pogody. Przy lekkim szronie wystarczy mało, a przy śnieżycy trzeba dać dużo. Zbyt mało soli to gołoledź i wypadki. Zbyt dużo to koszty i zanieczyszczenie.

Nasz program dla danych o pogodzie wylicza, ile soli rozsypać, w gramach na metr kwadratowy (g/m²). Robi to metodą **logiki rozmytej** (typ Mamdani). Zamiast ostrych progów typu „poniżej −10 °C sypiemy X”, system korzysta z pojęć takich jak „trochę zimno” albo „bardzo mokro”, które mogą być częściowo prawdziwe naraz.

## Dane wejściowe (co wpisujemy)

Są trzy wejścia, a jedno wyjście:

| Co | Jednostka | Zakres | Uwaga |
|---|---|---|---|
| Temperatura nawierzchni (T_n) | °C | −15 … 5 | temperatura jezdni, nie powietrza |
| Intensywność opadu | mm/h | 0 … 5 | 1 mm/h ≈ 1 cm śniegu na godzinę |
| Wilgotność względna (RH) | % | 20 … 100 | |
| **Wyjście: dawka soli** | g/m² | 0 … 30 | to, co chcemy znać |

## Jak wygląda program (GUI)

Uruchamiamy aplikację (patrz instrukcja z venvem), a w przeglądarce widzimy:

- **Po lewej: suwaki** temperatury, opadu i wilgotności. Można je przesuwać ręcznie. Lista „Gotowy scenariusz testowy” ustawia wszystkie trzy naraz na wartości z gotowych przykładów.
- **Zakładki**:
  - *Wnioskowanie*: główny ekran, tu widać cały proces dla bieżących warunków.
  - *Powierzchnie sterowania*: wykresy 3D, jak dawka zmienia się przy różnych warunkach.
  - *Symulacja nocy*: jak system i stała dawka poradziłyby sobie przez całą noc.
  - *Baza wiedzy*: wszystkie 25 reguł z uzasadnieniami.
  - *Scenariusze testowe*: 10 przykładów z oczekiwanymi wynikami.
- **Na górze zakładki Wnioskowanie**: „Dawka z FIS” (wynik logiki rozmytej), „Nastawa rozsypywarki” (zaokrąglona dawka do wykonania) i porównanie z prostą tabelą progów.

## Pięć kroków Mamdaniego

Każdy krok ma swój fragment na ekranie. Przykład do pokazania: **T_n = −4 °C, opad 0,8 mm/h, RH = 92 %**. Wynik to 15,8 g/m², czyli nastawa 16 g/m².

**Krok 1. Rozmywanie.** Każde wejście zamieniamy na stopnie przynależności do pojęć. Na przykład −4 °C to „umiarkowany mróz” z przynależnością 1,00. Opad 0,8 mm/h to „słaby” z przynależnością 0,83 i „umiarkowany” z 0,17. Wilgotność 92 % to „wysoka” z 1,00.
*Gdzie na ekranie:* trzy górne wykresy w zakładce Wnioskowanie („1. Rozmywanie”). Czerwone kropki pokazują przynależności dla bieżących wartości.

**Krok 2. Ocena reguł.** Każda reguła ma kilka warunków. Jej siła to iloczyn przynależności tych warunków. Na przykład R17 (umiarkowany mróz i słaby opad) ma siłę 1,00 × 0,83 = 0,83. R18 (umiarkowany mróz i umiarkowany opad) ma siłę 0,17.
*Gdzie na ekranie:* tabela „Aktywne reguły” pod wykresami oraz lista po prawej stronie wykresu w zakładce Wnioskowanie.

**Krok 3. Implikacja.** Konkluzja każdej reguły (np. „dawka średnia”) zostaje przeskalowana jej siłą. Mocniejsza reguła ma wyższy szczyt.
*Gdzie na ekranie:* szare krzywe na dolnym wykresie. Wysokość szczytu szarej krzywej to siła reguły.

**Krok 4. Agregacja.** Wszystkie przeskalowane konkluzje sumujemy w jeden kształt.
*Gdzie na ekranie:* niebieska krzywa na dolnym wykresie. To wynik połączenia wszystkich aktywnych reguł.

**Krok 5. Defuzyfikacja.** Z tego kształtu liczymy środek ciężkości, czyli jedną liczbę: dawkę w g/m². Tu wychodzi 15,8 g/m².
*Gdzie na ekranie:* pionowa czarna linia i napis „D = 15,8 g/m²”. Liczba jest też w kafelku „Dawka z FIS”.

**Poza Mamdanim:** zaokrąglenie 15,8 do 16 g/m² i sprawdzenie, czy rozsypywarka to wykona (zakres 5–30 g/m², poniżej 2,5 g/m² nie sypiemy). To robi zwykła logika w pliku `decyzja.py`, a nie logika rozmyta.

## Co mamy do zrobienia przy prezentacji

- Pokazać na żywo przykład z powyższych warunków.
- Wyjaśnić pięć kroków na przykładzie, w kolejności od 1 do 5.
- Omówić, skąd biorą się reguły (przepisy i wytyczne drogowe) i co znaczą trapezy na wykresach.

## Szybkie pytania, na które warto umieć odpowiedzieć

- *Dlaczego logika rozmyta?* Bo progi w przepisach nie są ostre, a system ma działać podobnie jak doświadczony drogowiec.
- *Dlaczego trapezy?* Płaska część odpowiada pasmom z rozporządzenia: w tym zakresie zbiór jest pełny.
- *Dlaczego środek ciężkości?* Uwzględnia wszystkie aktywne reguły, a zmiany wyniku są płynne.
- *Dlaczego tylko NaCl w obliczeniach?* Model fizyczny opisuje solankę NaCl. Poniżej −10 °C program tylko zaleca mieszaninę NaCl + CaCl₂.
