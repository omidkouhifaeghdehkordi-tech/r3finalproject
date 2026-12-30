"""Check the settings files that the start script reads, without ROS or Kautham."""

from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tamp_config
from validate_pddl_plan import validate


class TampConfigTest(unittest.TestCase):
    def test_each_problem_names_its_own_valid_plan(self):
        self.assertTrue({1, 2, 3} <= set(tamp_config.available()))
        for number in tamp_config.available():
            config = tamp_config.load(number)
            self.assertTrue(config.problem.name.startswith(f"problem_{number:02}_"))
            self.assertTrue(validate(config.domain, config.problem, config.plan))

    def test_unknown_problem_or_tree_is_refused(self):
        for arguments in (["99"], ["2", "--tree", "TestPick"]):
            run = subprocess.run([sys.executable, str(ROOT / "scripts/tamp_config.py"), *arguments],
                                 capture_output=True, text=True)
            self.assertEqual((run.returncode, run.stdout), (2, ""))
            self.assertIn("available", run.stderr)


if __name__ == "__main__":
    unittest.main()
