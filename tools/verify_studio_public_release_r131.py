#!/usr/bin/env python3
"""Read-only public release acceptance. No login, upload, deletion or deploy."""
import argparse
import concurrent.futures
import csv
import gzip
import hashlib
from html.parser import HTMLParser
import io
import json
import re
import sys
import time
from urllib.parse import urljoin, urlsplit, parse_qs
from urllib.request import Request, urlopen

RELEASE = "20261213-r13.1-data-workspace-magic"
SOURCE = "cf436a0408abe0ddd791060c8f1e08d574d7bc82"
PINS = {
    "js/nuclear-3d-core.js": "369b09a33cad46bfd25f23ff5d02b7e278db2bfc",
    "js/nuclear-3d-render.js": "d51ce690bef1bea227e2c4405054fd557d9b7c79",
    "js/nuclear-3d-ui.js": "03ce15fe6001c8537c9146ddd3e91c85c6e80fe3",
    "css/nuclear-3d-studio.css": "2664ad39bdbc4f4e7d75908d00901896433080d6",
    "js/nuclear-studio-workspace.js": "b0fe57b6b816a9287f744e5387a7ee28236283d2",
    "js/nuclide-chart.js": "96ef81dc1ae036b3e1279d696f544aeb6fa78b9c",
    "js/chain-plot.js": "f4a878ab53c9f07312f9f54f67fa18797bc9abbf"
}
BASES = ("https://gezhuang0717.github.io/",
         "https://gezhuang0717.github.io/traps.github.io/",
         "https://gezhuang0717.github.io/igisol.github.io/",
         "https://users.jyu.fi/~zgexy/")
PAGES = ("lab/", "zh-hans/lab/", "fi/lab/", "de/lab/", "ja/lab/", "fr/lab/", "CoN_PT/")
FIELDS = ("base","kind","path","status","expected","actual","sha256","note")
MAX_BYTES = 16 * 1024**2

def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()

def payload(raw, encoding):
    encoding = (encoding or "identity").strip().lower()
    if encoding == "gzip":
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
            raw = stream.read(MAX_BYTES + 1)
    elif encoding != "identity":
        raise ValueError("Unsupported Content-Encoding: " + encoding)
    if len(raw) > MAX_BYTES:
        raise ValueError("Response exceeds size limit")
    if raw.startswith(b"\x1f\x8b"):
        raise ValueError("Unlabelled or double-compressed gzip payload")
    return raw

def fetch(base, path, nonce, timeout):
    expected = urljoin(base, path)
    req = Request(expected + "?studio_release_check=" + nonce, headers={
        "User-Agent": "Scientific-Studio-release-check/1.0",
        "Accept-Encoding": "identity", "Cache-Control": "no-cache"})
    with urlopen(req, timeout=timeout) as response:
        if response.status != 200:
            raise ValueError("Unexpected HTTP " + str(response.status))
        a, b = urlsplit(expected), urlsplit(response.url)
        if (a.scheme, a.netloc, a.path) != (b.scheme, b.netloc, b.path):
            raise ValueError("Unexpected redirect: " + response.url)
        data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("Response exceeds size limit")
        return payload(data, response.headers.get("Content-Encoding")), response.headers.get_content_type()

class Scripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sources = []
    def handle_starttag(self, tag, attrs):
        if tag == "script":
            src = dict(attrs).get("src")
            if src:
                self.sources.append(src)

def page_binding(base, path, data, chart_sha256):
    parser = Scripts()
    parser.feed(data.decode("utf-8", errors="strict"))
    page = urljoin(base, path)
    target = urlsplit(urljoin(base, "js/nuclide-chart.js"))
    relevant = [urlsplit(urljoin(page, s)) for s in parser.sources
                if urlsplit(s).path.endswith("/nuclide-chart.js") or urlsplit(s).path == "nuclide-chart.js"]
    if not relevant:
        raise ValueError("No nuclear-chart script binding")
    for src in relevant:
        if (src.scheme, src.netloc, src.path) != (target.scheme, target.netloc, target.path):
            raise ValueError("Unexpected nuclear-chart script binding: " + src.geturl())
        versions = parse_qs(src.query).get("v", [])
        for version in versions:
            if re.fullmatch(r"[a-fA-F0-9]{64}", version):
                if not chart_sha256 or version.lower() != chart_sha256:
                    raise ValueError("HTML script fingerprint does not match current chart asset")
    return "Chart dependency points to this site's chart asset; any SHA-256 version token matches"

def record(base, kind, path, expected, actual="", sha256="", status="PASS", note=""):
    return dict(base=base, kind=kind, path=path, status=status, expected=expected,
                actual=actual, sha256=sha256, note=note)

