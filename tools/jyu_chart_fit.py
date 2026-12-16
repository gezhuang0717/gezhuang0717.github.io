#!/usr/bin/env python3
"""Build a public-file-only JYU release; preview, apply, verify and roll back via SSH."""
import argparse
import concurrent.futures
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import pwd
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile

BASE = "https://users.jyu.fi/~zgexy/"
LANGS = ("", "fi/", "de/", "ja/", "zh-hans/", "fr/")
DATA = ("ame2026.json", "nubase2026.json", "ame2026-reactions.json",
        "nuclear-states2026.json", "ame2026-source-manifest.json", "daily.json")
CRITICAL = tuple(p + q for p in LANGS for q in
                 ("index.html", "lab/index.html", "daily/index.html")) + tuple(
                     "data/" + n for n in DATA) + (
                     "js/daily.js", "js/nuclide-chart.js", "js/nobel-of-the-day.js",
                     "data/nobel-laureates.json", "data/nobel-directory.json", "react/index.html",
                     "constants/index.html", "constants/physical_constants.csv",
                     "constants/reference_masses.csv", "constants/calculation_conventions.txt",
                      "constants/constants_by_edition.csv",
                     "js/lab-calculators.js") + tuple("fr/" + page + "/index.html" for page in
                     ("research", "publications", "talks", "facilities", "games", "projects", "group", "posts", "cv"))
TEXT = {".html", ".js", ".css", ".json", ".xml", ".txt", ".svg", ".csv",
        ".tsv", ".geojson", ".webmanifest", ".mjs"}
ALLOWED = TEXT | {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".ico",
                  ".pdf", ".woff", ".woff2", ".ttf", ".otf", ".mp4", ".webm",
                  ".mp3", ".ogg", ".wasm", ".map", ".bin", ".zip"}
MAX_TOTAL = 950 * 1024**2
MAX_FILE = 55 * 1024**2

def sha(b):
    return hashlib.sha256(b).hexdigest()

def http_payload(blob, encoding):
    """Do not accept raw gzip bytes as ordinary HTML or other public files."""
    encoding = (encoding or "").strip().lower()
    if encoding == "gzip":
        if not blob.startswith(b"\x1f\x8b"):
            raise ValueError("Invalid gzip response")
        # Bound decoded payload size, including for unexpected server responses.
        with gzip.GzipFile(fileobj=io.BytesIO(blob)) as stream:
            body = stream.read(MAX_FILE + 1)
        if len(body) > MAX_FILE:
            raise ValueError("Oversized decoded response")
        return body
    if encoding not in ("", "identity"):
        raise ValueError("Unsupported Content-Encoding: " + encoding)
    if blob.startswith(b"\x1f\x8b"):
        raise ValueError("Gzip bytes served without Content-Encoding: gzip")
    return blob

def safe_name(rel):
    p = PurePosixPath(rel)
    if (str(p) != rel or p.is_absolute() or not p.parts or
        any(x.startswith(".") or x == ".." for x in p.parts) or
        "\\" in rel or any(ord(x) < 32 for x in rel) or
        p.suffix.lower() not in ALLOWED):
        raise ValueError("Unsafe or unexpected public path: " + rel)
    return p

