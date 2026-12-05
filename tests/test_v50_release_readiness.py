"""V50 paper-only release controls: configuration and repository hygiene."""
import subprocess
import sys
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bot

class ReleaseReadinessControls(unittest.TestCase):
    def test_current_risk_configuration_drift_is_detected_not_silently_changed(self):
        # Record the current code values and assert the previously approved
        # limits remain visibly different until the owner confirms a change.
        observed = {"risk_per_trade": float(bot.CONFIG["risk_per_trade"]),
                    "max_position_fraction": float(bot.CONFIG["max_position_fraction"]),
                    "daily_loss_limit": float(bot.CONFIG["daily_loss_limit"]),
                    "max_drawdown": float(bot.CONFIG["max_drawdown"])}
        approved = {"risk_per_trade": 0.01, "max_position_fraction": 0.20,
                    "daily_loss_limit": 0.02, "max_drawdown": 0.05}
        current = {"risk_per_trade": 0.005, "max_position_fraction": 0.20,
                   "daily_loss_limit": 0.01, "max_drawdown": 0.05}
        self.assertEqual(observed, current)
        self.assertEqual({key for key in approved if observed[key] != approved[key]},
                         {"risk_per_trade", "daily_loss_limit"})

    def test_production_paper_state_and_real_credentials_are_not_tracked(self):
        git = subprocess.run(["git", "ls-files", "--", "paper_state.json", ".env"],
                             cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(git.stdout.strip(), "")
        ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("paper_state.json", ignored)
        self.assertIn(".env", ignored)
        self.assertFalse((ROOT / "paper_state.json").exists())
        env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
        for line in env_example.splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                self.assertIn(key, {"T212_ENV", "T212_API_KEY", "T212_API_SECRET"})
                self.assertEqual(value.strip(), "" if key != "T212_ENV" else "demo")

    def test_dashboard_and_broker_source_remain_paper_only(self):
        app_source = (ROOT / "app.py").read_text(encoding="utf-8").lower()
        bot_source = (ROOT / "bot.py").read_text(encoding="utf-8").lower()
        self.assertIn("paper mode only", app_source)
        for source in (app_source, bot_source):
            self.assertNotIn("live.trading212.com", source)
            self.assertNotIn("demo.trading212.com", source)
            self.assertNotIn("trading212api", source)
            self.assertNotIn("requests.post(", source)
            self.assertNotIn("httpx.post(", source)

if __name__ == "__main__":
    unittest.main(verbosity=2)