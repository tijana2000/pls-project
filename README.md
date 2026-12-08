# Power Load Sharing (PLS)

Projekat iz predmeta **Napredni infrastrukturni sistemi**: aplikacija za proporcionalnu raspodelu
aktivne snage između više generatora u mikromreži AI Data Centre (Python + PySide6 + matplotlib).

## Pokretanje (macOS)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Testovi

```bash
pytest
```

## Algoritam

Za opterećenje `D` i generatore sa raspoloživim kapacitetom `Kap_i`:

```
P_i = D · Kap_i / Σ Kap
```

1. Uzimaju se samo uključeni generatori sa raspoloživim kapacitetom.
2. Ako je `D ≥ Σ Kap`, svi rade na maksimumu, a razlika je prikazana kao **nedostatak snage**.
3. Generator čiji bi udeo bio ispod `P_min` postavlja se na `P_min`, a ostatak se ponovo raspoređuje
   proporcionalno na preostale (iterativno, isto važi i za `P_max`).
4. Ako je `D` manji od zbira svih `P_min`, najmanji generatori prelaze u standby.

## Struktura

| Fajl | Opis |
|---|---|
| `pls_algorithm.py` | Logika raspodele snage (bez GUI-ja) |
| `scenarios.py` | Tri simulaciona scenarija |
| `gui.py` | PySide6 interfejs + matplotlib grafici |
| `main.py` | Pokretanje aplikacije |
| `tests/test_pls.py` | Unit testovi algoritma |

## Scenariji

1. Normalan režim rada
2. Povećanje opterećenja (do preopterećenja)
3. Isključenje jednog generatora (G2) i ponovna raspodela