ORIGINAL={'CoN_PT/de.html': 'bf9ec3d289bb196b1c23c4effa7f26f7b87b4f7a62c0b54a33df2687a37cc60e', 'CoN_PT/fi.html': 'bb0d4e63fd2b73d1be29554399bdce01bf7cc8578c456138ec207acc5e5d602d', 'CoN_PT/fr.html': '3abd381af7499020dc3b45cacbd08baaa865ccf105d2e90cf318d3726da18427', 'CoN_PT/index.html': 'd9df64e48d33ec9502d54a45c2c511c32a1548affe92e3b1a4af45edb752c3ef', 'CoN_PT/ja.html': '82c3f74d2dfc88e86a56d67357c99f5a8bc0e453282b22bbc4f566afa2323ad0', 'CoN_PT/zh.html': 'afedb1e3e4df2c3d57dd097feb075cabeeac705d45b044788042a9c47c079fda', 'de/lab-panel/index.html': '3f506bf924bbd6ac5bff4c29d22153a7e63d8a75e7d958cc19e986608d3737d1', 'de/lab/index.html': '44cab9133ef495a06434a2f23840096c02644871e0ec9aaa49da7f97bac2b7fb', 'fi/lab-panel/index.html': '04506d39ec3903fd1e40396c5a116f59ba5afb14f89fff793711a9d552a850a7', 'fi/lab/index.html': '578140f8c0db816815559279e7ff41ca07c22fbe8c0d3874f9502941ec339a07', 'fr/lab-panel/index.html': '474fab85398a4c2ba070cb26da572cc3b38027c06cb06433cac8f34a8f3c8996', 'fr/lab/index.html': '14c2a2c84245553d2aedb4379cd424e890bca621891e61d69bafe76648ceeb09', 'ja/lab-panel/index.html': '1754d46b4d27917784182771840e0935e7da588d40935aff4b7bcf13e9798083', 'ja/lab/index.html': '86336277548289ed8e00d9ae727836daace1299c7cd52370aff1e36a6e8a5e51', 'js/nuclide-chart.js': 'f3bcc3aae8d7d2222b191e6f65d3b9a17402945993db095ed44ea472dee77368', 'lab-panel/index.html': 'd987bc88a4996f54a04c5d529b399f6c85826ec489b1a8df5450d1c949187f48', 'lab/index.html': 'f8611d8350fa058c976d23156e9183bcebd27de2337d02d95e7385bedc6ff85b', 'zh-hans/lab-panel/index.html': '663c681126be8e5731eb4d1f88df9c8ff8ffdc70a1a898a31f68b9802d6d7cb9', 'zh-hans/lab/index.html': 'e2a13ec31b61db9af4e751f45c44b10abbc800166d7f8b554851964aab534e2e'}
EXPECTED={'CoN_PT/de.html': '18a4175639304ac0bd4cb1a2155e5ecdfc3a2e5048ce92bbfa37ef847ec069e3', 'CoN_PT/fi.html': 'c88e232effae161e82808f86ecb4d72a3d0dc9874038bd834d188cffc473ee95', 'CoN_PT/fr.html': 'bd6dcff934306ad2a64c7390564912c623d471bf57f2bc6e95612c7e56e23716', 'CoN_PT/index.html': 'bc65760dd50cbbf502bfb3b5930496a171a3116530c9629182a6526c9b5b9238', 'CoN_PT/ja.html': 'db98e0ad3ce65809e57b76cf7f1ccdbb00ffc79d15e0dfe8fd5fba36d16e82fc', 'CoN_PT/zh.html': '1fbc1ba4cdef93004383371aae2a491b85072747678f8990301ebf1cde53fe09', 'de/lab-panel/index.html': 'f5274e8efb8db1b257902394ba98b3a200344d23d3d28d2afffda00979ab704e', 'de/lab/index.html': '335fe112b21128eb8f056dffc1ea9c071a3386104c753b04d32931c75a2f5214', 'fi/lab-panel/index.html': 'ae5ac2e6b5ff4bc174693bbdf1b0b3cf21bcc1783194acada3165491c152ea92', 'fi/lab/index.html': 'c329e3cd38303dcd83224454caeee618b93473e870505ce8838ccc0171d367ea', 'fr/lab-panel/index.html': '530fa168effce6c0b4b926cfcb014e3b8eb7ce189b6dd8c0f0771b4a5d56aed6', 'fr/lab/index.html': 'e8db53b9b144001711fde57bcdff9cc10ac096d1b5dca8d69a740623618a801d', 'ja/lab-panel/index.html': '272819989f95ea36e3553c1867d37e4a35225ba2fe657d692b4da64379acf9ab', 'ja/lab/index.html': '9cc0f66d36f976de6796a36c3df7304243de361b2386076801c292dd46f330f2', 'js/nuclide-chart.js': 'abdbef85947f03df583620f482307359bbcab5e10cbae029108472992313f3a1', 'lab-panel/index.html': 'caa92f280d69c4d1ade07fae600dd2f2aff342e6f114e76b262b850948cb4e6a', 'lab/index.html': '7df476777c1bc6f0546264c6ecadc44030b770b87fdf86d8728fc0fb83727409', 'zh-hans/lab-panel/index.html': '9510771d0c8362f9b502994ccda51030106e579f28476fd024e1576dca0e3596', 'zh-hans/lab/index.html': '93462e41afa50e24f5b222b86d4078e7ef445a4f782b7935c5c68ab29d0ae2cb'}
EDITS=[(836, 837, b'    for(const n of ticks.n){const x=v.x+(n+.5)*v.s;if(x<42*sc||x>width-48*sc)continue;\n'), (1003, 1004, b'      const fill = r.mo && (mode === "decay" || MODES[mode].f) ? "#cbd5e1" : colour(r); c.fillStyle = fill; const gap=Math.min(sc,s*0.16); c.fillRect(x+gap/2,y+gap/2,s-gap,s-gap);\n'), (1040, 1041, b''), (1042, 1042, b'    // Axis titles must be painted after the tick backgrounds on screen and in exports.\n    c.save();c.globalAlpha=1;c.fillStyle=sc>1?\'#222\':ink;c.font=(12*sc)+\'px system-ui\';\n    c.textAlign=\'right\';c.textBaseline=\'bottom\';c.fillText("N \xe2\x86\x92",Wd-5*sc,Hd-5*sc);\n    c.textAlign=\'left\';c.textBaseline=\'middle\';c.fillText("Z \xe2\x86\x91",5*sc,10*sc);c.restore();\n'), (1266, 1267, b"  function fittedChartView(gate,data,w,h,numbered){\n    // Fit full cell edges inside the plot. The screen-space gutters also\n    // scale with the canvas when exporting, independently of cell size.\n    const left=numbered?45:6, bottom=numbered?30:6, top=8, right=8;\n    const v=CP.coordinateGateFit(gate,data,Math.max(1,w-left-right),Math.max(1,h-top-bottom));\n    return {s:v.s,x:v.x+left,y:v.y+bottom};\n  }\n  function fit() {\n    cancelAnimationFrame(anim); chartFitted=true;\n    view=fittedChartView(nzGate,allRows(),W(),H(),root.querySelector('[name=nc-axis-scale]')?.checked);\n    draw();\n  }\n"), (2618, 2619, b"  root.querySelector('[name=nc-axis-scale]')?.addEventListener('change',()=>{if(chartFitted)fit();else draw();});\n")]
def assert_site(read,names):
    if set(names)!=set(EXPECTED) or any(sha(read(n))!=h for n,h in EXPECTED.items()):
        raise ValueError("AME update differs from pinned release")
