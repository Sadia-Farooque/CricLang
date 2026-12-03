"""
CricLang Studio - browser-based interface for the CricLang compiler.

Run:   python web_gui.py
It starts a small local server (Python standard library only) and opens the
studio in your browser. Nothing is sent over the internet.
"""

import json
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from compiler import Compiler                # noqa: E402
from grammar import grammar_summary          # noqa: E402

PAGE = os.path.join(ROOT, "web", "index.html")
EXAMPLES = os.path.join(ROOT, "examples")


def ball_records(ast):
    """Ball-by-ball data for the 3D over view."""
    data = []
    if ast is None:
        return data
    for item in ast.items:
        if item.kind != "Innings":
            continue
        overs = []
        for ov in item.overs:
            balls = []
            for b in ov.balls:
                kind = b.type
                if kind == "runs" and b.runs in (4, 6):
                    kind = "boundary"
                if kind == "extra":
                    kind = b.extra                       # wd, nb, lb, b
                balls.append({"batter": b.batter, "kind": kind, "runs": b.runs,
                              "text": b.text.replace(" ;", ";"), "line": b.line})
            overs.append({"number": ov.number, "bowler": ov.bowler, "balls": balls})
        data.append({"bat": item.bat, "bowl": item.bowl, "overs": overs})
    return data


def to_json(result):
    front_ok = not (result.lex_errors or result.syntax_errors)
    sem_ok = front_ok and not result.semantic_errors
    runtime_error = any(str(o).startswith("Runtime error") for o in result.output)
    stages = {
        "lexical": "error" if result.lex_errors else "ok",
        "syntax": "error" if result.syntax_errors else "ok",
        "semantic": ("error" if result.semantic_errors else "ok") if front_ok else "skipped",
        "tac": "ok" if sem_ok else "skipped",
        "run": ("error" if runtime_error else "ok") if sem_ok else "skipped",
    }
    return {
        "stages": stages,
        "tokens": [{"type": t.type, "lexeme": t.lexeme, "line": t.line, "col": t.col}
                   for t in result.tokens],
        "errors": [{"phase": e.phase, "line": e.line, "col": e.col,
                    "message": e.message, "recovery": getattr(e, "recovery", "")}
                   for e in result.errors],
        "tree": result.parse_tree.to_dict() if result.parse_tree is not None else None,
        "trace": result.trace[:1500],
        "trace_total": len(result.trace),
        "symbols": result.symbol_table,
        "rules": result.rule_report,
        "tac": [str(ins) for ins in result.tac],
        "ball_updates": result.ball_updates,
        "updates_per_over": result.updates_per_over,
        "output": [str(o) for o in result.output],
        "innings": result.innings,
        "balls": ball_records(result.ast) if sem_ok else [],
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            with open(PAGE, "rb") as fh:
                self.reply(fh.read(), "text/html")
        elif self.path == "/api/examples":
            items = []
            for name in sorted(os.listdir(EXAMPLES)):
                if name.endswith(".cric"):
                    with open(os.path.join(EXAMPLES, name), encoding="utf-8") as fh:
                        items.append({"name": name, "source": fh.read()})
            self.reply(json.dumps(items))
        elif self.path == "/api/grammar":
            self.reply(json.dumps(grammar_summary()))
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/api/compile":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", 0))
        source = json.loads(self.rfile.read(length) or b"{}").get("source", "")
        try:
            body = to_json(Compiler(run=True).compile(source))
        except Exception as error:                      # keep the studio alive during a demo
            body = {"stages": {}, "errors": [{"phase": "Internal", "line": 0, "col": 0,
                    "message": f"Internal error: {error}", "recovery": ""}]}
        self.reply(json.dumps(body, default=str))


def main():
    server = None
    for port in range(8765, 8785):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    if server is None:
        print("No free port found.")
        return
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"CricLang Studio is running at {url}  (press Ctrl+C to stop)")
    if "--no-browser" not in sys.argv:
        threading.Timer(0.7, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
