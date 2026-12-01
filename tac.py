"""
Three-address code generation and execution for CricLang.

Owner: Abdul Qudoos
"""

from dataclasses import dataclass
from typing import Any, Iterable, List


@dataclass
class TACInstruction:
    op: str
    arg1: Any = None
    arg2: Any = None
    result: Any = None
    line: int = 0
    extra: Any = None

    def __str__(self):
        if self.op == "LABEL":
            return f"{self.result}:"
        if self.op == "GOTO":
            return f"  GOTO {self.arg1}"
        if self.op == "CONST":
            return f"  {self.result} = {self.arg1}"
        if self.op == "LOAD":
            return f"  {self.result} = LOAD {self.arg1}"
        if self.op == "STAT":
            return f"  {self.result} = {self.arg1}({self.arg2})"
        if self.op == "NOT":
            return f"  {self.result} = NOT {self.arg1}"
        if self.op == "IF_FALSE":
            return f"  IF_FALSE {self.arg1} GOTO {self.arg2}"
        if self.op in ("MATCH", "TEAM", "INNINGS", "OVER", "PRINT", "BALL"):
            args = " ".join("" if v is None else str(v) for v in (self.arg1, self.arg2, self.result) if v is not None)
            return f"  {self.op} {args}".rstrip()
        if self.result is not None and self.op not in ("ASSIGN", "LET", "PARAM"):
            return f"  {self.result} = {self.arg1} {self.op} {self.arg2}"
        if self.op in ("ASSIGN", "LET"):
            return f"  {self.result} = {self.arg1}"
        if self.op == "PRINT_EXPR":
            return f"  PRINT_EXPR {self.arg1}"
        if self.op == "STAT":
            return f"  {self.result} = {self.arg1}({self.arg2})"
        return f"  {self.op} {self.arg1 if self.arg1 is not None else ''} {self.arg2 if self.arg2 is not None else ''}".rstrip()


class TACGenerator:
    def __init__(self):
        self.code = []
        self.temp_count = 0
        self.label_count = 0

    def emit(self, op, arg1=None, arg2=None, result=None, line=0, extra=None):
        ins = TACInstruction(op, arg1, arg2, result, line, extra)
        self.code.append(ins)
        return ins

    def temp(self):
        self.temp_count += 1
        return f"t{self.temp_count}"

    def label(self):
        self.label_count += 1
        return f"L{self.label_count}"

    def generate(self, ast):
        self.emit("MATCH", ast.match.name if ast.match else "", ast.match.format if ast.match else "t20")
        for item in ast.items:
            if item.kind == "Team":
                self.emit("TEAM", item.name, tuple(p for p, _, _ in item.players), line=item.line)
            elif item.kind == "Innings":
                self.emit("INNINGS", item.bat, item.bowl, line=item.line)
                for ov in item.overs:
                    self.emit("OVER", ov.number, ov.bowler, line=ov.line)
                    for ball in ov.balls:
                        dismissal = getattr(ball, "dismissal", None)
                        fielder = getattr(ball, "fielder", None)
                        extra = getattr(ball, "extra", None)
                        self.emit("BALL", ball.batter, ball.type, ball.runs,
                                  ball.line, f"{dismissal}|{fielder}|{extra}")
            else:
                self._stmt(item)
        return self.code

    def generate_tac(self, ast):
        return self.generate(ast)

    def _stmt(self, stmt):
        if stmt.kind == "Let":
            value = self._expr(stmt.expr)
            self.emit("LET", value, result=stmt.name, line=stmt.line)
        elif stmt.kind == "Assign":
            value = self._expr(stmt.expr)
            self.emit("ASSIGN", value, result=stmt.name, line=stmt.line)
        elif stmt.kind == "Print":
            if stmt.string is not None:
                self.emit("PRINT", stmt.string, line=stmt.line)
            else:
                value = self._expr(stmt.expr)
                self.emit("PRINT_EXPR", value, line=stmt.line)
        elif stmt.kind == "If":
            cond = self._expr(stmt.cond)
            else_label = self.label()
            end_label = self.label()
            self.emit("IF_FALSE", cond, else_label, line=stmt.line)
            for child in stmt.then:
                self._stmt(child)
            self.emit("GOTO", end_label)
            self.emit("LABEL", result=else_label)
            for child in stmt.els or []:
                self._stmt(child)
            self.emit("LABEL", result=end_label)
        elif stmt.kind == "While":
            start = self.label()
            end = self.label()
            self.emit("LABEL", result=start)
            cond = self._expr(stmt.cond)
            self.emit("IF_FALSE", cond, end, line=stmt.line)
            for child in stmt.body:
                self._stmt(child)
            self.emit("GOTO", start)
            self.emit("LABEL", result=end)

    def _expr(self, expr):
        if expr.kind == "Num":
            if expr.type == "score":
                value = expr.value
            else:
                value = expr.value
            temp = self.temp()
            self.emit("CONST", value, result=temp, line=expr.line)
            return temp
        if expr.kind == "Var":
            temp = self.temp()
            self.emit("LOAD", expr.name, result=temp, line=expr.line)
            return temp
        if expr.kind == "Stat":
            temp = self.temp()
            self.emit("STAT", expr.stat, expr.arg, temp, line=expr.line)
            return temp
        if expr.kind == "Not":
            value = self._expr(expr.expr)
            temp = self.temp()
            self.emit("NOT", value, result=temp, line=expr.line)
            return temp
        if expr.kind == "Bin":
            left = self._expr(expr.left)
            right = self._expr(expr.right)
            temp = self.temp()
            self.emit(expr.op, left, right, temp, expr.line)
            return temp
        raise ValueError("Unknown expression node")

    def to_text(self):
        return "\n".join(str(ins) for ins in self.code)

    @property
    def instructions(self):
        return self.code


