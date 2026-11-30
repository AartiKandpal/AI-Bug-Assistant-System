
import ast
import re

from pyflakes.checker import Checker

ERROR_TYPES = {"UndefinedName", "UndefinedLocal"}


class LogicVisitor(ast.NodeVisitor):
    def __init__(self):
        self.issues = []

    def add(self, node, message):
        self.issues.append({
            "line": getattr(node, "lineno", None),
            "message": message,
            "severity": "warning"
        })

    def generic_visit(self, node):
        for field in ("body", "orelse", "finalbody"):
            stmts = getattr(node, field, None)

            if isinstance(stmts, list):
                for i, statement in enumerate(stmts[:-1]):
                    if isinstance(statement, (
                        ast.Return, ast.Raise, ast.Break, ast.Continue
                    )):
                        self.add(
                            stmts[i + 1],
                            "Unreachable code after '%s'."
                            % type(statement).__name__.lower()
                        )
                        break

        super().generic_visit(node)

    def visit_FunctionDef(self, node):
        defaults = (
            list(node.args.defaults)
            + [d for d in node.args.kw_defaults if d is not None]
        )

        for default in defaults:
            if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                self.add(
                    default,
                    "Mutable default argument in function '%s'."
                    % node.name
                )

        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ExceptHandler(self, node):
        if node.type is None:
            self.add(node, "Bare 'except:' catches every error.")

        self.generic_visit(node)

    def visit_Compare(self, node):
        for op, comp in zip(node.ops, node.comparators):
            if (
                isinstance(op, (ast.Eq, ast.NotEq))
                and isinstance(comp, ast.Constant)
                and comp.value is None
            ):
                self.add(
                    node,
                    "Use 'is None' or 'is not None' instead of comparing with == None or != None."
                )

        self.generic_visit(node)

    def visit_While(self, node):
        if isinstance(node.test, ast.Constant) and node.test.value is True:
            exits = any(
                isinstance(n, (ast.Break, ast.Return, ast.Raise))
                for stmt in node.body
                for n in ast.walk(stmt)
            )

            if not exits:
                self.add(
                    node,
                    "'while True' may run forever because no exit was found."
                )

        self.generic_visit(node)


def check_python_logic(code):
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return {
            "supported": True,
            "issues": [],
            "skipped": True
        }

    issues = []

    checker = Checker(tree, filename="uploaded")

    for msg in checker.messages:
        severity = (
            "error"
            if type(msg).__name__ in ERROR_TYPES
            else "warning"
        )

        issues.append({
            "line": msg.lineno,
            "message": msg.message % msg.message_args,
            "severity": severity
        })

    visitor = LogicVisitor()
    visitor.visit(tree)
    issues.extend(visitor.issues)

    issues.sort(key=lambda issue: issue["line"] or 0)

    return {
        "supported": True,
        "issues": issues
    }


def check_c_cpp_logic(language, code):
    issues = []

    lines = code.splitlines()

    patterns = [
        (
            r"\bif\s*\(\s*[A-Za-z_]\w*\s*=\s*[^=]",
            "Possible assignment used instead of comparison in an if condition."
        ),
        (
            r"\bwhile\s*\(\s*[A-Za-z_]\w*\s*=\s*[^=]",
            "Possible assignment used instead of comparison in a while condition."
        ),
        (
            r"\b(?:if|while)\s*\(\s*true\s*\)",
            "Constant true condition; verify that the loop or branch has a valid exit."
        ),
        (
            r"\b(?:if|while)\s*\(\s*1\s*\)",
            "Constant true condition; verify that the loop or branch has a valid exit."
        ),
        (
            r"\bfor\s*\(\s*;\s*;\s*\)",
            "Infinite for loop; verify that it has a reachable exit."
        ),
        (
            r"\bwhile\s*\(\s*1\s*\)",
            "Potential infinite loop; verify that it has a reachable exit."
        ),
        (
            r"\bwhile\s*\(\s*true\s*\)",
            "Potential infinite loop; verify that it has a reachable exit."
        ),
    ]

    for line_number, line in enumerate(lines, start=1):
        stripped = line.strip()

        if not stripped or stripped.startswith("//"):
            continue

        for pattern, message in patterns:
            if re.search(pattern, line):
                issues.append({
                    "line": line_number,
                    "message": message,
                    "severity": "warning"
                })

        # Detect empty loop bodies written with a semicolon.
        if re.search(r"\b(?:for|while)\s*\(.*\)\s*;\s*$", line):
            issues.append({
                "line": line_number,
                "message": "Loop has an empty body.",
                "severity": "warning"
            })

    return {
        "supported": True,
        "issues": issues,
        "analysis_type": "heuristic"
    }


def check_logic(language, code):
    if language == "Python":
        return check_python_logic(code)

    if language in ("C", "C++"):
        return check_c_cpp_logic(language, code)

    return {
        "supported": False,
        "issues": [],
        "reason": "Logic analysis is not implemented for " + language + "."
    }
