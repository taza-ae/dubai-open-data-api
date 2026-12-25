"""The ThingSpeak tool builds its message from the two tables without touching the network.

The fixtures are the last rows of dubai-climate/data/monthly.csv and dubai-air/data/monitor_monthly.csv.
Run: python3 -m unittest tests/test_thingspeak.py
"""
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "tools", "thingspeak_dubai_updater.py")
FIX = os.path.join(ROOT, "tests", "fixtures")


class ThingSpeakUpdaterTest(unittest.TestCase):
    def run_tool(self, *extra):
        return subprocess.run(
            [sys.executable, SCRIPT, "--climate-csv", os.path.join(FIX, "climate_monthly.csv"),
             "--air-csv", os.path.join(FIX, "air_monitor_monthly.csv"), *extra],
            capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k != "THINGSPEAK_WRITE_API_KEY"},
        )

    def test_dry_run_builds_the_message(self):
        proc = self.run_tool("--dry-run")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertTrue(out["dry_run"])
        payload = out["payload"]
        for key in ("field1", "field2", "field3", "field4", "field5", "status"):
            self.assertIn(key, payload)
        self.assertGreater(float(payload["field1"]), 10.0)
        self.assertGreater(float(payload["field4"]), 0.0)
        self.assertIn("https://taza.ae/open-data/", payload["status"])

    def test_no_key_no_post(self):
        proc = self.run_tool()
        self.assertEqual(proc.returncode, 2)
        self.assertIn("api-key", proc.stderr)


if __name__ == "__main__":
    unittest.main()
