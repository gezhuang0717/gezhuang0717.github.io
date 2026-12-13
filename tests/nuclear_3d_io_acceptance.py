#!/usr/bin/env python3
"""Actual built-page input/output acceptance. No button passes on click alone.

Five independent Playwright contexts, actual file inputs, browser downloads
read back and checked, data/plot census, screenshot per mode, and a per-action
register. Synthetic inputs are explicitly labelled, never evaluated data.
"""
import argparse
import csv
import hashlib
import io
import json
import mimetypes
import struct
import time
import zipfile
import zlib
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit, unquote
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--built", type=Path, required=True)
parser.add_argument("--base-url", required=True)
parser.add_argument("--browser", choices=("chromium", "webkit"), default="chromium")
parser.add_argument("--passes", type=int, choices=range(1, 6), default=5)
parser.add_argument("--out", type=Path, default=Path("studio-io-evidence"))
args = parser.parse_args()
base = args.base_url.rstrip("/") + "/"
origin = urlsplit(base)
prefix = origin.path.rstrip("/") + "/"
out = args.out / args.browser
out.mkdir(parents=True, exist_ok=True)
rootdir = args.built.resolve()
CASES = [("lab/", 1440), ("zh-hans/lab/", 390), ("CoN_PT/", 850),
         ("fi/lab/", 768), ("fr/lab/", 1024)]
MODES = ["scatter", "lines", "stems", "surface", "wireframe", "hist3d",
         "heat-count", "heat-value", "heat-mean", "heat-weighted", "heat-median",
         "heat-min", "heat-max", "heat-std", "heat-sum", "hist1d"]
WEIGHTED = b"X,Y,Z,w,comment\n0,0,-2,1,synthetic\n0,0,2,3,synthetic\n1,1,4,-1,invalid\n2,2,6,,missing\n"
NUCLEAR = ("Z,N,A,nuclide,state,value,sigma,unit,d5n,d5p,w,comment\n"
           "28,50,78,78Ni,g,-91652.8,20,keV,0,2,1,synthetic\n"
           "28,51,79,79Ni,g,199320,?,keV,3,,3,synthetic\n"
           "29,50,79,79Cu,g,0,0,keV,,4,1,synthetic\n"
           "29,51,80,80Cu,g,12.500#,0.2#,keV,6,7,2,synthetic\n").encode()
CHART_HEAD = "Z,N,A,nuclide,state,measurement_id,value [keV],value [keV]_sigma,Other [fm],w,comment\n"
CHART_ROWS = ["50,66,116,116Sn,g,a,10.000#,0.1#,3.5,1,synthetic alpha\n",
              "50,67,117,117Sn,g,b,20,0.2,3.6,3,synthetic beta\n",
              "50,68,118,118Sn,g,c,30,0.3,3.7,2,synthetic gamma\n"]
events = []

def route_asset(route):
    u = urlsplit(route.request.url)
    if (u.scheme, u.netloc) != (origin.scheme, origin.netloc) or not u.path.startswith(prefix):
        route.abort()
        return
    p = (rootdir / unquote(u.path[len(prefix):])).resolve()
    if not p.is_relative_to(rootdir):
        route.fulfill(status=403, body="Outside build")
        return
    if p.is_dir():
        p /= "index.html"
    if not p.is_file():
        route.fulfill(status=404, body="Missing " + p.name)
        return
    route.fulfill(status=200, path=str(p), content_type=mimetypes.guess_type(str(p))[0] or "application/octet-stream")

def rows(raw, delimiter=","):
    result = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter=delimiter))
    assert result and all(None not in r for r in result), "Empty or malformed exported table"
    return result

def xlsx_rows(raw):
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert z.testzip() is None
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            shared = ["".join(el.itertext()) for el in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("s:si", ns)]
        table = []
        for rr in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).findall(".//s:sheetData/s:row", ns):
            line = []
            for cell in rr.findall("s:c", ns):
                inline = cell.find("s:is", ns)
                val = cell.find("s:v", ns)
                line.append("".join(inline.itertext()) if inline is not None else shared[int(val.text)] if cell.get("t") == "s" and val is not None else val.text or "" if val is not None else "")
            table.append(line)
    assert len(table) >= 2 and table[0]
    return table

