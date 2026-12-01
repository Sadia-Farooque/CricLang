"""
CricLang Grammar, FIRST/FOLLOW sets and LL(1) parsing table
Owner: Abdul Qudoos

The 75 productions are numbered exactly as in the report.
The table is BUILT AUTOMATICALLY from FIRST and FOLLOW sets, and the
builder reports any conflict (two productions in one cell). CricLang has 0.
"""

EPS = "ε"
END = "$"

# (number, head, body)   body = [] means ε
PRODUCTIONS = [
    (1,  "Program",    ["MatchDecl", "ItemList"]),
    (2,  "MatchDecl",  ["match", "id", "format", "Format", ";"]),
    (3,  "Format",     ["t20"]),
    (4,  "Format",     ["odi"]),
    (5,  "ItemList",   ["Item", "ItemList"]),
    (6,  "ItemList",   []),
    (7,  "Item",       ["TeamDecl"]),
    (8,  "Item",       ["Innings"]),
    (9,  "Item",       ["Stmt"]),
    (10, "TeamDecl",   ["team", "id", "{", "PlayerList", "}"]),
    (11, "PlayerList", ["id", "PlayerTail"]),
    (12, "PlayerTail", [",", "id", "PlayerTail"]),
    (13, "PlayerTail", []),
    (14, "Innings",    ["innings", "id", "vs", "id", "{", "OverList", "}"]),
    (15, "OverList",   ["Over", "OverList"]),
    (16, "OverList",   []),
    (17, "Over",       ["over", "INT", "by", "id", "{", "BallList", "}"]),
    (18, "BallList",   ["Ball", "BallList"]),
    (19, "BallList",   []),
    (20, "Ball",       ["id", "Outcome", ";"]),
    (21, "Outcome",    ["INT"]),
    (22, "Outcome",    ["EXTRA"]),
    (23, "Outcome",    ["dot"]),
    (24, "Outcome",    ["out", "Dismissal"]),
    (25, "Dismissal",  ["bowled"]),
    (26, "Dismissal",  ["lbw"]),
    (27, "Dismissal",  ["caught", "by", "id"]),
    (28, "Dismissal",  ["runout"]),
    (29, "Dismissal",  ["stumped"]),
    (30, "Stmt",       ["let", "id", "=", "Expr", ";"]),
    (31, "Stmt",       ["id", "=", "Expr", ";"]),
    (32, "Stmt",       ["print", "PrintItem", ";"]),
    (33, "Stmt",       ["IfStmt"]),
    (34, "Stmt",       ["while", "(", "Expr", ")", "Block"]),
    (35, "PrintItem",  ["Expr"]),
    (36, "PrintItem",  ["STRING"]),
    (37, "IfStmt",     ["if", "(", "Expr", ")", "Block", "ElsePart"]),
    (38, "ElsePart",   ["else", "ElseTail"]),
    (39, "ElsePart",   []),
    (40, "ElseTail",   ["Block"]),
    (41, "ElseTail",   ["IfStmt"]),
    (42, "Block",      ["{", "StmtList", "}"]),
    (43, "StmtList",   ["Stmt", "StmtList"]),
    (44, "StmtList",   []),
    (45, "Expr",       ["AndE", "Expr'"]),
    (46, "Expr'",      ["||", "AndE", "Expr'"]),
    (47, "Expr'",      []),
    (48, "AndE",       ["RelE", "AndE'"]),
    (49, "AndE'",      ["&&", "RelE", "AndE'"]),
    (50, "AndE'",      []),
    (51, "RelE",       ["AddE", "RelE'"]),
    (52, "RelE'",      ["RELOP", "AddE"]),
    (53, "RelE'",      []),
    (54, "AddE",       ["Term", "AddE'"]),
    (55, "AddE'",      ["+", "Term", "AddE'"]),
    (56, "AddE'",      ["-", "Term", "AddE'"]),
    (57, "AddE'",      []),
    (58, "Term",       ["Factor", "Term'"]),
    (59, "Term'",      ["*", "Factor", "Term'"]),
    (60, "Term'",      ["/", "Factor", "Term'"]),
    (61, "Term'",      []),
    (62, "Factor",     ["!", "Factor"]),
    (63, "Factor",     ["(", "Expr", ")"]),
    (64, "Factor",     ["INT"]),
    (65, "Factor",     ["DECIMAL"]),
    (66, "Factor",     ["SCORE"]),
    (67, "Factor",     ["id"]),
    (68, "Factor",     ["Stat", "(", "id", ")"]),
    (69, "Stat",       ["score"]),
    (70, "Stat",       ["wickets"]),
    (71, "Stat",       ["overs"]),
    (72, "Stat",       ["runrate"]),
    (73, "Stat",       ["runs"]),
    (74, "Stat",       ["balls"]),
    (75, "Stat",       ["extras"]),
]

