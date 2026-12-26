import json
from pathlib import Path
import tempfile
import unittest

from fakebees.config import load_config
from fakebees.flight import sample_at, timing
from tools.compare_flight_log import compare_log


ROOT = Path(__file__).parents[1]
EXAMPLE = ROOT / "config" / "fakebees.example.json"


class FlightLogCompareTests(unittest.TestCase):
    def test_host_generated_truth_matches_itself(self):
        config = load_config(EXAMPLE)
        derived = timing(config)
        lines = []
        for elapsed_s in (
            0.0,
            10.0,
            30.0,
            35.0,
            60.0,
            10.0 + derived.ascend_s + derived.outbound_s + derived.orbit_s,
            10.0 + derived.airborne_s - derived.descend_s,
            10.0 + derived.airborne_s - 0.001,
            10.0 + derived.airborne_s,
            10.0 + derived.airborne_s + 0.001,
            10.0 + derived.airborne_s + 1.0 / config["test"]["sample_hz"] + 0.001,
            10.0 + derived.cycle_s + 0.001,
        ):
            sample = sample_at(config, elapsed_s)
            lines.append(
                json.dumps(
                    {
                        "event": "truth",
                        "state": sample.state.value,
                        "flight_index": sample.flight_index,
                        "elapsed_s": elapsed_s,
                        "east_m": sample.east_m,
                        "north_m": sample.north_m,
                        "relative_altitude_m": sample.relative_altitude_m,
                        "speed_mps": sample.speed_mps,
                        "heading_deg": sample.heading_deg,
                        "phase_rad": sample.phase_rad,
                    }
                )
            )

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "flight.jsonl"
            path.write_text("\n".join(lines), encoding="utf-8")
            count, errors = compare_log(config, path)

        self.assertEqual(count, len(lines))
        self.assertEqual(errors, [])
