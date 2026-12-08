"""Power Load Sharing (PLS) - proporcionalna raspodela aktivne snage.

Cista logika, bez GUI-ja, da bi se lako testirala.
"""
from __future__ import annotations

from dataclasses import dataclass, field

EPS = 1e-9

STATUS_RUNNING = "RADI"
STATUS_STANDBY = "STANDBY"
STATUS_OFF = "ISKLJUČEN"


@dataclass
class Generator:
    name: str
    p_min: float            # minimalna aktivna snaga [kW]
    p_max: float            # maksimalna aktivna snaga [kW]
    online: bool = True     # radno stanje (uključen / isključen)
    available: float | None = None  # raspoloživi kapacitet [kW], default = p_max

    @property
    def capacity(self) -> float:
        """Stvarno raspoloživi kapacitet; 0 ako je generator isključen."""
        if not self.online:
            return 0.0
        avail = self.p_max if self.available is None else self.available
        return max(0.0, min(self.p_max, avail))

    @property
    def effective_p_min(self) -> float:
        return min(self.p_min, self.capacity)


@dataclass
class GeneratorResult:
    name: str
    power: float
    capacity: float
    p_min: float
    p_max: float
    status: str

    @property
    def utilization(self) -> float:
        """Iskorišćenje u procentima u odnosu na raspoloživi kapacitet."""
        return 100.0 * self.power / self.capacity if self.capacity > EPS else 0.0


@dataclass
class PLSResult:
    load: float
    generators: list[GeneratorResult]
    warnings: list[str] = field(default_factory=list)

    @property
    def production(self) -> float:
        return sum(g.power for g in self.generators)

    @property
    def balance(self) -> float:
        """Proizvodnja - potrošnja (negativno = nedostatak)."""
        return self.production - self.load

    @property
    def shortage(self) -> float:
        return max(0.0, self.load - self.production)

    @property
    def surplus(self) -> float:
        return max(0.0, self.production - self.load)


def distribute_load(load: float, generators: list[Generator]) -> PLSResult:
    """Raspodeljuje `load` [kW] na generatore proporcionalno raspoloživom kapacitetu,
    uz poštovanje P_min / P_max ograničenja svakog generatora."""
    load = max(0.0, float(load))
    warnings: list[str] = []
    power = {g.name: 0.0 for g in generators}
    standby: set[str] = set()

    active = [g for g in generators if g.capacity > EPS]
    total_cap = sum(g.capacity for g in active)

    if not active:
        if load > EPS:
            warnings.append("Nijedan generator nije raspoloživ.")
    elif load <= EPS:
        standby.update(g.name for g in active)
    elif load >= total_cap - EPS:
        # Svi na maksimumu, ostatak je nedostatak.
        for g in active:
            power[g.name] = g.capacity
        if load > total_cap + EPS:
            warnings.append(
                f"Opterećenje ({load:.0f} kW) premašuje ukupni raspoloživi kapacitet "
                f"({total_cap:.0f} kW)."
            )
    else:
        # Ako je opterećenje manje od zbira minimuma, najmanji generatori idu u standby.
        while len(active) > 1 and sum(g.effective_p_min for g in active) > load + EPS:
            smallest = min(active, key=lambda g: g.capacity)
            active.remove(smallest)
            standby.add(smallest.name)
            warnings.append(
                f"{smallest.name} je u standby režimu (opterećenje je ispod zbira P_min)."
            )

        # Proporcionalna raspodela + iterativno "klemovanje" na granice.
        fixed: dict[str, float] = {}
        free = list(active)
        while free:
            remaining = load - sum(fixed.values())
            cap_free = sum(g.capacity for g in free)
            share = {g.name: remaining * g.capacity / cap_free for g in free}

            low = [g for g in free if share[g.name] < g.effective_p_min - EPS]
            if low:
                for g in low:
                    fixed[g.name] = g.effective_p_min
                free = [g for g in free if g not in low]
                continue

            high = [g for g in free if share[g.name] > g.capacity + EPS]
            if high:
                for g in high:
                    fixed[g.name] = g.capacity
                free = [g for g in free if g not in high]
                continue

            fixed.update(share)
            free = []

        power.update(fixed)
        if sum(power.values()) > load + EPS:
            warnings.append(
                "Proizvodnja je veća od opterećenja jer generator ne može ispod svog P_min."
            )

    results = []
    for g in generators:
        if not g.online:
            status = STATUS_OFF
        elif g.name in standby or power[g.name] <= EPS:
            status = STATUS_STANDBY
        else:
            status = STATUS_RUNNING
        results.append(
            GeneratorResult(g.name, power[g.name], g.capacity, g.p_min, g.p_max, status)
        )
    return PLSResult(load, results, warnings)
