# 🏏 CricLang

**A programming language for cricket – and a complete compiler for it, written from scratch in Python.**

Scorers record a match ball by ball. Spreadsheets and scoring apps happily accept a seven-ball
over, a batter who is already out, or a bowler bowling two overs in a row. CricLang treats a
scorebook as a *program*: it is lexed, parsed, checked against the laws of cricket, translated
into three-address code and executed to produce the scorecard and any statistics you ask for.

```
match PAKvIND format t20;

team PAK { Babar, Rizwan, Fakhar, Saim, Iftikhar, Shadab, Imad, Shaheen, Naseem, Haris, Abrar }
team IND { Rohit, Virat, Gill, Surya, Pant, Hardik, Jadeja, Axar, Bumrah, Siraj, Arshdeep }

innings PAK vs IND {
  over 1 by Bumrah {
    Babar 4;  Babar dot;  Babar 1;  Rizwan 1wd;  Rizwan 6;
    Rizwan out caught by Jadeja;
    Fakhar 2lb;
  }
}

let rr = runrate(PAK);
if (wickets(PAK) < 3 && rr > 8.5) { print "Strong start"; }
else                              { print "Under pressure"; }
```

---

## Highlights

| | |
|---|---|
| **Hand-written lexer** | One DFA for every token that starts with a digit: `145/3` is a score, `8.5` a decimal, `4nb` an extra, `150` an integer. Longest match, so `145/3` and `145 / 3` mean different things. |
| **LL(1) grammar, verified by the program itself** | 75 productions. FIRST and FOLLOW sets and the predictive table are **computed at start-up**, not typed in: 34 × 50 table, 191 entries, **0 conflicts**. |
| **Table-driven parser with error recovery** | Explicit stack, full parse tree. A missing `;`, `}` or `by` is inserted (phrase-level recovery); anything else is skipped to a safe point (panic mode). One run reports every error, not just the first. |
| **The laws of cricket as semantic rules** | 12 rules: 11 players per team, six legal balls per over, no consecutive overs, bowler quotas (4 in T20, 10 in ODI), no batting after dismissal, at most 10 wickets, runs 0–6, plus full type checking. |
| **Real three-address code** | Every ball becomes counter updates (`PAK.runs = PAK.runs + 4`), conditions use short-circuit jumps, loops use labels. The scorecard is produced by **running** this code. |
| **Workbench GUI** | Syntax highlighting, error lines marked in the editor, a pipeline indicator for every phase, and tabs for tokens, parse tree, symbol table, rule checks, TAC, scorecard and the LL(1) table. |

No external libraries: everything runs on a standard Python installation.

---

## Getting started

Requires **Python 3.10 or newer**.

```bash
python main.py                                   # open the workbench (GUI)
python main.py examples/valid_match.cric         # compile and run in the terminal
python main.py examples/valid_match.cric --tac   # also print the three-address code
```

In the workbench, pick any program from **Examples** on the left and press **Run**.
The status bar shows each phase – `Lexical ✓  Syntax ✓  Semantic ✓  TAC ✓  Run ✓` – and on an
error, the line is marked in red; double-click the error to jump to it.

---

## How the compiler works

```
 source ──► Lexer ──► tokens ──► LL(1) parser ──► parse tree / AST ──► Semantic analysis ──► TAC ──► Executor
  .cric      lexer.py            parser.py + grammar.py                 semantic.py          tac.py    tac.py
                                       │
                                       └─ errors? stop here: a recovered program could give a wrong scorecard
```

**1 · Lexical analysis** (`lexer.py`) – keywords are read as words and looked up in a table, so
`overseas` is a name while `overs` is a keyword. Errors such as `@`, `2lbw` or an unterminated string
are reported with line and column; the lexer skips them and continues.

**2 · Syntax analysis** (`grammar.py`, `parser.py`) – the grammar has no left recursion and is
left-factored, which makes it LL(1). The parser pushes `$ Program`, then repeatedly either matches
a token or expands a nonterminal using `TABLE[top, lookahead]`.

**3 · Semantic analysis** (`semantic.py`) – one pass, top to bottom, with a symbol table for teams,
players and variables. Counters track legal balls per over, wickets, dismissed batters and overs
per bowler. Types: `runs`, `decimal`, `score`, `bool`.

