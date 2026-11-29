#!/usr/bin/env python3
"""Render the idea brief and build summary to PDF with Chromium.

Inputs:  submission/01_Idea_Brief.md, submission/02_Build_Summary.md
Outputs: submission/01_Idea_Brief.pdf, submission/02_Build_Summary.pdf
         submission/06_Data_and_Methods/ (copies of the evidence files)

Chromium is used in headless mode; no network access is needed.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
SUB = ROOT / "submission"

TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>{title}</title>
<style>
@page {{ size: A4; margin: 15mm 15mm; }}
* {{ box-sizing: border-box; }}
body {{ font-family: "IBM Plex Sans", "Helvetica Neue", Arial, sans-serif;
  font-size: 9.2pt; line-height: 1.42; color: #101A16; margin: 0; }}
h1 {{ font-family: Georgia, "Times New Roman", serif; font-size: 21pt; line-height: 1.06;
  letter-spacing: -0.02em; margin: 0 0 6pt; }}
h2 {{ font-family: Georgia, serif; font-size: 12pt; margin: 11pt 0 3pt; }}
h3 {{ font-size: 10.5pt; margin: 10pt 0 3pt; }}
p {{ margin: 0 0 6pt; }}
ul, ol {{ margin: 0 0 7pt; padding-left: 16pt; }}
li {{ margin-bottom: 2.5pt; }}
table {{ width: 100%; border-collapse: collapse; font-size: 8.2pt; margin: 6pt 0 9pt; }}
th, td {{ border-bottom: 0.5pt solid #bbb; padding: 3pt 4pt; text-align: left; vertical-align: top; }}
th {{ font-size: 7.6pt; text-transform: uppercase; letter-spacing: 0.04em; color: #555; }}
blockquote {{ margin: 8pt 0; padding: 7pt 9pt; border-left: 2.5pt solid #B5452A;
  background: #f6f0e6; font-size: 8.6pt; color: #4a2a20; }}
blockquote p {{ margin: 0; }}
code {{ font-family: "IBM Plex Mono", monospace; font-size: 8.4pt; background: #efe7da; padding: 0 2pt; }}
strong {{ font-weight: 600; }}
a {{ color: #101A16; text-decoration: underline; text-decoration-color: #D9A441; }}
.foot {{ margin-top: 12pt; border-top: 0.5pt solid #999; padding-top: 5pt;
  font-family: "IBM Plex Mono", monospace; font-size: 7.4pt; color: #666; }}
</style></head><body>
{body}
<div class="foot">ViperBinder · Round 1 · Campus to Cloud Hackathon (AWS) · computational candidates only · sources in data/sources.md</div>
</body></html>"""


def render(md_path: Path) -> Path:
    text = md_path.read_text()
    body = markdown.markdown(text, extensions=["tables", "sane_lists", "nl2br"])
    html = TEMPLATE.format(title=md_path.stem.replace("_", " "), body=body)
    tmp = Path(tempfile.mkdtemp()) / f"{md_path.stem}.html"
    tmp.write_text(html)
    out = md_path.with_suffix(".pdf")
    cmd = [
        "chromium", "--headless", "--disable-gpu", "--no-sandbox",
        "--no-pdf-header-footer", f"--print-to-pdf={out}", tmp.as_uri(),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out.exists():
        raise RuntimeError(f"chromium failed for {md_path}: {proc.stderr[-1000:]}")
    print(f"{out.relative_to(ROOT)}  {out.stat().st_size // 1024} KB")
    return out


def main() -> int:
    render(SUB / "01_Idea_Brief.md")
    render(SUB / "02_Build_Summary.md")

    evidence = SUB / "06_Data_and_Methods"
    evidence.mkdir(exist_ok=True)
    for name in ["methods.md", "sources.md", "targets.md", "schema.md", "validation.md",
                 "candidates.csv", "targets.json", "candidates.json", "cross_reactivity.json"]:
        src = ROOT / "data" / name
        if src.exists():
            shutil.copyfile(src, evidence / name)
    (SUB / "03_Demo_Video_Script.md").write_text((ROOT / "submission" / "demo" / "script.md").read_text()
                                                 if (ROOT / "submission" / "demo" / "script.md").exists() else "")
    print(f"copied evidence to {evidence.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
