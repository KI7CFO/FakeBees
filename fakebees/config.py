"""Validation and fingerprinting for FakeBees build-time configuration."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import math
from pathlib import Path
from typing import Any


SUPPORTED_SCHEMA_VERSION = 1
SUPPORTED_MODES = {"ble_legacy"}


class ConfigError(ValueError):
    """Raised when a FakeBees configuration cannot be used safely."""


def _require_mapping(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{name} must be an object")
    return value


def _require_keys(config: dict[str, Any], keys: set[str], name: str) -> None:
    missing = sorted(keys - config.keys())
    if missing:
        raise ConfigError(f"{name} is missing required field(s): {', '.join(missing)}")


def _number(value: Any, name: str, *, minimum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{name} must be a number")
    result = float(value)
    if not math.isfinite(result):
        raise ConfigError(f"{name} must be finite")
    if minimum is not None and result < minimum:
        raise ConfigError(f"{name} must be >= {minimum}")
    return result


def _positive(value: Any, name: str) -> float:
    result = _number(value, name)
    if result <= 0:
        raise ConfigError(f"{name} must be > 0")
    return result


def _nonempty_string(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{name} must be a non-empty string")
    return value


def validate_config(raw: Any) -> dict[str, Any]:
    """Validate and return a detached copy of a FakeBees configuration.

    This first increment intentionally validates only configuration safety and
    does not calculate a trajectory or encode radio messages.
    """

    config = _require_mapping(raw, "configuration")
    _require_keys(config, {"schema_version", "home", "flight", "identity", "test"}, "configuration")

    version = config["schema_version"]
    if isinstance(version, bool) or not isinstance(version, int):
        raise ConfigError("schema_version must be an integer")
    if version != SUPPORTED_SCHEMA_VERSION:
        raise ConfigError(
            f"unsupported schema_version {version}; expected {SUPPORTED_SCHEMA_VERSION}"
        )

    home = _require_mapping(config["home"], "home")
    _require_keys(home, {"lat_deg", "lon_deg", "ellipsoid_m"}, "home")
    latitude = _number(home["lat_deg"], "home.lat_deg")
    longitude = _number(home["lon_deg"], "home.lon_deg")
    if not -90 <= latitude <= 90:
        raise ConfigError("home.lat_deg must be between -90 and 90")
    if not -180 <= longitude <= 180:
        raise ConfigError("home.lon_deg must be between -180 and 180")
    _number(home["ellipsoid_m"], "home.ellipsoid_m")

    flight = _require_mapping(config["flight"], "flight")
    _require_keys(
        flight,
        {
            "height_above_launch_m",
            "diameter_m",
            "speed_mps",
            "laps",
            "clockwise",
            "climb_mps",
            "descent_mps",
            "acceleration_mps2",
            "wait_after_landing_s",
            "repeat",
        },
        "flight",
    )
    for field in (
        "height_above_launch_m",
        "diameter_m",
        "speed_mps",
        "climb_mps",
        "descent_mps",
        "acceleration_mps2",
    ):
        _positive(flight[field], f"flight.{field}")
    laps = flight["laps"]
    if isinstance(laps, bool) or not isinstance(laps, int) or laps <= 0:
        raise ConfigError("flight.laps must be a positive integer")
    if not isinstance(flight["clockwise"], bool):
        raise ConfigError("flight.clockwise must be boolean")
    _number(flight["wait_after_landing_s"], "flight.wait_after_landing_s", minimum=0)
    if not isinstance(flight["repeat"], bool):
        raise ConfigError("flight.repeat must be boolean")

    identity = _require_mapping(config["identity"], "identity")
    _require_keys(
        identity,
        {
            "fixture_id",
            "make",
            "model",
            "ua_type",
            "id_type",
            "aircraft_id_fixture",
            "operator_id_fixture",
            "operator_location",
            "description",
        },
        "identity",
    )
    for field in (
        "fixture_id",
        "make",
        "model",
        "ua_type",
        "id_type",
        "aircraft_id_fixture",
        "operator_id_fixture",
        "operator_location",
        "description",
    ):
        _nonempty_string(identity[field], f"identity.{field}")

    test = _require_mapping(config["test"], "test")
    _require_keys(
        test,
        {
            "mode",
            "sample_hz",
            "countdown_s",
            "simulation_start_utc",
            "allow_wifi_connect_failure",
            "allow_time_sync_failure",
            "seed",
            "profile",
        },
        "test",
    )
    mode = _nonempty_string(test["mode"], "test.mode")
    if mode not in SUPPORTED_MODES:
        supported = ", ".join(sorted(SUPPORTED_MODES))
        raise ConfigError(f"unsupported test.mode {mode!r}; supported: {supported}")
    _positive(test["sample_hz"], "test.sample_hz")
    _number(test["countdown_s"], "test.countdown_s", minimum=0)
    _nonempty_string(test["simulation_start_utc"], "test.simulation_start_utc")
    for field in ("allow_wifi_connect_failure", "allow_time_sync_failure"):
        if not isinstance(test[field], bool):
            raise ConfigError(f"test.{field} must be boolean")
    if isinstance(test["seed"], bool) or not isinstance(test["seed"], int):
        raise ConfigError("test.seed must be an integer")
    _nonempty_string(test["profile"], "test.profile")

    return deepcopy(config)


def load_config(path: str | Path) -> dict[str, Any]:
    """Load and validate a JSON configuration file."""

    config_path = Path(path)
    try:
        with config_path.open("r", encoding="utf-8") as stream:
            raw = json.load(stream)
    except FileNotFoundError as exc:
        raise ConfigError(f"configuration file not found: {config_path}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"invalid JSON in {config_path}: {exc.msg}") from exc
    return validate_config(raw)


def config_fingerprint(config: dict[str, Any]) -> str:
    """Return the SHA-256 fingerprint of canonical validated JSON."""

    validated = validate_config(config)
    canonical = json.dumps(
        validated,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    return sha256(canonical).hexdigest()