**4 · Intermediate code** (`tac.py`) – for the two-over case study:

```
    PAK.runs = PAK.runs + 4               // Babar 4;
    Babar.runs = Babar.runs + 4
    Babar.balls = Babar.balls + 1
    PAK.legal = PAK.legal + 1
    Bumrah.conceded = Bumrah.conceded + 4
    ...
    t1 = PAK.runs * 6                     // runrate(PAK)
    t2 = t1 / PAK.legal
    rr = t2
    if PAK.wkts < 3 goto L1
    goto L2
L1:
    if rr > 8.5 goto L3
    goto L2
L3:
    print "Strong start"
```

| Ball | Counter updates |
|---|---|
| runs (`Babar 4`) | team runs, batter runs, batter balls, legal balls, bowler conceded |
| dot | batter balls, legal balls |
| wide / no-ball (`1wd`, `4nb`) | team runs, extras, bowler conceded – *not* a legal ball |
| leg-bye / bye (`2lb`, `1b`) | team runs, extras, batter balls, legal balls – *not* charged to the bowler |
| wicket | team wickets, legal balls, batter balls, bowler wickets (not for a run out) |

**5 · Execution** (`tac.py`) – a small virtual machine runs the TAC. It stops safely on division by
zero (a run rate before any legal ball) and on a `while` loop that never ends.

Case-study result: **PAK 26/2 in 2.0 overs, 7 extras, run rate 13.0, 60 counter updates** → `Strong start`.

---

## The language

| | |
|---|---|
| Match | `match NAME format t20;` or `format odi;` |
| Teams | `team PAK { p1, p2, …, p11 }` – exactly 11 distinct players |
| Innings | `innings PAK vs IND { over 1 by Bumrah { … } … }` |
| Ball outcomes | `0`–`6` · `dot` · `Nwd` `Nnb` `Nlb` `Nb` · `out bowled` · `out lbw` · `out caught by X` · `out runout` · `out stumped` |
| Statistics | `score(T)` `wickets(T)` `overs(T)` `runrate(T)` `extras(T)` · `runs(X)` `balls(X)` for a team or a player · `wickets(bowler)` |
| Statements | `let x = …;` · `x = …;` · `print …;` · `if (…) { } else if (…) { } else { }` · `while (…) { }` |
| Operators | `* /` › `+ -` › `< <= > >= == !=` › `&&` › `\|\|`, plus `!` – usual precedence, left-associative |
| Literals | `25` runs · `8.5` decimal · `145/3` score · `"text"` (only in `print`) · `// comments` |

---

## Examples

| Program | Shows |
|---|---|
| `valid_match.cric` | A complete match: teams, an innings, extras, statistics and an `if / else` |
| `boundary_match.cric` | Boundary values: 0 and 6 runs, dot balls, an extra, ODI format |
| `invalid_syntax.cric` | Syntax errors and how the parser recovers from them |
| `invalid_semantic.cric` | Programs that parse correctly but break the laws of cricket |

---

## Project structure

```
CricLang/
├── main.py          command-line runner and GUI launcher
├── compiler.py      pipeline connecting all phases
├── lexer.py         lexical analysis
├── grammar.py       grammar, FIRST/FOLLOW sets, LL(1) table construction
├── parser.py        table-driven parser, parse tree, AST, error recovery
├── semantic.py      symbol table, cricket rules, type checking
├── tac.py           three-address code generation, executor, scorecard
├── ui/app.py        workbench GUI (tkinter)
├── simple_gui.py    opens the workbench directly
├── criclang/        the same modules as an importable package
└── examples/        valid, boundary and invalid programs
```

## Team

**Group 6 – Compiler Construction Lab, Sukkur IBA University**

| Member | Responsibilities |
|---|---|
| **Sadia Fatima** | Lexical analyzer · grammar and LL(1) table construction · table-driven parser and AST · error recovery · semantic analysis and symbol table |
| **Abdul Qudoos** | Three-address code generation · TAC executor and scorecard · compiler pipeline · command-line runner · workbench GUI · test programs |

## Known limitations

- One outcome per ball, so a wicket on a wide or no-ball cannot be recorded.
- A score is compared by its runs; `145/3` (score) and `145 / 3` (division) depend on spacing.
- Strike rotation is not checked; only T20 and ODI formats are supported.
