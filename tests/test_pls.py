import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import pytest
from pls_algorithm import Generator, distribute_load


def gens():
    return [Generator("G1", 100, 400), Generator("G2", 50, 300), Generator("G3", 50, 300)]


def powers(res):
    return [round(g.power, 6) for g in res.generators]


def test_proportional_example_from_spec():
    r = distribute_load(600, gens())
    assert powers(r) == [240, 180, 180]
    assert r.shortage == 0 and r.balance == pytest.approx(0)
    assert all(g.utilization == pytest.approx(60) for g in r.generators)


def test_overload_gives_shortage():
    r = distribute_load(1100, gens())
    assert powers(r) == [400, 300, 300]
    assert r.shortage == pytest.approx(100)


def test_generator_off_redistributes():
    g = gens(); g[1].online = False
    r = distribute_load(600, g)
    assert powers(r) == [pytest.approx(342.857142, abs=1e-3), 0, pytest.approx(257.142857, abs=1e-3)]
    assert r.production == pytest.approx(600)


def test_generator_off_and_overload():
    g = gens(); g[1].online = False
    r = distribute_load(800, g)
    assert powers(r) == [400, 0, 300]
    assert r.shortage == pytest.approx(100)


def test_p_min_is_respected():
    r = distribute_load(300, [Generator("A", 200, 400), Generator("B", 0, 300)])
    assert powers(r) == [200, 100]


def test_low_load_puts_small_generators_in_standby():
    r = distribute_load(100, gens())
    assert powers(r) == [100, 0, 0]
    assert r.warnings


def test_reduced_availability_changes_shares():
    g = gens(); g[0].available = 200
    r = distribute_load(400, g)
    assert powers(r) == [pytest.approx(400 * 200 / 800), pytest.approx(150), pytest.approx(150)]


@pytest.mark.parametrize("load", range(0, 1200, 37))
def test_invariants(load):
    r = distribute_load(load, gens())
    for g in r.generators:
        assert g.power <= g.capacity + 1e-6
        assert g.power == 0 or g.power >= min(g.p_min, g.capacity) - 1e-6
    assert r.production <= load + 1e-6 or r.surplus > 0
    if load <= 1000:
        assert r.shortage == pytest.approx(0, abs=1e-6)
