# CricLang Compiler – A Cricket Scoring Language

Compiler Construction Lab Project · Group 6 · Sukkur IBA University
**Sadia Fatima (023-24-0213) · Abdul Qudoos (023-24-0233)**

CricLang records a cricket match ball by ball. The compiler checks the record against
cricket rules, translates it into three-address code (TAC), runs the code and prints
statistics and a scorecard.

---

## Project structure

```
CricLang/
├── ui/
│   └── app.py          # advanced graphical interface
├── main.py             # CLI and GUI launcher
├── simple_gui.py       # graphical entry point
├── compiler.py         # compiler pipeline
├── lexer.py            # lexical analysis
├── grammar.py          # grammar, FIRST/FOLLOW, LL(1) table
├── parser.py           # parser, parse tree, AST, recovery
├── semantic.py         # symbol table and cricket rules
├── tac.py              # TAC generation and execution
├── criclang/           # import compatibility package
├── .gitignore
└── README.md
```

## How to run

Requires **Python 3.8 or newer**. No extra packages are needed (standard library only).

```bash
python main.py
```

or:

```bash
python simple_gui.py
```

A window opens with a code editor and these tabs:

| Tab | Shows |
|---|---|
| Errors | phase, line:column, message and the recovery used (double-click to jump to the line) |
| Tokens | every token with its type, lexeme and position |
| Parse Tree | the LL(1) parse tree with production numbers |
| Symbol Table | teams, players and variables with their types |
| Semantic Checks | pass / fail for each of the 12 cricket rules |
| Grammar / LL(1) | 75 productions, FIRST/FOLLOW sets, table size and conflicts |

Use the **Sample** list to load a valid program or one with lexical, syntax or semantic errors.

## Compiler phases and work distribution

| # | Part | File | Member | Status |
|---|---|---|---|---|
| 1 | Project structure + README | – | Sadia Fatima | ✅ Done |
| 2 | Lexical analyzer: digit DFA (SCORE, DECIMAL, EXTRA, INT), longest match, keyword table, lexical errors | `criclang/lexer.py` | Sadia Fatima | ✅ Done |
| 3 | Grammar (75 productions), FIRST/FOLLOW sets, automatic LL(1) table (34 × 50, 191 cells, 0 conflicts) | `criclang/grammar.py` | Sadia Fatima | ✅ Done |
| 4 | Table-driven LL(1) parser with explicit stack, parse tree, AST | `criclang/parser.py` | Sadia Fatima | ✅ Done |
| 5 | Error recovery: phrase-level insertion and panic mode with synchronising tokens | `criclang/parser.py` | Sadia Fatima | ✅ Done |
| 6 | Semantic analysis: symbol table, 12 cricket rules, type checking + simple GUI | `criclang/semantic.py`, `simple_gui.py` | Sadia Fatima | ✅ Done |
| 7 | Three-address code generation | `criclang/tac.py` | Abdul Qudoos | ✅ Done |
| 8 | TAC execution, scorecard and program output | `criclang/tac.py` | Abdul Qudoos | ✅ Done |
| 9 | Compiler pipeline connecting all phases | `criclang/compiler.py` | Abdul Qudoos | ✅ Done |
| 10 | Command-line runner | `main.py` | Abdul Qudoos | ✅ Done |
| 11 | Advanced graphical interface | `main.py`, `ui/` | Abdul Qudoos | ⏳ In progress |
| 12 | Test cases (normal, boundary, invalid) | `examples/` | Abdul Qudoos | ✅ Done |

## Language summary

```
match PAKvIND format t20;
team PAK { Babar, Rizwan, ... }          // exactly 11 players
innings PAK vs IND {
  over 1 by Bumrah {
    Babar 4;  Babar dot;  Rizwan 1wd;  Fakhar 2lb;
    Rizwan out caught by Jadeja;
  }
}
let rr = runrate(PAK);
if (wickets(PAK) < 3 && rr > 8.5) { print "Strong start"; } else { print "Under pressure"; }
```

* **Outcomes:** `0–6`, `dot`, extras `Nwd Nnb Nlb Nb`, `out bowled | lbw | caught by X | runout | stumped`
* **Statistics:** `score wickets overs runrate runs balls extras`
* **Statements:** `let`, assignment, `print`, `if / else if / else`, `while`

## Known limitations

* One outcome per ball – a wicket on a wide or no-ball cannot be written.
* A score is compared by its runs part only; `145/3` (score) and `145 / 3` (division) depend on spacing.
* Strike rotation is not checked; only T20 and ODI formats.
