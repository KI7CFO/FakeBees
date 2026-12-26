"""Deterministic, transport-independent FakeBees flight model."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
from typing import Any


class FlightState(str, Enum):
    COUNTDOWN = "COUNTDOWN"
    ASCEND = "ASCEND"
    OUTBOUND = "OUTBOUND"
    ORBIT = "ORBIT"
    RETURN = "RETURN"
    DESCEND = "DESCEND"
    LANDED = "LANDED"
    WAIT = "WAIT"
    IDLE = "IDLE"


@dataclass(frozen=True)
class FlightSample:
    """Truth at one monotonic simulation time."""

    elapsed_s: float
    flight_index: int
    state: FlightState
    east_m: float
    north_m: float
    relative_altitude_m: float
    speed_mps: float
    heading_deg: float | None
    phase_rad: float | None = None


@dataclass(frozen=True)
class FlightTiming:
    """Derived boundaries for one flight cycle."""

    countdown_s: float
    ascend_s: float
    outbound_s: float
    orbit_s: float
    return_s: float
    descend_s: float
    airborne_s: float
    wait_s: float
    cycle_s: float


def _positive(config: dict[str, Any], path: str) -> float:
    value: Any = config
    for part in path.split("."):
        value = value[part]
    return float(value)


def timing(config: dict[str, Any]) -> FlightTiming:
    """Calculate deterministic one-flight and repeated-cycle boundaries."""

    flight = config["flight"]
    test = config["test"]
    height = _positive(config, "flight.height_above_launch_m")
    diameter = _positive(config, "flight.diameter_m")
    speed = _positive(config, "flight.speed_mps")
    climb = _positive(config, "flight.climb_mps")
    descent = _positive(config, "flight.descent_mps")
    radius = diameter / 2.0
    laps = int(flight["laps"])

    ascend_s = height / climb
    outbound_s = radius / speed
    orbit_s = laps * math.pi * diameter / speed
    return_s = radius / speed
    descend_s = height / descent
    airborne_s = ascend_s + outbound_s + orbit_s + return_s + descend_s
    wait_s = float(flight["wait_after_landing_s"])
    countdown_s = float(test["countdown_s"])

    return FlightTiming(
        countdown_s=countdown_s,
        ascend_s=ascend_s,
        outbound_s=outbound_s,
        orbit_s=orbit_s,
        return_s=return_s,
        descend_s=descend_s,
        airborne_s=airborne_s,
        wait_s=wait_s,
        cycle_s=airborne_s + wait_s,
    )


def total_duration(config: dict[str, Any]) -> float | None:
    """Return the complete run duration, or None for a repeating run."""

    if config["flight"]["repeat"]:
        return None
    derived = timing(config)
    return derived.countdown_s + derived.cycle_s


def _heading(east_velocity: float, north_velocity: float) -> float | None:
    if math.isclose(east_velocity, 0.0, abs_tol=1e-12) and math.isclose(
        north_velocity, 0.0, abs_tol=1e-12
    ):
        return None
    return math.degrees(math.atan2(east_velocity, north_velocity)) % 360.0


def _sample_one_flight(
    config: dict[str, Any],
    elapsed_s: float,
    flight_index: int,
    derived: FlightTiming,
) -> FlightSample:
    """Sample the airborne portion of a flight, from t=0 at launch."""

    flight = config["flight"]
    height = float(flight["height_above_launch_m"])
    diameter = float(flight["diameter_m"])
    speed = float(flight["speed_mps"])
    climb = float(flight["climb_mps"])
    descent = float(flight["descent_mps"])
    radius = diameter / 2.0
    laps = int(flight["laps"])
    clockwise = bool(flight["clockwise"])

    ascend_end = derived.ascend_s
    outbound_end = ascend_end + derived.outbound_s
    orbit_end = outbound_end + derived.orbit_s
    return_end = orbit_end + derived.return_s

    if elapsed_s < ascend_end:
        return FlightSample(
            elapsed_s=elapsed_s,
            flight_index=flight_index,
            state=FlightState.ASCEND,
            east_m=0.0,
            north_m=0.0,
            relative_altitude_m=climb * elapsed_s,
            speed_mps=climb,
            heading_deg=None,
        )

    if elapsed_s < outbound_end:
        outbound_elapsed = elapsed_s - ascend_end
        return FlightSample(
            elapsed_s=elapsed_s,
            flight_index=flight_index,
            state=FlightState.OUTBOUND,
            east_m=0.0,
            north_m=speed * outbound_elapsed,
            relative_altitude_m=height,
            speed_mps=speed,
            heading_deg=0.0,
        )

    if elapsed_s < orbit_end:
        orbit_elapsed = elapsed_s - outbound_end
        angular_speed = speed / radius
        unsigned_phase = angular_speed * orbit_elapsed
        phase = unsigned_phase if clockwise else -unsigned_phase
        east = radius * math.sin(phase)
        north = radius * math.cos(phase)
        east_velocity = radius * angular_speed * math.cos(phase)
        north_velocity = -radius * angular_speed * math.sin(phase)
        if not clockwise:
            east_velocity = -east_velocity
            north_velocity = -north_velocity
        return FlightSample(
            elapsed_s=elapsed_s,
            flight_index=flight_index,
            state=FlightState.ORBIT,
            east_m=east,
            north_m=north,
            relative_altitude_m=height,
            speed_mps=speed,
            heading_deg=_heading(east_velocity, north_velocity),
            phase_rad=phase,
        )

    if elapsed_s < return_end:
        return_elapsed = elapsed_s - orbit_end
        return_distance = max(radius - speed * return_elapsed, 0.0)
        return FlightSample(
            elapsed_s=elapsed_s,
            flight_index=flight_index,
            state=FlightState.RETURN,
            east_m=0.0,
            north_m=return_distance,
            relative_altitude_m=height,
            speed_mps=speed,
            heading_deg=180.0,
        )

    descent_elapsed = min(max(elapsed_s - return_end, 0.0), derived.descend_s)
    altitude = max(height - descent * descent_elapsed, 0.0)
    if descent_elapsed >= derived.descend_s:
        return FlightSample(
            elapsed_s=elapsed_s,
            flight_index=flight_index,
            state=FlightState.LANDED,
            east_m=0.0,
            north_m=0.0,
            relative_altitude_m=0.0,
            speed_mps=0.0,
            heading_deg=None,
        )
    return FlightSample(
        elapsed_s=elapsed_s,
        flight_index=flight_index,
        state=FlightState.DESCEND,
        east_m=0.0,
        north_m=0.0,
        relative_altitude_m=altitude,
        speed_mps=descent,
        heading_deg=None,
    )


def sample_at(config: dict[str, Any], elapsed_s: float) -> FlightSample:
    """Return the flight truth at monotonic seconds since firmware boot.

    The function is pure: it does not read the clock, mutate configuration,
    maintain state, or perform any radio/IO operation.
    """

    if not math.isfinite(elapsed_s) or elapsed_s < 0:
        raise ValueError("elapsed_s must be finite and non-negative")

    derived = timing(config)
    if elapsed_s < derived.countdown_s:
        return FlightSample(
            elapsed_s=elapsed_s,
            flight_index=0,
            state=FlightState.COUNTDOWN,
            east_m=0.0,
            north_m=0.0,
            relative_altitude_m=0.0,
            speed_mps=0.0,
            heading_deg=None,
        )

    after_countdown = elapsed_s - derived.countdown_s
    if not config["flight"]["repeat"] and after_countdown > derived.cycle_s:
        return FlightSample(
            elapsed_s=elapsed_s,
            flight_index=0,
            state=FlightState.IDLE,
            east_m=0.0,
            north_m=0.0,
            relative_altitude_m=0.0,
            speed_mps=0.0,
            heading_deg=None,
        )

    if derived.cycle_s == 0:
        raise ValueError("flight cycle duration must be positive")

    flight_index = int(after_countdown // derived.cycle_s)
    cycle_elapsed = after_countdown - flight_index * derived.cycle_s
    # Preserve a visible touchdown sample for the configured truth cadence.
    # This makes a 10 Hz device log observable at the DESCEND -> LANDED
    # boundary even when the scheduler does not land on the exact timestamp.
    landing_hold_s = 1.0 / float(config["test"]["sample_hz"])
    if cycle_elapsed > derived.airborne_s + landing_hold_s:
        return FlightSample(
            elapsed_s=elapsed_s,
            flight_index=flight_index,
            state=FlightState.WAIT,
            east_m=0.0,
            north_m=0.0,
            relative_altitude_m=0.0,
            speed_mps=0.0,
            heading_deg=None,
        )
    if math.isclose(cycle_elapsed, derived.airborne_s, abs_tol=1e-12):
        return _sample_one_flight(config, derived.airborne_s, flight_index, derived)
    return _sample_one_flight(config, cycle_elapsed, flight_index, derived)
