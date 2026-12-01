# CricLang Compiler – A Cricket Scoring Language

Compiler Construction Lab Project · Group 6 · Sukkur IBA University
**Sadia Fatima (023-24-0213) · Abdul Qudoos (023-24-0233)**

CricLang records a cricket match ball by ball. The compiler checks the record against
cricket rules, translates it into three-address code (TAC), runs the code and prints
statistics and a scorecard.

---

## How to run

Requires **Python 3.8 or newer**. No extra packages are needed (standard library only).

```bash
python main.py                         # opens the graphical interface in your browser
python main.py examples/01_case_study.cric    # compile a file in the terminal (no GUI)
```

On Windows you can also double-click `run.bat`. If the browser does not open by itself,
open the address printed in the terminal (usually http://127.0.0.1:8765/).
Stop the compiler with **Ctrl + C** in the terminal.

## Using the interface

1. Pick a test case from **Load test case…**, open a `.cric` file, or type a program.
2. Press **▶ Compile** (or Ctrl + Enter).
3. The coloured pipeline at the top shows each phase: **Lexical → Syntax → Semantic → TAC → Run**.
4. Tabs on the right show the result of every phase:

| Tab | Shows |
|---|---|
| Output & Scorecard | `print` output, batting/bowling scorecard, over log, final counters |
| Errors | phase, line:column, message and the recovery used. **Click an error to jump to the line** |
| Tokens | every token with its type, lexeme and position |
| Parse Tree | the LL(1) parse tree with production numbers; recovered nodes in red |
| Parse Trace | stack / lookahead / action for every parsing step |
| Grammar & LL(1) Table | 75 productions, FIRST/FOLLOW sets, the full 34 × 50 table (191 cells, 0 conflicts) |
| Symbol Table | teams, players and variables with their types |
| Semantic Checks | pass / fail for each of the 12 cricket rules |
| Three-Address Code | generated TAC with the source line of each ball |

## Compiler phases (files)

| Phase | File | What it does |
|---|---|---|
| Lexical analysis | `criclang/lexer.py` | DFA for digit tokens (SCORE, DECIMAL, EXTRA, INT), longest match, keyword table, error skipping |
| Grammar + LL(1) table | `criclang/grammar.py` | 75 productions; computes FIRST, FOLLOW and the predictive table automatically; reports conflicts |
| Syntax analysis | `criclang/parser.py` | table-driven predictive parser with an explicit stack; builds parse tree and AST |
| Error recovery | `criclang/parser.py` | phrase-level insertion (`; ) } { , by`), panic mode with synchronising tokens, special diagnostics |
| Semantic analysis | `criclang/semantic.py` | symbol table, 12 cricket rules, type checking |
| Intermediate code | `criclang/tac.py` | syntax-directed translation to TAC, short-circuit `&&`/`||`, loops, label numbering |
| Execution | `criclang/tac.py` | runs the TAC, builds the scorecard; stops on division by zero or an infinite loop |
| Pipeline | `criclang/compiler.py` | connects the phases; stops before semantics if the parse needed recovery |
| Interface | `main.py`, `ui/index.html` | local web GUI and command-line mode |

## Work distribution

| Member | Responsibilities | Files |
|---|---|---|
| **Abdul Qudoos** | Lexical analyser (DFA, longest match, 145/3 vs 145 / 3) · Grammar, FIRST/FOLLOW and automatic LL(1) table · Table-driven parser, parse tree and AST · TAC generation (counter updates, temporaries, labels, short-circuit jumps) | `lexer.py`, `grammar.py`, `parser.py` (parsing part), `tac.py` (generator) |
| **Sadia Fatima** | Error detection and recovery (phrase-level + panic mode) · Symbol table and the 12 cricket semantic rules + type checking · TAC executor and scorecard · Graphical interface · Test cases | `parser.py` (recovery part), `semantic.py`, `tac.py` (executor), `compiler.py`, `main.py`, `ui/`, `examples/` |

## Test cases (`examples/`)

| File | Kind | Expected result |
|---|---|---|
| `01_case_study.cric` | Normal | Report case study: **PAK 26/2**, 12 legal balls, 7 extras, RR **13.0**, 60 ball updates (28 + 32), prints **Strong start** |
| `02_while_loop_analysis.cric` | Normal | while loop, precedence (2 + 3 * 4 = 14), left associativity (20 − 5 − 3 = 12), `||` and `!` |
| `03_boundary_cases.cric` | Boundary | 0 and 6 runs, every extra type, incomplete final over, ODI format, `145/3` vs `145 / 3` |
| `10_lexical_errors.cric` | Invalid | illegal character, lone `&`, `2lbw`, `12.`, unterminated string |
| `11_syntax_errors.cric` | Invalid | every recovery from the report's error table |
| `12_semantic_errors.cric` | Invalid | runs > 6, wrong team, dismissed batter, 7 legal balls, consecutive overs, missing over, type errors |
| `13_team_rules.cric` | Invalid | duplicate player, not 11 players, undeclared team |
| `14_bowler_quota.cric` | Invalid | T20 bowler bowls a 5th over |
| `15_runtime_infinite_loop.cric` | Invalid (runtime) | a while loop that never ends is stopped safely |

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

Outcomes: `0–6`, `dot`, extras `Nwd Nnb Nlb Nb`, `out bowled | lbw | caught by X | runout | stumped`.
Statistics: `score wickets overs runrate runs balls extras`. Statements: `let`, assignment, `print`, `if / else if / else`, `while`.

## Known limitations (as in the report)

* One outcome per ball – a wicket on a wide or no-ball cannot be written.
* A score is compared by its runs part only; `145/3` (score) and `145 / 3` (division) depend on spacing.
* Strike rotation is not checked; only T20 and ODI formats.
