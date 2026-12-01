"""
Three-address code generation and execution for CricLang.

Owner: Abdul Qudoos

Every instruction has at most one operator on the right-hand side:
    x = y op z      x = y      x = ! y
    if x relop y goto L      goto L      L:      print x

Ball records are translated into counter updates:
    runs ball        team.runs, batter.runs, batter.balls, team.legal, bowler.conceded   (5)
    dot ball         batter.balls, team.legal                                            (2)
    wide / no-ball   team.runs, team.extras, bowler.conceded   - not a legal ball        (3)
    leg-bye / bye    team.runs, team.extras, batter.balls, team.legal - not the bowler's (4)
    wicket           team.wkts, team.legal, batter.balls, bowler.wkts                    (4)

Conditions use short-circuit jumps: for a && b the second test only runs if the
first one was true; for a || b only if the first one was false.
"""

from dataclasses import dataclass, field
from typing import Any, List


@dataclass
class TACInstruction:
    op: str                      # assign | bin | not | if | goto | label | print | print_score
    args: List[Any] = field(default_factory=list)
    comment: str = ""
    line: int = 0

    def __str__(self):
        a = self.args
        if self.op == "label":
            text = f"{a[0]}:"
        elif self.op == "assign":
            text = f"    {a[0]} = {fmt(a[1])}"
        elif self.op == "bin":
            text = f"    {a[0]} = {fmt(a[1])} {a[2]} {fmt(a[3])}"
        elif self.op == "not":
            text = f"    {a[0]} = ! {fmt(a[1])}"
        elif self.op == "if":
            text = f"    if {fmt(a[0])} {a[1]} {fmt(a[2])} goto {a[3]}"
        elif self.op == "goto":
            text = f"    goto {a[0]}"
        elif self.op == "print":
            text = f"    print {fmt(a[0])}"
        elif self.op == "print_score":
            text = f'    print {fmt(a[0])} "/" {fmt(a[1])}'
        else:
            text = f"    {self.op} {a}"
        if self.comment:
            text = f"{text:<38} // {self.comment}"
        return text


def fmt(value):
    if isinstance(value, float):
        return str(round(value, 4))
    return str(value)