def generate_tac(ast):
    return TACGenerator().generate(ast)


def innings_totals(ast):
    totals = []
    for item in ast.items:
        if item.kind != "Innings":
            continue
        totals.append(_innings_totals(item))
    return totals


def _innings_totals(innings):
    runs = extras = wickets = legal_balls = 0
    bat_runs = {}
    bat_balls = {}
    bat_out = {}
    dismissals = {}
    score_runs = 0
    runs_by_batter = {}
    for ov in innings.overs:
        for ball in ov.balls:
            name = ball.batter
            bat_runs.setdefault(name, 0)
            bat_balls.setdefault(name, 0)
            ball_runs = ball.runs
            if ball.type == "extra":
                extras += ball_runs
                runs += ball_runs
                if ball.extra not in ("wd", "nb"):
                    legal_balls += 1
                    bat_balls[name] += 1
            else:
                legal_balls += 1
                bat_balls[name] += 1
                if ball.type == "runs":
                    bat_runs[name] += ball_runs
                    runs += ball_runs
                    score_runs += ball_runs
                elif ball.type == "dot":
                    pass
            if ball.type == "out":
                wickets += 1
                dismissal = getattr(ball, "dismissal", "bowled")
                bat_out[name] = True
                dismissals[name] = dismissal
    overs = overs_value(legal_balls)
    return {
        "bat": innings.bat,
        "bowl": innings.bowl,
        "runs": runs,
        "wickets": wickets,
        "extras": extras,
        "balls": legal_balls,
        "overs": overs,
        "bat_runs": bat_runs,
        "bat_balls": bat_balls,
        "bat_out": bat_out,
        "dismissals": dismissals,
    }


def overs_value(legal_balls):
    complete, remainder = divmod(legal_balls, 6)
    return float(f"{complete}.{remainder}")


