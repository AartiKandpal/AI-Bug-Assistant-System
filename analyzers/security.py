
import ast
import re

SECRET_NAMES = re.compile(
    r"(password|passwd|pwd|secret|api_?key|token)",
    re.I
)

CALL_RULES = {
    "eval": ("Use of eval() can execute arbitrary code.", "high"),
    "exec": ("Use of exec() can execute arbitrary code.", "high"),
    "os.system": ("os.system() runs shell commands; risk of command injection.", "high"),
    "os.popen": ("os.popen() runs shell commands; risk of command injection.", "high"),
    "pickle.load": ("pickle can run arbitrary code when loading untrusted data.", "high"),
    "pickle.loads": ("pickle can run arbitrary code when loading untrusted data.", "high"),
    "marshal.loads": ("marshal is unsafe for untrusted data.", "medium"),
    "hashlib.md5": ("MD5 is a weak hash; do not use it for passwords or security.", "medium"),
    "hashlib.sha1": ("SHA1 is a weak hash; do not use it for passwords or security.", "medium"),
    "tempfile.mktemp": ("tempfile.mktemp() is insecure (race condition).", "medium"),
}

C_CPP_CALL_RULES = {
    "gets": ("gets() is unsafe because it does not limit input length.", "high"),
    "strcpy": ("strcpy() does not check destination buffer capacity.", "medium"),
    "strcat": ("strcat() does not check destination buffer capacity.", "medium"),
    "sprintf": ("sprintf() does not limit output length; consider snprintf().", "medium"),
    "system": ("system() executes a shell command; review input handling carefully.", "high"),
    "popen": ("popen() executes a shell command; review input handling carefully.", "high"),
    "scanf": ("scanf() with %s may read more characters than the destination can hold.", "medium"),
    "vsprintf": ("vsprintf() does not limit output length; consider vsnprintf().", "medium"),
}


def dotted_name(node):
    parts = []

    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value

    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))

    return None


def is_const(node, value):
    return isinstance(node, ast.Constant) and node.value is value


def is_str_const(node):
    return (
        isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and node.value.strip() != ""
    )


def is_dynamic_string(node):
    if isinstance(node, ast.JoinedStr):
        return True

    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
        return (
            isinstance(node.left, ast.Constant)
            and isinstance(node.left.value, str)
        ) or (
            isinstance(node.right, ast.Constant)
            and isinstance(node.right.value, str)
        )

    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "format"
    ):
        return True

    return False


class SecurityVisitor(ast.NodeVisitor):
    def __init__(self):
        self.issues = []

    def add(self, node, message, severity):
        self.issues.append({
            "line": node.lineno,
            "message": message,
            "severity": severity
        })

    def visit_Call(self, node):
        name = dotted_name(node.func) or ""
        kw = {k.arg: k.value for k in node.keywords if k.arg}

        if name in CALL_RULES:
            msg, sev = CALL_RULES[name]
            self.add(node, msg, sev)

        if name.startswith("subprocess.") and is_const(kw.get("shell"), True):
            self.add(
                node,
                "subprocess called with shell=True; risk of command injection.",
                "high"
            )

        if name.startswith("requests.") and is_const(kw.get("verify"), False):
            self.add(
                node,
                "SSL certificate verification disabled (verify=False).",
                "medium"
            )

        if name.endswith(".run") and is_const(kw.get("debug"), True):
            self.add(
                node,
                "Debug mode enabled (debug=True); never use it in production.",
                "medium"
            )

        if name == "yaml.load" and "Loader" not in kw:
            self.add(
                node,
                "yaml.load() without a safe Loader can run arbitrary code.",
                "medium"
            )

        if name.endswith(".execute") and node.args and is_dynamic_string(node.args[0]):
            self.add(
                node,
                "Possible SQL injection: query is built from a string. Use parameterized queries.",
                "high"
            )

        for k in node.keywords:
            if k.arg and SECRET_NAMES.search(k.arg) and is_str_const(k.value):
                self.add(
                    node,
                    "Hardcoded secret passed as '%s'." % k.arg,
                    "high"
                )

        self.generic_visit(node)

    def visit_Assign(self, node):
        if is_str_const(node.value):
            for target in node.targets:
                name = (
                    target.id if isinstance(target, ast.Name)
                    else target.attr if isinstance(target, ast.Attribute)
                    else None
                )

                if name and SECRET_NAMES.search(name):
                    self.add(
                        node,
                        "Hardcoded secret in '%s'. Do not store credentials in source code." % name,
                        "high"
                    )

        self.generic_visit(node)

    def visit_Dict(self, node):
        for key, value in zip(node.keys, node.values):
            if (
                isinstance(key, ast.Constant)
                and isinstance(key.value, str)
                and SECRET_NAMES.search(key.value)
                and is_str_const(value)
            ):
                self.add(
                    node,
                    "Hardcoded secret in dictionary key '%s'." % key.value,
                    "high"
                )

        self.generic_visit(node)


def check_python_security(code):
    try:
        tree = ast.parse(code)

    except (SyntaxError, ValueError):
        return {
            "supported": True,
            "issues": [],
            "skipped": True
        }

    visitor = SecurityVisitor()
    visitor.visit(tree)

    visitor.issues.sort(key=lambda issue: issue["line"])

    return {
        "supported": True,
        "issues": visitor.issues
    }


def check_c_cpp_security(code):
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

    call_pattern = re.compile(
        r"\b(gets|strcpy|strcat|sprintf|system|popen|scanf|vsprintf)\s*\("
    )

    secret_pattern = re.compile(
        r'\b(password|passwd|pwd|secret|api_?key|token)\b'
        r'\s*=\s*("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')',
        re.I
    )

    for line_number, line in enumerate(code.splitlines(), start=1):
        stripped = line.strip()

        if not stripped or stripped.startswith("//") or stripped.startswith("*"):
            continue

        for match in call_pattern.finditer(line):
            function = match.group(1)

            # scanf is only flagged when its format string contains %s.
            if function == "scanf":
                args = line[match.end():]
                format_match = re.search(r'"([^"]*)"', args)

                if not format_match or "%s" not in format_match.group(1):
                    continue

            message, severity = C_CPP_CALL_RULES[function]
            add(line_number, message, severity)

        if secret_pattern.search(line):
            add(
                line_number,
                "Possible hardcoded credential. Avoid storing secrets in source code.",
                "high"
            )

    issues.sort(key=lambda issue: issue["line"])

    return {
        "supported": True,
        "issues": issues,
        "analysis_type": "heuristic"
    }


def check_security(language, code):
    if language == "Python":
        return check_python_security(code)

    if language in ("C", "C++"):
        return check_c_cpp_security(code)

    return {
        "supported": False,
        "issues": [],
        "reason": "Security analysis is not implemented for " + language + "."
    }
