"""Simulacioni scenariji. Svaki scenario je niz koraka (opterećenje + stanje generatora)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    label: str
    load: float                      # ukupno opterećenje [kW]
    online: tuple[bool, ...]         # stanje generatora G1, G2, G3, ...


@dataclass(frozen=True)
class Scenario:
    name: str
    description: str
    steps: tuple[Step, ...]


ALL_ON = (True, True, True)

SCENARIOS: list[Scenario] = [
    Scenario(
        "Normalan režim rada",
        "Opterećenje od 600 kW se proporcionalno raspoređuje na sva tri generatora.",
        (Step("Normalan rad, svi generatori rade", 600, ALL_ON),),
    ),
    Scenario(
        "Povećanje opterećenja",
        "Opterećenje raste korak po korak. Pri 1000 kW svi su na maksimumu, a pri 1100 kW "
        "pojavljuje se nedostatak snage.",
        (
            Step("Početno opterećenje", 600, ALL_ON),
            Step("Opterećenje raste", 800, ALL_ON),
            Step("Opterećenje raste dalje", 950, ALL_ON),
            Step("Maksimalni kapacitet", 1000, ALL_ON),
            Step("Preopterećenje, nedostatak snage", 1100, ALL_ON),
        ),
    ),
    Scenario(
        "Isključenje jednog generatora",
        "G2 ispada iz pogona, pa G1 i G3 preuzimaju njegov deo opterećenja u skladu sa "
        "svojim raspoloživim kapacitetima.",
        (
            Step("Normalan rad", 600, ALL_ON),
            Step("G2 se isključuje, ponovna raspodela", 600, (True, False, True)),
            Step("G2 isključen, opterećenje raste", 650, (True, False, True)),
            Step("G2 isključen, preopterećenje", 800, (True, False, True)),
        ),
    ),
]
