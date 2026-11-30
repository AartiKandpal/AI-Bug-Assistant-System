
import json
import urllib.request
import urllib.error


# Local Ollama configuration
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MODEL = "qwen2.5:7b"


# Keyword-based suggestions from static analysis
FIX_RULES = [
    ("imported but unused", "Remove the unused import."),
    ("assigned to but never used", "Remove the variable or use it."),
    ("undefined name", "Define the variable or function, or import it. Check for typos."),
    ("unreachable", "Remove unreachable code or move it before the return, raise or break."),
    ("mutable default", "Use None as the default and create the mutable object inside the function."),
    ("bare 'except", "Catch a specific exception and handle it appropriately."),
    ("== none", "Use 'is None' or 'is not None'."),
    ("while true", "Add a suitable termination condition."),
    ("eval()", "Avoid eval(). Use ast.literal_eval() or json.loads() for data."),
    ("exec()", "Avoid exec(). Use actual function calls instead."),
    ("os.system", "Prefer subprocess.run() with a list of arguments."),
    ("os.popen", "Use subprocess.run() with capture_output=True and text=True."),
    ("shell=true", "Pass commands as a list and avoid shell=True."),
    ("hardcoded", "Move secrets into environment variables."),
    ("sql injection", "Use parameterized SQL queries."),
    ("pickle", "Prefer JSON for data exchange, or only load trusted pickle data."),
    ("yaml.load", "Use yaml.safe_load() instead."),
    ("md5", "Use SHA-256 for general hashing; use password hashing for passwords."),
    ("sha1", "Use SHA-256 for general hashing; use password hashing for passwords."),
    ("mktemp", "Use tempfile.NamedTemporaryFile() or tempfile.mkstemp()."),
    ("verify=false", "Remove verify=False so SSL certificates are checked."),
    ("debug mode", "Disable debug mode in production."),
    ("o(n^2)", "Consider using sets or dictionaries to reduce repeated lookups."),
    ("o(n^3)", "Restructure the algorithm and precompute repeated values."),
    ("range(len", "Consider using direct iteration or enumerate()."),
    ("string concatenation", "Collect strings in a list and join them once."),
    ("n+1", "Fetch related database rows together instead of querying inside a loop."),
    ("network request inside", "Consider reusing sessions or batching network requests."),
    ("file opened inside", "Open the file once outside the loop when appropriate."),
    ("cyclomatic", "Split complex functions into smaller functions."),
    ("lines long", "Split long functions into smaller helper functions."),
    ("expected ':'", "Add a colon at the end of the relevant statement."),
    ("was never closed", "Check that every opening bracket and quote has a matching closing character."),
    ("indent", "Use consistent four-space indentation."),
    ("invalid syntax", "Check for missing brackets, quotes, commas or colons."),
]


def find_fix(message):
    message = str(message).lower()

    for keyword, fix in FIX_RULES:
        if keyword in message:
            return fix

    return "Review the line and correct the problem described."


def get_ai_review(language, code, issue_lines):
    """
    Generate a code review using the locally installed Ollama model.

    Returns:
        (review_text, status)
    """

    issues_text = "\n".join(issue_lines)

    if not issues_text:
        issues_text = "No issues were detected by static analysis."

    prompt = f"""
You are BugLens AI, a precise and conservative code reviewer.

Review the exact source code provided below.

Programming language: {language}

STATIC ANALYSIS FINDINGS:
{issues_text}

SOURCE CODE:
```{language}
{code[:12000]}
```

STRICT REVIEW RULES:

1. Read the complete provided source code before reporting problems.
2. Never invent bugs, missing tags, duplicate elements, variables or functions.
3. Verify that every reported issue actually exists in the supplied source.
4. For every confirmed issue, quote the exact original line or a short source snippet.
5. If you cannot identify exact source evidence, do not report the issue.
6. Never claim a closing tag, bracket or quotation mark is missing if it exists.
7. Never contradict the supplied source code.
8. Treat static analysis findings as suggestions to verify, not automatically confirmed bugs.
9. Distinguish confirmed bugs from possible improvements.
10. Never suggest moving code that is already in the correct location.
11. Preserve the original program's intended functionality in corrections.
12. Do not invent security or performance vulnerabilities.
13. Do not claim you executed or tested the program.
14. If uncertain, clearly state that the issue needs manual verification.

OUTPUT FORMAT:

## Overall Review
Briefly describe the code and its general correctness.

## Confirmed Bugs
List only verified bugs.

For each issue include:
- Location:
- Original code:
- Why it is wrong:
- Suggested correction:

If there are no confirmed bugs, explicitly say so.

## Possible Improvements
Mention optional security, performance, readability or accessibility improvements.
Do not present optional improvements as bugs.

## Final Verdict
Give a short, honest assessment.

Be concise, technically accurate and understandable for a student.
"""

    payload = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_predict": 1500
        }
    }

    try:
        request_data = json.dumps(payload).encode("utf-8")

        req = urllib.request.Request(
            OLLAMA_URL,
            data=request_data,
            headers={"Content-Type": "application/json"},
            method="POST"
        )

        with urllib.request.urlopen(req, timeout=800) as response:
            response_data = json.loads(
                response.read().decode("utf-8")
            )

        review = response_data.get("response", "").strip()

        if not review:
            return None, "error: Ollama returned an empty review."

        return review, "ok"

    except urllib.error.URLError:
        return None, (
            "error: Ollama is not running. "
            "Start Ollama and try again."
        )

    except TimeoutError:
        return None, "error: AI review timed out. Please try again."

    except Exception as error:
        return None, "error: " + str(error)[:200]


def generate_fixes(language, code, results):
    issue_lines = []
    rule_based = []

    for module in ("syntax", "logic", "security", "performance"):

        module_results = results.get(module) or {}

        for issue in module_results.get("issues", []):

            message = issue.get("message", "")

            issue_lines.append(
                "[%s] line %s: %s"
                % (module, issue.get("line"), message)
            )

            rule_based.append({
                "module": module,
                "line": issue.get("line"),
                "problem": message,
                "fix": find_fix(message)
            })

    ai_review, status = get_ai_review(
        language,
        code,
        issue_lines
    )

    return {
        "rule_based": rule_based,
        "ai_review": ai_review,
        "ai_status": status
    }
