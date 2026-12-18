#!/usr/bin/env python3
"""JYU incremental CoN and OES patch; preview, apply, verify and roll back via SSH."""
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

def plan(root, z, manifest):
    # Count the actual bytes that will be written, including gzip headers.
    changes = []
    for rel, digest in sorted(manifest["files"].items()):
        p = target(root, rel)
        old = stored(p)
        if old is not None and sha(old) == digest:
            continue
        data = z.read("site/" + rel)
        changes.append({"path": rel, "old": sha(old) if old is not None else None,
                        "new": sha(data), "decoded": manifest["decoded"][rel], "gzip": is_gzip(data),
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
    return z.read("site/" + row["path"])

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
                body = http_payload(blob, response.headers.get("Content-Encoding"))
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
        if b is None or sha(b) != digest:
            raise ValueError("Disk readback mismatch: " + rel)
    print("Disk verified:", len(files), "files", flush=True)
    if check_http:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda p: verify_url(p,manifest["decoded"][p]),files))
        print("HTTPS hashes verified",len(files))
        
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

    metadata=json.dumps({"root":str(root),"rows":rows,"source_commit":m["source_commit"]},indent=2).encode()
    receipt=b"Verified disk and critical HTTPS endpoints\n"
    private=req["old_bytes"]+len(metadata) if rows else 0
    peak=req["peak_extra_estimate"]
    net=req["net_allocated_estimate"]
    print("EXACT LOGICAL BYTES (excludes filesystem allocation, directories and quotas)")
    print("WEB_NET_BYTES",net,"WEB_PEAK_EXTRA_BYTES",peak)
    print("HOME_BACKUP_BYTES",private+len(receipt) if rows else 0)
    print("SHARED_PEAK_EXTRA_BYTES",private+max(peak,net+len(receipt)) if rows else 0)
    if action == "--preview":
        for row in rows:
            print(("NEW " if row["old"] is None else "UPDATE ") + row["path"], "gzip" if row["gzip"] else "plain",row["old_bytes"],"->",row["new_bytes"],flush=True)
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
    backup = Path(tempfile.mkdtemp(prefix="jyu-oes-backup-", dir=home))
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
    (backup/"manifest.json").write_bytes(metadata)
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
        if not backup_name or not re.fullmatch(r"jyu-oes-backup-[a-zA-Z0-9_]+", backup_name):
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

    files=prepare(root,sys.stdin.buffer.read(2000000))
    z,m=package(files)
    deploy(root,home,z,m,action)

PIN='495d0adee2bb659f199daf924740684bffc618fb'
PAYLOAD = 'BUILD_REQUIRED'
MATRIX='data/ame2026-covariance.bin'
def matrix_ok(data):
    import zlib
    if not data or not data.startswith(b'AMC1'): return False
    try:
        stream=zlib.decompressobj()
        raw=stream.decompress(data[4:],9000000)
        return stream.eof and not stream.unused_data and sha(raw)=='eb39dd55d097d0af40326a4498f47b81a5c8c922c148f445495cf352e1e3c84d'
    except zlib.error: return False

def download():
    url='https://raw.githubusercontent.com/gezhuang0717/gezhuang0717.github.io/'+PIN+'/static/'+MATRIX
    with urllib.request.urlopen(url,timeout=100) as r:
        return r.read(10000000)

def unpack(blob):
    if sha(blob)!=PAYLOAD: raise ValueError('changes.zip checksum failed')
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        return {k:z.read(k) for k in z.namelist()}

