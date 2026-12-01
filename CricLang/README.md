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

## Compiler phases and work distribution

| # | Part | File | Member |
|---|---|---|---|
| 1 | Project structure + README | – | Sadia Fatima |
| 2 | Lexical analyzer: digit DFA (SCORE, DECIMAL, EXTRA, INT), longest match, keyword table, lexical errors | `criclang/lexer.py` | Sadia Fatima |
| 3 | Grammar (75 productions), FIRST/FOLLOW sets, automatic LL(1) table (34 × 50, 191 cells, 0 conflicts) | `criclang/grammar.py` | Sadia Fatima |
| 4 | Table-driven LL(1) parser with explicit stack, parse tree, AST | `criclang/parser.py` | Sadia Fatima |
| 5 | Error recovery: phrase-level insertion and panic mode with synchronising tokens | `criclang/parser.py` | Sadia Fatima |
| 6 | Semantic analysis: symbol table, 12 cricket rules, type checking | `criclang/semantic.py` | Sadia Fatima |
| 7 | Three-address code generation (counter updates, temporaries, labels, short-circuit jumps, loops) | `criclang/tac.py` | Abdul Qudoos |
| 8 | TAC execution, scorecard and program output | `criclang/tac.py` | Abdul Qudoos |
| 9 | Compiler pipeline connecting all phases | `criclang/compiler.py` | Abdul Qudoos |
| 10 | Command-line runner | `main.py` | Abdul Qudoos |
| 11 | Graphical interface | `main.py`, `ui/index.html` | Abdul Qudoos |
| 12 | Test cases (normal, boundary, invalid) | `examples/` | Abdul Qudoos |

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
