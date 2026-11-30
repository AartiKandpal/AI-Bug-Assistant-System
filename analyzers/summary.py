
MODULES = ["syntax", "logic", "security", "performance"]


def norm_sev(value):
    v = (value or "").lower()
    if v in ("high", "error"):
        return "High"
    if v in ("medium", "warning"):
        return "Medium"
    return "Low"


def module_issues(results, module):
    return (results.get(module) or {}).get("issues", [])


def count_by_module(results):
    return {m: len(module_issues(results, m)) for m in MODULES}


def count_by_severity(results):
    counts = {"High": 0, "Medium": 0, "Low": 0}
    for m in MODULES:
        for i in module_issues(results, m):
            counts[norm_sev(i.get("severity", "high"))] += 1
    return counts
