#!/usr/bin/env python3
"""Stage published AME/NUBASE2026 reference and influence candidates.

No automatic promotion into the evaluated chart. PDF layout extraction is
lossy: verify candidates against printed pages, retain explicit nulls, and
resolve each abbreviated reference against a unique full bibliography key.
Python 3.12+, Poppler pdftotext; only standard-library Python modules.
"""
import argparse
import hashlib
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from urllib.request import Request, urlopen

BASE = "https://amdc.impcas.ac.cn/masstables/Ame2026/"
SOURCES = {
    "nubase": "Kondev_2026_Chinese_Phys._C_50_120001.pdf",
    "ame1": "Huang_2026_Chinese_Phys._C_50_120002.pdf",
    "ame2": "Huang_2026_Chinese_Phys._C_50_120003.pdf",
    "bibliography": "full_references.pdf",
}
PAGES = {"nubase": 206, "ame1": 378, "ame2": 469, "bibliography": 434}
FULL = re.compile(r"(?<![A-Za-z0-9])(?:19|20)\d{2}[A-Za-z]{2}(?:\d{2}|\.[A-Za-z0-9])(?![A-Za-z0-9])")
SHORT = re.compile(r"(?<![A-Za-z0-9])\d{2}[A-Za-z]{2}(?:\d{2}|\.[A-Za-z0-9])(?![A-Za-z0-9])")
ROW = re.compile(r"^\s*(\*?)\s*(\d{1,3})\s*([A-Z][a-z]?|n)([a-z]?)\b")
SOURCES_TABLE = {"nubase": (22, 206), "ame1": (34, 378), "ame2": (78, 115)}

def extract_pages(path):
    raw = subprocess.check_output(["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"])
    return raw.decode("utf-8").rstrip("\f").split("\f")

def ensure_pdf(path, url, download):
    if not path.exists():
        if not download:
            raise FileNotFoundError(f"Missing original PDF: {path}")
        request = Request(url, headers={"User-Agent": "AME2026-reference-research/1.0"})
        with urlopen(request, timeout=90) as response:
            payload = response.read(150_000_001)
        if len(payload) > 150_000_000 or not payload.startswith(b"%PDF-"):
            raise ValueError(f"Unexpected response for {url}")
        path.write_bytes(payload)
    if not path.read_bytes().startswith(b"%PDF-"):
        raise ValueError(f"Not a PDF: {path}")

def index_bibliography(pages):
    records = defaultdict(list)
    for page, body in enumerate(pages, 1):
        for line in body.splitlines():
            for match in FULL.finditer(line):
                key = match.group().upper()
                records[key].append({"page": page, "line": line.strip()})
    return dict(records)

def resolve(short, bibliography):
    matches = sorted(key for key in bibliography if key[2:] == short.upper())
    return matches[0] if len(matches) == 1 else None

def candidate_rows(name, pages, bibliography):
    first, last = SOURCES_TABLE[name]
    rows = []
    for page, body in enumerate(pages, 1):
        if not first <= page <= last:
            continue
        if name == "ame2" and not re.search(r"Influen|Influences", body, re.I):
            continue
        for line in body.splitlines():
            if not line.strip():
                continue
            keys = sorted(set(m.group().upper() for m in SHORT.finditer(line)))
            identity = ROW.match(line)
            # All AME I lines with reference-like tokens, all candidate NUBASE
            # row/remark identities, all candidate AME II influence rows.
            if not keys and (name == "ame1" or not identity):
                continue
            rows.append({"page": page, "raw": line.strip(),
                         "candidate_nuclide": (
                             {"A": int(identity[2]), "element": identity[3],
                              "suffix": identity[4] or "g", "remark": bool(identity[1])}
                             if identity else None),
                         "candidate_keys": [
                             {"printed": k, "resolved": resolve(k, bibliography)}
                             for k in keys]})
    return rows

def self_test():
    b = index_bibliography(["1982De03 PRVCA 25, 146", "1969Bl16 NUPAB 139, 434"])
    assert resolve("82De03", b) == "1982DE03"
    assert resolve("69Bl16", b) == "1969BL16"
    assert resolve("21XX99", b) is None
    assert resolve("82De03", {**b, "2082DE03": []}) is None
    pages = [""] * 21 + ["102Zr  -71581 9  08 19Do02 T\n*102Tcm J : 70Hu02 and 69Bl16"]
    rows = candidate_rows("nubase", pages, b)
    assert len(rows) == 2 and rows[0]["candidate_nuclide"]["A"] == 102
    assert rows[1]["candidate_nuclide"]["suffix"] == "m"
    assert rows[1]["candidate_nuclide"]["remark"]
    assert rows[1]["candidate_keys"][0]["resolved"] == "1969BL16"
    print("Fixture checks passed; no actual-PDF validation implied.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf-dir", type=Path, default=Path("reference-inputs"))
    parser.add_argument("--output", type=Path, default=Path("reference-staging"))
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    args.pdf_dir.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    manifest, pages = {}, {}
    for key, filename in SOURCES.items():
        path = args.pdf_dir / filename
        url = BASE + filename
        ensure_pdf(path, url, args.download)
        pages[key] = extract_pages(path)
        # Exact expected page counts from the official files as inspected on
        # 2026-12-07. Never silently parse a different/revised edition.
        if len(pages[key]) != PAGES[key]:
            raise ValueError(f"{key}: {len(pages[key])} pages, expected {PAGES[key]}")
        manifest[key] = {"url": url, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                         "pages": len(pages[key])}
    bib = index_bibliography(pages["bibliography"])
    payload = {"schema": "ame-nubase-reference-staging-v1", "edition": 2026,
               "status": "UNREVIEWED_CANDIDATES_NOT_FOR_PUBLICATION",
               "sources": manifest, "bibliography_candidates": bib,
               "tables": {name: candidate_rows(name, pages[name], bib) for name in SOURCES_TABLE}}
    counts = {"bibliography_keys": len(bib),
              **{name + "_candidate_lines": len(rows) for name, rows in payload["tables"].items()}}
    if not all(counts.values()):
        raise ValueError("An extraction produced no candidates; review the PDF layout")
    payload["counts"] = counts
    (args.output / "candidates.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.output / "manifest.json").write_text(json.dumps({"sources": manifest, "counts": counts, "status": payload["status"]}, indent=2), encoding="utf-8")
    print(json.dumps(counts, indent=2))
    print("Staged candidates only. Resolve page coordinates, equation identity, status, units and state joins before publication.")

if __name__ == "__main__":
    main()
