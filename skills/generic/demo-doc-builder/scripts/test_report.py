#!/usr/bin/env python3
"""Build a "test guide and results" .docx from one JSON file of findings and test cases.

    test_report.py report.json out.docx [--theme navy]

The counts, the verdict, the test column of the findings table, the retest sheet and the list of tests that have no picture are
all worked out from the cases, so they cannot disagree with each other. See references/test-report.md for every key, and
examples/test-report.json for a working file. Picture paths are relative to the JSON file.
Exit code 2, with every problem listed, when the file is inconsistent.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import demodoc as d  # noqa: E402

RESULTS = ("PASS", "FAIL", "GAP", "BLOCKED", "NOT RUN")
WORDS = {"PASS": "passed", "FAIL": "failed", "GAP": "gap", "BLOCKED": "blocked", "NOT RUN": "not run"}


def check(spec, base):
    problems = []
    cases, findings = spec.get("cases") or [], spec.get("findings") or []
    if not spec.get("title"):
        problems.append('"title" is missing')
    if not cases:
        problems.append('"cases" is empty')
    for label, items in (("case", cases), ("finding", findings)):
        ids = [i.get("id") for i in items]
        problems += [f"{label} id used twice: {i}" for i, n in Counter(ids).items() if n > 1]
        problems += [f"a {label} has no id or title: {i}" for i in items if not (i.get("id") and i.get("title"))]
    known = {f.get("id") for f in findings}
    for c in cases:
        cid = c.get("id")
        if c.get("result") not in RESULTS:
            problems.append(f"{cid}: result must be one of {', '.join(RESULTS)}")
        problems += [f"{cid}: \"{k}\" is missing" for k in ("steps", "expected") if not c.get(k)]
        if c.get("result") != "NOT RUN" and not c.get("observed"):
            problems.append(f"{cid}: \"observed\" is missing. Write what happened, or set the result to NOT RUN")
        if c.get("result") in ("FAIL", "GAP") and not c.get("finding"):
            problems.append(f"{cid}: a {c['result']} case needs a \"finding\"")
        if c.get("finding") and c["finding"] not in known:
            problems.append(f"{cid}: no finding called {c['finding']}")
        problems += [f"{cid}: picture not found: {g.get('file')}" for g in c.get("figures", []) if not (base / g.get("file", "-")).is_file()]
    used = {c.get("finding") for c in cases}
    problems += [f"finding {f['id']}: no case points to it" for f in findings if f.get("id") and f["id"] not in used]
    problems += [f"finding {f.get('id')}: \"severity\" is missing" for f in findings if not f.get("severity")]
    return problems


def verdict_of(cases):
    counts = Counter(c["result"] for c in cases)
    if counts["FAIL"]:
        head = "NOT READY FOR SIGN-OFF"
    elif len(cases) != counts["PASS"]:
        head = "NOT COMPLETE, OPEN ITEMS REMAIN"
    else:
        head = "ALL TESTS PASSED"
    return head, ", ".join(f"{counts[r]} {WORDS[r]}" for r in RESULTS if counts[r])


def table_with_widths(rows, shares, **kw):
    width = d.S["width"] - 0.1
    d.table(rows, widths=[round(width * s, 2) for s in shares], **kw)


def build(spec, base, out, theme):
    cases, findings = spec["cases"], spec.get("findings", [])
    head, counts = verdict_of(cases)
    title = spec["title"]
    d.init(theme=theme or spec.get("theme", "navy"), footer=spec.get("footer", title), title=title)
    d.cover(title, spec.get("subtitle", "Test guide and results"), rows=spec.get("meta", []) + [["Result", f"**{head}**: {counts}"]])
    section = [0]

    def heading(text):
        section[0] += 1
        d.h1(f"{section[0]}  {text}")

    heading("Summary")
    if spec.get("summary"):
        d.p(spec["summary"])
    if findings:
        rows = [["#", "Finding", "Severity", "Came from", "Test"]]
        for f in findings:
            tests = ", ".join(c["id"] for c in cases if c.get("finding") == f["id"])
            rows.append([f["id"], f["title"], f["severity"], f.get("origin", ""), tests])
        table_with_widths(rows, [0.08, 0.44, 0.17, 0.2, 0.11], caption="Findings")
    if spec.get("requirements"):
        d.h2("What was asked for")
        rows = [["Requirement", "Observed", "Result"]] + [[r["need"], r["observed"], r["result"]] for r in spec["requirements"]]
        table_with_widths(rows, [0.34, 0.43, 0.23], caption="Requirements and results")

    setup = spec.get("setup") or {}
    if setup:
        heading("Before you test")
        for text in setup.get("how", []):
            d.p(text)
        if setup.get("users"):
            d.h2("Users and test data")
            table_with_widths([["User", "Roles", "Used for"]] + setup["users"], [0.25, 0.35, 0.4], caption="Test users")
        if setup.get("notes"):
            d.bullets(setup["notes"])
        if setup.get("warning"):
            d.callout("WARNING", setup["warning"])
        if setup.get("code"):
            d.code(setup["code"]["text"], setup["code"].get("title"))

    def show(case):
        suffix = f" (finding {case['finding']})" if case.get("finding") else ""
        d.h2(f"{case['id']}  {case['title']}{suffix}")
        lines = [f"**Result: {case['result']}**" + (f". User: {case['user']}." if case.get("user") else ""),
                 f"**Steps:** {case['steps']}", f"**Expected:** {case['expected']}"]
        if case.get("observed"):
            lines.append(f"**Observed:** {case['observed']}")
        d.bullets(lines)
        for g in case.get("figures", []):
            d.img(str(base / g["file"]), g.get("caption"), width=g.get("width", 5.0), max_h=g.get("max_h", 4.2))

    for label, wanted in (("Tests that passed", ("PASS",)), ("Tests that failed or are open", RESULTS[1:])):
        group = [c for c in cases if c["result"] in wanted]
        if group:
            heading(label)
            for case in group:
                show(case)

    if findings:
        heading("Findings: cause and suggested fix")
        for f in findings:
            d.h2(f"{f['id']}  {f['title']}")
            d.bullets(list(f.get("cause", [])) + ([f"**Suggested fix:** {f['fix']}"] if f.get("fix") else []))
            if f.get("code"):
                d.code(f["code"]["text"], f["code"].get("title"))
    if spec.get("observations"):
        d.h2("Also noticed")
        d.bullets(spec["observations"])

    heading("Checklist for the retest")
    table_with_widths([["Test", "Check", "Pass / Fail"]] + [[c["id"], c.get("check", c["title"]), ""] for c in cases], [0.14, 0.66, 0.2], caption="Retest sheet")

    heading("What was and was not checked")
    notes = list(spec.get("checked", []))
    bare = [c["id"] for c in cases if not c.get("figures") and c["result"] != "NOT RUN"]
    if bare:
        notes.append("Tests with no picture in this document: " + ", ".join(bare) + ".")
    notes += ["Not tested: " + item for item in spec.get("not_checked", [])]
    d.bullets(notes or ["Nothing recorded here: add \"checked\" and \"not_checked\" to the report file."])
    d.save(str(out))
    return head, counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--theme")
    a = ap.parse_args()
    path = Path(a.spec).resolve()
    spec = json.loads(path.read_text())
    problems = check(spec, path.parent)
    if problems:
        print("the report file has problems:")
        for p in problems:
            print("  !", p)
        sys.exit(2)
    Path(a.out).resolve().parent.mkdir(parents=True, exist_ok=True)
    head, counts = build(spec, path.parent, Path(a.out), a.theme)
    print(f"saved {a.out}\n{head}: {counts}")


if __name__ == "__main__":
    main()
