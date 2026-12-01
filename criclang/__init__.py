"""CricLang compiler package."""

from sys import path
from pathlib import Path

_root = str(Path(__file__).resolve().parent.parent)
if _root not in path:
    path.insert(0, _root)

from compiler import Compiler, compile_source
from lexer import Lexer, tokenize
from parser import Parser, parse, build_ast
from semantic import Analyzer, analyze
from tac import TACGenerator, TACExecutor, generate_tac, execute_tac

