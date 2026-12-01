"""
CricLang Semantic Analyzer + Symbol Table
Owner: Sadia Fatima

One top-to-bottom pass over the AST (declarations must come before use).
Checks the 12 cricket rules from the report and the type rules.

Types: runs (integer), decimal, score, bool (only in conditions), string (only in print).
"""

FORMAT_LIMITS = {"t20": (20, 4), "odi": (50, 10)}     # (max overs, bowler quota)

RULES = [
    (1, "Each team has exactly 11 distinct players"),
    (2, "Batter belongs to batting team; bowler and catcher to fielding team"),
    (3, "Runs off a ball are 0–6 (extras within limits)"),
    (4, "An over has six legal balls (wides/no-balls excluded; final over may be incomplete)"),
    (5, "Overs are consecutive and within the T20 (20) / ODI (50) limit"),
    (6, "A bowler cannot bowl consecutive overs"),
    (7, "A bowler cannot exceed the format quota (T20: 4, ODI: 10)"),
    (8, "At most 10 wickets in an innings"),
    (9, "A dismissed batter cannot bat again"),
    (10, "Over values (x.y with y ≤ 5) and score literals are valid"),
    (11, "Types are compatible (conditions, assignments, comparisons, statistics)"),
    (12, "Teams, players and variables are declared before use"),
]

STAT_TYPE = {"score": "score", "wickets": "runs", "overs": "decimal",
             "runrate": "decimal", "runs": "runs", "balls": "runs", "extras": "runs"}
TEAM_ONLY = {"score", "overs", "runrate", "extras"}


class SemErr:
    def __init__(self, rule, line, col, message):
        self.phase = "Semantic"
        self.rule = rule
        self.line = line
        self.col = col
        self.message = message
        self.recovery = f"Rule {rule}"