# ======================================================================
#                              Generator
# ======================================================================
class TACGenerator:
    def __init__(self):
        self.code = []
        self.temp_count = 0
        self.label_count = 0
        self.ball_updates = 0
        self.updates_per_over = []      # (team, over number, updates)
        self.innings_meta = []          # batting order, dismissals, bowlers, for the scorecard
        self.score_vars = set()         # variables that hold a score (runs/wickets pair)

    def emit(self, op, *args, comment="", line=0):
        ins = TACInstruction(op, list(args), comment, line)
        self.code.append(ins)
        return ins

    def temp(self):
        self.temp_count += 1
        return f"t{self.temp_count}"

    def label(self):
        self.label_count += 1
        return f"L{self.label_count}"

    def add(self, counter, amount, comment=""):
        self.emit("bin", counter, counter, "+", amount, comment=comment)
        self.ball_updates += 1

    # ------------------------------------------------------------------
    def generate(self, ast, statements=True):
        for item in ast.items:
            if item.kind == "Innings":
                self._innings(item)
            elif statements and item.kind in ("Let", "Assign", "Print", "If", "While"):
                self._stmt(item)
        self._renumber_labels()
        return self.code

    def generate_tac(self, ast):
        return self.generate(ast)

    # inherited attributes: batting team -> over -> bowler -> each ball
    def _innings(self, inn):
        meta = {"bat": inn.bat, "bowl": inn.bowl, "batters": [], "dismissals": {},
                "bowlers": [], "bowler_balls": {}}
        self.innings_meta.append(meta)
        team = inn.bat
        for ov in inn.overs:
            before = self.ball_updates
            if ov.bowler not in meta["bowlers"]:
                meta["bowlers"].append(ov.bowler)
            for ball in ov.balls:
                if ball.batter not in meta["batters"]:
                    meta["batters"].append(ball.batter)
                self._ball(ball, team, ov.bowler, meta)
            self.updates_per_over.append((team, ov.number, self.ball_updates - before))

    def _ball(self, b, team, bowler, meta):
        note = b.text
        legal = True
        if b.type == "runs":
            self.add(f"{team}.runs", b.runs, note)
            self.add(f"{b.batter}.runs", b.runs)
            self.add(f"{b.batter}.balls", 1)
            self.add(f"{team}.legal", 1)
            self.add(f"{bowler}.conceded", b.runs)
        elif b.type == "dot":
            self.add(f"{b.batter}.balls", 1, note)
            self.add(f"{team}.legal", 1)
        elif b.type == "extra" and b.extra in ("wd", "nb"):
            legal = False
            self.add(f"{team}.runs", b.runs, note)
            self.add(f"{team}.extras", b.runs)
            self.add(f"{bowler}.conceded", b.runs)
        elif b.type == "extra":                      # leg-bye or bye
            self.add(f"{team}.runs", b.runs, note)
            self.add(f"{team}.extras", b.runs)
            self.add(f"{b.batter}.balls", 1)
            self.add(f"{team}.legal", 1)
        else:                                        # wicket
            self.add(f"{team}.wkts", 1, note)
            self.add(f"{team}.legal", 1)
            self.add(f"{b.batter}.balls", 1)
            if b.dismissal != "runout":              # a run out is not credited to the bowler
                self.add(f"{bowler}.wkts", 1)
            meta["dismissals"][b.batter] = dismissal_text(b, bowler)
        if legal:
            meta["bowler_balls"][bowler] = meta["bowler_balls"].get(bowler, 0) + 1

    # ------------------------------------------------------------------
    def _stmt(self, s):
        k = s.kind
        if k in ("Let", "Assign"):
            if k == "Let" and self._is_score(s.expr):
                self.score_vars.add(s.name)
            if s.name in self.score_vars:
                runs, wkts = self._score_parts(s.expr)
                self.emit("assign", f"{s.name}.runs", runs, comment=f"{s.name} = score", line=s.line)
                self.emit("assign", f"{s.name}.wkts", wkts)
            else:
                value = self._expr(s.expr)
                self.emit("assign", s.name, value, line=s.line)
        elif k == "Print":
            if s.string is not None:
                self.emit("print", f'"{s.string}"', line=s.line)
            elif self._is_score(s.expr):
                runs, wkts = self._score_parts(s.expr)
                self.emit("print_score", runs, wkts, line=s.line)
            else:
                self.emit("print", self._expr(s.expr), line=s.line)
        elif k == "If":
            l_true, l_false = self.label(), self.label()
            self._cond(s.cond, l_true, l_false)
            self.emit("label", l_true)
            for child in s.then:
                self._stmt(child)
            if s.els:
                l_end = self.label()
                self.emit("goto", l_end)
                self.emit("label", l_false)
                for child in s.els:
                    self._stmt(child)
                self.emit("label", l_end)
            else:
                self.emit("label", l_false)
        elif k == "While":
            l_test, l_body, l_exit = self.label(), self.label(), self.label()
            self.emit("label", l_test)
            self._cond(s.cond, l_body, l_exit)
            self.emit("label", l_body)
            for child in s.body:
                self._stmt(child)
            self.emit("goto", l_test)
            self.emit("label", l_exit)

    def _cond(self, e, l_true, l_false):
        """Jump to l_true if e holds, otherwise to l_false (short-circuit)."""
        if e.kind == "Not":
            return self._cond(e.expr, l_false, l_true)
        if e.kind == "Bin" and e.op == "&&":
            middle = self.label()
            self._cond(e.left, middle, l_false)
            self.emit("label", middle)
            self._cond(e.right, l_true, l_false)
            return
        if e.kind == "Bin" and e.op == "||":
            middle = self.label()
            self._cond(e.left, l_true, middle)
            self.emit("label", middle)
            self._cond(e.right, l_true, l_false)
            return
        left, right, op = e.left, e.right, e.op
        # overs(T) relop x.y  ->  T.legal relop x*6 + y  (overs are stored as legal balls)
        if left.kind == "Stat" and left.stat == "overs" and right.kind == "Num" and right.type == "decimal":
            whole, part = right.text.split(".")
            self.emit("if", f"{left.arg}.legal", op, int(whole) * 6 + int(part), l_true, line=e.line)
            self.emit("goto", l_false)
            return
        a = self._expr(left)
        b = self._expr(right)
        self.emit("if", a, op, b, l_true, line=e.line)
        self.emit("goto", l_false)

    def _expr(self, e):
        k = e.kind
        if k == "Num":
            return e.value[0] if e.type == "score" else e.value     # a score compares by its runs
        if k == "Var":
            return f"{e.name}.runs" if e.name in self.score_vars else e.name
        if k == "Stat":
            x = e.arg
            is_team = getattr(e, "argkind", "team") == "team"
            if e.stat in ("runs", "score"):
                return f"{x}.runs"
            if e.stat == "wickets":
                return f"{x}.wkts"
            if e.stat == "extras":
                return f"{x}.extras"
            if e.stat == "balls":
                return f"{x}.legal" if is_team else f"{x}.balls"
            if e.stat == "runrate":
                t1 = self.temp()
                self.emit("bin", t1, f"{x}.runs", "*", 6, comment=f"runrate({x})")
                t2 = self.temp()
                self.emit("bin", t2, t1, "/", f"{x}.legal")
                return t2
            if e.stat == "overs":
                t1, t2, t3, t4 = self.temp(), self.temp(), self.temp(), self.temp()
                self.emit("bin", t1, f"{x}.legal", "div", 6, comment=f"overs({x}) as x.y")
                self.emit("bin", t2, f"{x}.legal", "mod", 6)
                self.emit("bin", t3, t2, "/", 10)
                self.emit("bin", t4, t1, "+", t3)
                return t4
        if k == "Bin":
            a = self._expr(e.left)          # left operand first: left associativity
            b = self._expr(e.right)
            t = self.temp()
            self.emit("bin", t, a, e.op, b, line=e.line)
            return t
        if k == "Not":
            a = self._expr(e.expr)
            t = self.temp()
            self.emit("not", t, a)
            return t
        raise ValueError(f"Cannot translate expression {k}")

    def _is_score(self, e):
        return ((e.kind == "Num" and e.type == "score")
                or (e.kind == "Stat" and e.stat == "score")
                or (e.kind == "Var" and e.name in self.score_vars))

    def _score_parts(self, e):
        if e.kind == "Num":
            return e.value
        if e.kind == "Var":
            return f"{e.name}.runs", f"{e.name}.wkts"
        return f"{e.arg}.runs", f"{e.arg}.wkts"

    def _renumber_labels(self):
        """Number labels in order of first use, so the listing reads top to bottom."""
        order = {}
        for ins in self.code:
            for a in ins.args:
                if isinstance(a, str) and a.startswith("L") and a[1:].isdigit() and a not in order:
                    order[a] = f"L{len(order) + 1}"
        for ins in self.code:
            ins.args = [order.get(a, a) if isinstance(a, str) else a for a in ins.args]

    def to_text(self):
        return "\n".join(str(ins) for ins in self.code)

    @property
    def instructions(self):
        return self.code