START = "Program"
PROD = {n: (h, b) for n, h, b in PRODUCTIONS}
NONTERMINALS = []
for _, h, _ in PRODUCTIONS:
    if h not in NONTERMINALS:
        NONTERMINALS.append(h)
NT_SET = set(NONTERMINALS)
TERMINALS = []
for _, _, b in PRODUCTIONS:
    for s in b:
        if s not in NT_SET and s not in TERMINALS:
            TERMINALS.append(s)
TERMINALS.append(END)


def is_terminal(sym):
    return sym not in NT_SET


def prod_str(n):
    h, b = PROD[n]
    return f"({n}) {h} → {' '.join(b) if b else EPS}"


# ---------------- FIRST ----------------
def compute_first():
    first = {A: set() for A in NONTERMINALS}
    changed = True
    while changed:
        changed = False
        for _, A, body in PRODUCTIONS:
            before = len(first[A])
            first[A] |= first_of_seq(body, first)
            if len(first[A]) != before:
                changed = True
    return first


def first_of_seq(seq, first):
    """FIRST of a sequence of grammar symbols (contains EPS if the whole sequence is nullable)."""
    out = set()
    for s in seq:
        if is_terminal(s):
            out.add(s)
            return out
        out |= first[s] - {EPS}
        if EPS not in first[s]:
            return out
    out.add(EPS)
    return out


# ---------------- FOLLOW ----------------
def compute_follow(first):
    follow = {A: set() for A in NONTERMINALS}
    follow[START].add(END)
    changed = True
    while changed:
        changed = False
        for _, A, body in PRODUCTIONS:
            for i, B in enumerate(body):
                if is_terminal(B):
                    continue
                before = len(follow[B])
                rest = first_of_seq(body[i + 1:], first)
                follow[B] |= rest - {EPS}
                if EPS in rest:
                    follow[B] |= follow[A]
                if len(follow[B]) != before:
                    changed = True
    return follow


# ---------------- LL(1) table ----------------
def build_table(first, follow):
    table = {}          # (A, a) -> production number
    conflicts = []
    for n, A, body in PRODUCTIONS:
        f = first_of_seq(body, first)
        predict = (f - {EPS}) | (follow[A] if EPS in f else set())
        for a in predict:
            key = (A, a)
            if key in table and table[key] != n:
                conflicts.append((A, a, table[key], n))
            else:
                table[key] = n
    return table, conflicts


FIRST = compute_first()
FOLLOW = compute_follow(FIRST)
TABLE, CONFLICTS = build_table(FIRST, FOLLOW)
NULLABLE = {A for A in NONTERMINALS if EPS in FIRST[A]}


def grammar_summary():
    """Data shown in the GUI's 'Grammar & LL(1) Table' tab."""
    return {
        "productions": [prod_str(n) for n, _, _ in PRODUCTIONS],
        "nonterminals": NONTERMINALS,
        "terminals": TERMINALS,
        "first": {A: sorted(FIRST[A]) for A in NONTERMINALS},
        "follow": {A: sorted(FOLLOW[A]) for A in NONTERMINALS},
        "nullable": sorted(NULLABLE),
        "table": {f"{A}|{a}": n for (A, a), n in TABLE.items()},
        "rows": len(NONTERMINALS),
        "cols": len(TERMINALS),
        "filled": len(TABLE),
        "conflicts": [f"{A}, {a}: ({p}) vs ({q})" for A, a, p, q in CONFLICTS],
    }


if __name__ == "__main__":
    s = grammar_summary()
    print(f"{s['rows']} nonterminals x {s['cols']} terminals, {s['filled']} filled cells, "
          f"{len(s['conflicts'])} conflicts")
    for c in s["conflicts"]:
        print("CONFLICT", c)