def validate(z):
    infos = z.infolist()
    names = [i.filename for i in infos]
    if len(set(names)) != len(names) or "manifest.json" not in names:
        raise ValueError("Duplicate entries or missing manifest")
    if sum(i.file_size for i in infos) > MAX_TOTAL + 5_000_000:
        raise ValueError("Oversized ZIP")
    if any(i.file_size > MAX_FILE or i.is_dir() or
           stat.S_ISLNK(i.external_attr >> 16) for i in infos):
        raise ValueError("Unexpected ZIP entry type or size")
    m = json.loads(z.read("manifest.json"))
    if m.get("schema") != 1 or m.get("base") != BASE or not re.fullmatch(
            r"[0-9a-f]{40}", m.get("source_commit", "")):
        raise ValueError("Invalid manifest")
    if m["source_commit"]!="8b36a68d9c561b29e35f1fdfa60d2c00f949cc2a":
        raise ValueError("Expected the 8b36a68 chart patch. Check the selected site.zip.")
    files = m["files"]
    if set(names) != {"manifest.json"} | {"site/" + r for r in files}:
        raise ValueError("Manifest entries do not match ZIP")
    for rel, digest in files.items():
        safe_name(rel)
        payload = z.read("site/" + rel)
        if PurePosixPath(rel).suffix.lower() in TEXT and payload.startswith(b"\x1f\x8b"):
            raise ValueError("Unexpected gzip public file: " + rel)
        if sha(payload) != digest:
            raise ValueError("Manifest hash mismatch: " + rel)
    assert_site(lambda rel: z.read("site/" + rel), files)
    return m

