"""AI-assisted regression contract for the discovery orchestration boundary."""
import re
import unittest
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

WORKFLOW = (Path(__file__).resolve().parents[1] /
            ".github/workflows/research.yml").read_text(encoding="utf-8")


class SchedulingContract(unittest.TestCase):
    def test_local_schedule_across_seasons(self):
        cron = re.search(r"cron: '([^']+)'\n\s+timezone: '([^']+)'", WORKFLOW)
        self.assertIsNotNone(cron)
        self.assertEqual(cron.group(1), "12 17,20,21 * * *")
        self.assertEqual(cron.group(2), "Europe/Amsterdam")
        zone = ZoneInfo(cron.group(2))
        for month, expected in ((1, [16, 19, 20]), (7, [15, 18, 19])):
            actual = [datetime(2026, month, 15, hour, 12, tzinfo=zone)
                      .astimezone(timezone.utc).hour for hour in (17, 20, 21)]
            self.assertEqual(actual, expected)

    def test_delayed_dispatch_has_no_wall_clock_gate(self):
        script = WORKFLOW.split("        run: |\n", 1)[1]
        commands = [line.strip() for line in script.splitlines() if line.strip()]
        self.assertEqual(len(commands), 3)
        self.assertTrue(commands[0].startswith("git config user.name "))
        self.assertTrue(commands[1].startswith("git config user.email "))
        self.assertEqual(commands[2], "python3 research_engine.py")
        self.assertIn("  workflow_dispatch:", WORKFLOW)
        self.assertIn("    if: github.event_name != 'pull_request'", WORKFLOW)
        self.assertIn("    needs: test", WORKFLOW)

    def test_permissions_and_serialization(self):
        self.assertIn("\npermissions:\n  contents: read\n", WORKFLOW)
        self.assertIn("    permissions:\n      contents: write\n      issues: read\n", WORKFLOW)
        self.assertIn("  cancel-in-progress: false", WORKFLOW)
        self.assertIn("|| 'production'", WORKFLOW)


if __name__ == "__main__":
    unittest.main()
