"""
CricLang compiler pipeline.

Owner: Abdul Qudoos
"""

from dataclasses import dataclass, field
from typing import List

from lexer import Lexer
from parser import parse, build_ast
from semantic import analyze
from tac import TACGenerator, TACExecutor, innings_totals


@dataclass
class CompileResult:
    source: str
    tokens: List = field(default_factory=list)
    lex_errors: List = field(default_factory=list)
    syntax_errors: List = field(default_factory=list)
    semantic_errors: List = field(default_factory=list)
    ast: object = None
    parse_tree: object = None
    trace: List = field(default_factory=list)
    symbol_table: List = field(default_factory=list)
    rule_report: List = field(default_factory=list)
    tac: List = field(default_factory=list)
    output: List = field(default_factory=list)
    innings: List = field(default_factory=list)
    ball_updates: int = 0
    updates_per_over: List = field(default_factory=list)

    @property
    def success(self):
        return not (self.lex_errors or self.syntax_errors or self.semantic_errors)

    @property
    def errors(self):
        return self.lex_errors + self.syntax_errors + self.semantic_errors


class Compiler:
    def __init__(self, run=True):
        self.run = run

    def compile(self, source):
        lexer = Lexer(source)
        tokens, lex_errors = lexer.tokenize()

        tree, syntax_errors, trace = parse(tokens)

        result = CompileResult(
            source=source,
            tokens=tokens,
            lex_errors=lex_errors,
            syntax_errors=syntax_errors,
            parse_tree=tree,
            trace=trace,
        )

        # If the parser had to recover from errors, stop here: the recovered tree
        # can be incomplete, and a scorecard built from it could be misleading.
        if lex_errors or syntax_errors:
            return result

        ast = build_ast(tree)
        semantic = analyze(ast)
        result.ast = ast
        result.semantic_errors = semantic.errors
        result.symbol_table = semantic.symbol_table()
        result.rule_report = semantic.rule_report()

        # Code generation only for a program that passed every check.
        if semantic.errors:
            return result

        generator = TACGenerator()
        result.tac = generator.generate(ast)
        result.ball_updates = generator.ball_updates
        result.updates_per_over = generator.updates_per_over
        result.innings = innings_totals(ast)

        if self.run:
            try:
                executed = TACExecutor().execute(ast)
                result.output = executed["output"]
            except (RuntimeError, ZeroDivisionError) as error:
                result.output = [f"Runtime error: {error}"]

        return result

    def compile_source(self, source):
        return self.compile(source)


def compile_source(source, run=True):
    return Compiler(run=run).compile(source)

