"""
CricLang LL(1) table-driven predictive parser + error recovery + AST builder

Owner: Sadia Fatima

The parser uses an explicit stack and the TABLE built in grammar.py.
  top is terminal  -> must match the lookahead
  top is nonterminal -> TABLE[top, lookahead] gives the production to expand
  empty cell -> syntax error -> recovery

Recovery (Section 4 of the report):
  * Phrase-level: insert a missing ; ) } { , or 'by' when the next token
    clearly begins what follows. At most one insertion per input position,
    so recovery can never loop forever.
  * Panic mode: skip input up to a synchronising token (; or } or a token
    valid for the current nonterminal), then resume.
  * Special diagnostics: ball outside an over, chained comparison,
    else without if, missing braces around an if/while body.
"""
try:
    from .grammar import (TABLE, FIRST, FOLLOW, NULLABLE, PROD, EPS, END,
                          is_terminal)
except ImportError:
    from grammar import (TABLE, FIRST, FOLLOW, NULLABLE, PROD, EPS, END,
                         is_terminal)

INSERTABLE = {";", ")", "}", "{", ",", "by"}
STARTERS = {"let", "print", "if", "while", "team", "innings", "over", "match", "else"}

DESCRIBE = {
    "Program": "a match declaration", "MatchDecl": "'match <name> format t20|odi;'",
    "Format": "a format (t20 or odi)", "Item": "a team, innings or statement",
    "TeamDecl": "a team declaration", "PlayerList": "a player name",
    "Innings": "an innings", "Over": "an over", "Ball": "a ball record",
    "Outcome": "a ball outcome (runs, extra, dot or out)",
    "Dismissal": "a dismissal (bowled, lbw, caught by, runout, stumped)",
    "Stmt": "a statement", "PrintItem": "an expression or string to print",
    "IfStmt": "an if statement", "ElseTail": "'{' or 'if' after else",
    "Block": "a braced block '{ ... }'", "Expr": "an expression",
    "AndE": "an expression", "RelE": "an expression", "AddE": "an expression",
    "Term": "an expression", "Factor": "a value, name, statistic or '('",
    "Stat": "a statistic name",
}


def tok_desc(t):
    if t.type == "$":
        return "end of input"
    if t.type in ("id", "INT", "EXTRA", "DECIMAL", "SCORE", "STRING", "RELOP"):
        return f"{t.type} '{t.lexeme}'"
    return f"'{t.lexeme}'"


class Node:
    """Parse-tree node."""
    _ids = 0

    def __init__(self, sym, prod=None, token=None, inserted=False):
        Node._ids += 1
        self.id = Node._ids
        self.sym = sym
        self.prod = prod
        self.token = token
        self.children = []
        self.inserted = inserted       # created by phrase-level recovery
        self.missing = False           # nonterminal popped by panic mode

    def to_dict(self):
        label = self.sym
        if self.token is not None and self.token.lexeme != self.sym:
            label = f"{self.sym}  {self.token.lexeme}"
        if self.prod is not None and not self.children and not is_terminal(self.sym):
            label += "  → ε"
        if self.inserted:
            label += "   [inserted by recovery]"
        if self.missing:
            label += "   [missing – recovered]"
        return {"label": label, "prod": self.prod,
                "children": [c.to_dict() for c in self.children]}


class SyntaxErr:
    def __init__(self, tok, message, recovery):
        self.phase = "Syntax"
        self.line = tok.line
        self.col = tok.col
        self.message = message
        self.recovery = recovery


