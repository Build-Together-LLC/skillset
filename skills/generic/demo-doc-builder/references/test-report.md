# Test guide and results (a document a testing team can run and sign)

Use this when the ask is "test guide", "test document", "how do I test this ticket / pull request", "UAT sheet" or "QA report". The
document says what was tried, what happened, what is broken and why, and gives a blank sheet for the retest. You write one JSON file;
`scripts/test_report.py` builds the .docx, so counts, verdict and cross references cannot drift.

```bash
$PY $SKILL/scripts/test_report.py report.json docs/<topic>/Test_Guide.docx
bash $SKILL/scripts/render_check.sh docs/<topic>/Test_Guide.docx
$PY $SKILL/scripts/privacy_scan.py docs/<topic>/Test_Guide.docx --deny names.txt --check-links
```

`examples/test-report.json` is a small working file (`bash examples/run-example.sh` builds it).

## Order of work

1. **Read the ticket, the pull request and its diff.** List every requirement and every rule the change claims. Read what is already
   attached to the ticket: an earlier guide may claim things you must check.
2. **Compare the target site with your local copy before testing** (read only). Things stored in the site, not in the code, change
   behaviour: server scripts, client scripts, workflows, custom permissions, settings, feature flags. If the target has one that your
   copy does not run, turn it on locally, or say the document does not cover it.
3. **Write the cases before running them**: the happy path, each rule, each refusal, every role the ticket names (sign in as that role,
   not as an administrator), a user with no rights, the wrong document state, a second submission, and the same action called through
   the API where the screen only hides a button.
4. **Run them.** Record the exact message or value in `observed`. A case you did not run is `NOT RUN`, never `PASS`.
5. **For each failure find the cause** in code or configuration and say whether it comes from this change or was there before.
6. Build, render, read every page, scan, then remove the test data.

## Keys

| Key | Required | Meaning |
|---|---|---|
| `title` | yes | Cover title and footer |
| `subtitle`, `theme`, `footer` | no | Defaults: "Test guide and results", `navy`, the title |
| `meta` | no | Cover rows `[label, value]`: ticket, pull request, build tested, test site, date, video. The result row is added |
| `summary` | no | Three sentences: what works, what blocks sign-off |
| `requirements` | no | `{need, observed, result}`, one per ticket requirement |
| `setup` | no | `how` (paragraphs), `users` (`[user, roles, used for]`), `notes`, `warning`, `code` (`{title, text}`) |
| `findings` | no | `{id, title, severity, origin, cause: [..], fix, code}`. Every finding needs at least one case |
| `cases` | yes | `{id, title, result, user, steps, expected, observed, finding, check, figures: [{file, caption, width, max_h}]}` |
| `observations` | no | Things noticed that are not test failures |
| `checked`, `not_checked` | no | What was run where (local, read only on a shared site) and what was left out |

`result` is `PASS`, `FAIL`, `GAP` (works as built, but the need is not met), `BLOCKED` or `NOT RUN`. `FAIL` and `GAP` need a `finding`.
`check` is the short line on the retest sheet (default: the title). Picture paths are relative to the JSON file.

The verdict: any `FAIL` gives NOT READY FOR SIGN-OFF; otherwise any case that is not `PASS` gives NOT COMPLETE; otherwise ALL TESTS
PASSED. The tool refuses to build an inconsistent file and lists every problem.

## Wording that keeps the report honest

- "Run through the API only" for a case without a screen.
- "Checked read only" for a shared or production site: list what you looked at. A setting that is present is not the same as a
  behaviour you saw.
- "Found by reading the code, not run" for a second place with the same fault.
- Keep client names, site addresses and personal data out of anything that is published outside the project.
