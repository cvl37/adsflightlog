#!/usr/bin/env python3
"""List figure and table titles per page of a planning-manual PDF (needs poppler-utils).

    pdf_index.py MANUAL.pdf [--grep WORD]

Then render the pages you need:  pdftoppm -r 400 -f P -l P -png MANUAL.pdf out/name
and read the text:              pdftotext -f P -l P -layout MANUAL.pdf -
"""
import argparse
import re
import subprocess

ap = argparse.ArgumentParser()
ap.add_argument("pdf")
ap.add_argument("--grep", help="only pages whose text contains this (case-insensitive)")
a = ap.parse_args()
info = subprocess.run(["pdfinfo", a.pdf], capture_output=True, text=True).stdout
n = int(re.search(r"Pages:\s+(\d+)", info).group(1))
for p in range(1, n + 1):
    t = subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), "-layout", a.pdf, "-"],
                       capture_output=True, text=True).stdout
    if a.grep and a.grep.lower() not in t.lower():
        continue
    titles = re.findall(r"(?:Figure|FIGURE|Table|TABLE)\s+[0-9A-Z]+[-.][0-9-]+[^\n]{0,70}", t)
    heads = re.findall(r"^\s*(\d+\.\d+(?:\.\d+)?\.?\s+[A-Z][A-Z ,/&-]{6,60})$", t, re.M)
    out = [s.strip() for s in titles[:2] + heads[:2]]
    if out:
        print(f"{p:4d}: " + " | ".join(re.sub(r"\s+", " ", s) for s in out))