class TACExecutor:
    def __init__(self):
        self.vars = {}
        self.output = []
        self.teams = {}
        self.innings = []
        self.current_innings = None
        self.player_stats = {}

    def execute(self, code_or_ast):
        ast = code_or_ast if hasattr(code_or_ast, "items") else None
        if ast is not None:
            code = TACGenerator().generate(ast)
            totals = {t["bat"]: t for t in innings_totals(ast)}
        elif isinstance(code_or_ast, Iterable) and not isinstance(code_or_ast, (str, bytes)):
            code = list(code_or_ast)
            totals = {}
        else:
            raise TypeError("TACExecutor needs an AST or an iterable of TACInstruction objects")

        ip = 0
        temps = {}
        labels = {}
        for i, ins in enumerate(code):
            if ins.op == "LABEL":
                labels[ins.result] = i
        loops = 0

        while ip < len(code):
            ins = code[ip]
            op = ins.op
            if op == "MATCH":
                pass
            elif op == "TEAM":
                players = tuple(ins.arg2) if isinstance(ins.arg2, (tuple, list)) else ()
                self.teams[ins.arg1] = {"players": players}
            elif op == "INNINGS":
                match = next((t for t in self.innings if t["bat"] == ins.arg1), None)
                if match is None:
                    match = {
                        "bat": ins.arg1, "bowl": ins.arg2, "runs": 0, "wickets": 0,
                        "extras": 0, "balls": 0, "overs": 0.0,
                        "bat_runs": {}, "bat_balls": {}, "bat_out": {}, "dismissals": {},
                    }
                    self.innings.append(match)
                self.current_innings = match
            elif op == "OVER":
                pass
            elif op == "BALL":
                self._ball(ins)
            elif op == "CONST":
                temps[ins.result] = ins.arg1
            elif op == "LET":
                self.vars[ins.result] = self._resolve(ins.arg1, temps)
            elif op == "ASSIGN":
                self.vars[ins.result] = self._resolve(ins.arg1, temps)
            elif op == "LOAD":
                temps[ins.result] = self.vars.get(ins.arg1, 0)
            elif op == "STAT":
                temps[ins.result] = self._stat(ins.arg1, ins.arg2, totals)
            elif op in ("+", "-", "*", "/", "<", "<=", ">", ">=", "==", "!=", "&&", "||"):
                left = self._resolve(ins.arg1, temps)
                right = self._resolve(ins.arg2, temps)
                temps[ins.result] = self._binary(op, left, right)
            elif op == "NOT":
                temps[ins.result] = not bool(self._resolve(ins.arg1, temps))
            elif op == "PRINT":
                self.output.append(str(ins.arg1))
            elif op == "PRINT_EXPR":
                self.output.append(str(self._resolve(ins.arg1, temps)))
            elif op == "IF_FALSE":
                if not bool(self._resolve(ins.arg1, temps)):
                    ip = labels[ins.arg2]
                    continue
            elif op == "GOTO":
                ip = labels[ins.arg1]
                continue

            ip += 1
            loops += 1
            if loops > 100000:
                raise RuntimeError("TAC execution exceeded 100000 steps (possible infinite while loop)")

        return {"output": self.output, "innings": self.innings, "variables": self.vars}

    def _resolve(self, value, temps):
        if isinstance(value, str) and value in temps:
            return temps[value]
        if isinstance(value, str) and value in self.vars:
            return self.vars[value]
        return value

    def _binary(self, op, left, right):
        if op == "+": return left + right
        if op == "-": return left - right
        if op == "*": return left * right
        if op == "/": return left / right if right != 0 else float("inf")
        if op == "<": return left < right
        if op == "<=": return left <= right
        if op == ">": return left > right
        if op == ">=": return left >= right
        if op == "==": return left == right
        if op == "!=": return left != right
        if op == "&&": return bool(left) and bool(right)
        if op == "||": return bool(left) or bool(right)
        raise ValueError(f"Unknown TAC operator {op}")

    def _stat(self, stat, team, totals):
        if team not in totals:
            return 0
        t = totals[team]
        if stat == "score": return (t["runs"], 0)
        if stat == "wickets": return t["wickets"]
        if stat == "overs": return t["overs"]
        if stat == "runrate":
            balls = t["balls"]
            return (t["runs"] * 6.0 / balls) if balls else 0.0
        if stat == "runs": return t["runs"]
        if stat == "balls": return t["balls"]
        if stat == "extras": return t["extras"]
        return 0

    def run(self, code_or_ast):
        return self.execute(code_or_ast)

    def _ball(self, ins):
        if self.current_innings is None:
            return
        batter = ins.arg1
        kind = ins.arg2
        runs = ins.arg1 if False else ins.extra
        if kind == "runs":
            value = ins.result
        elif kind == "extra":
            value = ins.result
        elif kind == "dot":
            value = 0
        else:
            value = 0

        current = self.current_innings
        current["bat_runs"].setdefault(batter, 0)
        current["bat_balls"].setdefault(batter, 0)
        is_extra = kind == "extra"
        packed = ins.extra or ""
        extra_name = packed.split("|")[-1]
        if kind == "runs":
            current["runs"] += value
            current["bat_runs"][batter] += value
            current["balls"] += 1
            current["bat_balls"][batter] += 1
        elif kind == "dot":
            current["balls"] += 1
            current["bat_balls"][batter] += 1
        elif is_extra:
            current["extras"] += value
            current["runs"] += value
            if extra_name not in ("wd", "nb"):
                current["balls"] += 1
                current["bat_balls"][batter] += 1
        if kind == "out":
            current["wickets"] += 1
            current["bat_out"][batter] = True
            dismissal = packed.split("|")[0] if packed else "out"
            current["dismissals"][batter] = dismissal
        complete, remainder = divmod(current["balls"], 6)
        current["overs"] = float(f"{complete}.{remainder}")


def execute_tac(code_or_ast):
    return TACExecutor().execute(code_or_ast)

