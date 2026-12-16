# AME2026 and NUBASE2026 checks, 16 December 2026

These checks cover the 2026 chart, its source files and the reference evidence exports. Public sources and local checksums are listed in [source-checksums.csv](source-checksums.csv). The scripts use Python 3.12, Node.js 24, Poppler pdftotext and curl. Run from this branch’s repository root. The PDF scripts fetch four publications into a local refaudit directory.

## 1. Publications and reference links

```sh
python3 ame2026-audit/download.py
python3 ame2026-audit/cites.py
python3 ame2026-audit/match.py
node ame2026-audit/allrefs.cjs
python3 ame2026-audit/links.py
```

All 6,151 state identities matched. All 15,092 NUBASE citation occurrences were present on their indicated pages. Of these, 15,087 had bibliography joins. All 8,965 distinct referenced bibliography keys matched the indicated PDF pages. The first comparison reports 667 lines with typography differences. The second removes spacing, punctuation and accent placement for comparison. All matched under that normalization, which cannot certify exact diacritics. Seventeen input pairs and 18 adjusted pairs split across lines matched within two adjacent lines. Page-level text presence cannot establish every row association. The reference index catalogue hash records the original extraction baseline. This audit checks state IDs against the revised catalogue directly.

The exported URL fields contained 9,440 distinct HTTPS addresses. The structural check covers host counts and PDF page bounds. Crossref returned metadata for eleven DOIs including the three evaluation papers. All three evaluation DOI redirects reached the publisher. Eight other publisher endpoints denied automated access with HTTP 403. Three representative NSR key links redirected successfully. Network tests sample remote endpoints and cannot establish availability for every NSR record.

[review.csv](review.csv) lists 5 unresolved NUBASE occurrences across 4 states and 177 input reference occurrences across 84 short codes without a resolved long key, plus the 46V influence. Keep these as candidates. No numerical weights were reassigned.

* [AME II, page 81](https://amdc.impcas.ac.cn/masstables/Ame2026/Huang_2026_Chinese_Phys._C_50_120003.pdf#page=81) prints 48Vxi for the 0.1% contribution to 46V. Compare the 48Vi row and [AME I, page 84](https://amdc.impcas.ac.cn/masstables/Ame2026/Huang_2026_Chinese_Phys._C_50_120002.pdf#page=84). Ask the authors to confirm the state.
* The [influence note](https://amdc.impcas.ac.cn/masstables/Ame2026/AME2026_influence_note.txt) still uses Table III twice. The Part II introduction identifies Table II as the influence table.

## 2. Numerical and display precision

```sh
python3 ame2026-audit/values_check.py
node --test tests/ame2026_roundtrip.test.cjs tests/ame2026_covariance.test.cjs tests/ame_display_precision.test.cjs tests/chart_axis_margins.test.cjs
```

Checked 3,723 mass records, 44,676 reaction slots and 6,151 states against fixed fields. Numeric comparisons use decimal conversion for ordinary numeric tokens. Qualified and missing fields retain their source strings. All 51,403 complete published pairs round-tripped through both display conventions. The derived total binding energy is excluded from that count. Published reaction uncertainties take precedence. For covered derived combinations use the signed covariance quadratic form after grouping repeated inputs. Uncovered inputs contribute independent variances.

## 3. Live files and browser checks

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 ame2026-audit/live.py
python3 ame2026-audit/chart.py
python3 ame2026-audit/browser.py
```

Site indices 0 to 3 correspond to personal, IGISOL, Traps and JYU. Check for DIFFERENT or HTTP errors. The chart test exercises each live formatter on all complete published pairs. The reference test mounts six state panels through the live module and checks the 102Tc CSV and narrative TXT against their respective local outputs. Older deployments can give a mismatch until Pages publishes. These are point-in-time tests.
