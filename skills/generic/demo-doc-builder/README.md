# Demo Doc Builder

Turn a short brief into a finished Word guide: real screenshots from a demo copy of the app, numbered badges on
each picture with a matching table, flow diagrams, exact commands with "what you should see" results, and
troubleshooting. Times New Roman 12 pt, one colour theme, numbered figures and tables, every URL a link.

The same tools also build two other kinds of document: a slide-style demo deck and a test report.

## What you can build

| You want | Output | How |
|---|---|---|
| A setup guide, how-to or user manual with screenshots | portrait .docx | `scripts/demodoc.py` (Python) or `scripts/build_from_spec.py` (JSON) |
| A deck for a live demo: one landscape slide per page, big screenshots | landscape .docx | `scripts/demoslides.py`, see [presentation-demo](references/presentation-demo.md) |
| A test guide and results for a ticket or pull request | .docx with verdict, findings, retest sheet | `scripts/test_report.py`, see [test-report](references/test-report.md) |
| A newer version of a guide you already built | same structure, new pictures | [updating-a-document](references/updating-a-document.md) |

## Is this the right skill?

| You want | Use |
|---|---|
| A written guide or deck with screenshots | **this skill** |
| A narrated screen-recorded video of the flow | `flow-video-builder` |
| A short GIF or clip for a help page | `responsive-ui-walkthrough-media` |
| A formal document without screenshots (SOP, spec, minutes) | `document-builder` |

## Requirements

- Python 3.10+, Node 18+ with `npm`, and Chrome or Chromium. Works on Linux and macOS.
- LibreOffice, only for the page preview (`render_check.sh`). Set `SOFFICE=/path/to/soffice` for a copy that is not installed.
- The app running on a copy with demo data. Never shoot a live site.

## Install and test (once)

```bash
bash skills/demo-doc-builder/scripts/setup.sh                # venv and playwright-core in ~/.cache/demo-doc-builder
bash skills/demo-doc-builder/examples/run-example.sh green    # builds a sample guide and a sample test report
```

The sample lands in `examples/work/`. Open `Example-Guide-green.docx` and compare it with the copy in `examples/`.
Use another tools folder with `DEMO_DOC_HOME=/path` and another browser with `CHROME=/path`.
To make Claude Code find the skill everywhere: `ln -s <repo>/skills/demo-doc-builder ~/.claude/skills/demo-doc-builder`.

## Make a guide

```bash
S=skills/demo-doc-builder/scripts
PY=${DEMO_DOC_HOME:-$HOME/.cache/demo-doc-builder}/venv/bin/python

node $S/screenshots.js shots.plan.json --jobs 4       # pictures (+ shots/boxes.json for every "targets" entry)
$PY  $S/contact_sheet.py /tmp/sheet.png shots/*.png   # look at all of them on one sheet
$PY  $S/annotate.py annotate.plan.json                # numbered badges and boxes, pixelate secrets
node $S/diagram.js diagrams.plan.json                 # flow diagrams and file trees
$PY  build_guide.py                                   # your script, using demodoc
bash $S/render_check.sh Guide.docx                    # PDF and page sheets: read every sheet
$PY  $S/privacy_scan.py Guide.docx --deny names.txt --check-links
```

Keep passwords out of plan files: write `"${DEMO_PASSWORD}"` in the plan and export the variable.
Retake one picture after a fix with `--only 04_error`.

### A guide in a few lines

```python
import sys; sys.path.insert(0, "skills/demo-doc-builder/scripts")
import demodoc as d

d.init(theme="green", footer="Acme: order flow", title="Acme: order flow")
d.cover("Acme", "Order flow", rows=[["Tested on", "v15, 1 Dec 2026"]], note="All names are examples.")
d.h1("1  Create the order")
d.img("img/01_order.png", "New order: 1 customer, 2 items", label="order")
d.table([["#", "Field", "What to enter"], ["1", "Customer", "Demo Shop"], ["2", "Items", "Two parts"]],
        caption="Fields in {fig:order}")
d.expect("The status changes to To Deliver.")
d.callout("WARNING", "Submitted orders cannot be edited, only cancelled.")
d.save("Order-Flow-guide.docx")
```

