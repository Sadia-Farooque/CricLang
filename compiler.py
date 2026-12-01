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
        ast = build_ast(tree)

        semantic = analyze(ast)
        semantic_errors = semantic.errors

        generator = TACGenerator()
        tac = generator.generate(ast)

        result = CompileResult(
            source=source,
            tokens=tokens,
            lex_errors=lex_errors,
            syntax_errors=syntax_errors,
            ast=ast,
            parse_tree=tree,
            trace=trace,
            symbol_table=semantic.symbol_table(),
            rule_report=semantic.rule_report(),
            semantic_errors=semantic_errors,
            tac=tac,
            innings=innings_totals(ast),
        )

        if self.run and result.success:
            executed = TACExecutor().execute(ast)
            result.output = executed["output"]

        return result

    def compile_source(self, source):
        return self.compile(source)


def compile_source(source, run=True):
    return Compiler(run=run).compile(source)