class Parser:
    MAX_STEPS = 200000

    def __init__(self, tokens):
        self.toks = tokens
        self.i = 0
        self.errors = []
        self.trace = []
        self.inserted_at = {}          # input position -> number of insertions

    @property
    def la(self):
        return self.toks[self.i]

    def err(self, tok, msg, rec):
        # avoid duplicate reports at the same position with the same message
        # one error per token position: later messages at the same token are cascades
        if self.errors and self.errors[-1].line == tok.line and self.errors[-1].col == tok.col:
            return
        self.errors.append(SyntaxErr(tok, msg, rec))

    def log(self, stack, action):
        if len(self.trace) < 3000:
            st = " ".join(s for s, _ in reversed(stack[-6:]))
            if len(stack) > 6:
                st += " …"
            self.trace.append({"stack": st, "input": self.la.lexeme, "action": action})

    def first_below(self, stack, depth_from_top):
        """FIRST of the stack contents below position (len - depth_from_top)."""
        out = set()
        for k in range(len(stack) - 1 - depth_from_top, -1, -1):
            s = stack[k][0]
            if is_terminal(s):
                out.add(s)
                return out
            out |= FIRST[s] - {EPS}
            if s not in NULLABLE:
                return out
        out.add(END)
        return out

    def can_insert(self):
        return self.inserted_at.get(self.i, 0) < 1

    def mark_insert(self):
        self.inserted_at[self.i] = self.inserted_at.get(self.i, 0) + 1

    def skip_until(self, stop):
        skipped = []
        while self.la.type not in stop and self.la.type != END:
            skipped.append(self.la.lexeme)
            self.i += 1
        return skipped

    def skip_block(self):
        """Skip a balanced { ... } block starting at the lookahead."""
        if self.la.type != "{":
            return
        depth = 0
        while self.la.type != END:
            if self.la.type == "{":
                depth += 1
            elif self.la.type == "}":
                depth -= 1
                if depth == 0:
                    self.i += 1
                    return
            self.i += 1

    # ------------------------------------------------------------------
    def parse(self):
        root = Node("Program")
        stack = [(END, None), ("Program", root)]
        steps = 0
        while stack:
            steps += 1
            if steps > self.MAX_STEPS:
                self.err(self.la, "Parser stopped: too many recovery steps", "Parsing abandoned")
                break
            X, node = stack[-1]
            a = self.la

            # ---------- bottom of stack ----------
            if X == END:
                if a.type == END:
                    self.log(stack, "accept")
                    stack.pop()
                    break
                self.err(a, f"Unexpected {tok_desc(a)} after the end of the program",
                         "Remaining input skipped")
                self.skip_until({END})
                continue

            # ---------- special diagnostics (before generic recovery) ----------
            if a.type == "else" and X in ("ItemList", "StmtList", "Item", "Stmt"):
                self.err(a, "'else' without a matching 'if'", "Skipped 'else' and its braced block")
                self.i += 1
                self.skip_block()
                self.log(stack, "error: else without if → skip")
                continue
            if a.type == "RELOP" and X in ("AndE'", "Expr'", ")", ";"):
                self.err(a, f"Comparisons cannot be chained (second comparison {tok_desc(a)})",
                         "Skipped to ')' and continued")
                self.skip_until({")", ";", "{"})
                self.log(stack, "error: chained comparison → skip to )")
                continue

            # ---------- terminal on top ----------
            if is_terminal(X):
                if X == a.type:
                    node.token = a
                    stack.pop()
                    self.i += 1
                    self.log(stack + [(X, None)], f"match {a.lexeme}")
                    continue
                self.terminal_error(stack, X, node, a)
                continue

            # ---------- nonterminal on top ----------
            n = TABLE.get((X, a.type))
            if n is not None:
                stack.pop()
                node.prod = n
                body = PROD[n][1]
                kids = [Node(s) for s in body]
                node.children = kids
                for s, k in reversed(list(zip(body, kids))):
                    stack.append((s, k))
                self.log(stack + [(X, None)] if False else stack, f"expand {X} → {' '.join(body) if body else EPS}  ({n})")
                continue
            self.nonterminal_error(stack, X, node, a)

        return root

    # ------------------------------------------------------------------
    def terminal_error(self, stack, X, node, a):
        below = self.first_below(stack, 1)
        # phrase-level: insert the missing terminal
        if X in INSERTABLE and self.can_insert() and (a.type in below or (X == "}" and a.type == END)):
            self.mark_insert()
            extra = ""
            if X == ";" and a.type == "id":
                extra = ""
            self.err(a, f"Expected '{X}' before {tok_desc(a)}{extra}", f"Inserted '{X}' (phrase-level recovery)")
            node.inserted = True
            stack.pop()
            self.log(stack, f"error: insert '{X}'")
            return

        # specific diagnostics
        if X == "=" and a.type in ("INT", "EXTRA", "dot", "out"):
            prev = self.toks[self.i - 1] if self.i > 0 else a
            msg = (f"Expected '=' after identifier '{prev.lexeme}' – a ball record "
                   f"is only allowed inside an over")
            rec = "Skipped to ';' and discarded the statement (panic mode)"
        elif X == ";" and a.type in ("INT", "EXTRA", "dot", "out"):
            msg = f"Expected ';' but found {tok_desc(a)} – only one outcome per ball"
            rec = "Skipped extra outcome up to ';' (panic mode)"
        else:
            msg = f"Expected '{X}' but found {tok_desc(a)}"
            rec = "Skipped to a synchronising token (panic mode)"
        self.err(a, msg, rec)

        # panic mode
        skipped = self.skip_until({X, ";", "}"})
        if self.la.type == X:
            self.log(stack, f"error: skipped {' '.join(skipped)}")
            return                       # now it matches
        sync = self.la.type
        # pop stack until a symbol that can accept the sync token
        while len(stack) > 1:
            s, _ = stack[-1]
            if s == sync:
                break
            if not is_terminal(s) and (TABLE.get((s, sync)) is not None):
                break
            stack.pop()
        if len(stack) == 1 and self.la.type != END:
            self.i += 1
        self.log(stack, f"error: panic, skipped {' '.join(skipped) or 'nothing'}")

    def nonterminal_error(self, stack, X, node, a):
        # Block without braces: treat the single following statement as the body
        if X == "Block" and a.type in FIRST["Stmt"]:
            self.err(a, "Braces are required around an if / while body",
                     "Parsed the single statement as the block body")
            stack.pop()
            node.prod = 42
            kid = Node("Stmt")
            node.children = [Node("{", inserted=True), Node("StmtList"), Node("}", inserted=True)]
            node.children[1].prod = 43
            node.children[1].children = [kid, Node("StmtList")]
            node.children[1].children[1].prod = 44
            stack.append(("Stmt", kid))
            self.log(stack, "error: missing braces → single statement body")
            return

        # phrase-level: X -> t β where t can be inserted and a starts β
        if self.can_insert():
            for n, (h, body) in PROD.items():
                if h == X and body and body[0] in INSERTABLE:
                    try:
                        from .grammar import first_of_seq
                    except ImportError:
                        from grammar import first_of_seq
                    if a.type in first_of_seq(body[1:], FIRST):
                        self.mark_insert()
                        self.err(a, f"Expected '{body[0]}' before {tok_desc(a)}",
                                 f"Inserted '{body[0]}' (phrase-level recovery)")
                        stack.pop()
                        node.prod = n
                        kids = [Node(s) for s in body]
                        kids[0].inserted = True
                        node.children = kids
                        for s, k in reversed(list(zip(body[1:], kids[1:]))):
                            stack.append((s, k))
                        self.log(stack, f"error: insert '{body[0]}'")
                        return

        # nullable: take ε and let the symbol below deal with the token
        if X in NULLABLE:
            stack.pop()
            node.prod = [n for n, (h, b) in PROD.items() if h == X and not b][0]
            self.log(stack, f"pop {X} (ε) on unexpected {a.lexeme}")
            return

        # panic mode
        desc = DESCRIBE.get(X, X)
        msg = f"Expected {desc} but found {tok_desc(a)}"
        if X == "Dismissal" and a.type == "id":
            msg = f"Unknown dismissal '{a.lexeme}' (use bowled, lbw, caught by, runout or stumped)"
        if X in ("Expr", "AndE", "RelE", "AddE", "Term", "Factor") and a.type in (";", ")"):
            msg = f"Expression expected before {tok_desc(a)}"
        sync = FOLLOW[X] | {";", "}"}
        skipped = []
        if a.type in STARTERS:
            # the next statement / record has already begun: do not swallow it
            self.err(a, msg, f"Popped {X} (panic mode); next construct kept")
            node.missing = True
            stack.pop()
            self.log(stack, f"error: pop {X}")
            return
        while a.type not in sync and TABLE.get((X, a.type)) is None and a.type != END:
            skipped.append(a.lexeme)
            self.i += 1
            a = self.la
        if TABLE.get((X, a.type)) is not None:
            self.err(self.toks[self.i - len(skipped)] if skipped else a, msg,
                     f"Skipped {' '.join(skipped)} and resumed")
            self.log(stack, f"error: skip {' '.join(skipped)}")
            return
        rec = (f"Skipped {' '.join(skipped)} up to {tok_desc(a)}; " if skipped else "") + \
              f"popped {X} (panic mode)"
        self.err(self.toks[self.i - len(skipped)] if skipped else a, msg, rec)
        node.missing = True
        stack.pop()
        self.log(stack, f"error: pop {X}")


