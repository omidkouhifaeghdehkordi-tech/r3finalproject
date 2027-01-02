"""Check the live view without ROS, Kautham or a browser."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import live_view
from validate_pddl_plan import domain_data, read_expr
import tamp_config

OLD, NEW = "KitchenSortingProblem9_20270101T120000Z_1", "KitchenSortingProblem1_20270102T090000Z_2"


class LiveViewTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for name in (OLD, NEW):
            self.write(name, live_view.ROBOT, [{"t": 1., "kind": "start"}, {"t": 3., "kind": "say", "text": "</script>"}])
            self.write(name, live_view.TREE, [{"t": 2., "uid": 1, "is": "RUNNING"}])

    def write(self, name, end, events):
        (self.folder / (name + end)).write_text("".join(json.dumps(event) + "\n" for event in events))

    def test_newest_run_first(self):
        """By time, not by the number of the problem."""
        self.assertEqual(list(live_view.runs([self.folder])), [NEW, OLD])
        self.assertEqual(live_view.title(NEW), "Problem 1, 2027-01-02 09:00 UTC")

    def test_events_of_both_programs_in_one_order(self):
        first = live_view.events_of(self.folder / (NEW + live_view.ROBOT))
        self.assertEqual([event["t"] for event in first["events"]], [1., 2., 3.])
        again = live_view.events_of(self.folder / (NEW + live_view.ROBOT), first["robot"], first["tree"])
        self.assertEqual(again["events"], [])

    def test_a_line_that_is_still_being_written_waits(self):
        path = self.folder / (NEW + live_view.ROBOT)
        path.write_text('{"t": 1}\n{"t": ')
        lines, place = live_view.new_lines(path, 0)
        self.assertEqual(lines, [{"t": 1}])
        path.write_text('{"t": 1}\n{"t": 2}\n')
        self.assertEqual(live_view.new_lines(path, place)[0], [{"t": 2}])

    def test_a_saved_page_needs_no_server(self):
        page = live_view.saved_page(NEW, self.folder / (NEW + live_view.ROBOT))
        self.assertIn('const SAVED = {"name": "' + NEW, page)
        self.assertEqual(page.count("</script>"), 1)  # a text in the run cannot end the program

    def test_the_server_only_gives_known_runs(self):
        with patch.object(live_view, "FOLDERS", [self.folder]), \
                patch.object(live_view, "runs", lambda: {NEW: self.folder / (NEW + live_view.ROBOT)}):
            server = ThreadingHTTPServer(("127.0.0.1", 0), live_view.Handler)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            address = f"http://127.0.0.1:{server.server_port}"
            try:
                with urlopen(f"{address}/events?run={NEW}") as answer:
                    self.assertEqual(len(json.load(answer)["events"]), 3)
                for wrong in ("/events?run=../secret", "/scripts/live_view.py", f"/events?run={OLD}"):
                    with self.assertRaises(HTTPError):
                        urlopen(address + wrong)
            finally:
                server.shutdown()
                server.server_close()

    def test_every_action_of_the_plans_has_words(self):
        page = live_view.PAGE.read_text()
        words = page[page.index("const STEPS"):page.index("const stepText")]
        for number in tamp_config.available():
            for action in domain_data(read_expr(tamp_config.load(number).domain))[3]:
                self.assertIn(f"{action}:", words)


if __name__ == "__main__":
    unittest.main()
