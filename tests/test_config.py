import json
from pathlib import Path
import unittest

from fakebees.config import ConfigError, config_fingerprint, load_config, validate_config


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


if __name__ == "__main__":
    unittest.main()