def locate():
    if pwd.getpwuid(os.getuid()).pw_name != "zgexy":
        raise ValueError("Unexpected JYU account")
    home = Path.home().resolve()
    candidates = [Path("/wwwhome/home/zgexy/public_html"),
                  Path("/autowebhome/home/zgexy/public_html"),
                  Path("/wwwhome" + str(home) + "/html"),
                  Path("/wwwhome" + str(home) + "/public_html"),
                  home / "www", home / "public_html"]
    roots = {p.resolve() for p in candidates if
             (p/"lab/index.html").is_file() and (p/"daily/index.html").is_file()}
    if len(roots) != 1:
        raise ValueError("Expected one JYU webroot; found " + str(roots))
    root = roots.pop()
    if root == home or root in home.parents:
        raise ValueError("Unsafe backup location")
    return root, home

def target(root, rel):
    p = root.joinpath(*safe_name(rel).parts)
    if p.resolve() != p or root not in p.parents:
        raise ValueError("Symlink or escaped target: " + rel)
    for parent in p.parents:
        if parent == root:
            break
        if parent.exists() and not parent.is_dir():
            raise ValueError("Parent is not directory: " + rel)
    if p.exists() and (not p.is_file() or p.stat().st_uid != os.getuid()):
        raise ValueError("Not an owned regular file: " + rel)
    return p

def stored(p):
    return p.read_bytes() if p.exists() else None

# JYU returns Content-Encoding gzip for these particular URLs even for
# identity requests. The two chart files contain base64 text inside JSON.
# Transport compression wraps the entire JSON document once.
GZIP_PATHS = frozenset({
    "data/chart-states2026-excited.json",
    "data/chart-states2026-ground.json",
    "data/examples/nudat3/example-guides.json",
    "data/examples/nudat3/mass-filter-recipes.json",
    "data/examples/nudat3/primary-evaluated-manifest.json",
    "data/examples/nudat3/scientific-presets.json",
    "data/ame2026.json", "data/ame2026-reactions.json",
    "data/nubase2026.json", "data/nuclear-states2026.json",
})

def plan(root, z, manifest):
    # Preserve the existing storage format of each compressed university asset.
    changes = []
    for rel, digest in sorted(manifest["files"].items()):
        p = target(root, rel)
        old = stored(p)
        if old is None:
            raise ValueError("Missing JYU baseline: "+rel)
        oldhash=sha(http_payload(old,"gzip") if old.startswith(b"\x1f\x8b") else old)
        if oldhash not in (ORIGINAL[rel],digest):
            raise ValueError("Unrecognized server change, stopped before writes: "+rel)
        was_gzip=bool(old and old.startswith(b"\x1f\x8b"))
        packed=rel in GZIP_PATHS if rel.endswith(".json") else was_gzip
        if old is not None and packed==was_gzip:
            if sha(http_payload(old,"gzip") if packed else old)==digest:
                continue
        data=z.read("site/"+rel)
        if packed:
            data=gzip.compress(data,compresslevel=7,mtime=0)
        changes.append({"path": rel, "old": sha(old) if old is not None else None,
                        "new": sha(data), "decoded": digest, "gzip": packed,
                        "old_bytes": len(old) if old is not None else 0,
                        "new_bytes": len(data),
                        "mode": stat.S_IMODE(p.stat().st_mode) if old is not None else 0o644})
    # Reduce quota pressure without overwriting existing files in place.
    # Perform shrinking replacements first; then other replacements and new files.
    changes.sort(key=lambda r: (r["new_bytes"] >= r["old_bytes"],
                               r["old"] is None,
                               r["new_bytes"] - r["old_bytes"], r["path"]))
    return changes