def png_dimensions(raw):
    assert raw[:8] == b"\x89PNG\r\n\x1a\n" and raw[12:16] == b"IHDR"
    width, height = struct.unpack(">II", raw[16:24])
    assert width > 0 and height > 0 and raw.endswith(b"IEND\xaeB\x60\x82")
    offset, idat, terminal = 8, [], False
    while offset + 12 <= len(raw):
        length = struct.unpack(">I", raw[offset:offset+4])[0]
        chunk = raw[offset+4:offset+8+length]
        assert len(chunk) == length + 4
        expected = struct.unpack(">I", raw[offset+8+length:offset+12+length])[0]
        assert zlib.crc32(chunk) & 0xffffffff == expected
        if chunk[:4] == b"IDAT":
            idat.append(chunk[4:])
        offset += length + 12
        if chunk[:4] == b"IEND":
            terminal = True
            break
    assert terminal and offset == len(raw) and idat
    assert len(zlib.decompress(b"".join(idat))) >= height
    return [width, height]

def pdf_check(raw):
    assert raw.startswith(b"%PDF-") and raw.rstrip().endswith(b"%%EOF")
    assert b"/Subtype /Image" in raw and b"startxref" in raw and len(raw) > 1000
    xref = int(raw.rsplit(b"startxref", 1)[1].split()[0])
    assert raw[xref:xref+4] == b"xref"
    assert b"\xff\xd8" in raw and b"\xff\xd9" in raw

def svg_check(raw):
    el = ET.fromstring(raw)
    assert el.tag.endswith("svg") and el.attrib.get("viewBox")
    assert len(list(el.iter())) > 10
    assert not any(token in raw for token in (b"NaN", b"Infinity", b"undefined"))