# ======================================================================
#                         AST built from the parse tree
# ======================================================================
class A:
    """Generic AST node: kind + fields + source position."""

    def __init__(self, kind, line=0, col=0, **kw):
        self.kind = kind
        self.line = line
        self.col = col
        self.__dict__.update(kw)

    def __repr__(self):
        return f"A({self.kind}, {self.__dict__})"


def _tok(n):
    return n.token


def _pos(n):
    """First real token position under a node."""
    if n.token is not None:
        return n.token.line, n.token.col
    for c in n.children:
        p = _pos(c)
        if p != (0, 0):
            return p
    return (0, 0)


def build_ast(root):
    prog = A("Program")
    md = root.children[0] if root.children else None
    prog.match = None
    if md and md.children:
        name_tok = md.children[1].token
        fmt_node = md.children[3]
        fmt = fmt_node.children[0].sym if fmt_node.children else "t20"
        prog.match = A("Match", *_pos(md), name=name_tok.lexeme if name_tok else "?", format=fmt)
    prog.items = []
    il = root.children[1] if len(root.children) > 1 else None
    while il is not None and il.children:
        item = il.children[0]
        if item.children:
            x = _item(item.children[0])
            if x:
                prog.items.append(x)
        il = il.children[1]
    return prog


def _list(node, item_index, next_index, conv):
    out = []
    while node is not None and node.children:
        out.append(conv(node.children[item_index]))
        node = node.children[next_index]
    return out


