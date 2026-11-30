
import os
from pygments.lexers import guess_lexer
from pygments.util import ClassNotFound

EXT_MAP = {
    ".py": "Python",
    ".js": "JavaScript",
    ".java": "Java",
    ".c": "C",
    ".cpp": "C++",
    ".php": "PHP",
    ".html": "HTML",
}


def detect_language(filename, code):
    """Check the file extension first, then fall back to guessing from the code."""
    ext = os.path.splitext(filename)[1].lower()
    if ext in EXT_MAP:
        return EXT_MAP[ext]
    try:
        return guess_lexer(code).name
    except ClassNotFound:
        return "Unknown"