def storage_requirements(rows, block=1):
    """Estimate extra payload allocation for sequential atomic replacement.

    This is not a quota API: filesystem metadata, directory creation, NFS
    allocation policy and other writers can require additional space.
    """
    if not isinstance(block, int) or block < 1:
        raise ValueError("Invalid allocation block size")
    rounded = lambda size: ((size + block - 1) // block) * block
    net = peak = 0
    for row in rows:
        new, old = rounded(row["new_bytes"]), rounded(row["old_bytes"])
        peak = max(peak, net + new)  # temporary file coexists with old file
        net += new - old
    return {"new_files": sum(r["old"] is None for r in rows),
            "old_bytes": sum(r["old_bytes"] for r in rows),
            "new_bytes": sum(r["new_bytes"] for r in rows),
            "net_allocated_estimate": net, "peak_extra_estimate": peak,
            "block": block}

def report_quota():
    """Report the server's own user quota; never assume df free is user headroom."""
    try:
        p = subprocess.run(["quota", "-s"], text=True, capture_output=True, timeout=20)
        print("SERVER USER QUOTA (home and web filesystems):", flush=True)
        print((p.stdout or p.stderr or "No quota output").strip(), flush=True)
        if p.returncode:
            print("Quota command exit:", p.returncode, flush=True)
    except (OSError, subprocess.SubprocessError) as exc:
        print("Quota unavailable:", str(exc), flush=True)

def material(z, row):
    b=z.read("site/" + row["path"])
    return gzip.compress(b,compresslevel=7,mtime=0) if row["gzip"] else b

def atomic(root, rel, expected, data, mode):
    p = target(root, rel)
    old = stored(p)
    if (sha(old) if old is not None else None) != expected:
        raise ValueError("Concurrent change: " + rel)
    if data is None:
        p.unlink()
        return
    # Create only missing directory components; keep all existing permissions.
    missing = []
    par = p.parent
    while not par.exists():
        missing.append(par)
        par = par.parent
    for d in reversed(missing):
        d.mkdir(mode=0o755)
        os.chmod(d, 0o755)
    fd, tmp = tempfile.mkstemp(prefix=".jyu-sync-", dir=p.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno()); os.fchmod(f.fileno(), mode)
        check = stored(p)
        if (sha(check) if check is not None else None) != expected:
            raise ValueError("Concurrent change: " + rel)
        if expected is None:
            os.link(tmp, p)
        else:
            os.replace(tmp, p)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def verify_url(rel, digest, literal=False):
    path = rel if literal else (rel[:-len("index.html")] if rel.endswith("/index.html") or rel == "index.html" else rel)
    url = BASE + urllib.parse.quote(path, safe="/")
    for attempt in range(3):
        try:
            req = urllib.request.Request(url + "?jyucheck=" + str(time.time_ns()),
                  headers={"Accept-Encoding": "identity", "Cache-Control": "no-cache"})
            with urllib.request.urlopen(req, timeout=30) as response:
                if not response.geturl().startswith(BASE):
                    raise ValueError("Unexpected redirect")
                blob = response.read(MAX_FILE+1)
                enc=response.headers.get("Content-Encoding")
                try:
                    body=http_payload(blob,enc)
                except (ValueError,OSError) as exc:
                    raise RuntimeError(f"{exc}. Content-Encoding={enc!r}, received={len(blob)}, first bytes={blob[:4].hex()}") from exc
                if len(blob)>MAX_FILE or sha(body) != digest:
                    raise ValueError("HTTPS content mismatch: expected SHA-256 " + digest + ", received " + sha(body) + ", bytes=" + str(len(body)) + ", Content-Encoding=" + str(response.headers.get("Content-Encoding")))
            return
        except Exception as exc:
            if attempt == 2:
                raise RuntimeError(rel + ": " + str(exc)) from exc
            time.sleep(2)

def verify_all(root, manifest, check_http=True):
    files = manifest["files"]
    for rel, digest in files.items():
        b = stored(target(root, rel))
        if b and rel.endswith(".json") and b.startswith(b"\x1f\x8b") != (rel in GZIP_PATHS):
            raise ValueError("JYU JSON storage encoding mismatch: "+rel)
        if b and b.startswith(b"\x1f\x8b"):b=http_payload(b,"gzip")
        if b is None or sha(b) != digest:
            raise ValueError("Disk readback mismatch: " + rel)
    print("Disk verified:", len(files), "files", flush=True)
    if check_http:
        # All manifest bytes are verified on disk; these functional endpoints are also verified via HTTPS.
        critical=[n for n in files if n.endswith(".html") or n.endswith('.json') or n.startswith('CoN_PT/') or n in ('js/nuclide-chart.js','js/periodic-table.js','js/nuclear-reference-evidence.js','js/ame-display-precision.js','data/ame2026.json','data/ame2026-mass-full.txt','data/ame2026-reactions.json','data/ame2026-covariance.bin','data/chart-states2026-ground.json','data/chart-states2026-excited.json','js/physics.js','data/nubase2026.json','data/nuclear-states2026.json','data/periodic-table.json')]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda p: verify_url(p,files[p]),critical))
        print("HTTPS verified",len(critical))