def prepare(root,blob,fetch=download):
    files=unpack(blob)
    for required in ['js/ame-evaluated.js','js/chain-plot.js']:
        if not target(root,required).is_file(): raise ValueError('Missing chart prerequisite '+required)
    matrix=decoded(stored(target(root,MATRIX)))
    if not matrix_ok(matrix):
        print('Fetching pinned covariance in memory')
        matrix=fetch()
        if not matrix_ok(matrix): raise ValueError('Invalid covariance')
    files[MATRIX]=matrix
    routes=['CoN_PT/'+n+'.html' for n in ('index','zh','fi','de','ja','fr')]+[p+'lab/index.html' for p in LANGS]
    for route in routes:
        raw=stored(target(root,route))
        if raw is None:
            if route=='CoN_PT/index.html':raise ValueError('Missing main chart')
            print('Absent, skipped',route)
            continue
        page=decoded(raw).decode()
        if 'data-nuclide-chart' not in page or 'ame2026.json' not in page:
            raise ValueError('Unsupported chart version '+route)
        for k,b in list(files.items()):
            if not k.startswith('js/'):continue
            pattern=r'(?P<prefix>(?:/|[="\x27])'+re.escape(k)+r')(?:\?[^"\x27\s>]*)?'
            page,count=re.subn(pattern,lambda m:m['prefix']+'?v='+sha(b),page)
            if not count and k in ('js/nuclide-chart.js','js/physics.js','js/mass-surface.js','js/mass-quantity-menu.js'):
                raise ValueError('Missing script '+k+' in '+route)
        def options(m):
            s=m[0]
            for key,label in [('la148-153','148,150–153La · JYFLTRAP 2025 · 5'),('ce151','151Ce · JYFLTRAP 2025 · 1')]:
                if key not in s:s=s[:-9]+f'<option value="{key}" data-doi="10.1103/PhysRevLett.134.042501">{label}</option></select>'
            return s
        page=re.sub(r'<select\b[^>]*\bnc-mass-published-set\b[^>]*>.*?</select>',options,page,flags=re.S)
        files[route]=page.encode()
    for rel,body in list(files.items()):
        path=target(root,rel)
        old=stored(path)
        if old is not None and decoded(old)==body:
            files[rel]=old  # retain bytes even for gzip with a different timestamp
        elif is_gzip(old) or (old is None and requires_gzip(root,path)):
            files[rel]=gzip.compress(body,compresslevel=9,mtime=0)
            if decoded(files[rel])!=body: raise ValueError('Gzip readback failed '+rel)
    print("Gzip files in scope",sum(is_gzip(b) for b in files.values()))
    return files

def is_gzip(data):
    return bool(data and data.startswith(b'\x1f\x8b'))

def decoded(data):
    return http_payload(data,'gzip') if is_gzip(data) else data

def requires_gzip(root,path):
    # For newly created files honor unconditional Apache AddEncoding mappings only.
    active=False
    for folder in [root]+[root.joinpath(*path.relative_to(root).parts[:i]) for i in range(1,len(path.relative_to(root).parts))]:
        conf=folder/'.htaccess'
        if conf.is_symlink() or not conf.is_file():continue
        depth=0
        for line in conf.read_text(errors='replace').lower().splitlines():
            line=line.split('#')[0].strip()
            if line.startswith('</'):depth=max(0,depth-1)
            elif line.startswith('<'):depth+=1
            if depth:continue
            bits=line.split()
            if not bits:continue
            if bits[0]=='addencoding' and len(bits)>=3 and path.suffix[1:] in [x.lstrip('.') for x in bits[2:]]:active=bits[1] in ('gzip','x-gzip')
            if bits[0]=='removeencoding' and path.suffix[1:] in [x.lstrip('.') for x in bits[1:]]:active=False
    return active

def package(files):
    class Source:
        def read(self,name):return files[name[5:]]
    return Source(),dict(files={k:sha(v) for k,v in files.items()},source_commit=PIN,decoded={k:sha(decoded(v)) for k,v in files.items()})

def main():
    a=sys.argv[1:]
    if a and a[0]=='--remote':
        if a[1] not in ('--preview','--apply','--verify','--rollback'):raise ValueError('action')
        return remote(a[1],a[2] if len(a)>2 else None)
    if a==['--test']:
        from test_patch import run
        return run()
    if not (a in (['--preview'],['--apply'],['--verify']) or len(a)==2 and a[0]=='--rollback'):
        sys.exit('Use --test, --preview, --apply, --verify or --rollback BACKUP_BASENAME')
    source=Path(__file__).read_text()
    blob=Path(__file__).with_name('changes.zip').read_bytes()
    unpack(blob)
    args=['python3','-I','-u','-c',source,'--remote']+a
    ssh=['ssh','-T','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=15','-o','ServerAliveInterval=20','-o','ForwardAgent=no','-o','ClearAllForwardings=yes','zgexy@jalava.cc.jyu.fi']
    result=subprocess.run(ssh+[shlex.join(args)],input=blob if a[0]!='--rollback' else b'')
    if result.returncode:sys.exit('JYU '+a[0]+' stopped. See the server message above. Exit '+str(result.returncode))
if __name__=='__main__':
    try: main()
    except Exception as exc: sys.exit('STOPPED: '+str(exc))
