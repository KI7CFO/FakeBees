import json
import math
from pathlib import Path
import unittest

from fakebees.config import ConfigError, config_fingerprint, load_config, validate_config
from fakebees.flight import FlightState, sample_at, timing, total_duration


ROOT = Path(__file__).parents[1]
EXAMPLE = ROOT / "config" / "fakebees.example.json"


class ConfigTests(unittest.TestCase):
    def test_example_configuration_is_valid(self):
        config = load_config(EXAMPLE)

        self.assertEqual(config["schema_version"], 1)
        self.assertEqual(config["test"]["mode"], "ble_legacy")
        self.assertEqual(config["flight"]["laps"], 3)

    def test_fingerprint_is_stable_for_key_order(self):
        config = load_config(EXAMPLE)
        reordered = json.loads(json.dumps(config))
        reordered["flight"] = dict(reversed(list(reordered["flight"].items())))

        self.assertEqual(config_fingerprint(config), config_fingerprint(reordered))

    def test_invalid_mode_fails_closed(self):
        config = load_config(EXAMPLE)
        config["test"]["mode"] = "wifi_5"

        with self.assertRaisesRegex(ConfigError, "unsupported test.mode"):
            validate_config(config)

    def test_zero_laps_are_rejected(self):
        config = load_config(EXAMPLE)
        config["flight"]["laps"] = 0

        with self.assertRaisesRegex(ConfigError, "flight.laps"):
            validate_config(config)

    def test_nonfinite_coordinate_is_rejected(self):
        config = load_config(EXAMPLE)
        config["home"]["lat_deg"] = float("nan")

        with self.assertRaisesRegex(ConfigError, "home.lat_deg must be finite"):
            validate_config(config)


class FlightTests(unittest.TestCase):
    def setUp(self):
        self.config = load_config(EXAMPLE)
        self.derived = timing(self.config)

    def test_timing_matches_geometry(self):
        self.assertAlmostEqual(self.derived.ascend_s, 20.0)
        self.assertAlmostEqual(self.derived.outbound_s, 5.0)
        self.assertAlmostEqual(self.derived.orbit_s, 30.0 * math.pi)
        self.assertAlmostEqual(self.derived.return_s, 5.0)
        self.assertAlmostEqual(self.derived.descend_s, 30.0)
        self.assertAlmostEqual(
            self.derived.airborne_s,
            60.0 / 3.0 + 100.0 / 10.0 + 3.0 * math.pi * 100.0 / 10.0 + 60.0 / 2.0,
        )

    def test_countdown_and_phases(self):
        self.assertEqual(sample_at(self.config, 0.0).state, FlightState.COUNTDOWN)
        self.assertEqual(sample_at(self.config, 9.999).state, FlightState.COUNTDOWN)
        self.assertEqual(sample_at(self.config, 10.0).state, FlightState.ASCEND)
        self.assertEqual(
            sample_at(self.config, 10.0 + self.derived.ascend_s).state,
            FlightState.OUTBOUND,
        )

    def test_orbit_starts_north_and_completes_at_north(self):
        orbit_start = 10.0 + self.derived.ascend_s + self.derived.outbound_s
        start = sample_at(self.config, orbit_start)
        self.assertEqual(start.state, FlightState.ORBIT)
        self.assertAlmostEqual(start.east_m, 0.0, places=9)
        self.assertAlmostEqual(start.north_m, 50.0, places=9)

        orbit_end = orbit_start + self.derived.orbit_s
        end = sample_at(self.config, orbit_end)
        self.assertEqual(end.state, FlightState.RETURN)
        self.assertAlmostEqual(end.east_m, 0.0, places=9)
        self.assertAlmostEqual(end.north_m, 50.0, places=9)

    def test_touchdown_and_idle(self):
        touchdown = 10.0 + self.derived.airborne_s
        landed = sample_at(self.config, touchdown)
        self.assertEqual(landed.state, FlightState.LANDED)
        self.assertEqual(landed.relative_altitude_m, 0.0)
        self.assertEqual((landed.east_m, landed.north_m), (0.0, 0.0))
        self.assertEqual(
            sample_at(
                self.config,
                touchdown + 1.0 / self.config["test"]["sample_hz"] - 0.001,
            ).state,
            FlightState.LANDED,
        )
        self.assertEqual(
            sample_at(
                self.config,
                touchdown + 1.0 / self.config["test"]["sample_hz"] + 0.001,
            ).state,
            FlightState.WAIT,
        )
        self.assertEqual(
            sample_at(self.config, touchdown + self.config["flight"]["wait_after_landing_s"] + 0.001).state,
            FlightState.IDLE,
        )

    def test_repeating_flight_increments_index(self):
        self.config["flight"]["repeat"] = True
        cycle_start = 10.0 + self.derived.cycle_s
        second = sample_at(self.config, cycle_start)
        self.assertEqual(second.state, FlightState.ASCEND)
        self.assertEqual(second.flight_index, 1)

    def test_negative_time_is_rejected(self):
        with self.assertRaises(ValueError):
            sample_at(self.config, -0.001)

    def test_nonrepeating_duration_is_finite(self):
        self.assertAlmostEqual(
            total_duration(self.config),
            10.0 + self.derived.airborne_s + 30.0,
        )



if __name__ == "__main__":
    unittest.main()