def restore(root, backup, rows):
    errors = []
    for row in reversed(rows):
        rel = row["path"]
        try:
            current = stored(target(root, rel))
            current_sha = sha(current) if current is not None else None
            if current_sha == row["old"]:
                continue
            if current_sha != row["new"]:
                raise ValueError("Concurrent edit; left untouched")
            data = (backup/"original"/rel).read_bytes() if row["old"] else None
            if data is not None and sha(data) != row["old"]:
                raise ValueError("Backup hash mismatch")
            atomic(root, rel, row["new"], data, row["mode"])
        except Exception as e:
            errors.append(rel + ": " + str(e))
    if errors:
        raise RuntimeError("ROLLBACK INCOMPLETE:\n" + "\n".join(errors))

def deploy(root, home, z, m, action, verify=verify_all):
    rows = plan(root, z, m)
    print("Source commit:", m["source_commit"], flush=True)
    print("Webroot:", root, flush=True)
    print("Manifest files:", len(m["files"]), "changed/new:", len(rows), flush=True)
    fs = os.statvfs(root)
    # NFS f_frsize/f_bsize describe filesystem accounting or I/O units;
    # neither is a reliable per-file quota allocation unit.
    req = storage_requirements(rows, 1)
    print("WEB PAYLOAD ESTIMATE (logical bytes, not measured quota):", json.dumps(req, sort_keys=True), flush=True)
    for assumed_block in (512, 4096, 16384, 65536):
        print("WEB ALLOCATION SCENARIO (assumed block, not quota prediction):", json.dumps(storage_requirements(rows, assumed_block), sort_keys=True), flush=True)
    print("Reported filesystem units (NOT per-file allocation):", fs.f_frsize, fs.f_bsize, flush=True)
    print("Web filesystem free bytes (not user quota):", shutil.disk_usage(root).free, flush=True)
    print("The quota limit must accommodate net growth and temporary replacements; estimate excludes metadata and concurrent writes.", flush=True)
    block=max(4096,fs.f_frsize or 4096)
    need=storage_requirements(rows,block)["peak_extra_estimate"]
    backup_need=sum(((r["old_bytes"]+block-1)//block)*block for r in rows)
    shared=root.stat().st_dev==home.stat().st_dev
    print("JYU estimated backup and peak web bytes:",backup_need,need,"shared filesystem:",shared,flush=True)
    if action=="--apply" and rows:
        if (shutil.disk_usage(home).free < backup_need+(need if shared else 0) or
                shutil.disk_usage(root).free < need):
            raise OSError("JYU filesystem space insufficient. No backup or public replacement started.")
    if action == "--preview":
        for row in rows:
            print(("NEW " if row["old"] is None else "UPDATE ") + row["path"] + (" [gzip]" if row["gzip"] else " [identity]"), flush=True)
        print("PREVIEW COMPLETE: no public files written.", flush=True)
        return
    if action == "--verify":
        verify(root, m)
        print("VERIFIED:", m["source_commit"], flush=True)
        return
    if not rows:
        verify(root, m)
        print("UP TO DATE AND VERIFIED:", m["source_commit"], flush=True)
        return
    backup_bytes = req["old_bytes"]
    print('APPLY PREFLIGHT: backup bytes required:', backup_bytes, 'filesystem free bytes:', shutil.disk_usage(home).free, flush=True)
    print('APPLY STAGE 1: create private backup (filesystem free space does not establish user quota)', flush=True)
    backup = Path(tempfile.mkdtemp(prefix="jyu-full-backup-", dir=home))
    print("Private backup:", backup, flush=True)
    for row in rows:
        if row["old"] is not None:
            b = stored(target(root, row["path"]))
            if b is None or sha(b) != row["old"]:
                raise ValueError("Changed during backup: " + row["path"])
            p = backup/"original"/row["path"]
            p.parent.mkdir(parents=True, exist_ok=True)
            try:
                p.write_bytes(b)
            except OSError as exc:
                raise RuntimeError('Backup write failed: ' + row['path'] + ': ' + str(exc)) from exc
            if sha(p.read_bytes()) != row["old"]:
                raise ValueError("Backup readback failed")
    (backup/"manifest.json").write_text(json.dumps({"root": str(root), "rows": rows,
           "source_commit": m["source_commit"]}, indent=2))
    if shutil.disk_usage(root).free < need:
        raise OSError("JYU web space insufficient after backup. No public replacements started.")
    attempted = []
    stage = 'public file replacement'
    try:
        print('APPLY STAGE 2: replace public files', flush=True)
        for i, row in enumerate(rows, 1):
            if i == 1 or i % 100 == 0 or i == len(rows):
                print(f'APPLY PROGRESS: {i}/{len(rows)} {row["path"]}', flush=True)
            new = material(z, row)
            if sha(new) != row["new"]:
                raise ValueError("Prepared bytes changed")
            attempted.append(row)
            try:
                atomic(root, row["path"], row["old"], new, row["mode"])
            except Exception as exc:
                raise RuntimeError('Public replacement failed: ' + row['path'] + ': ' + str(exc)) from exc
        stage = 'disk and HTTPS verification'
        print('APPLY STAGE 3: verify disk and HTTPS', flush=True)
        verify(root, m)
        (backup/"verified.txt").write_text("Verified disk and critical HTTPS endpoints\n")
    except BaseException as exc:
        print('APPLY FAILED at ' + stage + ': ' + str(exc), file=sys.stderr, flush=True)
        restore(root, backup, attempted)
        print("ROLLED BACK changed files:", backup, flush=True)
        raise
    print("PUBLISHED AND VERIFIED:", m["source_commit"], BASE, flush=True)

def remote(action, backup_name=None):
    import fcntl
    import signal
    os.umask(0o077)
    root, home = locate()
    lock = os.open(home/".jyu-full-sync.lock", os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW, 0o600)
    fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
    def interrupted(*args):
        raise InterruptedError("Interrupted")
    signal.signal(signal.SIGHUP, interrupted)
    signal.signal(signal.SIGTERM, interrupted)
    if action == "--rollback":
        if not backup_name or not re.fullmatch(r"jyu-full-backup-[a-zA-Z0-9_]+", backup_name):
            raise ValueError("Specify exact private backup directory basename")
        backup = home/backup_name
        if backup.resolve() != backup or not backup.is_dir():
            raise ValueError("Invalid backup directory")
        m = json.loads((backup/"manifest.json").read_text())
        if m["root"] != str(root):
            raise ValueError("Backup webroot mismatch")
        restore(root, backup, m["rows"])
        print("ROLLED BACK:", backup, flush=True)
        return
    report_quota()
    print("JYU server receiving package in memory", flush=True)
    data=sys.stdin.buffer.read(32*1024*1024+1)
    if len(data)>32*1024*1024:
        raise ValueError("Unexpected package size")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        m=validate(z)
        deploy(root,home,z,m,action)

def package_path():
    for path in (Path.cwd()/"site.zip", Path(__file__).resolve().with_name("site.zip"),
                 Path.home()/"Downloads"/"JYU-AME2026-Covariance"/"site.zip"):
        if path.is_file():
            return path
    raise FileNotFoundError("Run from the extracted JYU-AME2026-Covariance folder containing site.zip")

def create_patch():
    out=io.BytesIO()
    with zipfile.ZipFile(package_path()) as src,zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as dst:
        dst.writestr('manifest.json',json.dumps(dict(schema=1,base=BASE,source_commit="8b36a68d9c561b29e35f1fdfa60d2c00f949cc2a",files=EXPECTED)))
        js='js/nuclide-chart.js'
        for n,d in ORIGINAL.items():
            b=src.read("site/"+n)
            if sha(b)!=d:raise ValueError("Wrong baseline file: "+n)
            if n==js:
                lines=b.splitlines(True)
                for i,j,content in reversed(EDITS):lines[i:j]=[content]
                b=b''.join(lines)
            else:
                b=b.replace(ORIGINAL[js].encode(),EXPECTED[js].encode())
            if sha(b)!=EXPECTED[n]:raise ValueError("Patch mismatch: "+n)
            dst.writestr("site/"+n,b)
    out.seek(0)
    return out

def self_test():
    path=package_path()
    print("JYU chart margins | LOCAL read-only check",path,flush=True)
    with zipfile.ZipFile(create_patch()) as z:
        m=validate(z)
        total=sum(i.file_size for i in z.infolist())
    print("PASS",len(m["files"]),"files",total,"uncompressed bytes checked. No extraction or SSH.",flush=True)
    print("Source commit",m["source_commit"],flush=True)

def main():
    a = sys.argv[1:]
    if a in (["--self-test"],["--check-local"]):
        self_test(); return
    if len(a)>=2 and a[0]=="--remote":
        remote(a[1],a[2] if len(a)>2 else None); return
    if not a or a[0] not in ("--preview","--apply","--verify","--rollback"):
        raise ValueError("Use --preview|--apply|--verify [site.zip], or --rollback BACKUP_BASENAME")
    action=a[0]
    source=Path(__file__).read_text()
    args=["python3","-I","-u","-c",source,"--remote",action]
    ssh=["ssh","-T","-o","StrictHostKeyChecking=yes","-o","ConnectTimeout=15",
         "-o","ServerAliveInterval=20","-o","ForwardAgent=no","-o","ClearAllForwardings=yes",
         "zgexy@jalava.cc.jyu.fi"]
    if action=="--rollback":
        if len(a)!=2: raise ValueError("Specify backup basename")
        args.append(a[1])
        subprocess.run(ssh+[shlex.join(args)],stdin=subprocess.DEVNULL,check=True)
    else:
        archive=create_patch()
        with zipfile.ZipFile(archive) as z:
            m=validate(z)
        print("Local package verified:",m["source_commit"],flush=True)
        subprocess.run(ssh+[shlex.join(args)],input=archive.getvalue(),check=True)

if __name__=="__main__":
    try: main()
    except subprocess.CalledProcessError as exc:
        sys.exit("STOPPED: subprocess exit status " + str(exc.returncode) + "; see preceding server diagnostics")
    except Exception as exc:
        sys.exit("STOPPED: "+str(exc))
