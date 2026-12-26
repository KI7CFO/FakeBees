"""Compare ESP32 truth JSONL samples with the host flight-model oracle."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fakebees.config import load_config  # noqa: E402
from fakebees.flight import FlightState, sample_at, timing  # noqa: E402


EXPECTED_STATES = [
    FlightState.COUNTDOWN.value,
    FlightState.ASCEND.value,
    FlightState.OUTBOUND.value,
    FlightState.ORBIT.value,
    FlightState.RETURN.value,
    FlightState.DESCEND.value,
    FlightState.LANDED.value,
    FlightState.WAIT.value,
    FlightState.IDLE.value,
]


def _close(actual: float, expected: float, tolerance: float) -> bool:
    return math.isclose(actual, expected, abs_tol=tolerance, rel_tol=0.0)


def _heading_close(actual: float, expected: float, tolerance: float) -> bool:
    difference = abs(actual - expected) % 360.0
    return min(difference, 360.0 - difference) <= tolerance


def compare_log(
    config: dict[str, Any],
    log_path: Path,
    position_tolerance_m: float = 0.05,
    scalar_tolerance: float = 0.05,
    heading_tolerance_deg: float = 0.5,
    boundary_tolerance_s: float = 0.25,
) -> tuple[int, list[str]]:
    """Return (sample_count, errors) for a captured device log."""

    samples: list[dict[str, Any]] = []
    errors: list[str] = []
    for line_number, line in enumerate(
        log_path.read_text(encoding="utf-8", errors="replace").splitlines(), 1
    ):
        if not line.startswith("{"):
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if record.get("event") == "truth":
            record["_line"] = line_number
            samples.append(record)

    if not samples:
        return 0, ["no truth JSONL samples found"]

    last_elapsed = -1.0
    observed_states: list[str] = []
    transition_times: dict[str, float] = {}
    for record in samples:
        line_number = record["_line"]
        elapsed = record.get("elapsed_s")
        state = record.get("state")
        if not isinstance(elapsed, (int, float)) or not math.isfinite(elapsed):
            errors.append(f"line {line_number}: invalid elapsed_s")
            continue
        if elapsed < last_elapsed:
            errors.append(f"line {line_number}: elapsed_s moved backwards")
        last_elapsed = float(elapsed)
        if state not in EXPECTED_STATES:
            errors.append(f"line {line_number}: unknown state {state!r}")
            continue
        if not observed_states or observed_states[-1] != state:
            observed_states.append(state)
            transition_times.setdefault(state, float(elapsed))

        expected = sample_at(config, float(elapsed))
        if state != expected.state.value:
            errors.append(
                f"line {line_number}: state {state} != oracle "
                f"{expected.state.value} at {elapsed:.3f}s"
            )
            continue
        if record.get("flight_index") != expected.flight_index:
            errors.append(f"line {line_number}: flight_index differs from oracle")

        for key, tolerance in (
            ("east_m", position_tolerance_m),
            ("north_m", position_tolerance_m),
            ("relative_altitude_m", scalar_tolerance),
            ("speed_mps", scalar_tolerance),
        ):
            actual = record.get(key)
            expected_value = getattr(expected, key)
            if not isinstance(actual, (int, float)) or not _close(
                float(actual), expected_value, tolerance
            ):
                errors.append(
                    f"line {line_number}: {key}={actual!r}, "
                    f"expected {expected_value:.3f}"
                )

        actual_heading = record.get("heading_deg")
        if expected.heading_deg is None:
            if actual_heading is not None:
                errors.append(f"line {line_number}: heading should be null")
        elif not isinstance(actual_heading, (int, float)) or not _heading_close(
            float(actual_heading), expected.heading_deg, heading_tolerance_deg
        ):
            errors.append(f"line {line_number}: heading differs from oracle")

        actual_phase = record.get("phase_rad")
        if expected.phase_rad is None:
            if actual_phase is not None:
                errors.append(f"line {line_number}: phase_rad should be null")
        elif not isinstance(actual_phase, (int, float)) or not _close(
            float(actual_phase), expected.phase_rad, 0.001
        ):
            errors.append(f"line {line_number}: phase_rad differs from oracle")

    if observed_states != EXPECTED_STATES:
        errors.append(
            f"state sequence {observed_states!r} != expected {EXPECTED_STATES!r}"
        )

    derived = timing(config)
    boundaries = {
        "COUNTDOWN": 0.0,
        "ASCEND": derived.countdown_s,
        "OUTBOUND": derived.countdown_s + derived.ascend_s,
        "ORBIT": derived.countdown_s
        + derived.ascend_s
        + derived.outbound_s,
        "RETURN": derived.countdown_s
        + derived.ascend_s
        + derived.outbound_s
        + derived.orbit_s,
        "DESCEND": derived.countdown_s
        + derived.airborne_s
        - derived.descend_s,
        "LANDED": derived.countdown_s + derived.airborne_s,
        "WAIT": derived.countdown_s + derived.airborne_s,
        "IDLE": derived.countdown_s + derived.cycle_s,
    }
    for state, expected_time in boundaries.items():
        actual_time = transition_times.get(state)
        if actual_time is not None and abs(actual_time - expected_time) > boundary_tolerance_s:
            errors.append(
                f"{state} transition at {actual_time:.3f}s differs from "
                f"{expected_time:.3f}s"
            )
    return len(samples), errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="captured ESP32 serial log")
    parser.add_argument(
        "--config", type=Path, default=ROOT / "config" / "fakebees.example.json"
    )
    args = parser.parse_args()
    count, errors = compare_log(load_config(args.config), args.log)
    if errors:
        print(f"FAIL: {count} truth samples, {len(errors)} errors")
        print("\n".join(errors[:20]))
        return 1
    print(f"PASS: {count} truth samples matched the host oracle")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
