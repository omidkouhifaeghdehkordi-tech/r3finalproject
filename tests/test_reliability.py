"""Check the reliability test without ROS or Kautham."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import reliability_test as reliability


def read(made, ended, server=""):
    return reliability.read_result(made, f"BT RESULT: {ended}\n", server)


class ReliabilityTest(unittest.TestCase):
    def test_a_case_can_be_repeated(self):
        """The same two numbers always give the same case, and the problems take turns."""
        cases = [reliability.case(2027, run) for run in range(1, 29)]
        self.assertEqual(cases, [reliability.case(2027, run) for run in range(1, 29)])
        self.assertEqual([made.problem for made in cases[:8]], [1, 2, 3, 4, 5, 6, 7, 1])
        self.assertNotEqual([made.slips for made in cases], [reliability.case(1, run).slips for run in range(1, 29)])

    def test_when_a_failure_is_right(self):
        """Problem 4 has to fail if the glass can never be grasped. Problem 5 leaves it and asks for help."""
        strict, clever = (reliability.Case(1, 1, problem, {"glass": 3}) for problem in (4, 5))
        gave_up = "TIAGO SAYS: I tried 3 times, but I cannot pick up the glass."
        self.assertEqual((strict.should_end(), clever.should_end()), ("FAILURE", "SUCCESS"))
        self.assertEqual(read(strict, "FAILURE", gave_up)["right"], "yes")
        self.assertEqual(read(strict, "FAILURE", "BT request failed: the server is gone")["right"], "no")
        self.assertEqual(read(clever, "SUCCESS", gave_up + " Please help me with the glass.")["right"], "yes")
        self.assertEqual(read(clever, "SUCCESS", gave_up)["right"], "no")  # it did not ask for help

    def test_success_with_something_left_behind_is_wrong(self):
        made = reliability.Case(1, 1, 5, {"glass": 1})
        self.assertEqual(read(made, "SUCCESS", "Please help me with the glass.")["right"], "no")
        self.assertEqual(read(made, "SUCCESS")["right"], "yes")

    def test_table(self):
        rows = [dict(read(reliability.Case(1, run, 1, box=run == 2), ended), seconds="30")
                for run, ended in ((1, "SUCCESS"), (2, "FAILURE"))]
        rows = [{key: str(value) for key, value in row.items()} for row in rows]
        text = reliability.summary(rows)
        self.assertIn("| All runs | 1 of 2 | 50.0%", text)
        self.assertIn("- Run 2, Problem 1, no slips, box: FAILURE.", text)


if __name__ == "__main__":
    unittest.main()