def dismissal_text(ball, bowler):
    how = ball.dismissal
    if how == "caught":
        return f"c {ball.fielder} b {bowler}"
    if how == "lbw":
        return f"lbw b {bowler}"
    if how == "stumped":
        return f"st b {bowler}"
    if how == "runout":
        return "run out"
    return f"b {bowler}"


def generate_tac(ast):
    return TACGenerator().generate(ast)


# ======================================================================
#                              Executor
# ======================================================================
class TACExecutor:
    MAX_STEPS = 100000

    def __init__(self):
        self.memory = {}
        self.output = []
        self.steps = 0

    def value(self, x):
        if isinstance(x, (int, float)):
            return x
        if isinstance(x, str) and x.startswith('"'):
            return x[1:-1]
        return self.memory.get(x, 0)            # counters and variables start at 0

    def execute(self, code_or_ast):
        if hasattr(code_or_ast, "items"):        # an AST: generate the code first
            gen = TACGenerator()
            code = gen.generate(code_or_ast)
            meta = gen.innings_meta
        else:
            code = list(code_or_ast)
            meta = []
        labels = {ins.args[0]: i for i, ins in enumerate(code) if ins.op == "label"}

        pc = 0
        while pc < len(code):
            self.steps += 1
            if self.steps > self.MAX_STEPS:
                raise RuntimeError(f"Execution stopped after {self.MAX_STEPS} steps "
                                   f"(possible infinite while loop)")
            ins = code[pc]
            a = ins.args
            if ins.op == "assign":
                self.memory[a[0]] = self.value(a[1])
            elif ins.op == "bin":
                self.memory[a[0]] = self.arith(self.value(a[1]), a[2], self.value(a[3]), ins)
            elif ins.op == "not":
                self.memory[a[0]] = not self.value(a[1])
            elif ins.op == "if":
                if self.compare(self.value(a[0]), a[1], self.value(a[2])):
                    pc = labels[a[3]]
                    continue
            elif ins.op == "goto":
                pc = labels[a[0]]
                continue
            elif ins.op == "print":
                self.output.append(fmt(self.value(a[0])))
            elif ins.op == "print_score":
                self.output.append(f"{fmt(self.value(a[0]))}/{fmt(self.value(a[1]))}")
            pc += 1

        return {"output": self.output, "variables": self.memory,
                "innings": build_innings(meta, self.memory)}

    def run(self, code_or_ast):
        return self.execute(code_or_ast)

    @staticmethod
    def arith(x, op, y, ins):
        if op == "+":
            return x + y
        if op == "-":
            return x - y
        if op == "*":
            return x * y
        if op == "/":
            if y == 0:
                raise RuntimeError(f"Division by zero in '{str(ins).strip()}' "
                                   f"(for example a run rate before any legal ball)")
            return x / y
        if op == "div":
            return x // y
        if op == "mod":
            return x % y
        raise RuntimeError(f"Unknown operator {op}")

    @staticmethod
    def compare(x, op, y):
        return {"<": x < y, "<=": x <= y, ">": x > y, ">=": x >= y,
                "==": x == y, "!=": x != y}[op]


