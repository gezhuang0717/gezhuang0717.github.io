"""Five independent real-browser action sequences. No PASS from clickability alone.

Invoked by nuclear_3d_browser.py on the built website and on live acceptance.
Synthetic fixtures exercise UI behavior; evaluated source files stay unchanged.
Each successful download is read from disk, parsed, and retained with SHA-256.
"""
import csv
import hashlib
import io
import json
import os
import re
import subprocess
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

WEIGHTED = b"X,Y,Z,w,comment\n0,0,-2,1,synthetic\n0,0,2,3,synthetic\n1,1,4,-1,negative\n2,2,6,,missing\n"
NUCLEAR = b"Z,N,A,nuclide,state,value,sigma,unit,d3n,d3p,d5n,d5p\n50,50,100,100Sn,g,1.00,0.10,MeV,1,2,3,4\n50,51,101,101Sn,g,2.00#,?,MeV,1,,5,\n50,52,102,102Sn,g,3.00,0.20,MeV,1,2,,4\n50,53,103,103Sn,m,4.00,0.30,MeV,1,2,6,7\n"
CHART = b"Z,N,A,nuclide,state,measurement_id,value [keV],value [keV]_sigma,Other [fm],comment\n50,66,116,116Sn,g,a,10.000#,0.1#,3.5,test one\n50,67,117,117Sn,g,b,20,0.2,3.6,test two\n"