def two_sheet_xlsx(raw):
    # A real deflated XLSX; first worksheet is the website's own export.
    # Sheet 2 is intentionally distinct and explicitly synthetic.
    second = b'''<?xml version="1.0" encoding="UTF-8"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>
<row r="1"><c r="A1" t="inlineStr"><is><t>X [eV]</t></is></c><c r="B1" t="inlineStr"><is><t>Y [us]</t></is></c></row>
<row r="2"><c r="A2"><v>1</v></c><c r="B2"><v>2</v></c></row>
<row r="3"><c r="A3"><v>2</v></c><c r="B3"><v>4</v></c></row>
<row r="4"><c r="A4"><v>3</v></c><c r="B4"><v>9</v></c></row>
</sheetData></worksheet>'''
    output = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as z, zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as dest:
        for name in z.namelist():
            data = z.read(name)
            if name == "xl/workbook.xml":
                assert b"</sheets>" in data
                data = data.replace(b"</sheets>", b'<sheet name="Second" sheetId="2" r:id="rId2"/></sheets>')
            if name == "xl/_rels/workbook.xml.rels":
                assert b"</Relationships>" in data
                data = data.replace(b"</Relationships>", b'<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/></Relationships>')
            if name == "[Content_Types].xml":
                data = data.replace(b"</Types>", b'<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
            dest.writestr(name, data)
        dest.writestr("xl/worksheets/sheet2.xml", second)
    return output.getvalue()

def run_pass(browser, number, url, width):
    context = browser.new_context(viewport={"width": width, "height": 920}, has_touch=width < 500,
                                  accept_downloads=True, service_workers="block")
    context.route("**/*", route_asset)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    stem = out / ("pass-%02d" % number)
    stem.mkdir(exist_ok=True)
    verified = set()
    actions = []
    event_no = 0

    def mark(action, evidence, *, file=None, sha256=None):
        nonlocal event_no
        event_no += 1
        verified.add(action)
        row = dict(pass_no=number, browser=args.browser, page=url, viewport=width,
                   step=event_no, action=action, status="PASS", evidence=evidence,
                   file=file, sha256=sha256)
        events.append(row)
        print("PASS IO", args.browser, number, action, evidence, flush=True)

    def reveal(selector):
        item = studio.locator(selector).first
        item.evaluate("(e)=>{for(let p=e.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true}")
        return item

    def ctl(k):
        return reveal('[data-studio="' + k + '"]')

    def action(k):
        return reveal('[data-studio-action="' + k + '"]')

    def wait(state=None, source=None, count=None, full=None, mode=None, after=None):
        page.wait_for_function("""a=>{
          const h=document.querySelector('[data-nc-studio]'), d=h?.dataset,
          s=h?.querySelector('[data-studio=source]'),b=h?.querySelector('[data-studio-data-hub]');
          if(!d||!s||!b)return false;
          if(d.studioState==='error')throw Error(d.studioError||'Studio error');
          return (!a.state||d.studioState===a.state)&&(!a.source||s.value===a.source)
            &&(a.count===null||Number(d.studioPoints||0)===a.count)
            &&(a.full===null||Number(b.dataset.sourceRows||0)===a.full)
            &&(!a.mode||d.studioMode===a.mode)&&(a.after===null||Number(d.studioRevision||0)>a.after);
        }""", arg=dict(state=state, source=source, count=count, full=full, mode=mode, after=after), timeout=90000)

    def rev():
        return int(studio.get_attribute("data-studio-revision") or 0)

    def disabled(k):
        page.wait_for_function("k=>document.querySelector('[data-studio-action=\"'+k+'\"]')?.disabled===true", arg=k)
        assert action(k).is_disabled()

    def axis(k, name):
        opts = ctl(k).locator("option").evaluate_all("(a)=>a.map(x=>[x.value,x.textContent.trim()])")
        hits = [value for value, label in opts if label == name]
        assert len(hits) == 1, (k, name, opts)
        ctl(k).select_option(hits[0])
        return hits[0]

    def snapshot(name, canvas=False):
        target = studio.locator("[data-studio-canvas='0']").first if canvas else studio.locator("[data-studio-data-hub]")
        target.screenshot(path=str(stem / (name + ".png")), animations="disabled", timeout=60000)

    def receipt(k, suffix, check):
        # The file chooser/browser download is real. A UI receipt alone never passes.
        with page.expect_download(timeout=60000) as ev:
            action(k).click(timeout=30000)
        d = ev.value
        assert d.failure() is None, (k, d.failure())
        raw = Path(d.path()).read_bytes()
        assert raw and d.suggested_filename.lower().endswith(suffix), (k, d.suggested_filename)
        info = check(raw)
        dest = stem / ("%03d-%s-%s" % (event_no + 1, k, d.suggested_filename))
        dest.write_bytes(raw)
        mark(k, str(info) if info is not None else "%d bytes; parsed and validated" % len(raw),
             file=str(dest.relative_to(out)), sha256=hashlib.sha256(raw).hexdigest())
        return raw

    def file_input(name, raw, *, expected="applied", mime="text/csv"):
        ctl("local-file").set_input_files({"name": name, "mimeType": mime, "buffer": raw})
        page.wait_for_function("""a=>{
          const r=document.querySelector('[data-studio-file-receipt]');
          return r?.dataset.state===a.state;
        }""", arg={"state": expected}, timeout=60000)

    def exact_table(raw, n, delimiter=",", check_rows=None):
        r = rows(raw, delimiter)
        assert len(r) == n, (len(r), n)
        if check_rows:
            check_rows(r)
        return "all %d rows parsed" % n

    try:
        page.goto(base + url, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_function("document.querySelector('[data-nuclide-chart]')?.dataset.chartReady==='true'", timeout=120000)
        root = page.locator("[data-nuclide-chart]").first
        studio = root.locator("[data-nc-studio]")
        page.wait_for_function("document.querySelector('[data-nc-studio]')?.dataset.studioMounted==='true'", timeout=60000)
        if not studio.evaluate("(e)=>e.open"):
            studio.locator("summary").first.click()
        wait(state="ready", source="ame")
        assert studio.locator("[data-pdf-export]").count() == 0, "Misleading PDF proxy"
        actions = studio.locator("[data-studio-action]").evaluate_all("(a)=>[...new Set(a.map(e=>e.dataset.studioAction))].sort()")
        mark("initial-source", "AME loaded; no generated PDF proxy in Studio")
        hub = studio.locator("[data-studio-data-hub]")
        table = studio.locator("[data-studio-data-table]")
        learn = studio.locator("[data-studio-learning=input]")
        active = hub.locator("[data-studio-source-used]")
        action("clear-active-source").click()
        wait(state="empty", source="empty", count=0, full=0)
        assert not active.is_checked()
        for k in ("csv", "svg", "png", "pdf", "bins-csv", "bar-csv", "full-table-csv", "apply-local", "save-portable-session"):
            disabled(k)
        assert ctl("local-file").is_enabled() and action("load-settings").is_enabled()
        mark("clear-active-source", "empty source, no stale outputs; import and settings load still available")
        snapshot("empty-data-workspace")

        # Tutorial selection is not application. The advertised example output
        # must contain the actual synthetic table, not a generic placeholder.
        reveal("[data-studio-example-menu=input]").select_option("weighted")
        assert learn.locator("[data-studio-learn=input]").is_checked()
        assert hub.get_attribute("data-source-rows") == "0"
        reveal("[data-studio-learn=input]").uncheck()
        disabled("learn-apply-input"); disabled("download-input-example")
        reveal("[data-studio-learn=input]").check()
        def sample_check(b):
            rr = rows(b)
            assert len(rr) == 4 and [x["Z"] for x in rr] == ["-2", "2", "4", "6"]
            assert [x["w"] for x in rr] == ["1", "3", "-1", ""]
            assert rr[0]["comment"] == "synthetic demonstration"
            return "four actual synthetic values and weights match the tutorial"
        sample = receipt("download-input-example", ".csv", sample_check)
        action("learn-apply-input").click()
        page.wait_for_function("document.querySelector('[data-studio-draft-table]')?.dataset.totalRows==='4'")
        assert hub.get_attribute("data-draft-status") == "draft" and hub.get_attribute("data-source-rows") == "0"
        mark("learn-apply-input", "four synthetic draft records; active data unchanged")
        ctl("autoApplyFile").uncheck()
        file_input("weighted.csv", WEIGHTED, expected="loaded")
        assert not learn.locator("[data-studio-learn=input]").is_checked()
        assert hub.get_attribute("data-source-rows") == "0"
        draft = ctl("local-text").input_value()
        assert "synthetic" in draft
        mark("file-picker:preview", "actual CSV file; four draft rows; not applied")
        receipt("save-input-csv", ".csv", lambda b: exact_table(b, 4))
        receipt("save-input-txt", ".txt", lambda b: exact_table(b, 4, "\t"))
        receipt("save-input-xlsx", ".xlsx", lambda b: "4 XLSX rows" if len(xlsx_rows(b)) == 5 else (_ for _ in ()).throw(AssertionError("XLSX row count")))
        ctl("local-text").fill("X,Y\n1,2,3\n")
        disabled("apply-local"); disabled("save-input-csv")
        action("restore-draft").click()
        assert ctl("local-text").input_value() == draft
        mark("restore-draft", "malformed edit undone byte-for-byte")
        action("apply-local").click()
        wait(state="ready", source="local", count=4, full=4)
        assert active.is_checked()
        mark("apply-local", "four rows applied; draft and source agree")
        ctl("workspaceMode").select_option("studio3d")
        ctl("multi").uncheck()
        ctl("measured").uncheck()
        ctl("composite").uncheck()
        for k, n in (("x", "X"), ("y", "Y"), ("z", "Z")):
            axis(k, n)
        ctl("binMode").select_option("uniform")
        ctl("mode").select_option("heat-weighted")
        ctl("plane").select_option("xy")
        weight = axis("weight", "w")
        wait(state="ready", source="local", count=4, mode="heat-weighted")
        assert ctl("weightEnabled").is_checked()

        def weighted_check(raw, expected):
            rr = rows(raw)
            assert sum(int(x["count"]) for x in rr) == 4
            pair = next(x for x in rr if x["count"] == "2")
            assert abs(float(pair["weightedMean"]) - expected) < 1e-12
            if expected == 1:
                assert sum(int(x["weightCount"]) for x in rr) == 2
                assert all(x["weightedMean"] == "" for x in rr if x["count"] == "1")
            return "four records conserved; paired-cell mean = " + str(expected)
        receipt("bins-csv", ".csv", lambda b: weighted_check(b, 1))
        old = rev(); ctl("weightEnabled").uncheck()
        wait(state="ready", count=4, mode="heat-weighted", after=old)
        assert ctl("weight").input_value() == weight
        receipt("bins-csv", ".csv", lambda b: weighted_check(b, 0))
        mark("weight-toggle", "off uses unit weights, selected column retained, exact downloaded mean 0")
        ctl("weight").select_option("")
        page.wait_for_function("document.querySelector('[data-studio=weightEnabled]')?.disabled===true")
        assert not ctl("weightEnabled").is_checked()
        axis("weight", "w")
        wait(state="ready", count=4, mode="heat-weighted")
        assert ctl("weightEnabled").is_checked()
        snapshot("weighted-bin-figure", True)
        ctl("mode").select_option("scatter")
        wait(state="ready", count=4, mode="scatter")
        disabled("bins-csv")
        receipt("csv", ".csv", lambda b: exact_table(b, 4))
        receipt("full-table-csv", ".csv", lambda b: exact_table(b, 4))
        receipt("full-table-txt", ".txt", lambda b: exact_table(b, 4, "\t"))
        workbook = receipt("full-table-xlsx", ".xlsx", lambda b: "all 4 rows in workbook" if len(xlsx_rows(b)) == 5 else (_ for _ in ()).throw(AssertionError("source XLSX census")))
        # Figure file type, vector structure, and raster dimensions.
        ctl("width").fill("600")
        receipt("svg", ".svg", svg_check)
        receipt("png", ".png", png_dimensions)
        receipt("pdf", ".pdf", pdf_check)
        receipt("bar-svg", ".svg", svg_check)
        receipt("bar-png", ".png", png_dimensions)
        receipt("bar-csv", ".csv", lambda b: "colour scale: %d rows" % len(rows(b)))

        # Source-independent session export must contain the applied local table.
        portable = receipt("save-portable-session", ".txt",
                           lambda b: "portable session has local table" if any(r["key"] == "local_table" and r["value"].startswith("TABLE\n") for r in rows(b, "\t")) else (_ for _ in ()).throw(AssertionError("missing portable table")))
        action("clear-active-source").click()
        wait(state="empty", source="empty", count=0, full=0)
        with page.expect_file_chooser() as fc:
            action("load-settings").click()
        fc.value.set_files({"name": "portable.txt", "mimeType": "text/plain", "buffer": portable})
        wait(state="ready", source="local", count=4, full=4, mode="scatter")
        assert ctl("weightEnabled").is_checked()
        assert ctl("weight").locator("option:checked").inner_text().strip() == "w"
        mark("load-settings", "real chooser; portable data, scatter settings and active weight restored")

        # Real exported workbook roundtrip, then compressed two-sheet workbook.
        ctl("autoApplyFile").check()
        file_input("roundtrip.xlsx", workbook, mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        wait(state="ready", source="local", count=4, full=4)
        assert ctl("inputSheet").is_visible()
        mark("file-picker:xlsx-roundtrip", "website export reopened through actual XLSX file input")
        file_input("two-sheets.xlsx", two_sheet_xlsx(workbook), mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        wait(state="ready", source="local", count=4, full=4)
        ctl("inputSheet").select_option("1")
        page.wait_for_function("document.querySelector('[data-studio-file-receipt]')?.dataset.state==='applied' && document.querySelector('[data-studio-file-receipt]').textContent.includes('Second')")
        wait(state="ready", source="local", count=3, full=3, mode="chain1d")
        assert "9" in ctl("local-text").input_value()
        mark("input-sheet", "deflated XLSX second worksheet selected; independent two-column XY")
        def xy_check(b):
            rr = rows(b)
            assert len(rr) == 3 and sorted(float(x["x_value"]) for x in rr) == [1,2,3]
            assert sorted(float(x["value"]) for x in rr) == [2,4,9]
            assert all(not x["Z"] and not x["N"] and not x["A"] for x in rr)
            return "true XY: 1→2, 2→4, 3→9; no nuclear identity fabricated"
        receipt("chain-csv", ".csv", xy_check)
        receipt("chain-xlsx", ".xlsx", lambda b: "three XY rows" if len(xlsx_rows(b)) == 4 else (_ for _ in ()).throw(AssertionError("chain XLSX census")))
        receipt("chain-svg", ".svg", svg_check)
        receipt("chain-png", ".png", png_dimensions)
        receipt("chain-pdf", ".pdf", pdf_check)

        file_input("broken.csv", b"X,Y\n1,2,3\n", expected="error")
        assert hub.get_attribute("data-source-rows") == "3"
        assert not ctl("inputSheet").is_visible()
        assert studio.get_attribute("data-studio-action-error")
        mark("file-picker:malformed", "bad replacement did not replace applied 3-row XY; stale worksheet hidden")
        ctl("autoApplyFile").uncheck()
        file_input("whitespace.txt", b"0 1\n1 2\n2 4\n", expected="loaded", mime="text/plain")
        assert not studio.get_attribute("data-studio-action-error")
        assert hub.get_attribute("data-source-rows") == "3"
        receipt("save-input-csv", ".csv", lambda b: exact_table(b, 3))
        action("apply-local").click()
        wait(state="ready", source="local", count=3, full=3, mode="chain1d")
        mark("file-picker:headerless-recovery", "normalized headerless input; correct output and explicit apply")

        # Deterministic fault injection: hold the actual file's arrayBuffer
        # promise, clear active source using its real button, release read.
        page.evaluate("""()=>{const original=File.prototype.arrayBuffer;window.__ioOrigArrayBuffer=original;
          File.prototype.arrayBuffer=function(){if(this.name==='late.csv')return new Promise(resolve=>{window.__ioReleaseFile=()=>resolve(original.call(this));});return original.call(this);};}""")
        ctl("autoApplyFile").check()
        file_input("late.csv", WEIGHTED, expected="loading")
        page.wait_for_function("typeof window.__ioReleaseFile==='function'")
        action("clear-active-source").click()
        wait(state="empty", source="empty", count=0, full=0)
        page.evaluate("async()=>{window.__ioReleaseFile();File.prototype.arrayBuffer=window.__ioOrigArrayBuffer;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));}")
        wait(state="empty", source="empty", count=0, full=0)
        mark("file-picker:cancel-race", "delayed real file read cannot reapply after clear-active")

        # Nuclear filter, exact source/plot separation, then every plot mode.
        file_input("nuclear.csv", NUCLEAR)
        wait(state="ready", source="local", full=4)
        ctl("workspaceMode").select_option("studio3d")
        ctl("multi").uncheck(); ctl("measured").uncheck(); ctl("composite").uncheck()
        for k, n in (("x", "N"), ("y", "Z"), ("z", "value [keV]")):
            axis(k, n)
        ctl("mode").select_option("scatter"); ctl("plane").select_option("3d")
        wait(state="ready", source="local", count=4, full=4, mode="scatter")
        ctl("pairingGate").select_option("p5both")
        wait(state="ready", count=2, full=4)
        receipt("full-table-csv", ".csv", lambda b: exact_table(b, 4))
        receipt("csv", ".csv", lambda b: exact_table(b, 2))
        mark("pairingGate", "both finite five-point columns; 2 plot rows / 4 immutable source rows")
        action("reset-record-filters").click()
        wait(state="ready", count=4, full=4)
        assert not ctl("recordFiltersEnabled").is_checked()
        mark("reset-record-filters", "all four source records restored to plot")
        ctl("gate1Enabled").check()
        axis("gate1Key", "value [keV]")
        ctl("gate1Min").fill("1000000")
        ctl("gate1Min").press("Tab")
        wait(state="empty", source="local", count=0, full=4)
        disabled("csv"); disabled("svg"); disabled("bins-csv")
        receipt("full-table-csv", ".csv", lambda b: exact_table(b, 4))
        mark("empty-cohort", "no eligible points; source retained; source export works, plot output disabled")
        action("reset-record-filters").click()
        wait(state="ready", count=4, full=4)
        ctl("binMode").select_option("unit")
        ctl("histMetric").select_option("count") if ctl("histMetric").is_enabled() else None
        for mode in MODES:
            ctl("mode").select_option(mode)
            if mode == "hist3d":
                ctl("histMetric").select_option("count")
                ctl("plane").select_option("3d")
            elif mode.startswith("heat-"):
                ctl("plane").select_option("xy")
            elif mode != "hist1d":
                ctl("plane").select_option("3d")
            wait(state="ready", source="local", count=4, full=4, mode=mode)
            snapshot("mode-" + mode, True)
            if mode == "hist3d" or mode == "hist1d" or mode.startswith("heat-"):
                def bins_check(b):
                    rr = rows(b)
                    assert sum(int(x["count"]) for x in rr) == 4
                    return "%d occupied bins; four source points conserved" % len(rr)
                receipt("bins-csv", ".csv", bins_check)
            else:
                disabled("bins-csv")
            mark("mode:" + mode, "actual canvas capture; correct cohort; bin-output state verified")
        ctl("mode").select_option("scatter"); ctl("plane").select_option("3d")
        wait(state="ready", count=4, mode="scatter")

        # Linked Chart My Data is a separate applied source, not the Studio draft.
        ctl("source").select_option("mine")
        wait(state="empty", source="mine", count=0, full=0)
        action("open-chart-my-data").click()
        chart_text = root.locator("[name=nc-mine-text]")
        assert chart_text.evaluate("(e)=>document.activeElement===e")
        mark("open-chart-my-data", "actual chart input opened and focused")
        chart_file = root.locator("[name=nc-mine-file]")
        chart_file.evaluate("(e)=>{for(let p=e.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true}")
        chart_status = root.locator(".nc-mine-status")
        def chart_upload(name, raw):
            chart_file.set_input_files({"name": name, "mimeType": "text/csv", "buffer": raw})
        chart_upload("chart.csv", (CHART_HEAD + "".join(CHART_ROWS)).encode())
        wait(state="ready", source="mine", count=3, full=3)
        assert chart_status.get_attribute("data-mine-applied-rows") == "3"
        page.wait_for_function("document.querySelector('[data-studio-data-table]')?.dataset.totalRows==='3'")
        assert "10.000#" in table.locator("tbody").inner_text() and "synthetic alpha" in table.locator("tbody").inner_text()
        mark("chart-file:apply", "3 accepted records; raw flags, units and comments in linked full table")
        axis("weight", "w")
        wait(state="ready", source="mine", count=3, full=3)
        prior = {k: ctl(k).input_value() for k in ("x", "y", "z", "weight")}
        chart_upload("chart-same-schema.csv", (CHART_HEAD + "".join(CHART_ROWS[1:])).encode())
        wait(state="ready", source="mine", count=2, full=2)
        assert {k: ctl(k).input_value() for k in prior} == prior and ctl("weightEnabled").is_checked()
        mark("chart-file:same-schema", "3→2 linked rows; compatible axes and weight preserved")
        chart_upload("chart-new-schema.csv", b"Z,N,value,sigma\n50,66,7,0.2\n")
        wait(state="ready", source="mine", count=1, full=1)
        assert not ctl("weightEnabled").is_checked() and ctl("weightEnabled").is_disabled()
        assert not ctl("recordFiltersEnabled").is_checked()
        mark("chart-file:new-schema", "2→1 rows; obsolete weight and filters reset")
        chart_upload("bad-chart.csv", b"Z,N,value\nx,y,z\n")
        page.wait_for_function("document.querySelector('.nc-mine-status')?.dataset.mineDraftError")
        assert chart_status.get_attribute("data-mine-applied-rows") == "1"
        assert hub.get_attribute("data-source-rows") == "1"
        receipt("full-table-csv", ".csv", lambda b: exact_table(b, 1))
        mark("chart-file:rejected", "malformed draft; last applied linked chart row still exportable")
        reveal("[data-studio-example-menu=quick-output]").select_option("full-csv")
        receipt("learn-apply-quick-output", ".csv", lambda b: exact_table(b, 1))
        reveal("[data-studio-learn=quick-output]").uncheck()
        disabled("learn-apply-quick-output")
        # Clear local Studio data while chart is active: no mutation of chart.
        action("clear-local").click()
        wait(state="ready", source="mine", count=1, full=1)
        assert not ctl("local-text").input_value()
        mark("clear-local", "Studio draft/local copy cleared; linked chart data untouched")
        root.locator("[data-nc=mine-clear]").click()
        wait(state="empty", source="mine", count=0, full=0)
        assert chart_status.get_attribute("data-mine-applied-rows") == "0"
        disabled("full-table-csv"); disabled("csv")
        mark("chart:mine-clear", "chart and linked Studio source cleared; outputs disabled")
        assert not errors, errors
        assert studio.evaluate("(e)=>e.scrollWidth<=e.clientWidth+4"), "Studio horizontal overflow"
        snapshot("final-empty")
        print("PASS IO SEQUENCE", args.browser, number, url, flush=True)
    except Exception as e:
        try:
            page.screenshot(path=str(stem / "FAILURE.png"), full_page=False)
            diag = page.evaluate("""()=>({studio:{...document.querySelector('[data-nc-studio]')?.dataset},
              hub:{...document.querySelector('[data-studio-data-hub]')?.dataset},
              receipt:document.querySelector('[data-studio-file-receipt]')?.textContent,
              source:document.querySelector('[data-studio=source]')?.value})""")
        except Exception:
            diag = {}
        events.append(dict(pass_no=number, browser=args.browser, page=url, viewport=width,
                           step=event_no + 1, action="sequence", status="FAIL", evidence=str(e),
                           diagnostics=diag, page_errors=errors))
        raise
    finally:
        inventory = [{"action": x, "status": "PASS" if x in verified else "NOT_TESTED"} for x in actions]
        (stem / "action-inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2))
        (stem / "page-errors.json").write_text(json.dumps(errors, ensure_ascii=False, indent=2))
        context.close()

failures = []
try:
    with sync_playwright() as pw:
        browser = getattr(pw, args.browser).launch()
        for number, (url, width) in enumerate(CASES[:args.passes], 1):
            try:
                run_pass(browser, number, url, width)
            except Exception as e:
                failures.append((number, url, str(e)))
                print("FAIL IO SEQUENCE", args.browser, number, url, str(e), flush=True)
        browser.close()
finally:
    (out / "action-results.json").write_text(json.dumps(events, ensure_ascii=False, indent=2))
    with (out / "action-results.csv").open("w", newline="", encoding="utf-8") as f:
        keys = ["pass_no", "browser", "page", "viewport", "step", "action", "status", "evidence", "file", "sha256"]
        writer = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(events)
    (out / "summary.json").write_text(json.dumps({"browser": args.browser, "passes_requested": args.passes,
       "passed_sequences": args.passes-len(failures), "failures": failures,
       "verified_action_checks": sum(e["status"] == "PASS" for e in events),
       "definition": "PASS requires a checked postcondition or parsed downloaded bytes; NOT_TESTED is not working."}, indent=2))
if failures:
    raise SystemExit(1)
