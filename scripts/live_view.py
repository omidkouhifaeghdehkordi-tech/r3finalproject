#!/usr/bin/env python3
"""Show in the browser what Tiago does, thinks and says, while it works or later.

  python3 scripts/live_view.py                     then open http://localhost:8765
  python3 scripts/live_view.py --save-page FILE    write the newest run as one page, to open anywhere
  python3 scripts/live_view.py --list              the runs that can be shown

Every start script run_bt_problemN.sh writes two event files beside its logs. This program only
reads them, so it can be started before, during or after a run, and it cannot disturb the robot.
It needs Python and nothing else: no ROS, no container. So it runs in a normal Ubuntu window.
"""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import time
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
PAGE = Path(__file__).with_name("live_view.html")
FOLDERS = (ROOT / "docs/evidence", ROOT / "build")
ROBOT, TREE = ".events.jsonl", ".tree.jsonl"
NAME = re.compile(r"KitchenSortingProblem(\d+)_(\d{8})T(\d{6})Z_\d+")
QUIET = 300  # s without a new event, after which a run without an end counts as broken off


def runs(folders=FOLDERS):
    """{name: file with the events of the robot program}, the newest run first."""
    found = {path.name.removesuffix(ROBOT): path for folder in folders for path in folder.rglob(f"*{ROBOT}")}
    return dict(sorted(found.items(), key=lambda item: item[1].name.split("_", 1)[-1], reverse=True))


def title(name):
    parts = NAME.fullmatch(name)
    if not parts:
        return name
    number, day, clock = parts.groups()
    return f"Problem {number}, {day[:4]}-{day[4:6]}-{day[6:]} {clock[:2]}:{clock[2:4]} UTC"


def new_lines(path, start):
    """The complete lines after position `start`, and where the next ones begin."""
    if not path.is_file():
        return [], start
    with path.open("rb") as file:
        file.seek(start)
        data = file.read()
    end = data.rfind(b"\n") + 1
    return [json.loads(line) for line in data[:end].splitlines()], start + end


def events_of(path, robot=0, tree=0):
    """New events of both programs in the order of time, with the positions to go on from."""
    other = path.with_name(path.name.removesuffix(ROBOT) + TREE)
    (first, robot), (second, tree) = new_lines(path, robot), new_lines(other, tree)
    newest = max((file.stat().st_mtime for file in (path, other) if file.is_file()), default=0)
    return {"events": sorted(first + second, key=lambda event: event["t"]), "robot": robot, "tree": tree,
            "quiet": time.time() - newest > QUIET}


def saved_page(name, path):
    """The page with one run inside. It needs no server."""
    data = json.dumps({"name": name, "title": title(name), **events_of(path)}).replace("</", "<\\/")
    return PAGE.read_text().replace("const SAVED = null;", f"const SAVED = {data};")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        address = urlparse(self.path)
        query = {key: values[0] for key, values in parse_qs(address.query).items()}
        if address.path == "/":
            self.answer(PAGE.read_bytes(), "text/html; charset=utf-8")
        elif address.path == "/runs":
            self.answer(json.dumps([{"name": name, "title": title(name)} for name in runs()]).encode())
        elif address.path == "/events" and query.get("run") in (known := runs()):
            self.answer(json.dumps(events_of(known[query["run"]], int(query.get("robot", 0)),
                                             int(query.get("tree", 0)))).encode())
        else:
            self.send_error(404)

    def answer(self, body, kind="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass  # the page asks several times in a second


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--list", action="store_true", help="list the runs that can be shown")
    parser.add_argument("--save-page", type=Path, metavar="FILE", help="write one run as a page of its own")
    parser.add_argument("--run", help="with --save-page: the name of the run; default: the newest")
    args = parser.parse_args()
    known = runs()
    if args.list:
        print("\n".join(f"{name}  {title(name)}" for name in known) or "No run with events yet.")
        return
    if args.save_page:
        name = args.run or next(iter(known), None)
        if name not in known:
            parser.exit(1, "There is no such run. Use --list to see them.\n")
        args.save_page.write_text(saved_page(name, known[name]))
        print(f"{title(name)} is in {args.save_page}")
        return
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError as error:
        parser.exit(1, f"Port {args.port} cannot be used ({error.strerror}). Try another one, "
                       f"for example --port {args.port + 1}.\n")
    print(f"Open http://localhost:{args.port} in the browser. {len(known)} saved runs. Ctrl+C ends the live view.",
          flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()
