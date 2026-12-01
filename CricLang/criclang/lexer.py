"""
CricLang Lexical Analyzer
Owner: Abdul Qudoos

Reads source characters and groups them into tokens.
  - Longest-match rule; on a tie the earlier rule wins.
  - Digit-starting tokens share one DFA (S0..S9 in the report):
        145/3 -> SCORE, 8.5 -> DECIMAL, 4nb -> EXTRA, 150 -> INT
  - Identifiers are read completely, then looked up in the keyword table
    (so 'overs' is a keyword but 'overseas' is an ID).
  - Two-character operators (<= >= == != && ||) are tried before one-character ones.
  - Lexical errors: report line/column, skip the bad lexeme, continue.
"""

KEYWORDS = {
    "match", "format", "t20", "odi", "team", "innings", "vs", "over", "by",
    "dot", "out", "bowled", "lbw", "caught", "runout", "stumped",
    "let", "print", "if", "else", "while",
    # the seven built-in statistics
    "score", "wickets", "overs", "runrate", "runs", "balls", "extras",
}

STAT_NAMES = {"score", "wickets", "overs", "runrate", "runs", "balls", "extras"}

EXTRA_SUFFIXES = ("wd", "nb", "lb", "b")    # longer suffixes first (longest match)


class Token:
    def __init__(self, type_, lexeme, line, col, value=None):
        self.type = type_        # grammar terminal name, e.g. 'INT', 'id', ';', 'over'
        self.lexeme = lexeme     # exact text from the source
        self.line = line
        self.col = col
        self.value = value       # converted value (int, float, (runs, kind), ...)

    def __repr__(self):
        return f"{self.type}({self.lexeme})@{self.line}:{self.col}"


class LexError:
    def __init__(self, line, col, message, recovery):
        self.phase = "Lexical"
        self.line = line
        self.col = col
        self.message = message
        self.recovery = recovery


def _is_ident_start(c):
    return c.isalpha() or c == "_"


def _is_ident_char(c):
    return c.isalnum() or c == "_"


class Lexer:
    def __init__(self, source):
        self.src = source
        self.pos = 0
        self.line = 1
        self.col = 1
        self.tokens = []
        self.errors = []

    # ---------- helpers ----------
    def peek(self, k=0):
        i = self.pos + k
        return self.src[i] if i < len(self.src) else ""

    def advance(self):
        c = self.src[self.pos]
        self.pos += 1
        if c == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return c

    def add(self, type_, lexeme, line, col, value=None):
        self.tokens.append(Token(type_, lexeme, line, col, value))

    def error(self, line, col, msg, recovery):
        self.errors.append(LexError(line, col, msg, recovery))

    def skip_bad_lexeme(self):
        """Skip the rest of a malformed lexeme (letters, digits, '_', '.', '/')."""
        while self.peek() and (_is_ident_char(self.peek()) or self.peek() in "./"):
            self.advance()

    # ---------- main loop ----------
    def tokenize(self):
        while self.pos < len(self.src):
            c = self.peek()
            line, col = self.line, self.col

            # whitespace
            if c in " \t\r\n":
                self.advance()
                continue

            # comment: // to end of line
            if c == "/" and self.peek(1) == "/":
                while self.peek() and self.peek() != "\n":
                    self.advance()
                continue

            # digit-starting tokens: one shared DFA
            if c.isdigit():
                self.scan_number(line, col)
                continue

            # identifiers and keywords
            if _is_ident_start(c):
                start = self.pos
                while self.peek() and _is_ident_char(self.peek()):
                    self.advance()
                word = self.src[start:self.pos]
                if word in KEYWORDS:
                    self.add(word, word, line, col)          # keyword: its own terminal
                else:
                    self.add("id", word, line, col, word)
                continue

            # string literal: must close on the same line
            if c == '"':
                self.advance()
                start = self.pos
                while self.peek() and self.peek() not in '"\n':
                    self.advance()
                if self.peek() == '"':
                    text = self.src[start:self.pos]
                    self.advance()
                    self.add("STRING", '"' + text + '"', line, col, text)
                else:
                    self.error(line, col, "Unterminated string (a string must close on the same line)",
                               "Reported at end of line; string discarded, lexing continues on next line")
                continue

            # two-character operators first (longest match)
            two = c + self.peek(1)
            if two in ("<=", ">=", "==", "!="):
                self.advance(); self.advance()
                self.add("RELOP", two, line, col, two)
                continue
            if two in ("&&", "||"):
                self.advance(); self.advance()
                self.add(two, two, line, col)
                continue

            # one-character operators / punctuation
            if c in "<>":
                self.advance()
                self.add("RELOP", c, line, col, c)
                continue
            if c in "{}();,=+-*/!":
                self.advance()
                self.add(c, c, line, col)
                continue

            # anything else is illegal
            self.advance()
            if c in "&|":
                msg = f"Single '{c}' is not an operator (did you mean '{c}{c}'?)"
            else:
                msg = f"Illegal character '{c}'"
            self.error(line, col, msg, "Character skipped")

        self.add("$", "<EOF>", self.line, self.col)
        return self.tokens, self.errors

    # ---------- the digit DFA ----------
    def scan_number(self, line, col):
        start = self.pos
        # S0 -> S1 : digits
        while self.peek().isdigit():
            self.advance()
        digits = self.src[start:self.pos]

        # S1 -> S2 -> S3 : '/' digit+  => SCORE
        if self.peek() == "/" and self.peek(1).isdigit():
            self.advance()
            while self.peek().isdigit():
                self.advance()
            lex = self.src[start:self.pos]
            if self.boundary_ok(lex, line, col):
                r, w = lex.split("/")
                self.add("SCORE", lex, line, col, (int(r), int(w)))
            return

        # S1 -> S4 -> S5 : '.' digit+  => DECIMAL
        if self.peek() == ".":
            if self.peek(1).isdigit():
                self.advance()
                while self.peek().isdigit():
                    self.advance()
                lex = self.src[start:self.pos]
                if self.boundary_ok(lex, line, col):
                    self.add("DECIMAL", lex, line, col, float(lex))
            else:
                self.advance()   # consume the dot
                self.error(line, col, f"Malformed decimal '{digits}.' (digits needed after the point)",
                           "Malformed lexeme skipped")
            return

        # S1 -> S9 : wd | nb | lb | b  => EXTRA  (longest suffix first)
        for suf in EXTRA_SUFFIXES:
            if self.src.startswith(suf, self.pos):
                for _ in suf:
                    self.advance()
                lex = self.src[start:self.pos]
                if self.boundary_ok(lex, line, col):
                    self.add("EXTRA", lex, line, col, (int(digits), suf))
                return

        # S1 accept : INT
        if self.boundary_ok(digits, line, col):
            self.add("INT", digits, line, col, int(digits))

    def boundary_ok(self, lex, line, col):
        """A finished number token must not be followed by a letter, digit or '_'."""
        nxt = self.peek()
        if nxt and (_is_ident_char(nxt) or (nxt == "." and lex.replace(".", "").isdigit() and "." in lex)):
            start_pos = self.pos
            self.skip_bad_lexeme()
            bad = lex + self.src[start_pos:self.pos]
            if any(bad[len(lex) - len(s):len(lex)] == s for s in EXTRA_SUFFIXES if lex.endswith(s)):
                msg = f"Malformed extra '{bad}' (extra suffix must be wd, nb, lb or b, followed by a delimiter)"
            else:
                msg = f"Malformed number/token '{bad}'"
            self.error(line, col, msg, "Malformed lexeme skipped; parser resumes at next token")
            return False
        return True


def tokenize(source):
    return Lexer(source).tokenize()