def run_action_audit(browser, base, route_handler, ready):
    evidence = Path(os.environ.get("STUDIO_EVIDENCE_DIR", "studio-ui-evidence")) / "action-audit"
    evidence.mkdir(parents=True, exist_ok=True)
    records, failures = [], []
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()

    def persist():
        report = {"commit": commit, "base": base, "scope": "built site" if route_handler else "live site",
                  "browser": browser.version, "records": records, "failed_sequences": failures}
        (evidence / "ACTION_ACCEPTANCE.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        with (evidence / "ACTION_ACCEPTANCE.csv").open("w", encoding="utf-8", newline="") as stream:
            out = csv.DictWriter(stream, fieldnames=["sequence", "page", "viewport", "action", "result", "evidence", "screenshot"])
            out.writeheader()
            for row in records:
                out.writerow({**row, "evidence": json.dumps(row["evidence"], ensure_ascii=False)})

    cases = [("lab/", 1200, "weighted-outputs"), ("zh-hans/lab/", 390, "preview-xlsx"),
             ("CoN_PT/", 850, "chart-sync"), ("fi/lab/", 768, "pairing"),
             ("ja/lab/", 390, "race-projection")]
    for index, (path, width, name) in enumerate(cases, 1):
        context = browser.new_context(viewport={"width": width, "height": 920}, has_touch=width < 500,
                                      accept_downloads=True, service_workers="block")
        if route_handler:
            context.route("**/*", route_handler)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        stem = f"pass{index}-{name}"
        try:
            page.goto(base + path, wait_until="domcontentloaded", timeout=90000)
            page.wait_for_function("document.querySelector('[data-nuclide-chart]')?.dataset.chartReady==='true'", timeout=120000)
            root = page.locator("[data-nuclide-chart]")
            studio = root.locator("[data-nc-studio]")
            page.wait_for_function("document.querySelector('[data-nc-studio]')?.dataset.studioMounted==='true'", timeout=60000)
            if not studio.evaluate("(e)=>e.open"):
                studio.locator("summary").first.click()
            ready(page, source="ame")
            hub = studio.locator("[data-studio-data-hub]")
            table = studio.locator("[data-studio-data-table]")
            receipt_box = studio.locator("[data-studio-file-receipt]")

            def reveal(item):
                item.evaluate("(e)=>{for(let p=e.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true}")
                return item

            def loc(key):
                return reveal(studio.locator("[data-studio='" + key + "']"))

            def action(key):
                return reveal(studio.locator("[data-studio-action='" + key + "']"))

            def rev():
                return int(studio.get_attribute("data-studio-revision") or 0)

            def capture(label, item=None):
                file = stem + "-" + label + ".png"
                if item is not None:
                    reveal(item).scroll_into_view_if_needed()
                    item.screenshot(path=str(evidence / file), animations="disabled")
                else:
                    page.screenshot(path=str(evidence / file), animations="disabled")
                return file

            def record(label, detail, screenshot=""):
                records.append({"sequence": index, "page": path, "viewport": width, "action": label,
                                "result": "PASS", "evidence": detail, "screenshot": screenshot})
                print("ACTION PASS", stem, label, json.dumps(detail, ensure_ascii=False), flush=True)
                persist()

            def download(key, check):
                item = action(key)
                assert item.is_enabled(), key + " unexpectedly disabled"
                with page.expect_download(timeout=60000) as event:
                    item.click()
                download = event.value
                assert download.failure() is None, download.failure()
                data = Path(download.path()).read_bytes()
                assert data, key + " empty download"
                detail = check(data)
                file = stem + "-" + str(len(records)) + "-" + re.sub(r"[^A-Za-z0-9._-]", "_", download.suggested_filename)
                (evidence / file).write_bytes(data)
                record(key, {"file": file, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                             "verified": detail})
                return data

            def csv_rows(data, sep=","):
                return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter=sep))

            def count_csv(data, count, sep=","):
                rows = csv_rows(data, sep)
                assert len(rows) == count, (len(rows), count)
                return {"rows": count, "columns": list(rows[0]) if rows else []}

            def workbook(data, expected):
                with zipfile.ZipFile(io.BytesIO(data)) as book:
                    assert book.testzip() is None
                    assert "xl/workbook.xml" in book.namelist()
                    sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
                    ns = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
                    rows = sheet.findall(".//x:sheetData/x:row", ns)
                    assert len(rows) == expected + 1, (len(rows), expected + 1)
                    return {"worksheet_rows_including_header": len(rows), "zip_crc": "verified"}

            def ready_file(count, mode=None):
                page.wait_for_function("document.querySelector('[data-studio-file-receipt]').dataset.state==='applied'", timeout=60000)
                ready(page, count, source="local", mode=mode)
                assert hub.get_attribute("data-source-rows") == str(count)
                assert hub.locator("[data-studio-source-used]").is_checked()

            def upload(data, filename="audit.csv", count=4, mode=None):
                action("open-input-editor").click()
                loc("autoApplyFile").check()
                loc("local-file").set_input_files({"name": filename, "mimeType": "application/octet-stream", "buffer": data})
                ready_file(count, mode)

            def empty_source(source="empty"):
                page.wait_for_function("(s)=>document.querySelector('[data-studio=source]').value===s && document.querySelector('[data-nc-studio]').dataset.studioState==='empty'", arg=source, timeout=60000)
                assert hub.get_attribute("data-source-rows") == "0"
                assert not hub.locator("[data-studio-source-used]").is_checked()

            def axis(control, label):
                choices = loc(control).evaluate("(e)=>Array.from(e.options,o=>[o.value,o.textContent])")
                keys = [k for k, v in choices if v == label]
                assert len(keys) == 1, (control, label, choices)
                return keys[0]

            if name == "weighted-outputs":
                action("clear-active-source").click()
                empty_source()
                blocked = ["csv", "txt", "xlsx", "svg", "png", "pdf", "bins-csv", "bar-csv", "full-table-csv", "save-portable-session"]
                assert all(action(k).is_disabled() for k in blocked), [k for k in blocked if action(k).is_enabled()]
                assert loc("local-file").is_enabled()
                record("clear-active-source and empty-state gating", {"disabled": blocked, "picker_enabled": True})
                learn = reveal(studio.locator("[data-studio-learning=input]"))
                toggle = learn.locator("[data-studio-learn=input]")
                toggle.uncheck()
                assert action("learn-apply-input").is_disabled() and action("download-input-example").is_disabled()
                learn.locator("[data-studio-example-menu=input]").select_option("weighted")
                assert toggle.is_checked()
                old = rev()
                sample = download("download-input-example", lambda b: count_csv(b, 4))
                action("learn-apply-input").click()
                assert hub.get_attribute("data-draft-status") == "draft" and rev() == old
                assert hub.get_attribute("data-source-rows") == "0"
                record("learn-apply-input", {"draft_only": True, "source_rows": 0}, capture("draft", studio.locator("[data-studio-draft-table]")))
                toggle.uncheck()
                assert action("learn-apply-input").is_disabled() and action("download-input-example").is_disabled()
                loc("autoApplyFile").check()
                loc("local-file").set_input_files({"name": "weighted-example.csv", "mimeType": "text/csv", "buffer": sample})
                ready_file(4)
                record("CSV automatic apply", {"rows": 4, "receipt": receipt_box.inner_text()})
                loc("workspaceMode").select_option("studio3d")
                loc("mode").select_option("heat-weighted");loc("plane").select_option("xy");loc("binMode").select_option("uniform")
                loc("weight").select_option(axis("weight", "w"))
                ready(page, 4, source="local", mode="heat-weighted")
                assert loc("weightEnabled").is_checked()

                def weighted(data, value):
                    rows = csv_rows(data)
                    assert sum(int(r["count"]) for r in rows) == 4
                    target = next(r for r in rows if r["count"] == "2")
                    assert abs(float(target["weightedMean"]) - value) < 1e-12
                    return {"count": 4, "two_record_weighted_mean": value, "weightCount": target["weightCount"]}

                download("bins-csv", lambda b: weighted(b, 1))
                old = rev()
                loc("weightEnabled").uncheck();ready(page, 4, source="local", mode="heat-weighted", after=old)
                assert loc("weight").input_value() == axis("weight", "w")
                download("bins-csv", lambda b: weighted(b, 0))
                record("weight toggle and retained column", {"weighted_mean": 1, "unit_mean": 0}, capture("weighted-plot", studio.locator("[data-studio-canvas='0']")))
                full = download("full-table-csv", lambda b: count_csv(b, 4))
                txt = download("full-table-txt", lambda b: count_csv(b, 4, "\t"))
                assert csv_rows(full) == csv_rows(txt, "\t")
                download("full-table-xlsx", lambda b: workbook(b, 4))
                download("csv", lambda b: count_csv(b, 4))
                def svg_check(b):
                    node = ET.fromstring(b)
                    assert node.tag.endswith("svg") and node.get("viewBox")
                    assert not re.search(rb"\b(?:NaN|Infinity|undefined)\b", b)
                    return {"root": "svg", "viewBox": node.get("viewBox")}
                def png_check(b):
                    assert b.startswith(b"\x89PNG\r\n\x1a\n") and b[12:16] == b"IHDR"
                    w, h = int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")
                    assert w > 0 and h > 0
                    return {"width": w, "height": h}
                def pdf_check(b):
                    assert b.startswith(b"%PDF-") and b"%%EOF" in b[-2048:]
                    return {"format": "PDF", "eof": True}
                download("svg", svg_check);download("png", png_check);download("pdf", pdf_check)
                old = rev();loc("mode").select_option("scatter");ready(page, 4, mode="scatter", after=old)
                assert action("bins-csv").is_disabled() and action("csv").is_enabled()
                record("mode-specific output state", {"scatter_bins_disabled": True, "point_csv_enabled": True})

            elif name == "preview-xlsx":
                upload(WEIGHTED)
                original = download("full-table-csv", lambda b: count_csv(b, 4))
                loc("autoApplyFile").uncheck()
                old = rev()
                text = "X [eV]\tY [us]\n1\t2\n2\t4\n3\t6\n"
                loc("local-file").set_input_files({"name": "utf16.txt", "mimeType": "text/plain", "buffer": text.encode("utf-16")})
                page.wait_for_function("document.querySelector('[data-studio-file-receipt]').dataset.state==='loaded'")
                assert hub.get_attribute("data-source-rows") == "4" and rev() == old
                assert hub.get_attribute("data-draft-status") == "draft"
                assert download("full-table-csv", lambda b: count_csv(b, 4)) == original
                record("UTF-16 preview without replacement", {"active_rows": 4, "draft_rows": 3}, capture("preview", studio.locator("[data-studio-draft-table]")))
                action("apply-local").click()
                ready_file(3, "chain1d")
                assert loc("chainType").input_value() == "xy"
                record("apply-local creates true independent XY", {"rows": 3, "mode": "chain1d"})
                xlsx = download("full-table-xlsx", lambda b: workbook(b, 3))
                loc("autoApplyFile").check()
                loc("local-file").set_input_files({"name": "roundtrip.xlsx", "mimeType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "buffer": xlsx})
                ready_file(3, "chain1d")
                assert loc("inputSheet").is_visible()
                record("XLSX roundtrip", {"rows": 3, "worksheet_selector": True}, capture("xy", studio.locator("[data-studio-chain-canvas]")) if studio.locator("[data-studio-chain-canvas]").count() else "")
                before = download("full-table-csv", lambda b: count_csv(b, 3))
                old = rev()
                loc("local-file").set_input_files({"name": "bad.csv", "mimeType": "text/csv", "buffer": b"X,Y\n1,2,3\n"})
                page.wait_for_function("document.querySelector('[data-studio-file-receipt]').dataset.state==='error'")
                assert rev() == old and hub.get_attribute("data-source-rows") == "3"
                assert download("full-table-csv", lambda b: count_csv(b, 3)) == before
                record("malformed file nonreplacement", {"source_preserved": True, "file_state": "error"})
                draft = loc("local-text").input_value()
                loc("local-text").fill("X,Y\n1,2\n2,4\n3,6\n4,8\n")
                action("restore-draft").click()
                assert loc("local-text").input_value() == draft
                assert not studio.get_attribute("data-studio-action-error")
                record("restore-draft", {"restored_exact_text": True, "stale_error_cleared": True})
                download("chain-csv", lambda b: count_csv(b, 3))

            elif name == "chart-sync":
                upload(WEIGHTED)
                loc("source").select_option("mine");empty_source("mine")
                action("open-chart-my-data").click()
                chart_text = reveal(root.locator("[name=nc-mine-text]"))
                assert chart_text.evaluate("(e)=>document.activeElement===e")
                record("open-chart-my-data", {"focused_actual_chart_editor": True})
                chart_file = reveal(root.locator("[name=nc-mine-file]"))
                chart_file.set_input_files({"name": "chart.csv", "mimeType": "text/csv", "buffer": CHART})
                ready(page, 2, source="mine")
                first = download("full-table-csv", lambda b: count_csv(b, 2))
                assert b"10.000#" in first and b"0.1#" in first and b"test one" in first
                loc("z").select_option(axis("z", "Other [fm]"))
                ready(page, 2, source="mine")
                old = rev()
                chart_file.set_input_files({"name": "invalid.csv", "mimeType": "text/csv", "buffer": b"bad\ntext\n"})
                page.wait_for_function("document.querySelector('.nc-mine-status').dataset.mineReady!=='true'")
                assert rev() == old and hub.get_attribute("data-source-rows") == "2"
                assert download("full-table-csv", lambda b: count_csv(b, 2)) == first
                record("invalid Chart My Data preserves applied snapshot", {"rows": 2, "revision_unchanged": True})
                replacement = CHART.splitlines()[0] + b"\n" + CHART.splitlines()[1].replace(b"10.000#", b"11.000#") + b"\n"
                chart_file.set_input_files({"name": "chart-replacement.csv", "mimeType": "text/csv", "buffer": replacement})
                ready(page, 1, source="mine", after=old)
                assert loc("z").input_value() == axis("z", "Other [fm]")
                latest = download("full-table-csv", lambda b: count_csv(b, 1))
                assert b"11.000#" in latest and b"10.000#" not in latest
                record("same-schema Chart My Data replacement", {"rows": 1, "axis_retained": "Other [fm]"}, capture("chart-table", table))
                reveal(root.locator("[data-nc=mine-clear]")).click();empty_source("mine")
                record("Chart My Data clear", {"linked_rows": 0, "active_indicator": False})
                loc("source").select_option("local");ready(page, 4, source="local")
                assert hub.get_attribute("data-source-rows") == "4"
                record("independent Studio file survived Chart clear", {"local_rows": 4})

            elif name == "pairing":
                upload(NUCLEAR)
                loc("workspaceMode").select_option("studio3d")
                loc("mode").select_option("scatter")
                ready(page, 4, source="local", mode="scatter")
                original = download("full-table-csv", lambda b: count_csv(b, 4))
                for gate, count in [("p3n", 4), ("p3p", 3), ("p5n", 3), ("p5p", 3), ("p5both", 2)]:
                    old = rev()
                    loc("pairingGate").select_option(gate)
                    ready(page, count, source="local", after=old)
                    assert loc("recordFiltersEnabled").is_checked()
                    assert hub.get_attribute("data-source-rows") == "4"
                    download("csv", lambda b, n=count: count_csv(b, n))
                    record("pairing " + gate, {"plot_rows": count, "source_rows": 4})
                loc("recordFiltersEnabled").uncheck();ready(page, 4, source="local")
                assert download("full-table-csv", lambda b: count_csv(b, 4)) == original
                record("disable filters restores source cohort", {"rows": 4}, capture("pairing-restored", studio.locator("[data-studio-canvas='0']")))

            elif name == "race-projection":
                upload(WEIGHTED)
                loc("workspaceMode").select_option("studio3d")
                loc("mode").select_option("scatter");ready(page, 4, source="local", mode="scatter")
                loc("sideBasis").select_option("nuclear")
                loc("exportView").select_option("xy")
                assert action("csv").is_disabled() and action("svg").is_disabled()
                record("unavailable physical projection cannot advertise data/figure export", {"data_disabled": True, "figure_disabled": True})
                loc("sideBasis").select_option("axes")
                page.wait_for_function("!document.querySelector('[data-studio-action=csv]').disabled")
                download("csv", lambda b: count_csv(b, 4))
                record("valid hidden axes projection remains exportable", {"rows": 4})
                loc("exportView").select_option("main")
                # Delay the actual browser file-read promise, not the application
                # handler. The real picker still dispatches a real change event.
                page.evaluate("""()=>{const orig=File.prototype.arrayBuffer;window.auditOriginalRead=orig;
                  File.prototype.arrayBuffer=async function(){if(this.name==='slow.csv'){
                    await new Promise(resolve=>{window.auditRelease=resolve;window.auditStarted=true;});}
                    const b=await orig.call(this);if(this.name==='slow.csv')window.auditReturned=true;return b;};}""")
                loc("local-file").set_input_files({"name": "slow.csv", "mimeType": "text/csv", "buffer": NUCLEAR})
                page.wait_for_function("window.auditStarted===true")
                assert action("apply-local").is_disabled()
                action("clear-active-source").click();empty_source()
                page.evaluate("()=>window.auditRelease()")
                page.wait_for_function("window.auditReturned===true")
                page.wait_for_function("document.querySelector('[data-studio=source]').value==='empty'")
                assert hub.get_attribute("data-source-rows") == "0"
                assert receipt_box.get_attribute("data-state") == "cancelled"
                page.evaluate("()=>{File.prototype.arrayBuffer=window.auditOriginalRead;}")
                record("cancelled slow file cannot reactivate cleared source", {"source_rows": 0, "file_state": "cancelled"}, capture("cancelled"))
                upload(WEIGHTED)
                record("new file accepted after cancellation", {"source_rows": 4}, capture("recovered", studio.locator("[data-studio-canvas='0']")))
            assert not errors, errors
            record("sequence completed", {"page_errors": errors})
        except Exception as exc:
            failure = {"sequence": index, "page": path, "error": repr(exc), "page_errors": errors}
            failures.append(failure)
            screenshot = stem + "-FAIL.png"
            try:
                page.screenshot(path=str(evidence / screenshot), animations="disabled")
            except Exception:
                screenshot = ""
            records.append({"sequence": index, "page": path, "viewport": width, "action": name,
                            "result": "FAIL", "evidence": failure, "screenshot": screenshot})
            print("ACTION FAIL", json.dumps(failure, ensure_ascii=False), flush=True)
            persist()
        finally:
            context.close()
    persist()
    if failures:
        raise AssertionError(f"Action audit failed: {failures}")
    print("PASS five real-browser action sequences; verified action receipts", len(records), flush=True)
