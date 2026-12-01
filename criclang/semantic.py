from sys import path
from pathlib import Path
_root = str(Path(__file__).resolve().parent.parent)
if _root not in path:
    path.insert(0, _root)
from semantic import *
