
import ast
import os
import re
import shutil
import subprocess
import tempfile


def check_python_syntax(code):
    try:
        ast.parse(code)
        return {"supported": True, "issues": []}

    except SyntaxError as e:
        return {
            "supported": True,
            "issues": [{
                "line": e.lineno,
                "column": e.offset,
                "message": e.msg,
                "text": (e.text or "").strip(),
                "severity": "error"
            }]
        }

    except ValueError as e:
        return {
            "supported": True,
            "issues": [{
                "line": None,
                "column": None,
                "message": str(e),
                "text": "",
                "severity": "error"
            }]
        }


def check_compiled_syntax(language, code):
    is_cpp = language == "C++"
    compiler = shutil.which("g++" if is_cpp else "gcc")

    if not compiler:
        return {
            "supported": False,
            "issues": [],
            "reason": (
                "g++ compiler was not found."
                if is_cpp else "GCC compiler was not found."
            )
        }

    suffix = ".cpp" if is_cpp else ".c"
    standard = "c++14" if is_cpp else "c11"

    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            source_path = os.path.join(temp_dir, "uploaded" + suffix)

            with open(source_path, "w", encoding="utf-8") as file:
                file.write(code)

            command = [
                compiler,
                "-fsyntax-only",
                "-Wall",
                "-Wextra",
                "-std=" + standard,
                source_path
            ]

            process = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=15,
                cwd=temp_dir,
                errors="replace"
            )

            output = (process.stderr or "") + (process.stdout or "")
            issues = []

            pattern = re.compile(
                r":(\d+):(?:(\d+):)?\s*(warning|error):\s*(.*)"
            )

            for line in output.splitlines():
                match = pattern.search(line)

                if match:
                    issues.append({
                        "line": int(match.group(1)),
                        "column": (
                            int(match.group(2))
                            if match.group(2) else None
                        ),
                        "message": match.group(4).strip(),
                        "text": "",
                        "severity": match.group(3)
                    })

            if process.returncode != 0 and not issues:
                issues.append({
                    "line": None,
                    "column": None,
                    "message": output.strip() or "Compilation check failed.",
                    "text": "",
                    "severity": "error"
                })

            return {
                "supported": True,
                "issues": issues
            }

    except subprocess.TimeoutExpired:
        return {
            "supported": True,
            "issues": [{
                "line": None,
                "column": None,
                "message": "Syntax checking timed out.",
                "text": "",
                "severity": "error"
            }]
        }

    except OSError as e:
        return {
            "supported": False,
            "issues": [],
            "reason": str(e)
        }


def check_syntax(language, code):
    if language == "Python":
        return check_python_syntax(code)

    if language in ("C", "C++"):
        return check_compiled_syntax(language, code)

    return {
        "supported": False,
        "issues": [],
        "reason": "Syntax checking is not implemented for " + language + "."
    }