def _item(n):
    if n.sym == "TeamDecl":
        players = []
        pl = n.children[3]
        if pl.children:
            t = pl.children[0].token
            if t:
                players.append((t.lexeme, t.line, t.col))
            tail = pl.children[1]
            while tail is not None and tail.children:
                t = tail.children[1].token
                if t:
                    players.append((t.lexeme, t.line, t.col))
                tail = tail.children[2]
        return A("Team", *_pos(n), name=n.children[1].token.lexeme, players=players)
    if n.sym == "Innings":
        bat = n.children[1].token
        bowl = n.children[3].token
        overs = _list(n.children[5], 0, 1, _over)
        return A("Innings", *_pos(n), bat=bat.lexeme, bowl=bowl.lexeme, overs=overs,
                 bat_pos=(bat.line, bat.col), bowl_pos=(bowl.line, bowl.col))
    if n.sym == "Stmt":
        return _stmt(n)
    return None


def _over(n):
    num = n.children[1].token
    bowler = n.children[3].token
    balls = _list(n.children[5], 0, 1, _ball)
    return A("Over", num.line, num.col, number=num.value, bowler=bowler.lexeme,
             bowler_pos=(bowler.line, bowler.col), balls=balls)


def _ball(n):
    bt = n.children[0].token
    oc = n.children[1]
    first = oc.children[0]
    b = A("Ball", bt.line, bt.col, batter=bt.lexeme)
    if first.sym == "INT":
        b.type, b.runs = "runs", first.token.value
    elif first.sym == "EXTRA":
        b.type = "extra"
        b.runs, b.extra = first.token.value
    elif first.sym == "dot":
        b.type, b.runs = "dot", 0
    else:
        b.type, b.runs = "out", 0
        d = oc.children[1].children[0]
        b.dismissal = d.sym
        b.fielder = None
        if d.sym == "caught":
            ft = oc.children[1].children[2].token
            b.fielder = ft.lexeme
            b.fielder_pos = (ft.line, ft.col)
    b.text = " ".join(_leaves(n))
    return b