Helpers: `cover contents h1 h2 h3 p bullets steps expect code callout table img figrow pagebreak spacer link fit`.
Themes: `green navy blue purple orange teal slate`.

## Folder layout of one guide

```
my-guide/
  shots.plan.json      screenshot plan (no passwords in it)
  annotate.plan.json   badges and boxes
  diagrams.plan.json   diagrams
  build_guide.py       the document, in Python
  shots/  img/         raw and annotated pictures
  names.txt            real names that must not appear (deny list). Keep it out of git
```

Keep this folder until the guide is final. Without it, a change means rebuilding the guide from scratch.

## Scripts

| Script | What it does |
|---|---|
| `setup.sh` | Tools folder: Python venv (python-docx, Pillow, PyMuPDF), playwright-core, browser and LibreOffice check |
| `screenshots.js` | JSON plan to PNG: logins per user, `scale: 2`, `dismiss` for stray popups, `targets` records element boxes, `element`/`clip`, `--only`, `--jobs` |
| `annotate.py` | Badges, boxes, arrows, labels, pixelate and blur; `{"box": [shot, n]}` uses a recorded target |
| `crop.py` | Crop by CSS pixels |
| `contact_sheet.py` | Many images on one labelled sheet |
| `diagram.js` | Flow diagrams and file trees from JSON |
| `demodoc.py` | The guide library |
| `demoslides.py` | The slide-deck library |
| `build_from_spec.py` | JSON spec to guide, no Python needed |
| `test_report.py` | JSON of cases and findings to a test report |
| `chat_mock.py` | WhatsApp-style phone screens from a transcript |
| `render_check.sh` | .docx to PDF to page sheets |
| `privacy_scan.py` | Finds foreign emails, tokens, keys and denied names in the .docx; `--check-links` requests every link |

Frappe / ERPNext helpers in `templates/`: `frappe_preflight.py` (read-only check of what could send real messages,
run it first), `frappe_seed_teardown.py` (seed and remove fictional records with a manifest), `frappe_run.py` (run a
script in a site without `bench console`).

## Before you share the guide

Full list: [review-checklist](references/review-checklist.md).

1. Every page read on the `render_check.sh` sheets. No cut images, no split code blocks, no empty headings.
2. Every badge number matches a row in the table under the picture.
3. `privacy_scan.py` finds nothing and every link returns 200.
4. Demo data removed, changed settings restored, servers you started stopped.

## Troubleshooting

| Problem | Likely cause | Fix |
|---|---|---|
| `No Chrome or Chromium found` | Browser path | Install one or set `CHROME=/path` |
| Shots show 500 errors or load forever | The app's cache, queue or worker is down | Start them, then retake with `--only` |
| A Frappe popup (Session Defaults) in every shot | Modal on first load | `"dismiss": true` on the shot |
| Badge in the wrong place | Page scrolled or layout changed | Use `targets` instead of fixed coordinates |
| A button or dialog from new code does not appear | The app's front-end build is older than the code | Rebuild the assets (`bench build --app <app>`), then retake |
| `libreoffice not found, cannot render` | No LibreOffice | Install it or set `SOFFICE` |
| Venv broken after a Python upgrade | The venv points at the removed interpreter | Run `setup.sh` again; it rebuilds the venv |

## Related

- `flow-video-builder`: the narrated video of the same flow. Build the guide first; its plan and text make a good storyboard.
- Detail: [writing style](references/writing-style.md), [security and privacy](references/security-and-privacy.md),
  [Frappe demo data](references/frappe-demo-data.md), [hosting recipes](references/hosting-recipes.md),
  [chat mockups](references/chat-mockups.md).
