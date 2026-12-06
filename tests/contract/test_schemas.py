"""Every contract example must validate; broken copies must not."""

from __future__ import annotations

import copy

import pytest

from ghdt.common.schemas import NAMES, validate


def test_one_example_per_schema(examples: dict[str, dict]) -> None:
    assert sorted(examples) == sorted(NAMES)


@pytest.mark.parametrize("name", NAMES)
def test_example_validates(name: str, examples: dict[str, dict]) -> None:
    validate(name, examples[name])


@pytest.mark.parametrize("name", NAMES)
def test_missing_v_fails(name: str, examples: dict[str, dict]) -> None:
    bad = copy.deepcopy(examples[name])
    del bad["v"]
    with pytest.raises(ValueError, match=name):
        validate(name, bad)


@pytest.mark.parametrize(
    ("name", "path", "value"),
    [
        ("telemetry", ("temp",), 81),
        ("telemetry", ("hum",), 101),
        ("telemetry", ("soil_raw",), 4096),
        ("telemetry", ("lux",), 70000),
        ("telemetry", ("act", "fan"), 2),
        ("telemetry", ("extra",), 1),
        ("cmd", ("set", "grow"), 101),
        ("state", ("safety",), ["NOPE"]),
        ("alarm", ("code",), "NOPE"),
    ],
)
def test_ranges_and_enums(name: str, path: tuple, value: object, examples: dict[str, dict]) -> None:
    bad = copy.deepcopy(examples[name])
    target = bad
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ValueError):
        validate(name, bad)


def test_null_sensor_allowed(examples: dict[str, dict]) -> None:
    tel = copy.deepcopy(examples["telemetry"])
    tel["temp"] = None
    tel["hum"] = None
    validate("telemetry", tel)


def test_cmd_needs_mode_or_set(examples: dict[str, dict]) -> None:
    cmd = copy.deepcopy(examples["cmd"])
    del cmd["mode"]
    del cmd["set"]
    with pytest.raises(ValueError):
        validate("cmd", cmd)
