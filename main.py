"""
Command-line runner for CricLang.

Usage:
  python main.py program.cric
  python main.py -              # read source from stdin
"""

import argparse
import sys
from pathlib import Path

from compiler import Compiler


def format_scorecard(result):
    lines = []
    for index, inn in enumerate(result.innings, 1):
        line = (f"Innings {index}: {inn['bat']} vs {inn['bowl']} "
                f"{inn['runs']}/{inn['wickets']} "
                f"in {inn['overs']:.1f} overs "
                f"(extras {inn['extras']})")
        lines.append(line)
        for batter, runs in inn["bat_runs"].items():
            balls = inn["bat_balls"].get(batter, 0)
            suffix = inn["dismissals"].get(batter)
            status = suffix if suffix else "not out"
            lines.append(f"  {batter}: {runs} ({balls}) - {status}")
        for b in inn.get("bowlers", []):
            lines.append(f"  {b['name']}: {b['overs']} overs, {b['runs']} runs, {b['wickets']} wkts")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="CricLang compiler and runner")
    parser.add_argument("file", nargs="?", help="CricLang source file, or '-' for stdin")
    parser.add_argument("--no-run", action="store_true", help="Compile without executing")
    parser.add_argument("--tac", action="store_true", help="Print generated three-address code")
    parser.add_argument("--gui", action="store_true", help="Open the graphical interface")
    args = parser.parse_args(argv)

    if args.gui or (args.file is None and not args.no_run and not args.tac):
        from ui.app import launch
        launch()
        return 0

    if args.file and args.file != "-":
        source = Path(args.file).read_text(encoding="utf-8")
    else:
        source = sys.stdin.read()

    result = Compiler(run=not args.no_run).compile(source)

    if result.errors:
        for error in result.errors:
            print(f"{error.phase} error at {error.line}:{error.col}: {error.message}", file=sys.stderr)
        return 1

    if args.tac:
        print("Three-address code:")
        for instruction in result.tac:
            print(instruction)
    scorecard = format_scorecard(result)
    if scorecard:
        print(scorecard)
    for text in result.output:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