def _leaves(n):
    if is_terminal(n.sym):
        return [n.token.lexeme] if n.token is not None else []
    out = []
    for c in n.children:
        out += _leaves(c)
    return out


def _stmt(n):
    p = n.prod
    c = n.children
    line, col = _pos(n)
    if p == 30:
        t = c[1].token
        return A("Let", line, col, name=t.lexeme, expr=_expr(c[3]))
    if p == 31:
        t = c[0].token
        return A("Assign", line, col, name=t.lexeme, expr=_expr(c[2]))
    if p == 32:
        pi = c[1]
        if pi.children[0].sym == "STRING":
            return A("Print", line, col, string=pi.children[0].token.value, expr=None)
        return A("Print", line, col, string=None, expr=_expr(pi.children[0]))
    if p == 33:
        return _if(c[0])
    if p == 34:
        return A("While", line, col, cond=_expr(c[2]), body=_block(c[4]))
    raise ValueError("bad stmt")


def _if(n):
    c = n.children
    line, col = _pos(n)
    node = A("If", line, col, cond=_expr(c[2]), then=_block(c[4]), els=None)
    ep = c[5]
    if ep.children:
        tail = ep.children[1]
        inner = tail.children[0]
        node.els = _block(inner) if inner.sym == "Block" else [_if(inner)]
    return node


def _block(n):
    return _list(n.children[1], 0, 1, _stmt)


def _expr(n):
    s = n.sym
    c = n.children
    if s in ("Expr", "AndE", "AddE", "Term"):
        left = _expr(c[0])
        tail = c[1]
        while tail.children:
            op = tail.children[0].token.lexeme
            right = _expr(tail.children[1])
            left = A("Bin", left.line, left.col, op=op, left=left, right=right)
            tail = tail.children[2]
        return left
    if s == "RelE":
        left = _expr(c[0])
        tail = c[1]
        if tail.children:
            op = tail.children[0].token.lexeme
            right = _expr(tail.children[1])
            return A("Bin", left.line, left.col, op=op, left=left, right=right)
        return left
    if s == "Factor":
        f = c[0]
        if n.prod == 62:
            return A("Not", f.token.line, f.token.col, expr=_expr(c[1]))
        if n.prod == 63:
            return _expr(c[1])
        if n.prod == 68:
            stat = c[0].children[0].sym
            arg = c[2].token
            return A("Stat", f.children[0].token.line, f.children[0].token.col,
                     stat=stat, arg=arg.lexeme)
        t = f.token
        if n.prod == 64:
            return A("Num", t.line, t.col, value=t.value, type="runs", text=t.lexeme)
        if n.prod == 65:
            return A("Num", t.line, t.col, value=t.value, type="decimal", text=t.lexeme)
        if n.prod == 66:
            return A("Num", t.line, t.col, value=t.value, type="score", text=t.lexeme)
        if n.prod == 67:
            return A("Var", t.line, t.col, name=t.lexeme)
    raise ValueError(f"bad expr {s}")


def parse(tokens):
    p = Parser(tokens)
    tree = p.parse()
    return tree, p.errors, p.trace