class Analyzer:
    def __init__(self, ast):
        self.ast = ast
        self.errors = []
        self.teams = {}        # name -> {players: [...], line, batted: bool}
        self.players = {}      # name -> team
        self.vars = {}         # name -> {type, line}
        self.innings = []      # per-innings metadata for the scorecard
        self.rule_fail = {n: 0 for n, _ in RULES}
        self.fmt = ast.match.format if ast.match else "t20"
        self.max_overs, self.quota = FORMAT_LIMITS[self.fmt]

    def err(self, rule, line, col, msg):
        self.rule_fail[rule] += 1
        self.errors.append(SemErr(rule, line, col, msg))

    # ------------------------------------------------------------------
    def run(self):
        for item in self.ast.items:
            if item.kind == "Team":
                self.team(item)
            elif item.kind == "Innings":
                self.do_innings(item)
            else:
                self.stmt(item)
        return self

    # ---------------- declarations ----------------
    def team(self, t):
        if t.name in self.teams:
            self.err(12, t.line, t.col, f"Team '{t.name}' is declared twice")
            return
        if t.name in self.players or t.name in self.vars:
            self.err(12, t.line, t.col, f"Name '{t.name}' is already used")
        names = [p for p, _, _ in t.players]
        seen = set()
        for p, l, c in t.players:
            if p in seen:
                self.err(1, l, c, f"Player '{p}' appears twice in team {t.name}")
            elif p in self.players:
                self.err(1, l, c, f"Player '{p}' is already in team {self.players[p]}")
            seen.add(p)
        distinct = len(set(names))
        if distinct != 11:
            self.err(1, t.line, t.col, f"Team {t.name} has {distinct} distinct players (exactly 11 required)")
        self.teams[t.name] = {"players": names, "line": t.line, "batted": False}
        for p in names:
            self.players.setdefault(p, t.name)

    # ---------------- innings and balls ----------------
    def do_innings(self, inn):
        bat, bowl = inn.bat, inn.bowl
        ok = True
        for name, pos in ((bat, inn.bat_pos), (bowl, inn.bowl_pos)):
            if name not in self.teams:
                self.err(12, pos[0], pos[1], f"Team '{name}' is not declared (declare teams before the innings)")
                ok = False
        if bat == bowl:
            self.err(2, inn.line, inn.col, f"A team cannot play against itself ('{bat} vs {bowl}')")
        if ok and self.teams[bat]["batted"]:
            self.err(12, inn.line, inn.col, f"Team {bat} has already batted")
        if ok:
            self.teams[bat]["batted"] = True
        bat_players = set(self.teams[bat]["players"]) if bat in self.teams else set()
        bowl_players = set(self.teams[bowl]["players"]) if bowl in self.teams else set()

        meta = {"bat": bat, "bowl": bowl, "batters": [], "dismissal": {}, "bowlers": [],
                "bowler_balls": {}, "overs": []}
        wickets = 0
        dismissed = set()
        prev_bowler = None
        expected = 1
        bowler_overs = {}
        n_overs = len(inn.overs)

        for idx, ov in enumerate(inn.overs):
            # rule 5: consecutive and within limit
            if ov.number != expected:
                self.err(5, ov.line, ov.col, f"Over {ov.number} is out of sequence (expected over {expected})")
            if ov.number > self.max_overs:
                self.err(5, ov.line, ov.col, f"Over {ov.number} exceeds the {self.fmt.upper()} limit of {self.max_overs} overs")
            expected = ov.number + 1
            # rule 2: bowler in fielding team
            bl, bc = ov.bowler_pos
            if ok and ov.bowler not in bowl_players:
                where = f"in team {self.players[ov.bowler]}" if ov.bowler in self.players else "not declared"
                self.err(2, bl, bc, f"Bowler '{ov.bowler}' is not in fielding team {bowl} ({where})")
            # rule 6: consecutive overs
            if ov.bowler == prev_bowler:
                self.err(6, bl, bc, f"{ov.bowler} cannot bowl two consecutive overs (overs {ov.number - 1} and {ov.number})")
            prev_bowler = ov.bowler
            # rule 7: quota
            bowler_overs[ov.bowler] = bowler_overs.get(ov.bowler, 0) + 1
            if bowler_overs[ov.bowler] == self.quota + 1:
                self.err(7, bl, bc, f"{ov.bowler} exceeds the {self.fmt.upper()} quota of {self.quota} overs")
            if ov.bowler not in meta["bowlers"]:
                meta["bowlers"].append(ov.bowler)

            legal = 0
            over_runs = 0
            for b in ov.balls:
                if wickets >= 10:
                    self.err(8, b.line, b.col, f"Ball after the innings ended: all 10 wickets have fallen")
                    continue
                # rule 2: batter in batting team
                if ok and b.batter not in bat_players:
                    where = f"plays for {self.players[b.batter]}" if b.batter in self.players else "is not declared"
                    self.err(2, b.line, b.col, f"Batter '{b.batter}' is not in batting team {bat} ({where})")
                # rule 9: dismissed batter
                if b.batter in dismissed:
                    self.err(9, b.line, b.col, f"{b.batter} is already out and cannot bat again")
                if b.batter not in meta["batters"]:
                    meta["batters"].append(b.batter)
                # rule 3: runs range
                if b.type == "runs" and not (0 <= b.runs <= 6):
                    self.err(3, b.line, b.col, f"{b.runs} runs off one ball is impossible (runs must be 0–6)")
                if b.type == "extra":
                    lim = 7 if b.extra in ("wd", "nb") else 6
                    if not (1 <= b.runs <= lim):
                        self.err(3, b.line, b.col, f"Extra '{b.runs}{b.extra}' is out of range (1–{lim})")
                is_legal = not (b.type == "extra" and b.extra in ("wd", "nb"))
                if is_legal:
                    legal += 1
                    if legal == 7:
                        self.err(4, b.line, b.col, f"Over {ov.number} has more than six legal balls ('{b.text}' is the 7th)")
                    meta["bowler_balls"][ov.bowler] = meta["bowler_balls"].get(ov.bowler, 0) + 1
                over_runs += b.runs
                if b.type == "out":
                    wickets += 1
                    dismissed.add(b.batter)
                    if wickets == 11:
                        self.rule_fail[8] += 0
                    if b.dismissal == "caught":
                        fl, fc = b.fielder_pos
                        if ok and b.fielder not in bowl_players:
                            self.err(2, fl, fc, f"Catcher '{b.fielder}' is not in fielding team {bowl}")
                        meta["dismissal"][b.batter] = f"c {b.fielder} b {ov.bowler}"
                    elif b.dismissal == "runout":
                        meta["dismissal"][b.batter] = "run out"
                    elif b.dismissal == "stumped":
                        meta["dismissal"][b.batter] = f"st b {ov.bowler}"
                    elif b.dismissal == "lbw":
                        meta["dismissal"][b.batter] = f"lbw b {ov.bowler}"
                    else:
                        meta["dismissal"][b.batter] = f"b {ov.bowler}"
            is_last = idx == n_overs - 1
            if legal < 6 and not is_last and wickets < 10:
                self.err(4, ov.line, ov.col, f"Over {ov.number} has only {legal} legal ball{'' if legal == 1 else 's'} (only the final over may be incomplete)")
            meta["overs"].append({"number": ov.number, "bowler": ov.bowler, "legal": legal, "runs": over_runs})
        if wickets > 10:
            self.err(8, inn.line, inn.col, f"{wickets} wickets in one innings (maximum 10)")
        self.innings.append(meta)

    # ---------------- statements ----------------
    def stmt(self, s):
        k = s.kind
        if k == "Let":
            t = self.expr(s.expr)
            if s.name in self.vars:
                self.err(12, s.line, s.col, f"Variable '{s.name}' is already declared (line {self.vars[s.name]['line']})")
            elif s.name in self.teams or s.name in self.players:
                self.err(12, s.line, s.col, f"'{s.name}' is a team/player name and cannot be a variable")
            if t == "bool":
                self.err(11, s.line, s.col, f"A truth value cannot be stored in variable '{s.name}'")
                t = None
            if s.name not in self.vars:
                self.vars[s.name] = {"type": t or "runs", "line": s.line}
        elif k == "Assign":
            t = self.expr(s.expr)
            if s.name not in self.vars:
                self.err(12, s.line, s.col, f"Variable '{s.name}' is assigned before it is declared (use 'let')")
                return
            vt = self.vars[s.name]["type"]
            if t == "bool":
                self.err(11, s.line, s.col, "A truth value cannot be stored in a variable")
            elif t and not self.assignable(vt, t):
                self.err(11, s.line, s.col, f"Cannot assign a {t} value to '{s.name}' (type {vt})")
        elif k == "Print":
            if s.expr is not None:
                t = self.expr(s.expr)
                if t == "bool":
                    self.err(11, s.line, s.col, "Cannot print a truth value (use if to test it)")
        elif k == "If":
            self.cond(s.cond)
            for x in s.then:
                self.stmt(x)
            for x in (s.els or []):
                self.stmt(x)
        elif k == "While":
            self.cond(s.cond)
            for x in s.body:
                self.stmt(x)

    def assignable(self, target, value):
        if target == value:
            return True
        return target == "decimal" and value == "runs"

    def cond(self, e):
        t = self.expr(e)
        if t and t != "bool":
            self.err(11, e.line, e.col, f"Condition must be a comparison (truth value), not a {t} value")

    # ---------------- expressions ----------------
    def expr(self, e):
        k = e.kind
        if k == "Num":
            if e.type == "score":
                r, w = e.value
                if w > 10:
                    self.err(10, e.line, e.col, f"Score literal {e.text} has more than 10 wickets")
            return e.type
        if k == "Var":
            if e.name in self.vars:
                return self.vars[e.name]["type"]
            if e.name in self.teams or e.name in self.players:
                self.err(11, e.line, e.col, f"'{e.name}' is a team/player; use a statistic such as runs({e.name})")
                return None
            self.err(12, e.line, e.col, f"Variable '{e.name}' is used before it is declared")
            return None
        if k == "Stat":
            if e.arg in self.teams:
                if e.stat in ("runrate", "overs") and not self.teams[e.arg]["batted"]:
                    self.err(12, e.line, e.col, f"{e.stat}({e.arg}): {e.arg} has not batted yet")
                e.argkind = "team"
            elif e.arg in self.players:
                if e.stat in TEAM_ONLY:
                    self.err(11, e.line, e.col, f"{e.stat}() needs a team, but '{e.arg}' is a player")
                e.argkind = "player"
            else:
                self.err(12, e.line, e.col, f"'{e.arg}' in {e.stat}({e.arg}) is not a declared team or player")
                e.argkind = "team"
            return STAT_TYPE[e.stat]
        if k == "Not":
            t = self.expr(e.expr)
            if t and t != "bool":
                self.err(11, e.line, e.col, f"'!' needs a truth value, not {t}")
            return "bool"
        if k == "Bin":
            lt = self.expr(e.left)
            rt = self.expr(e.right)
            op = e.op
            if op in ("&&", "||"):
                for t, side in ((lt, e.left), (rt, e.right)):
                    if t and t != "bool":
                        self.err(11, side.line, side.col, f"'{op}' needs comparisons on both sides, not a {t} value")
                return "bool"
            if op in ("<", "<=", ">", ">=", "==", "!="):
                self.check_over_literal(e)
                if lt and rt:
                    if "bool" in (lt, rt):
                        self.err(11, e.line, e.col, "Cannot compare truth values")
                    elif (lt == "score") != (rt == "score"):
                        self.err(11, e.line, e.col, f"Cannot compare a {lt} with a {rt} (a score compares only with a score)")
                return "bool"
            # arithmetic
            if lt and rt:
                if "bool" in (lt, rt):
                    self.err(11, e.line, e.col, f"Arithmetic '{op}' cannot use truth values")
                    return None
                if "score" in (lt, rt):
                    self.err(11, e.line, e.col, f"Arithmetic '{op}' cannot be applied to a score")
                    return None
                if op == "/":
                    return "decimal"
                return "decimal" if "decimal" in (lt, rt) else "runs"
            return None
        return None

    def check_over_literal(self, e):
        """Rule 10: a decimal compared with overs() must be a valid over value (x.0 – x.5)."""
        for a, b in ((e.left, e.right), (e.right, e.left)):
            if a.kind == "Stat" and a.stat == "overs" and b.kind == "Num" and b.type == "decimal":
                balls = b.text.split(".")[1]
                if len(balls) != 1 or int(balls) > 5:
                    self.err(10, b.line, b.col, f"{b.text} is not a valid over value (balls part must be 0–5)")

    # ---------------- outputs for the GUI ----------------
    def symbol_table(self):
        rows = []
        for t, info in self.teams.items():
            rows.append({"name": t, "kind": "team", "type": "–",
                         "info": f"{len(info['players'])} players; batted: {'yes' if info['batted'] else 'no'}"})
        for p, t in self.players.items():
            rows.append({"name": p, "kind": "player", "type": "–", "info": f"team {t}"})
        for v, info in self.vars.items():
            rows.append({"name": v, "kind": "variable", "type": info["type"], "info": f"declared line {info['line']}"})
        return rows

    def rule_report(self):
        return [{"rule": n, "text": t, "fails": self.rule_fail[n]} for n, t in RULES]


def analyze(ast):
    return Analyzer(ast).run()