def asset(base, path, pin, nonce, timeout):
    try:
        data, mime = fetch(base, path, nonce, timeout)
        valid = mime in ({"text/css"} if path.endswith(".css") else
                         {"application/javascript", "text/javascript", "application/x-javascript"})
        actual = git_blob(data)
        version_ok = path != "js/nuclear-3d-ui.js" or RELEASE.encode() in data
        passed = valid and actual == pin and version_ok
        return record(base, "asset", path, pin, actual, hashlib.sha256(data).hexdigest(),
                      "PASS" if passed else "FAIL",
                      mime + ("; R13.1 release marker present" if path.endswith("3d-ui.js") and version_ok
                              else "; R13.1 release marker absent" if path.endswith("3d-ui.js") else ""))
    except Exception as exc:
        return record(base,"asset",path,pin,status="FAIL",note=str(exc))

def page_check(base, path, chart_sha, nonce, timeout):
    try:
        data, mime = fetch(base, path, nonce, timeout)
        if mime not in ("text/html","application/xhtml+xml"):
            raise ValueError("Unexpected HTML content type: " + mime)
        note = page_binding(base, path, data, chart_sha)
        return record(base,"page",path,"HTTP 200 and same chart binding",
                      "verified",hashlib.sha256(data).hexdigest(),note=note)
    except Exception as exc:
        return record(base,"page",path,"HTTP 200 and same chart binding",status="FAIL",note=str(exc))

def self_test():
    assert git_blob(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a"
    assert payload(b"abc",None) == b"abc"
    assert payload(gzip.compress(b"abc"),"gzip") == b"abc"
    def rejects(fn):
        try:
            fn()
        except (ValueError,OSError):
            return
        raise AssertionError("Expected rejection")
    rejects(lambda:payload(gzip.compress(b"abc"),None))
    rejects(lambda:payload(b"abc","br"))
    rejects(lambda:payload(b"abc","gzip"))
    rejects(lambda:payload(gzip.compress(gzip.compress(b"abc")),"gzip"))
    base = "https://example.com/~user/"
    token = "a"*64
    html = ('<script src="/~user/js/nuclide-chart.js?v='+token+'"></script>').encode()
    assert page_binding(base,"fr/lab/",html,token)
    rejects(lambda:page_binding(base,"fr/lab/",html,"b"*64))
    rejects(lambda:page_binding(base,"fr/lab/",b"<html></html>",token))
    rejects(lambda:page_binding(base,"fr/lab/",b'<script src="/js/nuclide-chart.js"></script>',token))
    assert page_binding(base,"CoN_PT/",b'<script src="../js/nuclide-chart.js"></script>',token)
    print("PASS 12 local fixture checks",file=sys.stderr)

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",action="append",help="Repeat for selected public sites (default: all four)")
    p.add_argument("--timeout",type=float,default=20)
    p.add_argument("--csv",help="Write readable per-resource CSV receipt")
    p.add_argument("--json",help="Write detailed JSON receipt")
    p.add_argument("--self-test",action="store_true",help="Run local fixtures; no network")
    a = p.parse_args(argv)
    if a.self_test:
        self_test()
        return 0
    bases = [b.rstrip("/")+"/" for b in (a.base or BASES)]
    for b in bases:
        parts=urlsplit(b)
        if parts.scheme!="https" or not parts.netloc or parts.username or parts.password or parts.query or parts.fragment:
            p.error("Use a public HTTPS base URL")
    nonce=str(time.time_ns())
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results=list(pool.map(lambda q:asset(q[0],q[1],q[2],nonce,a.timeout),
                     [(b,path,pin) for b in bases for path,pin in PINS.items()]))
        chart={r["base"]:r["sha256"] for r in results if r["path"]=="js/nuclide-chart.js"}
        results.extend(pool.map(lambda q:page_check(q[0],q[1],chart.get(q[0]),nonce,a.timeout),
                       [(b,path) for b in bases for path in PAGES]))
    summary={b:{"pass":sum(r["status"]=="PASS" for r in results if r["base"]==b),
                "total":sum(r["base"]==b for r in results)} for b in bases}
    report={"release":RELEASE,"production_source":SOURCE,"summary":summary,"resources":results,
            "scope":"HTTP response and asset identity; not interactive browser or on-disk installation tests"}
    if a.csv:
        with open(a.csv,"w",encoding="utf-8-sig",newline="") as f:
            w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(results)
    if a.json:
        with open(a.json,"w",encoding="utf-8") as f:json.dump(report,f,indent=2,ensure_ascii=False)
    print(json.dumps(report,indent=2,ensure_ascii=False))
    return 0 if all(r["status"]=="PASS" for r in results) else 1

if __name__=="__main__":
    sys.exit(main())
