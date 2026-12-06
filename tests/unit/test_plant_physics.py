"""Truth-plant sanity tests (T01 step 6, a to h)."""

from __future__ import annotations

import time
from datetime import UTC, datetime

import numpy as np
import pytest

from ghdt.common.interfaces import Actuators
from ghdt.plant.params import load_params
from ghdt.plant.plant import Plant, is_finite_state
from ghdt.plant.sensors import SensorModel
from ghdt.plant.weather import Weather, clear_sky, hour_of_day


def ms(hour: int, day: int = 15) -> int:
    """Epoch ms for 2026-06-<day> <hour>:00 UTC."""
    return int(datetime(2026, 6, day, hour, tzinfo=UTC).timestamp() * 1000)


NIGHT = {"T_out": 15.0, "S": 0.0, "RH_out": 70.0}


def test_plant_all_off_decays_to_outside() -> None:
    p = Plant(1, ms(2), overrides={"weather_frozen": NIGHT})
    lowest = p.x[0]
    for _ in range(6 * 60):
        p.step(60, Actuators())
        lowest = min(lowest, p.x[0])
    assert lowest >= 15.0 - 0.1
    assert p.x[0] - 15.0 < 0.3  # has decayed most of the initial +2 degC


def test_plant_heater_six_hours_rise() -> None:
    p = Plant(1, ms(2), overrides={"weather_frozen": NIGHT})
    p.step(6 * 3600, Actuators(heater=1))
    excess = p.x[0] - 15.0
    assert 9.5 <= excess <= 11.5


def test_plant_fan_cuts_steady_excess() -> None:
    off = Plant(1, ms(2), overrides={"weather_frozen": NIGHT})
    on = Plant(1, ms(2), overrides={"weather_frozen": NIGHT})
    off.step(24 * 3600, Actuators(heater=1))
    on.step(24 * 3600, Actuators(heater=1, fan=1))
    assert (off.x[0] - 15.0) >= 3.0 * (on.x[0] - 15.0)


def test_plant_fan_ineffective_override() -> None:
    p = Plant(1, ms(2), overrides={"weather_frozen": NIGHT, "fan_effective": False})
    p.step(24 * 3600, Actuators(heater=1, fan=1))
    assert p.x[0] - 15.0 > 9.5


def test_plant_noon_irradiance() -> None:
    w = Weather(3, ms(6), load_params().weather)
    for t in range(ms(6), ms(12) + 1, 60_000):
        _, _, s = w.at(t)
    assert hour_of_day(ms(12)) == pytest.approx(12.0)
    assert 550 * w.kappa <= s <= 650 * w.kappa
    assert clear_sky(3.0, 650) == 0.0


def test_plant_weather_monotonic() -> None:
    w = Weather(3, ms(6), load_params().weather)
    w.at(ms(7))
    with pytest.raises(ValueError):
        w.at(ms(6))


def test_plant_dht22_noise() -> None:
    sp = load_params().sensors
    sm = SensorModel(5, sp)
    temps = []
    for i in range(10_000):
        r = sm.read(i * 5000, 25.0, 60.0, 50.0, 0.0, 0, 20.0, 60.0)
        if r.temp is not None:
            temps.append(r.temp)
            assert round(r.temp * 10) == pytest.approx(r.temp * 10, abs=1e-6)  # 0.1 resolution
    arr = np.array(temps)
    assert abs(arr.std() - 0.15) <= 0.03
    assert abs(arr.mean() - 25.2) < 0.02  # +0.2 bias
    assert 9_900 <= len(temps) < 10_000  # some (~0.2 %) nulls


def test_plant_soil_raw_and_lux() -> None:
    sm = SensorModel(5, load_params().sensors)
    r = sm.read(0, 25.0, 60.0, 50.0, 500.0, 50, 20.0, 60.0)
    assert abs(r.soil_raw - 2100) < 60
    assert abs(r.lux - (48000 + 4000)) < 52000 * 0.05


def test_plant_pump_pulse() -> None:
    p = Plant(1, ms(2), overrides={"weather_frozen": NIGHT})
    before = p.x[4]
    p.step(10, Actuators(pump=1))
    assert 4.5 <= p.x[4] - before <= 5.5


def test_plant_same_seed_same_trajectory() -> None:
    def run() -> list:
        p = Plant(42, ms(6))
        out = []
        for i in range(720):
            p.step(5, Actuators(fan=i % 200 > 100, heater=0, pump=0, grow=40))
            out.append((p.truth(), p.read_sensors()))
        return out

    assert run() == run()


def test_plant_day_is_fast_and_finite() -> None:
    p = Plant(7, ms(0))
    t0 = time.process_time()
    p.step(24 * 3600, Actuators())
    assert time.process_time() - t0 < 3.0
    assert is_finite_state(p.x)
    tr = p.truth()
    assert tr["ts"] == ms(0, day=16)
    assert 0 <= tr["rh"] <= 100


def test_plant_truth_validates() -> None:
    from ghdt.common.schemas import validate

    p = Plant(1, ms(10))
    p.step(60, Actuators(grow=80))
    validate("sim_truth", {"v": 1, **p.truth()})
    validate("sim_env", {"v": 1, **p.env(p.read_sensors())})


def test_plant_rejects_unknown_override() -> None:
    with pytest.raises(ValueError):
        Plant(1, ms(0), overrides={"nope": 1})