def execute_tac(code_or_ast):
    return TACExecutor().execute(code_or_ast)


# ======================================================================
#                              Scorecard
# ======================================================================
def build_innings(meta, mem):
    cards = []
    for m in meta:
        team = m["bat"]
        legal = mem.get(f"{team}.legal", 0)
        runs = mem.get(f"{team}.runs", 0)
        complete, rest = divmod(legal, 6)
        bowlers = []
        for name in m["bowlers"]:
            balls = m["bowler_balls"].get(name, 0)
            conceded = mem.get(f"{name}.conceded", 0)
            bowlers.append({"name": name, "overs": f"{balls // 6}.{balls % 6}", "runs": conceded,
                            "wickets": mem.get(f"{name}.wkts", 0),
                            "economy": round(conceded * 6 / balls, 2) if balls else 0.0})
        cards.append({
            "bat": team, "bowl": m["bowl"],
            "runs": runs, "wickets": mem.get(f"{team}.wkts", 0),
            "extras": mem.get(f"{team}.extras", 0),
            "balls": legal, "overs": float(f"{complete}.{rest}"),
            "run_rate": round(runs * 6 / legal, 2) if legal else 0.0,
            "bat_runs": {p: mem.get(f"{p}.runs", 0) for p in m["batters"]},
            "bat_balls": {p: mem.get(f"{p}.balls", 0) for p in m["batters"]},
            "dismissals": dict(m["dismissals"]),
            "bowlers": bowlers,
        })
    return cards


def innings_totals(ast):
    """Scorecard for every innings, computed by running only the ball-by-ball TAC."""
    gen = TACGenerator()
    code = gen.generate(ast, statements=False)
    executor = TACExecutor()
    executor.execute(code)
    return build_innings(gen.innings_meta, executor.memory)
