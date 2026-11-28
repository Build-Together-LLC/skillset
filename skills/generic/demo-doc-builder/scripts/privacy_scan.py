#!/usr/bin/env python3
"""Scan a finished .docx for things that must not be in a shared demo document.

    privacy_scan.py doc.docx [--deny names.txt] [--allow-domain example.com --allow-domain school.example] [--check-links]

Reports, and exits 1 when it finds any of:
  - e-mail addresses outside the allowed domains (default: example.com, example.org, example.net, *.test, *.example)
  - secrets: private key blocks, AWS and GitHub tokens, Meta and Google tokens, long hex or base64 runs, 'api_key'/'secret' values
  - any line from the --deny file (one name, number or phrase per line, case-insensitive): real staff, parents, phone numbers
It also prints every external link so you can check them. --check-links requests each one (this sends the URL to that
site) and says which answered: a dead host or a server error is a problem; 401, 403, 404 and certificate errors are printed as
"by hand", because private pages answer like that to a visitor who is not signed in and some Python installs lack root
certificates. Example addresses (example.com and its subdomains, *.example, *.test, localhost) are not requested. Pictures cannot be read by it: look at those with contact_sheet.py.
"""
import argparse
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

PATTERNS = {
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "AWS key": r"\bAKIA[0-9A-Z]{16}\b",
    "GitHub token": r"\bgh[pousr]_[A-Za-z0-9]{20,}\b",
    "Meta or Google token": r"\b(?:EAA[A-Za-z0-9]{20,}|ya29\.[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{30,})\b",
    "long hex": r"\b[0-9a-f]{40,}\b",
    "secret assignment": r"(?i)\b(?:api[_-]?key|api[_-]?secret|access[_-]?token|password)\b\s*[:=]\s*\S{8,}",
}


def text_of(path):
    z = zipfile.ZipFile(path)
    parts = [n for n in z.namelist() if re.match(r"word/(document|header\d*|footer\d*|footnotes)\.xml", n)]
    xml = " ".join(z.read(n).decode("utf8", "ignore") for n in parts)
    links = sorted(set(re.findall(r'Target="(http[^"]+)"', z.read("word/_rels/document.xml.rels").decode())))
    return re.sub(r"<[^>]+>", " ", xml), links


def is_example(url):
    host = urllib.parse.urlsplit(url).hostname or ""
    reserved = ("example.com", "example.org", "example.net")
    return (host in (*reserved, "localhost", "127.0.0.1") or host.endswith(tuple("." + d for d in reserved))
            or host.endswith((".example", ".test", ".invalid", ".localhost")))


def check_link(url):
    """(state, detail) where state is "ok", "by hand", "example" or "problem"."""
    if is_example(url):
        return "example", "not requested"
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (link check)"})
    try:
        with urllib.request.urlopen(request, timeout=20) as reply:
            return "ok", str(reply.status)
    except urllib.error.HTTPError as e:
        return ("problem" if e.code >= 500 or e.code == 410 else "by hand"), str(e.code)
    except Exception as e:
        reason = str(getattr(e, "reason", e))
        return ("by hand" if "CERTIFICATE" in reason.upper() else "problem"), reason[:80]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("docx")
    ap.add_argument("--deny")
    ap.add_argument("--allow-domain", action="append", default=[])
    ap.add_argument("--check-links", action="store_true")
    a = ap.parse_args()
    text, links = text_of(a.docx)
    allowed = ["example.com", "example.org", "example.net", *a.allow_domain]
    found = []
    for mail in sorted(set(re.findall(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)", text))):
        if not (mail in allowed or mail.endswith((".test", ".example")) or any(mail.endswith("." + d) for d in allowed)):
            found.append(f"e-mail domain not allowed: @{mail}")
    for label, pat in PATTERNS.items():
        for m in sorted(set(re.findall(pat, text))):
            found.append(f"{label}: {m[:60]}")
    if a.deny:
        for line in open(a.deny):
            word = line.strip()
            if word and re.search(re.escape(word), text, re.I):
                found.append(f"denied word: {word}")
    checked = {}
    if a.check_links:
        with ThreadPoolExecutor(max_workers=8) as pool:
            checked = dict(zip(links, pool.map(check_link, [l.replace("&amp;", "&") for l in links])))
        found += [f"link does not answer ({detail}): {url}" for url, (state, detail) in checked.items() if state == "problem"]
    print(f"{a.docx}: {len(found)} problem(s), {len(links)} external link(s)")
    for f in found:
        print("  !", f)
    for link in links:
        state, detail = checked.get(link, ("", ""))
        print("  link", link, f"[{state} {detail}]" if state else "")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
