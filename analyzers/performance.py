import ast
import re
def dotted_name(node):
    parts = []

    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value

    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))

    return None


def complexity(func):
    count = 1

    for node in ast.walk(func):
        if isinstance(node, (
            ast.If, ast.For, ast.While, ast.AsyncFor,
            ast.ExceptHandler, ast.IfExp, ast.Assert
        )):
            count += 1

        elif isinstance(node, ast.comprehension):
            count += 1 + len(node.ifs)

        elif isinstance(node, ast.BoolOp):
            count += len(node.values) - 1

    return count


class PerfVisitor(ast.NodeVisitor):
    def __init__(self):
        self.issues = []
        self.depth = 0

    def add(self, node, message, severity):
        self.issues.append({
            "line": node.lineno,
            "message": message,
            "severity": severity
        })

    def _loop(self, node):
        self.depth += 1

        if self.depth == 2:
            self.add(
                node,
                "Nested loop (depth 2) may run in O(n^2) time. Consider a dict/set lookup.",
                "medium"
            )

        elif self.depth == 3:
            self.add(
                node,
                "Triple nested loop may run in O(n^3) time.",
                "high"
            )

        if isinstance(node, ast.For):
            iterator = node.iter

            if (
                isinstance(iterator, ast.Call)
                and dotted_name(iterator.func) == "range"
                and iterator.args
                and isinstance(iterator.args[0], ast.Call)
                and dotted_name(iterator.args[0].func) == "len"
            ):
                self.add(
                    node,
                    "'for i in range(len(x))' may be less readable than iterating directly or using enumerate().",
                    "low"
                )

        self.generic_visit(node)
        self.depth -= 1

    visit_For = _loop
    visit_AsyncFor = _loop
    visit_While = _loop

    def visit_AugAssign(self, node):
        if self.depth > 0 and isinstance(node.op, ast.Add) and (
            isinstance(node.value, ast.JoinedStr)
            or (
                isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)
            )
        ):
            self.add(
                node,
                "String concatenation inside a loop may be slow. Collect parts and use ''.join().",
                "low"
            )

        self.generic_visit(node)

    def visit_Call(self, node):
        if self.depth > 0:
            name = dotted_name(node.func) or ""

            if name.endswith((".execute", ".executemany")):
                self.add(
                    node,
                    "Database query inside a loop may cause an N+1 query problem.",
                    "medium"
                )

            elif name in (
                "requests.get",
                "requests.post",
                "urllib.request.urlopen"
            ):
                self.add(
                    node,
                    "Network request inside a loop may be slow. Consider batching requests.",
                    "medium"
                )

            elif name == "open":
                self.add(
                    node,
                    "File opened inside a loop. Consider opening it once outside the loop.",
                    "low"
                )

        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        count = complexity(node)

        if count > 20:
            self.add(
                node,
                "Function '%s' has very high cyclomatic complexity (%d)." % (
                    node.name, count
                ),
                "high"
            )

        elif count > 10:
            self.add(
                node,
                "Function '%s' has high cyclomatic complexity (%d)." % (
                    node.name, count
                ),
                "medium"
            )

        length = (node.end_lineno or node.lineno) - node.lineno + 1

        if length > 50:
            self.add(
                node,
                "Function '%s' is %d lines long." % (node.name, length),
                "low"
            )

        old_depth = self.depth
        self.depth = 0
        self.generic_visit(node)
        self.depth = old_depth

    visit_AsyncFunctionDef = visit_FunctionDef


def check_python_performance(code):
    try:
        tree = ast.parse(code)

    except (SyntaxError, ValueError):
        return {
            "supported": True,
            "issues": [],
            "skipped": True
        }

    visitor = PerfVisitor()
    visitor.visit(tree)

    visitor.issues.sort(key=lambda issue: issue["line"])

    return {
        "supported": True,
        "issues": visitor.issues
    }


def check_c_cpp_performance(code):
    issues = []
    seen = set()

    def add(line, message, severity):
        key = (line, message)

        if key not in seen:
            seen.add(key)
            issues.append({
                "line": line,
                "message": message,
                "severity": severity
            })

    lines = code.splitlines()
    loop_pattern = re.compile(r"\b(for|while)\s*\(")

    loop_lines = []

    for line_number, line in enumerate(lines, start=1):
        stripped = line.strip()

        if not stripped or stripped.startswith("//"):
            continue

        if loop_pattern.search(line):
            loop_lines.append(line_number)

            if re.search(r"\bfor\s*\(\s*;\s*;\s*\)", line):
                add(
                    line_number,
                    "Unconditional for loop. Verify that it has a valid exit.",
                    "medium"
                )

    # Detect visibly nested loops using brace depth.
    brace_depth = 0
    active_loops = []

    for line_number, line in enumerate(lines, start=1):
        stripped = line.strip()

        if not stripped or stripped.startswith("//"):
            continue

        if loop_pattern.search(line):
            active_loops = [
                depth for depth in active_loops
                if depth < brace_depth
            ]

            active_loops.append(brace_depth)

            if len(active_loops) == 2:
                add(
                    line_number,
                    "Nested loop detected. It may have O(n^2) time complexity.",
                    "medium"
                )

            elif len(active_loops) >= 3:
                add(
                    line_number,
                    "Three or more nested loops detected. Review time complexity.",
                    "high"
                )

        brace_depth += line.count("{") - line.count("}")
        brace_depth = max(0, brace_depth)

        active_loops = [
            depth for depth in active_loops
            if depth <= brace_depth
        ]

    # Detect repeated expensive operations inside loop-looking regions.
    in_loop = False
    loop_depth = 0

    for line_number, line in enumerate(lines, start=1):
        stripped = line.strip()

        if not stripped or stripped.startswith("//"):
            continue

        if loop_pattern.search(line):
            in_loop = True
            loop_depth += 1

        if in_loop:
            if re.search(r"\b(?:printf|fprintf|scanf|fscanf)\s*\(", line):
                add(
                    line_number,
                    "Repeated input/output inside a loop may reduce performance.",
                    "low"
                )

            if re.search(r"\b(?:malloc|calloc|realloc|free)\s*\(", line):
                add(
                    line_number,
                    "Memory allocation or deallocation inside a loop may add overhead.",
                    "low"
                )

        if "}" in line and in_loop:
            loop_depth -= line.count("}")
            if loop_depth <= 0:
                in_loop = False
                loop_depth = 0

    issues.sort(key=lambda issue: issue["line"])

    return {
        "supported": True,
        "issues": issues,
        "analysis_type": "heuristic"
    }


def check_performance(language, code):
    if language == "Python":
        return check_python_performance(code)

    if language in ("C", "C++"):
        return check_c_cpp_performance(code)

    return {
        "supported": False,
        "issues": [],
        "reason": "Performance analysis is not implemented for " + language + "."
    }
