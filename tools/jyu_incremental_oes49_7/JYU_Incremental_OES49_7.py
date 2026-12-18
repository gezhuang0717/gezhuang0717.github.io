#!/usr/bin/env python3
"""JYU OES49.7 targeted incremental updater. Single Python file; no site ZIP."""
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


PIN="18875eb838b81d6112536df3418ea62a62d936f2"
ASSETS={"css/nuclear-3d-studio.css":["3a909476fa4692e606865d94cae944674fc2d84c",15059],"data/ame2026-covariance.bin":["46c66a0f55a9ceab81c9fc4559a22ae4bccb797a",7558646],"data/ame2026-mass-full.txt":["c193f90f0fc2d2a777adfb4bab6a03747721d9f1",494518],"data/ame2026-mass-rounded.txt":["7014a722b8fd379c80cc8a2ab2a9bd8fade7ab29",444963],"data/ame2026-reactions.json":["a23b4dacf16b29dba45a87fb91e9982c54d2d012",9794328],"data/ame2026-source-manifest.json":["248ddf553a526c05faad1f57af9f99bfdbc184a9",2176],"data/ame2026.json":["63b7ca792f4098c0f1d4b713d44f7b1b8bf499a5",127032],"data/examples/nudat3/AME2026_Q_EC_proton.csv":["fecae3d20aafd3a25d01c82b378dac9f73428c1c",547409],"data/examples/nudat3/AME2026_Q_EC_proton.txt":["e419f0f16e041ce283dd31504c99efc9e8d89519",547409],"data/examples/nudat3/AME2026_Q_alpha.csv":["acf29642853491198cc32b8cbc02f4d3abef9c65",595313],"data/examples/nudat3/AME2026_Q_alpha.txt":["9acd0f6f206a5dab7cf858eda1f98b49e9016338",595313],"data/examples/nudat3/AME2026_Q_beta_minus.csv":["f7c6c9ccd81806ba579cd98b8f8aabb9e9f01ad6",574933],"data/examples/nudat3/AME2026_Q_beta_minus.txt":["2f1b51e015072037c87a703896488cd929395731",574933],"data/examples/nudat3/AME2026_Q_beta_minus_1n.csv":["4ae0054c9525c6be5bd8aae03dbc271ee01aaf9f",562002],"data/examples/nudat3/AME2026_Q_beta_minus_1n.txt":["d46d9c46af425f4301ce2b2afda8719b95339bbf",562002],"data/examples/nudat3/AME2026_Q_beta_plus.csv":["049087fe4add10d02fe929b1905affa526a93a25",1020555],"data/examples/nudat3/AME2026_Q_beta_plus.txt":["abdf254503cf346f6d0ef6294b4bd1968b5c61dc",1020555],"data/examples/nudat3/AME2026_Q_d_alpha.csv":["57ce990ad9311a7654b487004990098b06afd07f",609560],"data/examples/nudat3/AME2026_Q_d_alpha.txt":["dd24d67b0252bcfe7acfd143f16279192799e2ee",609560],"data/examples/nudat3/AME2026_Q_double_EC.csv":["c2e9b9e4b25df119b26bfad7a32713972406ac24",665063],"data/examples/nudat3/AME2026_Q_double_EC.txt":["4d668980b6c07ab056a38593a0809b5a6517b1f8",665063],"data/examples/nudat3/AME2026_Q_double_beta_minus.csv":["32bb968d931e7a5854cb1acad261627efbd9cef9",530818],"data/examples/nudat3/AME2026_Q_double_beta_minus.txt":["24c28a7ef6a34fe4b85d20e892414a60369d393f",530818],"data/examples/nudat3/AME2026_Q_electron_capture.csv":["8d42271ca558311908d5ed12bd84aa83c1dd944f",721791],"data/examples/nudat3/AME2026_Q_electron_capture.txt":["46c67e0c75cc5e236716c70d23131d3281c3a76e",721791],"data/examples/nudat3/AME2026_Q_n_alpha.csv":["e5510471208536b86ec6786f9c349f4cdb16ad07",583143],"data/examples/nudat3/AME2026_Q_n_alpha.txt":["3929c3734b4ec2cadd5cd0fe1d6c5cd4f8c4a926",583143],"data/examples/nudat3/AME2026_Q_p_alpha.csv":["f037b741226d2987670b8150368f813704fd2cc9",601557],"data/examples/nudat3/AME2026_Q_p_alpha.txt":["ed05dbcd5ec51e279aaa935c6f1d9e1603eb1a16",601557],"data/examples/nudat3/AME2026_Q_quadruple_beta_minus.csv":["36107c0be9c80eb4e1e5bfe28031b173789a87a4",433038],"data/examples/nudat3/AME2026_Q_quadruple_beta_minus.txt":["80e5cfeda87b9fe033684accb26dbfff19fa5791",433038],"data/examples/nudat3/AME2026_S2n_scientific_example.csv":["409dac6b54372b5844275dbf63651d1bcd70328b",390175],"data/examples/nudat3/AME2026_S2n_scientific_example.txt":["ad72363f3fbf4912f36b8d1f258939e5bf979c0b",390175],"data/examples/nudat3/AME2026_binding_energy_per_nucleon.csv":["ec9c99a6296ccc71d3bd9166ab6006dbe8edafef",644105],"data/examples/nudat3/AME2026_binding_energy_per_nucleon.txt":["586e101ccecfe46bc47133779db8cdf43a4c94a7",644105],"data/examples/nudat3/AME2026_dVpn_94Ag_region.csv":["f76b3748dcd05717c6317a17c289a16bdc2c5e54",182007],"data/examples/nudat3/AME2026_dVpn_94Ag_region.txt":["eabfb364768f3a0e71354404000e856c40b229e6",182007],"data/examples/nudat3/AME2026_derived_BE.csv":["5d5dd539b1654371fdbbe1b0cf1e540961a31783",61999],"data/examples/nudat3/AME2026_derived_BE.txt":["c5d42ce44eedd3ad521b2103b519a4493690d2e2",61999],"data/examples/nudat3/AME2026_derived_D1nS1n.csv":["308fbeaa2564fa769d4196ef83834cd053bff546",60204],"data/examples/nudat3/AME2026_derived_D1nS1n.txt":["c57f6fb3000384a066457711fb9bc3c6a6ba38b5",60204],"data/examples/nudat3/AME2026_derived_D1nS2n.csv":["f00563b6fdec48be6bea8fb0a52b46c922308c6b",66473],"data/examples/nudat3/AME2026_derived_D1nS2n.txt":["38a8cef91d55f41df98c0e18489b86205a2dcdc5",66473],"data/examples/nudat3/AME2026_derived_D1pS1n.csv":["2d8d7a5000e9f58c0ba6b2a85ef280c2b4759cd0",64267],"data/examples/nudat3/AME2026_derived_D1pS1n.txt":["4169bef82f9dfb8ebb458b444e525e10390a7f64",64267],"data/examples/nudat3/AME2026_derived_D1pS1p.csv":["c26f5818b982f1b3c9baf1dba807227988d4f8cc",59195],"data/examples/nudat3/AME2026_derived_D1pS1p.txt":["bedbf566d786af02af76cdabe7e07573b7f030b0",59195],"data/examples/nudat3/AME2026_derived_D1pS2n.csv":["b3f244b71351efdb72839e14a0e0cec17aefb2a9",66279],"data/examples/nudat3/AME2026_derived_D1pS2n.txt":["7244bdc6f6fa1dfc5db7e0d7a7f7453bef20915f",66279],"data/examples/nudat3/AME2026_derived_D1pS2p.csv":["69b1d937cf0b6c47a3c720ec2ab5a31640d1b1bf",60409],"data/examples/nudat3/AME2026_derived_D1pS2p.txt":["4cd331d1be33fad87b85ad3ca4adc0c9a3a26bc8",60409],"data/examples/nudat3/AME2026_derived_D2pS1n.csv":["e96c76d731d36912639498a5c5ea600942d9173e",61044],"data/examples/nudat3/AME2026_derived_D2pS1n.txt":["36a284a6a10675f4cd492a38e8e62baea09afdb2",61044],"data/examples/nudat3/AME2026_derived_D2pS2n.csv":["d4fb839e7176247ca62c1e08b50e426f4cb96b07",61965],"data/examples/nudat3/AME2026_derived_D2pS2n.txt":["fd01d5cf91e2ed852bf954e15425e95e7d2884d8",61965],"data/examples/nudat3/AME2026_derived_Gplus.csv":["30232638e9acc1558e4fc74a1a8db078a3ffed83",56410],"data/examples/nudat3/AME2026_derived_Gplus.txt":["fd76c13f9f9465a614c91c42b3d3843ed6c3db71",56410],"data/examples/nudat3/AME2026_derived_Gsym.csv":["b1554b21aba9a630d858bae90e2802c38e30a8b8",62346],"data/examples/nudat3/AME2026_derived_Gsym.txt":["7fb3f476169e49b9c7ab3ab5507eaaa2052ce4d2",62346],"data/examples/nudat3/AME2026_derived_atomic.csv":["1948742d6ff83102d9ff7aeba1e79d97709ec875",61655],"data/examples/nudat3/AME2026_derived_atomic.txt":["9ce9132502117dee3f0a26e82ca033652affc7ae",61655],"data/examples/nudat3/AME2026_derived_d2n.csv":["384945ced6fd33cb3eec1d9694e7e7286e705a5c",56067],"data/examples/nudat3/AME2026_derived_d2n.txt":["d5b97a7f77dac4711a8f417a2a0081d9c7d9d3b4",56067],"data/examples/nudat3/AME2026_derived_d2p.csv":["c99d0668499813efb1e00dd6f76c9d2538cd4c56",53299],"data/examples/nudat3/AME2026_derived_d2p.txt":["28c7c14e62a5dc057df7d1b8b503034d78aa917b",53299],"data/examples/nudat3/AME2026_derived_d3n.csv":["d5202731d772c3c39719ae2cb24a6e545e082686",59612],"data/examples/nudat3/AME2026_derived_d3n.txt":["a46b6ca32efdd9f729aba6306f3bca7c38b1d55e",59612],"data/examples/nudat3/AME2026_derived_d3p.csv":["da37187e7643407a8f24ac0d2a336c7fec33d8f4",58633],"data/examples/nudat3/AME2026_derived_d3p.txt":["cdae507aa477f0146f6ff525b07a428d07c104f5",58633],"data/examples/nudat3/AME2026_derived_d5n.csv":["90ff3f0c645410667fcd4d9a1057c1ec84723e75",71547],"data/examples/nudat3/AME2026_derived_d5n.txt":["af18e36f71cbc4529dfc1e7d2c803526a34da519",71547],"data/examples/nudat3/AME2026_derived_d5p.csv":["6eac310eac9a4f0984d4676e19952f2d6f40c615",67851],"data/examples/nudat3/AME2026_derived_d5p.txt":["c35c84afbe7c63d3526d2162d607bb369eb11f4c",67851],"data/examples/nudat3/AME2026_derived_q2bp.csv":["47cd92daa7e135d53b9b4dabe32837b7410879f8",73378],"data/examples/nudat3/AME2026_derived_q2bp.txt":["7ffc99f2446e60923a084b75fe728aeb053b6b50",73378],"data/examples/nudat3/AME2026_derived_qecbp.csv":["b5edbdece060ad7805d6dc993456848b65f27f1d",73840],"data/examples/nudat3/AME2026_derived_qecbp.txt":["ca3bc59660362132e37cd45bcdec37cde55d3631",73840],"data/examples/nudat3/AME2026_derived_wig.csv":["d3f35fbf707f11f0948dcd7c79016a57298e8b26",94803],"data/examples/nudat3/AME2026_derived_wig.txt":["74e9a9e3692a60835edc97bca63116b8e0d153b3",94803],"data/examples/nudat3/AME2026_full_evaluated_columns.csv":["1233ce621ea8dc37f01c763ef0679dda98048ea9",1756447],"data/examples/nudat3/AME2026_full_evaluated_columns.txt":["bd6a3770f492d741a4004ea9d99a81bd13bca9c5",1756435],"data/examples/nudat3/AME2026_ground_state_mass_excess.csv":["0118a65871b3eaaee78110f06eeb3362881e815e",618650],"data/examples/nudat3/AME2026_ground_state_mass_excess.txt":["b9070999face8cbfd187c5c8937d8947eacbf990",618650],"data/examples/nudat3/AME2026_neutron_separation_energy.csv":["8ca8e16e1c3ab5dc5becdce4deaacff6125be0ac",598434],"data/examples/nudat3/AME2026_neutron_separation_energy.txt":["31493ef662441080d37351503675639231786c00",598434],"data/examples/nudat3/AME2026_proton_separation_energy.csv":["59ca07c0dec427d99d27cb22cb85301fcef29b7e",587939],"data/examples/nudat3/AME2026_proton_separation_energy.txt":["331de27165091f5aae9efc463c4794fedd2c8ed7",587939],"data/examples/nudat3/AME2026_rounded_mass_columns.csv":["9d54ee7d7391b58aff3168571ec547cba135316e",776248],"data/examples/nudat3/AME2026_rounded_mass_columns.txt":["8aee9b5bbd4bb93655d15fc4f5807e92d1c6a074",776248],"data/examples/nudat3/AME2026_two_proton_separation_energy.csv":["f6ef9d0605f69f1f78451831ecbe9b97980245ae",564096],"data/examples/nudat3/AME2026_two_proton_separation_energy.txt":["99bb6ff4777ae3bedbe683ecd1fe35d05e3618f4",564096],"data/examples/nudat3/JYFLTRAP_2021_2026_mass_excess.csv":["73d95fbd5f2d4be3efeefc3404d59aacb5e672a0",22296],"data/examples/nudat3/JYFLTRAP_2021_2026_scope.csv":["7262cc2de170a5de3540e3648f8a8531202ec8e1",20612],"data/examples/nudat3/Li6_11_AMe2026_halo_charge_radii.csv":["42f1db3bb5a80634b4776a77a7774dcdf2f4a00e",2969],"data/examples/nudat3/Li6_11_AMe2026_halo_charge_radii.txt":["e3aef03277933eb5992036af42dbcd2fc6b12e05",2969],"data/examples/nudat3/Literature_94Ag_dVpn_ft_2026.csv":["86b01389941e09d2d10cda529ee6a36d183f248f",181359],"data/examples/nudat3/Literature_94Ag_dVpn_ft_2026.txt":["704268d36e7415dcdc174f373445e87343af9ea3",181359],"data/examples/nudat3/Literature_E2plus_NuDat3_78Ni_2019.csv":["650218d5a0a57104c11dcf98ade57d60893a3ee5",88127],"data/examples/nudat3/LiveChart_ground_state_charge_radius.csv":["92a0f2ae64c0b400855eecb0a114633d6c6a1621",162180],"data/examples/nudat3/LiveChart_ground_state_charge_radius.txt":["beaec13d59c4c75784d7f009752bdfb8d3b65723",162180],"data/examples/nudat3/LiveChart_ground_state_magnetic_moment.csv":["a969f85de5983a0039e595119e68484677a7a1e7",163011],"data/examples/nudat3/LiveChart_ground_state_magnetic_moment.txt":["63291b54daa03c557b06c649fa07b5467ccee1b5",163011],"data/examples/nudat3/NUBASE2026_all_state_columns.csv":["9ac3e73cce8a7c35abdebf87c1e6be584b64f35e",2668956],"data/examples/nudat3/NUBASE2026_all_state_columns.txt":["a915e3c93b388eee6ef09d49ab4406b81325233f",2668042],"data/examples/nudat3/NUBASE2026_branch_records.csv":["c8e487e2570c9b2437aff37f9818eccb9197feb7",1631259],"data/examples/nudat3/NUBASE2026_branch_records.txt":["38202c07cddf33e885ac1e0f6d9fbcddd375d1b1",1631237],"data/examples/nudat3/NUBASE2026_first_long_lived_isomer.csv":["d09691609992a07ea07c4ba5a2f8b9c63de825a8",208121],"data/examples/nudat3/NUBASE2026_first_long_lived_isomer.txt":["8637aa0f9e63eea15092d8ec1425766695e26081",208091],"data/examples/nudat3/NUBASE2026_ground_state_half_life.csv":["99be7dc71aa2292ee29a00a5182d44346b7d99f6",718939],"data/examples/nudat3/NUBASE2026_ground_state_half_life.txt":["4e8e14f24692eaed804e6a28dacbbd32ac724407",718867],"data/examples/nudat3/NuDat3_E2plus_first.csv":["1e8bf74c0d82301ab89d54d997995a797b5bf9d4",38617],"data/examples/nudat3/README.txt":["33ee72eff6132c637e1599ad4c9e794fb9b6e1e6",3567],"data/examples/nudat3/Synthetic_MRTOF_arbitrary_axes.csv":["bc1308a396d5d8837f673991f1e2d4003f241039",1308],"data/examples/nudat3/Synthetic_MRTOF_arbitrary_axes.txt":["4b13f654e9b726589956f243ebe5ca4e3a5d2658",1308],"data/examples/nudat3/Tutorial_RN_OES_diagonal.csv":["a256d1a28429b206c24dda5676a6c551e1a59f08",69430],"data/examples/nudat3/Tutorial_RN_OES_diagonal.txt":["a59f0caeb5fb797e01d45b62acb711e516cefd37",69128],"data/examples/nudat3/Tutorial_RN_diagonal.csv":["ce2f79e8970cf22bb708bfa1e4347eccf45c4d4b",68201],"data/examples/nudat3/Tutorial_RN_diagonal.txt":["d409fd2b8bc94caf94d03a16a7f3a25069c9934b",67899],"data/examples/nudat3/UserScenario_100Sn_S2n.csv":["b1dabc19076ff7b76eb7ab5777a73c2995b83495",65603],"data/examples/nudat3/UserScenario_100Sn_S2n.txt":["b4a7f7b20313ae01e7b49c9d00ae1b8f323e6870",65603],"data/examples/nudat3/UserScenario_94mAg_Ex.csv":["1887bff58e6b680eb88a692d2666621b0227300f",34374],"data/examples/nudat3/UserScenario_94mAg_Ex.txt":["14967b33b14c1c139ec5ec78d3d3acedb32c67d8",34370],"data/examples/nudat3/catalogue.csv":["10c66aaaaa42cb933f863da1f37507795af6cbca",29413],"data/examples/nudat3/catalogue.txt":["464b157d40b367fbe6f14259aee106795fc89a86",29353],"data/examples/nudat3/example-guides.json":["71ef9b46a6754e735d69eb9a3e71cae4640a3a84",108172],"data/examples/nudat3/mass-filter-recipes.json":["9ef793e3fd0a86cd4d2e45a7940c4109e93e25ab",20874],"data/examples/nudat3/primary-evaluated-manifest.json":["9cf62a63594a8a26517021900b3f18031995c88b",11051],"data/examples/nudat3/scientific-presets.json":["85e3a7c7b2ac526eec938831ac55e0408a9034e4",107664],"data/examples/published-mass-inputs/ag95-97.csv":["5e205f8a7a0637ec2f088b9ed21bd6bf2a5e30dd",1925],"data/examples/published-mass-inputs/br84.csv":["a72f574df31c48357ed9a40f51c9a334937e4911",908],"data/examples/published-mass-inputs/ce151.csv":["1a20bc3e194f65a12b3342f1e8fe9cb7d9121186",527],"data/examples/published-mass-inputs/cu76.csv":["b4d757909561f32a1aba47373385dc55eb0df895",1021],"data/examples/published-mass-inputs/la148-153.csv":["5c9a93e77aa655041b507e35e63e88bb49082f77",1774],"data/examples/published-mass-inputs/pd115.csv":["574663123335febfd0ba36c8ec72e29aa1589fbb",913],"data/examples/published-mass-inputs/tc104-106.csv":["9290e72423c92946ae8bfd13f8eef463e3e5abfc",1209],"data/examples/reproducibility/mass_filters.html":["13a5ffae935c76891c66a279d0f8b0d8108c5b7c",55010],"data/examples/reproducibility/mass_filters.txt":["a419ff116bbff8e4022a528200e255fe555f3534",12275],"data/examples/shell-workspace/README.txt":["95a34e16219d12a8b23c9281cd4e6e975e79fa71",850],"data/examples/shell-workspace/coordinates_calcium_N28_N36.csv":["2a170b2a1be5e978216f264253185635e917a860",58],"data/examples/shell-workspace/coordinates_calcium_N28_N36.txt":["25e3b6a06ca54c0b188cd7e8393decbb5a1d1e80",58],"data/examples/shell-workspace/coordinates_doubly_magic_nearby.csv":["a559a7e48129655ab047721893ca1a89cf6f8c8b",39],"data/examples/shell-workspace/coordinates_doubly_magic_nearby.txt":["90aa4b9a485355e5def489cc7c7aef7868cc095e",39],"data/examples/shell-workspace/coordinates_heavy_beyond_reference.csv":["e03e908203598338c06ff7c16cb91e05b8bddfd6",34],"data/examples/shell-workspace/coordinates_heavy_beyond_reference.txt":["8354710a3901d515dad7350be8fa1b31f5da182a",34],"data/examples/shell-workspace/coordinates_mid_shell_boundary.csv":["3035d2976a86d9a78f32382b4cfdfe417d28949b",33],"data/examples/shell-workspace/coordinates_mid_shell_boundary.txt":["d12e85ff316978d55ca09985e5073ee7a6b35648",33],"data/examples/shell-workspace/policy_Z40_N40.csv":["ca58f86c3b61b9db5cfa426c343bb55dd461ea88",85],"data/examples/shell-workspace/policy_Z40_N40.txt":["f88cb00ea091159bb26fe3a73af0493f21c78c55",85],"data/examples/shell-workspace/policy_Z64_N64.csv":["c3cc60369c84950656b29e57ba684411cc90cb27",85],"data/examples/shell-workspace/policy_Z64_N64.txt":["1e8bc26e0cd2cada7650aa7ac61f77418be25bc9",85],"data/examples/shell-workspace/policy_calcium_N32_N34.csv":["ddb8b0aced567a73c59c09beefc5e64fc1647114",85],"data/examples/shell-workspace/policy_calcium_N32_N34.txt":["d574dc975dfc7e1a6baeb7fb2448823f1c8f09f1",85],"data/examples/shell-workspace/policy_heavy_Z100_N184.csv":["b5fe32af4110d414d51480885f093a07817615cb",87],"data/examples/shell-workspace/policy_heavy_Z100_N184.txt":["f4d99443413e72fb060cf6d690910cc539418275",87],"data/examples/shell-workspace/policy_light_Z14_N16.csv":["a50591e616b95e855f2e13dbe937cf63d6ec2f7d",85],"data/examples/shell-workspace/policy_light_Z14_N16.txt":["0d648bb8ad56d8a5f8d822598e8b786fe39755e7",85],"data/examples/shell-workspace/policy_standard.csv":["8da75e69a64ae31ce6461c0e6fceee90bf509e3b",75],"data/examples/shell-workspace/policy_standard.txt":["a59a5175f2eafb3bdf6221ac6946d8f451234797",75],"data/examples/shell-workspace/recipes/Ca_N34_family.csv":["3883bad4ca33982f3d82c2509196e051dc9d635b",226],"data/examples/shell-workspace/recipes/Ca_N34_family.txt":["2aabaf1ca955192e4e5528603f0e41f6f7f5271e",226],"data/examples/shell-workspace/recipes/Ca_N34_folded.csv":["cd43469d6fc209884778595720331749786945ff",219],"data/examples/shell-workspace/recipes/Ca_N34_folded.txt":["490bbd3e00af638d4c387858e00f43c34208edb6",219],"data/examples/shell-workspace/recipes/N184_geometry.csv":["6665158691e1245759cce7ae7c409350d061ccd3",229],"data/examples/shell-workspace/recipes/N184_geometry.txt":["820445034d2517a4e9426a3b456e3ebbe7d5a530",229],"data/examples/shell-workspace/recipes/N82_RN_OES_ee.csv":["9754a2c55cc006a5b0b4764865bd93e46e5b990c",217],"data/examples/shell-workspace/recipes/N82_RN_OES_ee.txt":["aa8e70768e748ec6402a5d773a6dd010b3121f8b",217],"data/examples/shell-workspace/recipes/Ni_N50_surface.csv":["3ed3d5ae13878a27c6273633b6d537bf0474769e",216],"data/examples/shell-workspace/recipes/Ni_N50_surface.txt":["8dea0312ce9a2ceba6cdfd1616a2f4b77aa663a7",216],"data/examples/shell-workspace/recipes/Pb_N126_projections.csv":["cf7a57bd2f932f65a4de1ae955c6615e2220183f",219],"data/examples/shell-workspace/recipes/Pb_N126_projections.txt":["33ee02c7d83f96aa727d1d3568a65efc19d089ef",219],"data/examples/shell-workspace/recipes/Sn_N82_band.csv":["d7542771b89d950816981edd2b4ce5c4349dceca",219],"data/examples/shell-workspace/recipes/Sn_N82_band.txt":["f05bb78de2fba57059fbad0afbba195233402360",219],"data/examples/shell-workspace/recipes/Z50_isotones.csv":["0be90085516665cbd2bece0f6af0f0e81540b121",220],"data/examples/shell-workspace/recipes/Z50_isotones.txt":["d976dd376d1dd0d2614d03bb23f7432d367b1006",220],"data/jyfltrap-2021-2026/provenance.txt":["8c5e66a49cb872f0c7de0c5c2a76aa39b1515b23",1044],"data/nubase2026.json":["d1e7b26ed31976ae07dd3efe6b4407b0d068526b",432720],"data/nuclear-references2026-reviewed.json":["67e723ac4e92fe3d6b9307a5cb17016cd19ee9e8",5436],"data/nuclear-states2026.json":["199c5e10928fa0d9ea370a2ca8f1964423c7b4d3",6715599],"js/ame-display-precision.js":["8725d7c04c1f0d3da6b785d473c1c142a47ba27a",8113],"js/ame-evaluated.js":["8d30471bec5b1eeb1a0108d98aa78787a53d4ea6",3528],"js/chain-plot.js":["f4a878ab53c9f07312f9f54f67fa18797bc9abbf",13088],"js/chart-classes.js":["e036f80cd973921a494ab1c79b3fc047220e4d49",7041],"js/chart-export.js":["a7b07e451153a7476fd0c83f53d5f9922f5ca2ec",3817],"js/chart-stats.js":["2822a231be8d48a6aa432a7403e255f8a8c9a2b0",4379],"js/chart-typed-data.js":["5729f52b898bbd4dbc5652d9c215ec3585f7475f",11210],"js/chart-user-data.js":["625b141988b082fed06b2226196933714c2cd51d",13053],"js/chart-workspace.js":["979270d4b0cdd9c770700735e469b2acc7984e5e",27175],"js/decimal-controls.js":["352bb18812c272ab89af6c35b3ee8989d0a10d0e",5480],"js/figure-style.js":["3f3d32dffcd345495e5719884ce275ab9d298469",20303],"js/glossary.js":["51969933b7a54a1c6fd759dce2a1e0132f139008",7628],"js/independent-panels.js":["ec687b2fc079e10df51ff28db0416a329f3f6ce7",5293],"js/mass-quantity-menu.js":["1c541f5025c8b2c12840d0d1f7b3495336a72b79",1978],"js/mass-surface.js":["944b26dcb1d1bc86ebc177c5b201947d3a009a0b",34569],"js/measured-masses-ui.js":["e161dc3dd699ef0c4f1fdf45ee7c946755eac9d0",23557],"js/measured-masses.js":["4f2d035176e02b8028769e8e846a1549ae478b49",9689],"js/nuclear-3d-core.js":["d936890e2fb46ce177fbd9487693112209049e7e",95416],"js/nuclear-3d-render.js":["4b1ae53437414f8be01c54047b72eceb670043b6",98519],"js/nuclear-3d-ui.js":["91ff462e26d6ca3958b35d0c5bcbd1e316aa4d29",425675],"js/nuclear-card-expansion.js":["a09cc7f16a7f816373b70621730b5df3525fd5cf",5032],"js/nuclear-reference-evidence.js":["15ece7af6c829ca6396af46d0a1277b3646ef473",52239],"js/nuclear-studio-workspace.js":["a5357a2f95ad0b306542d37a665ea12e5f9df604",38040],"js/nuclide-chart.js":["3a54c0aad5544b2b186f11747a18224d7228463a",355273],"js/periodic-table-core.js":["3df8a9e2ca189307150c072bd2677799859a7415",32306],"js/periodic-table.js":["70b1ff722b54830400fdd5b44a076aa7ff3b77f4",181000],"js/physics.js":["4c61da97b3ac7f0077ab523875f35b2099cc2585",36958],"js/zg-export.js":["4d1f5aad3f75db81ad21de96b93cdb370419f526",10251],"js/zg-ui.js":["3ae245a6d5f6168bce6c201dd232a885a41c889a",15007],"oes/figures.html":["3d695818f29aeebd1dcb23663bc61ffa2aa981e2",4278],"oes/index.html":["ede4cd769953f175eb1ea4f4fda5eba678eef062",4001],"oes/lab.js":["4830627c26a00e8a1229f5546eb0aa856c349cdb",23483],"oes/ld.html":["2235d65109e3374f2848099b8a2d312aacfd75c8",9542],"oes/ld.js":["4b62ffa01a97279e56ac21b2383bb45c2bb7ba1c",11133],"oes/manuscript/EN/figures/LD_cov.pdf":["13d5c8d64aa2e6b88121da753b23b8b51eeb0705",28679],"oes/manuscript/EN/figures/LD_cov.png":["3ef03c198e9bd3ef959820441e2fff141a7a597d",139436],"oes/manuscript/EN/figures/endpoint.pdf":["f53e47d11ea9be70f0cc2ba106053bf2fab7cea8",25828],"oes/manuscript/EN/figures/endpoint.png":["149e618b507e009320700b75337e1f57d3a760f0",224549],"oes/manuscript/EN/figures/fig1_kernels.pdf":["edd092a509b28ff88189916231307057772f8452",29376],"oes/manuscript/EN/figures/fig1_kernels.png":["478f461d708582629f0fdc3d020d8b9105637de2",151553],"oes/manuscript/EN/figures/fig2_maps_neutron.pdf":["cc3dbebb7a0368f95c57e2a534b5f47c73c31ee7",69969],"oes/manuscript/EN/figures/fig2_maps_neutron.png":["3b89621b5b46b7d3e33468fe1f120651e3f6790f",267513],"oes/manuscript/EN/figures/figB_comparison.pdf":["a7d9dc21b0d8122d84b4038f1110d1e1931cee3a",35513],"oes/manuscript/EN/figures/figB_comparison.png":["f426a96b7dec11b3f268ff981a83f4f06d7a4f4b",228235],"oes/manuscript/EN/figures/figC_chains.pdf":["ac94bc13b8a0c1bbe71786920bc56d88aa864925",84673],"oes/manuscript/EN/figures/figC_chains.png":["9f119c883657336b4dba2f2417b53497eb5b6fce",749716],"oes/manuscript/EN/figures/figC_models.pdf":["00ddfeda9f046b939ca1f00690d62335fb93eda4",36877],"oes/manuscript/EN/figures/figC_models.png":["07ce176a5c4b7f250050566d277a6a1b43a9e9b6",509793],"oes/manuscript/EN/figures/figD6_closures.pdf":["581833299aa328657b5f9c311073a53f0e2b399c",40400],"oes/manuscript/EN/figures/figD6_closures.png":["de4aa3d67cd1492dc3a0b5c35466e60d1652f542",282679],"oes/manuscript/EN/figures/figE6_parity.pdf":["5d9c4b6aa0ada6c04aef58606fcfaab900ac1b84",31370],"oes/manuscript/EN/figures/figE6_parity.png":["952a536a02dc93d95a83478b78269152a7e18a2b",287370],"oes/manuscript/EN/figures/figF6_pn.pdf":["2a12af5b2219cc6d27ea2d82dbb45787e8ad37d6",53665],"oes/manuscript/EN/figures/figF6_pn.png":["e1d79cbe7dfae5a54c62ba03641e4b8eff723484",159844],"oes/manuscript/EN/figures/figG6_odd_proton.pdf":["de260fe569ab45671436f0c9356514506b17ea88",50471],"oes/manuscript/EN/figures/figG6_odd_proton.png":["f97d8f42f82b21b783a85628546d2f2d7b1c8e6a",474663],"oes/manuscript/EN/figures/figI6_screen.pdf":["e3c5bfed013421ee3c620720452826a74290bfc4",27575],"oes/manuscript/EN/figures/figI6_screen.png":["29b9326278e43c20c88872a99e8982f63ca10fe7",156965],"oes/manuscript/EN/figures/figJ7_recent.pdf":["d77a8655b0c053b630adaf2d8453fc12f4e3cc29",47286],"oes/manuscript/EN/figures/figJ7_recent.png":["8c4cb7dd70ccd93696796875051cc1ed98a7b4a3",465247],"oes/manuscript/ZH/figures/LD_cov.pdf":["4ac8417e838b1616ad7591841441c1b22453f9d5",42228],"oes/manuscript/ZH/figures/LD_cov.png":["42365ae07e9ef6429bf2949434ca7944d5c3ba30",142955],"oes/manuscript/ZH/figures/endpoint.pdf":["0af80ded6f71d6c91a5d612dc6fa44548e00eeab",32097],"oes/manuscript/ZH/figures/endpoint.png":["237a01a83f374a020d37bb7a59c5e6042fd6aaa1",221146],"oes/manuscript/ZH/figures/fig1_kernels.pdf":["3169e7e0e5d986ef7c7aa838cc4799cf39a77b29",27711],"oes/manuscript/ZH/figures/fig1_kernels.png":["9808c08eae48eaa83d4647c8f75d5141a901a73b",153234],"oes/manuscript/ZH/figures/fig2_maps_neutron.pdf":["81cb28e86cdc07f88f01b144d600d394b5d89734",78138],"oes/manuscript/ZH/figures/fig2_maps_neutron.png":["279a92941eed7e2fc556f280b417871198ebd481",278058],"oes/manuscript/ZH/figures/figB_comparison.pdf":["a7e5d43132e4c021769303f0f480c24426d29460",42115],"oes/manuscript/ZH/figures/figB_comparison.png":["6c7d064616fc1e5e9ba1ea0f3af875283e17394e",229502],"oes/manuscript/ZH/figures/figC_chains.pdf":["51f2ee1241533ddd57365773aef5f25bb43bb94d",81598],"oes/manuscript/ZH/figures/figC_chains.png":["a76c542847c497ef30804bb5b291eb3f69d627af",762294],"oes/manuscript/ZH/figures/figC_models.pdf":["60ea46aed52940c3dabae053b5ec0a869e5d20a8",33849],"oes/manuscript/ZH/figures/figC_models.png":["d6c7b368fdfa1b3918499acf8eb0be00042d3388",521443],"oes/manuscript/ZH/figures/figD6_closures.pdf":["6774dcae3517a76943fbf758a628d8c3f0d0ec1e",40006],"oes/manuscript/ZH/figures/figD6_closures.png":["af0154f13844344af7d5b3399bcf06ad823452b1",277099],"oes/manuscript/ZH/figures/figE6_parity.pdf":["574ff8bf08224bf1390c4c513ddcd424d745604a",40451],"oes/manuscript/ZH/figures/figE6_parity.png":["d29a4d6900e389e3b5d8a1905073b692e5264ac9",287565],"oes/manuscript/ZH/figures/figF6_pn.pdf":["cfb8b1b20d52632797575d4cad74f678a0a8e1b4",64377],"oes/manuscript/ZH/figures/figF6_pn.png":["3efa7565dce52650382bca6ecd5e81961104fde6",175736],"oes/manuscript/ZH/figures/figG6_odd_proton.pdf":["429efefc06fb46f009c4be4c6abce035f9a820fd",44692],"oes/manuscript/ZH/figures/figG6_odd_proton.png":["e06dd0c8c480c7b14d4cd62e2667027e4c7e4929",470025],"oes/manuscript/ZH/figures/figI6_screen.pdf":["842604eec6717b808e9f448f5ecb7915572084d5",29941],"oes/manuscript/ZH/figures/figI6_screen.png":["764abf8f39adadbe4cb42698743aab763aee8490",156045],"oes/manuscript/ZH/figures/figJ7_recent.pdf":["aac5cc7e3257e79fa866931edf8f76b58bd3ff37",49860],"oes/manuscript/ZH/figures/figJ7_recent.png":["9c4638767bad952a74b8f12a8d94b0c358fe4200",463456]}
INSTALLER_SOURCE="#!/usr/bin/env python3\n\"\"\"Independent JYU two-tab share page. Python 3.8+. No third-party packages.\n\nPreview: ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --preview' < CoN_PT_install.py\nApply:   ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --apply'   < CoN_PT_install.py\nVerify:  ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --verify'  < CoN_PT_install.py\n\nOnly six small CoN_PT HTML files are published. Existing website assets are read, never\ncopied or modified. Any previous page created by this utility is backed up\nprivately; unrelated files or configurations are not overwritten.\n\"\"\"\nimport argparse\nimport gzip\nimport hashlib\nimport html\nimport json\nfrom html.parser import HTMLParser\nimport os\nfrom pathlib import Path\nimport re\nimport stat\nimport tempfile\nimport time\nfrom urllib.parse import urljoin, urlsplit, unquote, parse_qs\nfrom urllib.request import Request, urlopen\n\nJYU_BASE = \"https://users.jyu.fi/~zgexy/\"\nBASE = JYU_BASE\nSITES = (\n    JYU_BASE,\n    \"https://gezhuang0717.github.io/\",\n    \"https://gezhuang0717.github.io/igisol.github.io/\",\n    \"https://gezhuang0717.github.io/traps.github.io/\",\n)\n\ndef configure_site(base):\n    global BASE\n    base=base.rstrip(\"/\")+\"/\"\n    if base not in SITES:raise ValueError(\"Unsupported CoN_PT site base: \"+base)\n    BASE=base\n\ndef storage_scope():\n    return \"CoN-PT\" if BASE==JYU_BASE else \"CoN-PT-\"+(urlsplit(BASE).path.strip(\"/\").replace(\".\",\"-\") or \"main\")\nWEBROOT = Path(\"/autowebhome/home/zgexy/public_html\")\nFOLDER = \"CoN_PT\"\nMARKER = \"<!-- CoN_PT standalone mirror; managed by CoN_PT_install.py -->\"\nSOURCE_PAGES = (\"lab/index.html\", \"games/index.html\", \"lab-panel/index.html\")\n# code: (existing JYU prefix, HTML language, native name, selector label, two tab labels)\nLANGS = {\n    \"en\": (\"\", \"en-US\", \"English\", \"Language\", \"Chart of nuclides\", \"Periodic table & origin of the elements\"),\n    \"zh\": (\"zh-hans/\", \"zh-CN\", \"中文\", \"语言\", \"核素图\", \"元素周期表与元素的起源\"),\n    \"fi\": (\"fi/\", \"fi-FI\", \"Suomi\", \"Kieli\", \"Nuklidikartta\", \"Jaksollinen järjestelmä ja alkuaineiden alkuperä\"),\n    \"de\": (\"de/\", \"de-DE\", \"Deutsch\", \"Sprache\", \"Nuklidkarte\", \"Periodensystem & Herkunft der Elemente\"),\n    \"ja\": (\"ja/\", \"ja-JP\", \"日本語\", \"言語\", \"核図表\", \"周期表と元素の起源\"),\n    \"fr\": (\"fr/\", \"fr-FR\", \"Français\", \"Langue\", \"Carte des nucléides\", \"Tableau périodique et origine des éléments\"),\n}\nPAGE_TEXT = {'en': ['Explore nuclear masses, decay data and isotope chains alongside the periodic table and the origins of the elements.', 'Scientific tools', 'Enable JavaScript to use these interactive tools.', 'More options', 'Periodic table', 'Author'], 'zh': ['探索核质量、衰变数据、同位素链、元素周期表及元素起源。', '科学工具', '请启用 JavaScript 以使用交互式工具。', '更多选项', '元素周期表', '作者'], 'fi': ['Tutki ydinmassoja, hajoamistietoja, isotooppiketjuja ja alkuaineiden alkuperää.', 'Tutkimustyökalut', 'Ota JavaScript käyttöön käyttääksesi näitä työkaluja.', 'Lisäasetukset', 'Jaksollinen järjestelmä', 'Tekijä'], 'de': ['Kernmassen, Zerfallsdaten, Isotopenketten und die Herkunft der Elemente im Periodensystem erkunden.', 'Wissenschaftliche Werkzeuge', 'Aktivieren Sie JavaScript für diese interaktiven Werkzeuge.', 'Weitere Optionen', 'Periodensystem', 'Autor'], 'ja': ['核質量、崩壊データ、同位体列、周期表と元素の起源を調べます。', '科学ツール', '操作には JavaScript を有効にしてください。', 'その他の設定', '周期表', '作成者'], 'fr': ['Explorez les masses nucléaires, les désintégrations, les chaînes isotopiques et l’origine des éléments.', 'Outils scientifiques', 'Activez JavaScript pour utiliser ces outils interactifs.', 'Plus d’options', 'Tableau périodique', 'Auteur']}\n\ndef page_name(lang):\n    return \"index.html\" if lang == \"en\" else lang + \".html\"\n\ndef source_pages(lang):\n    return tuple(LANGS[lang][0]+p for p in SOURCE_PAGES)\n\ndef mirror_url(lang):\n    return BASE+FOLDER+\"/\"+(\"\" if lang == \"en\" else page_name(lang))\n\nALL_SOURCES = tuple(p for lang in LANGS for p in source_pages(lang))\nMAX_TOTAL_OUTPUT = 2 * 1024 * 1024\nMAX_PAGE = 4 * 1024 * 1024\nMAX_OUTPUT = 512 * 1024\nCHART_JS = (\n    \"zg-ui.js\", \"glossary.js\", \"zg-export.js\", \"physics.js\", \"independent-panels.js\",\n    \"chain-plot.js\", \"figure-style.js\", \"mass-quantity-menu.js\", \"ame-evaluated.js\",\n    \"mass-surface.js\", \"measured-masses.js\", \"measured-masses-ui.js\",\n    \"chart-user-data.js\", \"chart-typed-data.js\", \"chart-classes.js\", \"chart-stats.js\",\n    \"chart-export.js\", \"nuclear-card-expansion.js\", \"nuclear-reference-evidence.js\",\n    \"ame-display-precision.js\", \"nuclide-chart.js\", \"chart-workspace.js\",\n    \"nuclear-3d-core.js\", \"nuclear-3d-render.js\", \"nuclear-studio-workspace.js\", \"nuclear-3d-ui.js\",\n    \"decimal-controls.js\",\n)\nPT_JS = (\"periodic-table-core.js\", \"periodic-table.js\")\nURL_DATA = {\n    \"data-child\",\"data-lab\",\"data-workspace-route\",\"data-reference-index\",\"data-aux\",\n    \"data-mass-full\",\"data-mass-rounded\",\"data-discovery\",\"data-catalogue\",\"data-ame\",\n    \"data-src\",\"data-reactions\",\"data-ame-2020\",\"data-src-2020\",\"data-catalogue-2020\",\n    \"data-reactions-2020\",\"data-models\",\"data-nc-example-base\",\"data-nc-example-remote-base\",\n}\n\ndef sha(data):\n    return hashlib.sha256(data).hexdigest()\n\ndef decoded(raw):\n    return gzip.decompress(raw) if raw.startswith(b\"\\x1f\\x8b\") else raw\n\ndef fetch(url):\n    req=Request(url,headers={\"Accept-Encoding\":\"identity\",\"Cache-Control\":\"no-cache\",\n                            \"User-Agent\":\"CoN_PT-validation/1.0\"})\n    with urlopen(req,timeout=45) as r:\n        if not r.geturl().startswith(BASE):\n            raise ValueError(\"Unexpected redirect: \"+r.geturl())\n        raw=r.read(MAX_PAGE+1)\n        enc=(r.headers.get(\"Content-Encoding\") or \"\").strip().lower()\n        if len(raw)>MAX_PAGE: raise ValueError(\"Oversized response: \"+url)\n        if enc==\"gzip\":\n            if not raw.startswith(b\"\\x1f\\x8b\"): raise ValueError(\"Invalid gzip: \"+url)\n            raw=gzip.decompress(raw)\n        elif enc not in (\"\",\"identity\") or raw.startswith(b\"\\x1f\\x8b\"):\n            raise ValueError(\"Incorrect HTTP encoding: \"+url)\n        if len(raw)>MAX_PAGE: raise ValueError(\"Oversized decoded response: \"+url)\n        return raw\n\nclass Extract(HTMLParser):\n    \"\"\"Preserve exact source ranges; don't serialize or simplify tool markup.\"\"\"\n    def __init__(self, source):\n        super().__init__(convert_charrefs=False)\n        self.source=source\n        self.lines=[0]+[m.end() for m in re.finditer(\"\\n\",source)]\n        self.blocks={};self.active=[];self.links=[];self.scripts={};self.tags=[]\n        self.feed(source);self.close()\n        if self.active: raise ValueError(\"Unclosed source section/script\")\n    def pos(self):\n        line,col=self.getpos();return self.lines[line-1]+col\n    def handle_starttag(self,tag,attrs):\n        a=dict(attrs);start=self.pos();end=start+len(self.get_starttag_text())\n        self.tags.append((start,end,tag,attrs))\n        for item in self.active:\n            if item[0]==tag:item[3]+=1\n        key=None\n        if tag==\"section\":\n            if a.get(\"id\") in (\"nuclide-chart\",\"g-ptable\"):key=a[\"id\"]\n            elif \"data-independent-panels\" in a:key=\"independent\"\n        elif tag==\"script\" and a.get(\"id\") in (\"zg-gloss-data\",\"zg-figure-notes\",\"zg-tool-steps\"):\n            key=a[\"id\"]\n        if key:self.active.append([tag,key,start,1])\n        if tag==\"link\" and a.get(\"href\") and urlsplit(a[\"href\"]).path.endswith(\".css\"):\n            self.links.append(a)\n        if tag==\"script\" and a.get(\"src\"):\n            name=urlsplit(a[\"src\"]).path.rsplit(\"/\",1)[-1]\n            self.scripts[name]=a\n    def handle_startendtag(self,tag,attrs):\n        self.handle_starttag(tag,attrs)\n    def handle_endtag(self,tag):\n        end=self.source.index(\">\",self.pos())+1\n        for item in self.active[:]:\n            if item[0]==tag:\n                item[3]-=1\n                if item[3]==0:\n                    if item[1] in self.blocks:raise ValueError(\"Duplicate tool: \"+item[1])\n                    self.blocks[item[1]]=self.source[item[2]:end]\n                    self.active.remove(item)\n\ndef attr_url(url, source):\n    return urljoin(BASE+source,url)\n\ndef shared_path(url):\n    u=urlsplit(url)\n    b=urlsplit(BASE)\n    if (u.scheme,u.netloc)!=(b.scheme,b.netloc) or not u.path.startswith(b.path):\n        return None\n    rel=unquote(u.path[len(b.path):])\n    if not rel or any(p in (\".\",\"..\") for p in Path(rel).parts):return None\n    return rel\n\ndef asset_tag(tag,attrs):\n    return \"<\"+tag+\"\".join(\" \"+k if v is None else ' '+k+'=\"'+html.escape(v,quote=True)+'\"' for k,v in attrs)+\">\"\n\ndef normalize(fragment, source, deps, lang):\n    doc=Extract(fragment)\n    changes=[]\n    for start,end,tag,attrs in doc.tags:\n        new=[];changed=False\n        for k,v in attrs:\n            if v and k in ({\"href\",\"src\",\"poster\"}|URL_DATA) and not v.startswith((\"#\",\"mailto:\",\"tel:\",\"data:\",\"javascript:\",\"blob:\")):\n                resolved=attr_url(v,source)\n                if k==\"data-lab\" and tag==\"section\" and \"data-independent-panels\" in dict(attrs):\n                    resolved=mirror_url(lang)\n                if k in URL_DATA or k in (\"src\",\"poster\"):\n                    rel=shared_path(resolved)\n                    if rel and not rel.startswith(FOLDER+\"/\"):deps.add(rel)\n                # Retain exact original markup unless the URL is actually relative,\n                # or a panel's full-view link should remain in the standalone mirror.\n                if (not v.startswith((\"/\",\"https://\",\"http://\"))) or (k==\"data-lab\" and resolved==mirror_url(lang)):\n                    v=resolved;changed=True\n            new.append((k,v))\n        if changed:changes.append((start,end,asset_tag(tag,new)))\n    for start,end,markup in reversed(changes):fragment=fragment[:start]+markup+fragment[end:]\n    return fragment\n\nCSS = \"\"\"\n.conpt-h1{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}\n#conpt-tabs button{hyphens:manual;word-break:normal;overflow-wrap:normal;min-inline-size:0}\n#conpt-chart .nc-more{margin:.35rem 0;border:1px solid var(--zg-line,#9aabbc66);border-radius:.65rem;background:var(--zg-soft,#6789ab08);padding:0 .7rem}\n.nc-more>summary{cursor:pointer;line-height:2.4;font-weight:600}\n#conpt-chart .nc-primary{display:flex;align-items:center;gap:.45rem;flex-wrap:wrap}\n.nc-primary [name=nc-search]{flex:1 1 11rem;min-width:0}\n.nc-primary label{flex:1 1 16rem}\n.nc-primary select{min-width:0;max-width:100%}\n/* Keep the CoN element navigator and the separate chemistry tab independent. */\n#conpt-chart .nc-ptable{display:grid;grid-template-columns:repeat(18,minmax(28px,1fr));overflow-x:auto;padding:.3rem;max-width:100%;overscroll-behavior-inline:contain}\n#conpt-chart .nc-ptable button:focus-visible{outline:2px solid #2563eb;outline-offset:-2px}\n#conpt-chart .nc-element-picker{max-width:100%;margin-block:.35rem}\n#conpt-chart .nc-shell-workspace{max-width:100%}\n#conpt-chart .nc>h2{margin-block:.35rem .65rem}\n#conpt-chart [data-figure-save]{display:flex;align-items:center}\n@media(max-width:480px){\n #conpt-tabs button{min-height:44px;hyphens:manual}\n #conpt-tab-periodic[data-short]{font-size:0}\n #conpt-tab-periodic[data-short]::after{content:attr(data-short);font-size:.89rem}\n #conpt-chart .nc-primary{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.3rem}\n #conpt-chart .nc-primary [type=search]{grid-column:span 2}\n #conpt-chart .nc-primary label{grid-column:1/-1;display:grid;grid-template-columns:auto minmax(0,1fr)}\n #conpt-chart .nc-primary button{font-size:.79rem;line-height:1.2;padding:.4rem .25rem;white-space:normal;min-width:0}\n #conpt-chart [data-figure-save] strong{display:none}\n #conpt-chart [data-figure-save] select{flex:1 1 6rem;min-width:0}\n}\n\n*{box-sizing:border-box}\nhtml{scroll-behavior:auto}\nbody{margin:0;color:var(--zg-ink,#172334);background:var(--zg-soft,#f7f9fc);font:16px/1.5 system-ui,-apple-system,BlinkMacSystemFont,\"Segoe UI\",sans-serif}\nbutton,input,select,textarea{font:inherit;max-width:100%}\na{color:var(--zg-blue,#2457a5)}\n[hidden]{display:none!important}\n.conpt-shell{max-width:1500px;margin:auto;padding:0 clamp(8px,2.4vw,36px) 28px}\n.conpt-top{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:10px 0 8px}\n.conpt-author{text-align:right;font-size:.88rem;margin:0}\n.conpt-language{display:flex;align-items:center;gap:8px;font-size:.88rem}\n.conpt-language select{padding:5px 8px;border:1px solid var(--zg-line,#cbd5e1);border-radius:7px;background:var(--zg-card,#fff);color:var(--zg-ink,#172334)}\n/* One shared language control, not a second selector inside the periodic table. */\n#conpt-periodic .pt-head > .pt-field{display:none!important}\n.conpt-author a{color:inherit;text-decoration:underline;text-underline-offset:3px}\n#conpt-tabs{display:grid;grid-template-columns:1fr 1fr;gap:4px;padding:4px;border:1px solid var(--zg-line,#cbd5e1);border-radius:11px;background:var(--zg-card,#fff);margin-bottom:14px}\n#conpt-tabs button{border:0;border-radius:8px;padding:12px 8px;cursor:pointer;background:transparent;color:inherit;font-weight:650;line-height:1.3}\n#conpt-tabs button[aria-selected=\"true\"]{background:#2457a5;color:white}\n#conpt-tabs button:focus-visible{outline:2px solid #2563eb;outline-offset:3px}\n.conpt-view{min-width:0;max-width:100%}\n.conpt-view>.zg-card{margin:0 0 12px;width:100%;max-width:100%}\n#nuclide-chart{max-width:100%}\nh2{font-size:clamp(1.2rem,2.2vw,1.65rem);line-height:1.25}\ncanvas,svg,img{max-width:100%}\ntable{border-collapse:collapse}\nth,td{text-align:left;padding:.3rem}\n@media(max-width:480px){body{font-size:15px}#conpt-tabs button{padding:10px 5px;font-size:.89rem}.conpt-shell{padding-inline:7px}.conpt-author{margin-top:7px}}\n\"\"\"\n# The regular chart and popup code share same-origin storage. Give the\n# standalone main panel a separate namespace without rewriting the share URL.\nINIT = \"\"\"\nObject.defineProperty(window,'ZGIndependentPanels',{configurable:true,set(api){\n const original=api.storageKey;\n if(typeof original==='function')api.storageKey=function(search){\n  const u=new URLSearchParams(search);if(!u.has('panelId'))u.set('panelId','CoN-PT');\n  return original.call(this,u.toString());\n };\n Object.defineProperty(window,'ZGIndependentPanels',{value:api,writable:true,configurable:true});\n}});\n\"\"\"\nTABS = \"\"\"\ndocument.addEventListener('DOMContentLoaded',()=>{\n const shell=document.querySelector('.conpt-shell'),root=document.querySelector('[data-nuclide-chart]'),stage=root.querySelector('.nc-stage'),studio=root.querySelector('[data-nc-studio]');\n const q=x=>root.querySelector(x);\n const main=document.createElement('div'),more=document.createElement('details'),summary=document.createElement('summary');\n main.className='nc-bar nc-primary';more.className='nc-more';summary.textContent=shell.dataset.more;more.append(summary);\n for(const selector of ['[name=nc-search]','[data-nc=search-zoom]','[data-nc=in]','[data-nc=out]','[data-nc=fit]','[name=nc-colour]']){\n  const el=q(selector);if(el)main.append(el.closest('label')||el);\n }\n const save=q('[data-figure-save]'),h=root.querySelector('h2');\n for(const el of [...root.children]){\n  if(el===stage)break;\n  if(el===h||el===save||el.matches('script,style,link,dialog'))continue;\n  more.append(el);\n }\n const independent=document.querySelector('#conpt-chart [data-independent-panels]');\n if(independent)more.append(independent);\n stage.before(main,more);if(save)stage.before(save);\n const keys=q('[data-mobile-shortcuts=chart]');if(keys)stage.before(keys);\n more.addEventListener('toggle',()=>window.dispatchEvent(new Event('resize')));\n const modules=JSON.parse(shell.dataset.modules);let job;\n const boot=()=>{\n  if(!studio?.open||job)return;\n  job=(async()=>{\n   for(const src of modules){\n    if(document.querySelector('script[data-loaded-studio][src=\"'+src+'\"]'))continue;\n    await new Promise((ok,bad)=>{const a=document.createElement('script');a.src=src;a.onload=()=>{a.dataset.loadedStudio='';ok()};a.onerror=()=>{a.remove();bad(Error(src))};document.head.append(a)});\n   }\n  })().catch(e=>{job=null;studio.dataset.studioState='error';console.error(e);});\n };\n studio?.addEventListener('toggle',boot);boot();\n});\n\n(function(){\n const tabs=[document.getElementById('conpt-tab-chart'),document.getElementById('conpt-tab-periodic')];\n const views=[document.getElementById('conpt-chart'),document.getElementById('conpt-periodic')];\n const hashes=['#nuclide-chart','#g-ptable'];\n function select(i,changeHash){\n  tabs.forEach((b,j)=>{b.setAttribute('aria-selected',String(j===i));b.tabIndex=j===i?0:-1;views[j].hidden=j!==i;});\n  if(changeHash){const u=new URL(location.href);u.hash=hashes[i];history.replaceState(null,'',u);}\n  requestAnimationFrame(()=>{window.dispatchEvent(new Event('resize'));requestAnimationFrame(()=>window.dispatchEvent(new Event('resize')));});\n }\n function fromHash(){select(location.hash==='#g-ptable'||location.hash==='#periodic-table'?1:0,false);}\n tabs.forEach((b,i)=>{\n  b.addEventListener('click',()=>select(i,true));\n  b.addEventListener('keydown',e=>{let n;if(e.key==='ArrowRight'||e.key==='ArrowLeft')n=1-i;else if(e.key==='Home')n=0;else if(e.key==='End')n=1;\n   if(n!==undefined){e.preventDefault();select(n,true);tabs[n].focus();}});\n });\n const lang=document.getElementById('conpt-language');\n lang.addEventListener('change',()=>{\n   // A language change reloads the document. Preserve the active tab and\n   // URL parameters; do not silently overwrite an imported measurement table.\n   // Read-only example/JSON preview fields are automatically populated by\n   // the scientific tool; they are NOT user edits. Detect real import/paste\n   // values and actual measurement rows (including invalid/unplotted rows).\n   const mine=document.querySelector('[name=nc-mine-text]');\n   const paste=document.querySelector('[name=nc-mass-paste]');\n   const loaded=document.querySelector('canvas.nc-plot:not(.nc-residual)')?.dataset||{};\n   const hasInput=!!(mine?.value.trim()||paste?.value.trim()||\n     document.querySelector('#nuclide-chart .nc-measured [data-row][data-field]')||\n     Number(loaded.computedLoadedCount||0)>0||Number(loaded.computedIsomerCount||0)>0||\n     Number(loaded.renderedLoadedCount||0)>0||Number(loaded.renderedIsomerCount||0)>0||\n     document.querySelector('[data-independent-panels] iframe'));\n   if(hasInput && !confirm(lang.dataset.confirm)){lang.value=lang.dataset.current;return;}\n   const u=new URL(lang.value,location.href);\n   u.search=location.search;\n   const name=document.querySelector('[name=nc-search]')?.value?.trim();\n   // The card link carries the catalogue source index, even for filtered states.\n   // Preserve the pair atomically. Typed text may be stale or still being edited.\n   const link=document.querySelector('#nuclide-chart .nc-card:not([hidden]) a[data-nc-state-bookmark]');\n   const selected=link ? new URL(link.href,location.href).searchParams : null;\n   if(selected?.has('nuclide') && selected.has('state')){\n     u.searchParams.set('nuclide',selected.get('nuclide'));\n     u.searchParams.set('state',selected.get('state'));\n   }else if(name && /^(?:[0-9]{1,3}[a-zA-Z]{1,3}|[a-zA-Z]{1,3}-?[0-9]{1,3})$/.test(name)){\n     if(name!==u.searchParams.get('nuclide'))u.searchParams.delete('state');\n     u.searchParams.set('nuclide',name);\n   }\n   u.hash=tabs[1].getAttribute('aria-selected')==='true'?hashes[1]:hashes[0];\n   location.assign(u.href);\n });\n window.addEventListener('hashchange',fromHash);\n fromHash();\n})();\n\"\"\"\n\n# French fallback labels inherited from the original English chart template.\n# Translate presentation only; never change nuclear values, units or sources.\nFR_FALLBACK = {\n    \"abund\":\"abondance\", \"cl_n\":\"Classes\", \"colour\":\"Colorier par\", \"csv\":\"Données CSV\",\n    \"decay\":\"Désintégration\", \"disc\":\"Découvert\", \"errnote\":\"Les énergies tabulées AME2026 utilisent les incertitudes évaluées ; les grandeurs non tabulées, nouvelles et théoriques utilisent la propagation de masses indépendantes (corrélations AME négligées)\",\n    \"extrap\":\"extrapolé (#)\", \"f_be\":\"Énergie de liaison totale {e} MeV : le noyau est {p} % plus léger que ses nucléons libres.\",\n    \"f_dmagic\":\"Doublement magique : Z et N sont tous deux des nombres magiques.\",\n    \"f_heavy\":\"L’isotope connu le plus lourd de cet élément.\", \"f_left\":\"Il resterait {p} % de l’échantillon après une journée.\",\n    \"f_light\":\"L’isotope connu le plus léger de cet élément.\", \"f_magic\":\"Nombre magique {k} : couche fermée.\",\n    \"f_mirror\":\"Son noyau miroir est {m}.\", \"f_nunb\":\"Au-delà de la limite de stabilité neutronique (Sₙ < 0).\",\n    \"f_nz\":\"N = Z : nombres égaux de protons et de neutrons.\", \"f_punb\":\"Au-delà de la limite de stabilité protonique (Sₚ < 0).\",\n    \"f_year\":\"Identifié pour la première fois en {y}, il y a {n} ans.\", \"filter\":\"Afficher\", \"fit\":\"Carte entière\",\n    \"fl_all\":\"Tous les nucléides\", \"fl_extr\":\"Masses extrapolées (#)\", \"fl_hl\":\"Période radioactive connue\",\n    \"fl_iso\":\"Avec isomères\", \"fl_magic\":\"Z ou N magique\", \"fl_meas\":\"Masses mesurées\", \"fl_stable\":\"Stable\",\n    \"hashnote\":\"# = valeur issue de la systématique (extrapolée), selon AME2026/NUBASE2026\",\n    \"hl\":\"Période radioactive\", \"in\":\"Zoom avant\", \"isomers\":\"isomères\", \"known\":\"isotopes connus\",\n    \"m_bea\":\"Énergie de liaison par nucléon\", \"m_decay\":\"Mode de désintégration\", \"m_dme\":\"Incertitude de masse\",\n    \"m_eo\":\"Parité de Z et N\", \"m_est\":\"Masse mesurée ou extrapolée\", \"m_hl\":\"Période radioactive\",\n    \"m_iso\":\"Nombre d’isomères\", \"m_me\":\"Excès de masse\", \"m_qa\":\"Valeur Q de désintégration α\",\n    \"m_qb\":\"Valeur Q de désintégration β⁻\", \"m_s2n\":\"Énergie de séparation de deux neutrons S₂ₙ\",\n    \"m_sn\":\"Énergie de séparation d’un neutron Sₙ\", \"m_sp\":\"Énergie de séparation d’un proton Sₚ\",\n    \"m_year\":\"Année de découverte\", \"me\":\"Excès de masse\", \"measured\":\"mesuré\", \"model\":\"Masses\",\n    \"note\":\"Utilisez la molette ou +/− pour zoomer, faites glisser la carte pour la déplacer et cliquez sur un nucléide pour afficher ses propriétés. Recherchez par exemple 100Sn ou Cs-133. Les lignes indiquent les nombres magiques et N = Z.\",\n    \"notfound\":\"Introuvable — essayez par exemple 100Sn\", \"nuclides\":\"nucléides\", \"out\":\"Zoom arrière\",\n    \"p_hint\":\"Cliquez sur un nucléide pour tracer sa chaîne.\", \"p_iso\":\"Chaîne isotopique\",\n    \"p_isob\":\"Chaîne isobarique\", \"p_isot\":\"Chaîne isotonique\", \"pchain\":\"Chaîne\",\n    \"plot\":\"Courbes par chaîne avec barres d’incertitude\", \"png\":\"PNG (haute résolution)\", \"pq\":\"Grandeur\",\n    \"pt\":\"Tableau périodique — cliquez sur un élément pour accéder à ses isotopes\",\n    \"ptnote\":\"Teinte = nombre d’isotopes connus (violet foncé = plus nombreux).\",\n    \"punst\":\"instable vis-à-vis de l’émission de particules\", \"random\":\"Surprenez-moi\",\n    \"search\":\"Rechercher un nucléide\", \"title\":\"Carte des nucléides — AME2026 / NUBASE2026\",\n    \"video\":\"Visite vidéo\",\n}\n\nclass FrenchChart(HTMLParser):\n    def __init__(self, source):\n        super().__init__(convert_charrefs=False)\n        self.source=source\n        self.lines=[0]+[m.end() for m in re.finditer(\"\\n\",source)]\n        self.edits=[];self.words={};self.script_depth=0\n        self.feed(source);self.close()\n    def pos(self):\n        line,col=self.getpos();return self.lines[line-1]+col\n    def translate(self,text):\n        # Exact presentation strings or a known button glyph + exact string.\n        # Avoid substring replacement in file names, references and data.\n        if text in self.words:return self.words[text]\n        t=text.strip()\n        if t in self.words:return text.replace(t,self.words[t],1)\n        for prefix in (\"＋ \",\"− \",\"⤓ \",\"💡 \",\"# \",\"📈 \",\"🗂 \"):\n            if t.startswith(prefix) and t[len(prefix):] in self.words:\n                return text.replace(t,prefix+self.words[t[len(prefix):]],1)\n        return text\n    def handle_starttag(self,tag,attrs):\n        a=dict(attrs)\n        if tag==\"script\":self.script_depth+=1\n        if tag==\"section\" and a.get(\"id\")==\"nuclide-chart\":\n            labels=json.loads(a[\"data-labels\"])\n            for k,v in FR_FALLBACK.items():\n                old=labels.get(k)\n                if old and old!=v:self.words[old]=v;labels[k]=v\n            attrs=[(k,json.dumps(labels,ensure_ascii=False,separators=(\",\",\":\")) if k==\"data-labels\" else v) for k,v in attrs]\n        else:\n            if self.script_depth:return\n            attrs=[(k,self.translate(v) if v and k in (\"title\",\"aria-label\",\"placeholder\",\"data-nc-aria-label\") else v) for k,v in attrs]\n        if attrs!=list(a.items()):\n            start=self.pos();self.edits.append((start,start+len(self.get_starttag_text()),asset_tag(tag,attrs)))\n    def handle_endtag(self,tag):\n        if tag==\"script\":self.script_depth=max(0,self.script_depth-1)\n    def handle_data(self,data):\n        if self.script_depth:return\n        new=self.translate(data)\n        if new!=data:\n            start=self.pos();self.edits.append((start,start+len(data),html.escape(new,quote=False)))\n    def result(self):\n        text=self.source\n        for start,end,value in reversed(self.edits):text=text[:start]+value+text[end:]\n        return text\n\ndef make_page(sources, lang=\"en\"):\n    pages=source_pages(lang)\n    _, locale, _, label, chart_title, pt_title=LANGS[lang]\n    desc,tools_label,nojs,more,short,author=map(html.escape,PAGE_TEXT[lang])\n    title=html.escape(chart_title+' · '+short+' — Zhuang Ge')\n    alternates=['<link rel=\"alternate\" hreflang=\"'+LANGS[k][1]+'\" href=\"'+mirror_url(k)+'\">' for k in LANGS]\n    alternates.append('<link rel=\"alternate\" hreflang=\"x-default\" href=\"'+mirror_url('en')+'\">')\n    docs={r:Extract(sources[r].decode(\"utf-8-sig\")) for r in pages}\n    lab,games,panel=(docs[r] for r in pages)\n    if not {\"nuclide-chart\",\"independent\"}<=lab.blocks.keys() or \"g-ptable\" not in games.blocks:\n        raise ValueError(\"Existing site lacks one of the requested tools\")\n    deps=set()\n    chart=normalize(lab.blocks[\"independent\"],pages[0],deps,lang)+normalize(lab.blocks[\"nuclide-chart\"],pages[0],deps,lang)\n    if lang==\"fr\":\n        chart=FrenchChart(chart).result()\n    periodic=normalize(games.blocks[\"g-ptable\"],pages[1],deps,lang)\n    # The historic French partial sometimes falls back to English headings.\n    # Preserve the scientific implementation, but ensure the public heading\n    # follows the same language as the tab and the periodic-table JS.\n    periodic=re.sub(r\"<h2\\b[^>]*>.*?</h2>\", \"<h2>\"+html.escape(pt_title)+\"</h2>\",periodic,count=1,flags=re.S)\n    styles=[];seen=set()\n    # The existing standalone chart page supplies the fingerprinted rainbow\n    # stylesheet containing both chart and periodic-table styles.\n    for source,doc in ((pages[2],panel),(pages[0],lab),(pages[1],games)):\n        for a in doc.links:\n            url=attr_url(a[\"href\"],source);rel=shared_path(url)\n            if not rel or rel in seen:continue\n            if not (re.fullmatch(r'css/extended/zg-rainbow(?:[.][a-zA-Z0-9_-]+)*[.]css',rel) or rel in {\n                'css/chart-user-data.css','css/chart-workspace.css','css/figure-style.css',\n                'css/nuclear-3d-studio.css','css/nuclear-card-expansion.css','css/workbenches.css'}):continue\n            seen.add(rel);deps.add(rel)\n            attrs=[(\"rel\",\"stylesheet\"),(\"href\",url)]\n            if a.get(\"integrity\"):attrs.append((\"integrity\",a[\"integrity\"]))\n            styles.append(asset_tag(\"link\",attrs))\n    if not any(\"zg-rainbow\" in x for x in seen):raise ValueError(\"Shared standalone tool stylesheet missing\")\n    scripts=[];lazy=[]\n    for name in CHART_JS+PT_JS:\n        source=pages[1] if name in PT_JS else pages[0]\n        doc=docs[source];a=doc.scripts.get(name)\n        if not a:\n            if name==\"glossary.js\":continue\n            # Traps has its own existing precision/formatting implementation.\n            # Never introduce an undeclared scientific module into that site.\n            if name==\"ame-display-precision.js\" and BASE.endswith(\"/traps.github.io/\"):continue\n            raise ValueError(\"Required shared script missing from source: \"+name)\n        url=attr_url(a[\"src\"],source);rel=shared_path(url)\n        if not rel:raise ValueError(\"Shared script outside JYU webroot: \"+url)\n        deps.add(rel)\n        attrs=[(\"defer\",None),(\"src\",url)]\n        if a.get(\"integrity\"):attrs.append((\"integrity\",a[\"integrity\"]))\n        if name in ('nuclear-3d-core.js','nuclear-3d-render.js','nuclear-studio-workspace.js','nuclear-3d-ui.js'):\n            lazy.append(url)\n            continue\n        scripts.append(asset_tag(\"script\",attrs)+\"</script>\")\n    metadata=\"\".join(lab.blocks.get(k,\"\") for k in (\"zg-gloss-data\",\"zg-figure-notes\",\"zg-tool-steps\"))\n    warnings={\n        \"en\":\"Changing language reloads the tools. Export unsaved imported data first. Continue?\",\n        \"zh\":\"切换语言将重新加载工具。请先导出未保存的导入数据。继续？\",\n        \"fi\":\"Kielen vaihtaminen lataa työkalut uudelleen. Vie tallentamattomat tiedot ensin. Jatketaanko?\",\n        \"de\":\"Beim Sprachwechsel werden die Werkzeuge neu geladen. Nicht gespeicherte Daten zuerst exportieren. Fortfahren?\",\n        \"ja\":\"言語を変更すると再読み込みします。未保存のデータを先にエクスポートしてください。続けますか？\",\n        \"fr\":\"Changer la langue recharge les outils. Exportez d’abord les données non enregistrées. Continuer ?\",\n    }\n    options=\"\".join('<option value=\"'+html.escape(mirror_url(k),quote=True)+'\"'+(\" selected\" if k==lang else \"\")+'>'+html.escape(v[2])+'</option>' for k,v in LANGS.items())\n    selector='<label class=\"conpt-language\" for=\"conpt-language\">'+html.escape(label)+'<select id=\"conpt-language\" data-current=\"'+mirror_url(lang)+'\" data-confirm=\"'+html.escape(warnings[lang],quote=True)+'\">'+options+'</select></label>'\n    result=(\"\\n\".join((\n        \"<!doctype html>\",MARKER,'<html lang=\"'+locale+'\"><head><meta charset=\"utf-8\">',\n        '<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">',\n        '<meta name=\"author\" content=\"Zhuang Ge\">',\n        '<meta name=\"description\" content=\"'+desc+'\">',\n        '<meta property=\"og:title\" content=\"'+title+'\"><meta property=\"og:description\" content=\"'+desc+'\">',\n        '<meta property=\"og:image\" content=\"'+BASE+'apple-touch-icon.png\"><meta property=\"og:url\" content=\"'+mirror_url(lang)+'\">',\n        '<meta name=\"twitter:card\" content=\"summary\"><link rel=\"icon\" href=\"'+BASE+'favicon-32x32.png\">',*alternates,\n        '<title>'+html.escape(chart_title+' | '+pt_title)+'</title>',\n        '<link rel=\"canonical\" href=\"'+mirror_url(lang)+'\">',\n        *styles,'<style>'+CSS+'</style>','<script>'+INIT.replace(\"'CoN-PT'\",json.dumps(storage_scope()))+'</script>',*scripts,\n        '</head><body><main class=\"conpt-shell\" data-more=\"'+more+'\" data-modules=\"'+html.escape(json.dumps(lazy),quote=True)+'\"><h1 class=\"conpt-h1\">'+title+'</h1>',\n        '<div class=\"conpt-top\">'+selector+'<p class=\"conpt-author\"><a href=\"'+html.escape(BASE,quote=True)+'\">'+author+': Zhuang Ge</a></p></div>',\n        '<div id=\"conpt-tabs\" role=\"tablist\" aria-label=\"'+tools_label+'\">',\n        '<button type=\"button\" id=\"conpt-tab-chart\" role=\"tab\" aria-controls=\"conpt-chart\" aria-selected=\"true\">'+html.escape(chart_title)+'</button>',\n        '<button type=\"button\" id=\"conpt-tab-periodic\" role=\"tab\" aria-controls=\"conpt-periodic\" aria-selected=\"false\" tabindex=\"-1\" data-short=\"'+short+'\">'+html.escape(pt_title)+'</button></div>',\n        '<div id=\"conpt-chart\" class=\"conpt-view\" role=\"tabpanel\" aria-labelledby=\"conpt-tab-chart\">'+chart+'</div>',\n        '<div id=\"conpt-periodic\" class=\"conpt-view\" role=\"tabpanel\" aria-labelledby=\"conpt-tab-periodic\" hidden>'+periodic+'</div>',\n        '<noscript>'+nojs+'</noscript>',\n        metadata,'<script>'+TABS+'</script>','</main></body></html>',''\n    ))).encode(\"utf-8\")\n    validate_studio_manifest(result.decode(\"utf-8\"),lazy,page_name(lang))\n    if len(result)>MAX_OUTPUT:raise ValueError(\"Standalone page exceeds 512 KiB budget\")\n    return result,sorted(deps)\n\ndef path_under(root,rel):\n    path=root.joinpath(*Path(rel).parts)\n    if root not in path.resolve().parents and path.resolve()!=root:raise ValueError(\"Path outside webroot: \"+rel)\n    if path.is_symlink():raise ValueError(\"Refusing symlink: \"+rel)\n    return path\n\ndef check_shared(root,deps):\n    for rel in deps:\n        p=path_under(root,rel)\n        if rel.endswith(\"/\"):\n            if not p.is_dir():raise ValueError(\"Missing shared directory: \"+rel)\n            if rel.rstrip(\"/\").endswith(\"lab-panel\") and not (p/\"index.html\").is_file():raise ValueError(\"Missing shared popup page\")\n        elif not p.is_file():raise ValueError(\"Missing shared file: \"+rel)\n\ndef canonical_script_urls(sources, lang):\n    \"\"\"The standalone page must reference the very same scripts as its source pages.\"\"\"\n    lab, games, _ = source_pages(lang)\n    result = []\n    for rel, names in ((lab, CHART_JS), (games, PT_JS)):\n        doc = Extract(sources[rel].decode(\"utf-8-sig\"))\n        for name in names:\n            if name in doc.scripts:\n                result.append(attr_url(doc.scripts[name][\"src\"], rel))\n    return result\n\ndef validate_shared_revisions(root, sources):\n    \"\"\"Detect an HTML/asset skew before changing *any* of the six mirrors.\"\"\"\n    checked = {}\n    for lang in LANGS:\n        for url in canonical_script_urls(sources, lang):\n            rel = shared_path(url)\n            version = parse_qs(urlsplit(url).query).get(\"v\", [\"\"])[0]\n            if rel and re.fullmatch(r\"[a-fA-F0-9]{64}\", version):\n                if rel not in checked:\n                    checked[rel] = sha(decoded(path_under(root, rel).read_bytes()))\n                if checked[rel] != version.lower():\n                    raise ValueError(\"Source HTML/script hash mismatch: \"+rel+\" (\"+lang+\")\")\n    print(\"Validated content-hashed shared scripts:\",len(checked),flush=True)\n\ndef validate_studio_manifest(page, expected, name):\n    \"\"\"Check the parsed HTML attribute, not just URL substrings in raw HTML.\"\"\"\n    class ManifestParser(HTMLParser):\n        def __init__(self):\n            super().__init__()\n            self.manifests=[]\n        def handle_starttag(self, tag, attrs):\n            if tag==\"main\" and \"conpt-shell\" in dict(attrs).get(\"class\",\"\").split():\n                self.manifests.extend(v for k,v in attrs if k==\"data-modules\")\n    parser=ManifestParser()\n    parser.feed(page)\n    parser.close()\n    try:\n        if len(parser.manifests)!=1:\n            raise ValueError(\"expected exactly one data-modules attribute\")\n        actual=json.loads(parser.manifests[0])\n        if not isinstance(actual,list) or actual!=expected:\n            raise ValueError(\"lazy module list differs from canonical source\")\n    except (ValueError,TypeError) as exc:\n        raise ValueError(\"Invalid 3D studio manifest in \"+name+\": \"+str(exc)) from exc\n\n\ndef assert_current_mirror(old, sources):\n    for lang in LANGS:\n        name = page_name(lang)\n        if old.get(name) is None:\n            raise ValueError(\"Missing mirror: \"+name)\n        raw_page = decoded(old[name]).decode(\"utf-8-sig\")\n        canonical = canonical_script_urls(sources, lang)\n        lazy = [url for url in canonical if urlsplit(url).path.rsplit(\"/\",1)[-1] in\n                (\"nuclear-3d-core.js\",\"nuclear-3d-render.js\",\"nuclear-studio-workspace.js\",\"nuclear-3d-ui.js\")]\n        validate_studio_manifest(raw_page,lazy,name)\n        page = html.unescape(raw_page)\n        missing = [url for url in canonical if url not in page]\n        if missing:\n            raise ValueError(\"Mirror is stale: \"+name+\"; \"+str(len(missing))+\n                             \" shared script URL(s) differ. Run --preview then --apply.\")\n    print(\"All six mirror script references match their Lab/Games sources\",flush=True)\n\ndef mirror_storage(original, page):\n    \"\"\"Retain the existing gzip/plain storage policy on the JYU server.\"\"\"\n    if original is not None and decoded(original) == page:\n        return original\n    return gzip.compress(page,compresslevel=9,mtime=0) if original and original.startswith(b\"\\x1f\\x8b\") else page\n\ndef disk_sources(root):\n    sources={}\n    for rel in ALL_SOURCES:\n        b=path_under(root,rel).read_bytes()\n        if len(b)>MAX_PAGE:raise ValueError(\"Oversized source: \"+rel)\n        plain=decoded(b)\n        if len(plain)>MAX_PAGE:raise ValueError(\"Oversized decoded source: \"+rel)\n        sources[rel]=plain\n    return sources\n\ndef build_all(sources):\n    pages={};deps=set()\n    for lang in LANGS:\n        data,shared=make_page(sources,lang)\n        pages[page_name(lang)]=data;deps.update(shared)\n    if sum(map(len,pages.values()))>MAX_TOTAL_OUTPUT:\n        raise ValueError(\"Six-language mirror exceeds 2 MiB budget\")\n    return pages,sorted(deps)\n\ndef verify_public(expected):\n    for name,data in expected.items():\n        suffixes=(\"\",\"index.html\") if name==\"index.html\" else (name,)\n        for suffix in suffixes:\n            url=BASE+FOLDER+\"/\"+suffix+\"?conptcheck=\"+str(time.time_ns())\n            got=fetch(url)\n            if got!=data:raise ValueError(\"Public byte mismatch: \"+url)\n            print(\"PASS HTTPS\",url.split(\"?\")[0],sha(got),flush=True)\n\ndef atomic(path,data,mode=0o644):\n    fd,tmp=tempfile.mkstemp(prefix=\".conpt-\",dir=path.parent)\n    try:\n        with os.fdopen(fd,\"wb\") as f:\n            f.write(data);f.flush();os.fsync(f.fileno());os.fchmod(f.fileno(),mode)\n        os.replace(tmp,path)\n    finally:\n        if os.path.exists(tmp):os.unlink(tmp)\n\ndef state_parts(raw):\n    \"\"\"Split by state class, preserve order and prove round-trip equality.\"\"\"\n    import base64\n    source=json.loads(decoded(raw))\n    ground=[];excited=[]\n    for i,record in enumerate(source[\"states\"]):\n        (excited if record[\"source_state_index\"] else ground).append([i,record])\n    out={};links=[]\n    for k,data in ((\"ground\",dict(source,states=ground)),(\"excited\",excited)):\n        b=gzip.compress(json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode(),mtime=0)\n        if json.loads(gzip.decompress(b))!=data:raise ValueError(\"State round-trip failed\")\n        path=\"data/chart-states2026-\"+k+\".json\"\n        out[path]=json.dumps(base64.b64encode(b).decode()).encode()\n        links.append([BASE+path+\"?v=\"+sha(out[path])[:16],sha(b)])\n    if [v for i,v in sorted(ground+excited)]!=source[\"states\"]:raise ValueError(\"State ordering\")\n    return out,html.escape(json.dumps(links),quote=True).encode()\n\ndef add_parts(pages,attrs):\n    result={}\n    for name,b in pages.items():\n        key=b'data-nuclide-chart'\n        if key not in b:raise ValueError(\"Missing chart\")\n        result[name]=b.replace(key,key+b' data-state-parts=\"'+attrs+b'\"',1)\n    return result\n\n\ndef main():\n    parser=argparse.ArgumentParser(description=__doc__)\n    mode=parser.add_mutually_exclusive_group(required=True)\n    for m in (\"preview\",\"apply\",\"verify\",\"public-build\",\"build-tree\"):\n        mode.add_argument(\"--\"+m,action=\"store_true\")\n    parser.add_argument(\"--output\",type=Path,help=\"Local English index.html for --public-build; siblings contain translations\")\n    parser.add_argument(\"--base-url\",default=JYU_BASE,help=\"Existing site base for candidate/build-tree only\")\n    parser.add_argument(\"--root\",type=Path,help=\"Completed public build directory, only for --build-tree\")\n    a=parser.parse_args()\n    configure_site(a.base_url)\n    if a.build_tree:\n        if a.root is None or a.output is not None:parser.error(\"--build-tree requires --root and no --output\")\n        root=a.root.resolve(strict=True)\n        sources=disk_sources(root)\n        pages,deps=build_all(sources)\n        check_shared(root,deps)\n        packed,attrs=state_parts(path_under(root,'data/nuclear-states2026.json').read_bytes())\n        for name,payload in packed.items():atomic(path_under(root,name),payload)\n        pages=add_parts(pages,attrs)\n        folder=path_under(root,FOLDER)\n        # Never replace an unrelated route or copy any dependency.\n        destinations={n:path_under(root,FOLDER+\"/\"+n) for n in pages}\n        for n,p in destinations.items():\n            if p.exists() and MARKER.encode() not in p.read_bytes():\n                raise ValueError(\"Existing unrelated file: \"+n)\n        folder.mkdir(exist_ok=True)\n        for n,b in pages.items():\n            atomic(destinations[n],b)\n            if destinations[n].read_bytes()!=b:raise ValueError(\"Build readback failed: \"+n)\n            print(\"CoN_PT BUILT\",n,len(b),\"bytes\",sha(b))\n        if disk_sources(root)!=sources:raise ValueError(\"Source HTML changed\")\n        print(\"CoN_PT TOTAL\",sum(map(len,pages.values())),\"bytes;\",len(deps),\"existing shared assets; no duplicated data\",flush=True)\n        return\n    if a.root is not None:parser.error(\"--root is only for --build-tree\")\n    if a.public_build:\n        if not a.output:parser.error(\"--public-build requires --output\")\n        sources={r:fetch(BASE+r) for r in ALL_SOURCES}\n        pages,deps=build_all(sources)\n        a.output.parent.mkdir(parents=True,exist_ok=True)\n        for name,data in pages.items():\n            dest=a.output.parent/name\n            dest.write_bytes(data)\n            print(\"CANDIDATE ONLY:\",dest,len(data),\"bytes; SHA-256\",sha(data))\n        print(\"TOTAL:\",sum(map(len,pages.values())),\"bytes;\",len(deps),\"shared assets\")\n        return\n    if a.output:parser.error(\"--output is only for --public-build\")\n    if BASE!=JYU_BASE:parser.error(\"SSH deployment modes are JYU-only\")\n    root=WEBROOT.resolve(strict=True)\n    if not (root/\"lab/index.html\").is_file():raise ValueError(\"Unexpected webroot\")\n    folder=path_under(root,FOLDER)\n    if folder.exists() and not folder.is_dir():raise ValueError(\"CoN_PT is not a directory\")\n    destinations={page_name(k):path_under(root,FOLDER+\"/\"+page_name(k)) for k in LANGS}\n    old={name:p.read_bytes() if p.exists() else None for name,p in destinations.items()}\n    for name,data in old.items():\n        if data is not None and MARKER.encode() not in decoded(data):\n            raise ValueError(\"Existing unrelated file will not be overwritten: \"+name)\n    sources=disk_sources(root)\n    pages,deps=build_all(sources)\n    check_shared(root,deps)\n    validate_shared_revisions(root,sources)\n    if a.verify:\n        assert_current_mirror(old,sources)\n        verify_public({n:decoded(b) for n,b in old.items()});print(\"VERIFIED; no files written\");return\n    plain_pages=pages\n    pages={n:mirror_storage(old[n],b) for n,b in plain_pages.items()}\n    for name,data in pages.items():\n        print(\"Output:\",destinations[name],\"bytes:\",len(data),\"SHA-256:\",sha(data))\n    print(\"Shared existing files/directories:\",len(deps))\n    print(\"Total HTML bytes:\",sum(map(len,pages.values())))\n    print(\"Additional logical bytes:\",sum(len(data)-len(old[name] or b\"\") for name,data in pages.items()))\n    print(\"No duplicated JS, CSS or scientific data. Only six managed CoN_PT HTML files can be written.\")\n    if a.preview:\n        print(\"PREVIEW COMPLETE; no files written\");return\n    import fcntl\n    home=Path.home().resolve()\n    # Use the same deployment lock as the full-site updater, plus the old mirror lock.\n    with (home/\".jyu-full-sync.lock\").open(\"a+b\") as global_lock, (home/\".conpt-mirror.lock\").open(\"a+b\") as lock:\n        fcntl.flock(global_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)\n        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)\n        if disk_sources(root)!=sources:raise ValueError(\"Source changed during preview; retry\")\n        if any((p.read_bytes() if p.exists() else None)!=old[n] for n,p in destinations.items()):\n            raise ValueError(\"Destination changed concurrently\")\n        changed=[name for name in pages if pages[name]!=old[name]]\n        if not changed:\n            assert_current_mirror(pages,sources);verify_public(plain_pages);print(\"UNCHANGED AND VERIFIED\");return\n        if any(old[n] is not None for n in changed):\n            backup=Path(tempfile.mkdtemp(prefix=\"conpt-backup-\",dir=home))\n            for n in changed:\n                if old[n] is not None:\n                    (backup/n).write_bytes(old[n])\n                    if (backup/n).read_bytes()!=old[n]:raise ValueError(\"Backup readback failed\")\n            print(\"Private rollback backup:\",backup)\n        made=not folder.exists()\n        if made:\n            folder.mkdir(mode=0o755)\n            folder.chmod(0o755)\n        attempted=[]\n        try:\n            # Write English last so its selector points to existing translations.\n            for n in sorted(changed,key=lambda n:n==\"index.html\"):\n                if (destinations[n].read_bytes() if destinations[n].exists() else None)!=old[n]:\n                    raise ValueError(\"Concurrent destination change: \"+n)\n                atomic(destinations[n],pages[n]);attempted.append(n)\n                if destinations[n].read_bytes()!=pages[n]:raise ValueError(\"Disk readback failed: \"+n)\n            assert_current_mirror(pages,sources)\n            verify_public(plain_pages)\n            if disk_sources(root)!=sources:raise ValueError(\"Source changed concurrently\")\n        except BaseException:\n            for n in reversed(attempted):\n                p=destinations[n]\n                if p.exists() and p.read_bytes()==pages[n]:\n                    if old[n] is None:p.unlink()\n                    else:atomic(p,old[n])\n            if made:\n                try:folder.rmdir()\n                except OSError:pass\n            raise\n        print(\"PUBLISHED AND VERIFIED:\",BASE+FOLDER+\"/\")\n        print(\"Original website source pages unchanged.\")\n\nif __name__==\"__main__\":\n    try:main()\n    except Exception as e:raise SystemExit(\"STOPPED: \"+str(e))\n\n"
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


import base64
import types

def generator():
    module=types.ModuleType('conpt_pinned')
    exec(compile(INSTALLER_SOURCE,'CoN_PT_install.py','exec'),module.__dict__)
    module.configure_site(module.JYU_BASE)
    return module

def git_blob(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()

def fetch_changed(rel, record):
    expected,size=record
    url='https://raw.githubusercontent.com/gezhuang0717/gezhuang0717.github.io/'+PIN+'/static/'+urllib.parse.quote(rel,safe='/')
    with urllib.request.urlopen(urllib.request.Request(url,headers={'Accept-Encoding':'identity'}),timeout=90) as r:
        if not r.geturl().startswith('https://raw.githubusercontent.com/gezhuang0717/gezhuang0717.github.io/'):
            raise ValueError('Unexpected asset redirect '+rel)
        data=r.read(size+1)
    if len(data)!=size or git_blob(data)!=expected:
        raise ValueError('Pinned asset mismatch '+rel)
    return data

def local_plain(root,rel):
    return decoded(stored(target(root,rel)))

def patch_source(c, raw, rel, bodies):
    # Parse real HTML start tags, update only known local SRC/CSS href attributes.
    page=raw.decode('utf-8-sig')
    doc=c.Extract(page)
    updates=[]
    for start,end,tag,attrs in doc.tags:
        key='src' if tag=='script' else 'href' if tag=='link' else None
        if not key: continue
        a=dict(attrs)
        path=c.shared_path(c.attr_url(a.get(key) or '',rel))
        if path not in bodies or not path.startswith(('js/','css/')): continue
        old=a[key]; digest=sha(bodies[path])
        parsed=urllib.parse.urlsplit(old)
        new=urllib.parse.urlunsplit(parsed._replace(query='v='+digest))
        if old==new: continue
        attrs=[(k,new if k==key else ('sha384-'+base64.b64encode(hashlib.sha384(bodies[path]).digest()).decode() if k=='integrity' and v else v)) for k,v in attrs]
        updates.append((start,end,c.asset_tag(tag,attrs)))
    for start,end,replace in reversed(updates):page=page[:start]+replace+page[end:]
    if rel.endswith('lab/index.html') and not rel.endswith('lab-panel/index.html'):
        doc=c.Extract(page)
        if 'mass-quantity-menu.js' not in doc.scripts:
            if 'js/mass-quantity-menu.js' not in bodies:raise ValueError('Missing menu asset')
            for start,end,tag,attrs in doc.tags:
                if tag=='script' and urllib.parse.urlsplit(dict(attrs).get('src') or '').path.endswith('/nuclide-chart.js'):
                    script=c.asset_tag('script',[('defer',None),('src',BASE+'js/mass-quantity-menu.js?v='+sha(bodies['js/mass-quantity-menu.js']))])+'</script>\n'
                    page=page[:start]+script+page[start:];break
            else:raise ValueError('Missing chart script '+rel)
    return page.encode()

def prepare_incremental(root, fetch=fetch_changed):
    c=generator(); plain={}; missing=[]
    for rel,record in ASSETS.items():
        data=local_plain(root,rel)
        if data is not None and len(data)==record[1] and git_blob(data)==record[0]:
            plain[rel]=data
        else: missing.append((rel,record))
    print('Exact unchanged source blobs:',len(plain),'individual downloads:',len(missing),flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for (rel,record),data in zip(missing,pool.map(lambda x:fetch(*x),missing)):
            if len(data)!=record[1] or git_blob(data)!=record[0]:raise ValueError('Bad asset '+rel)
            plain[rel]=data
    original=c.disk_sources(root)
    sources={rel:patch_source(c,data,rel,plain) for rel,data in original.items()}
    for rel,body in sources.items():
        if body!=original[rel]:plain[rel]=body
    pages,deps=c.build_all(sources)
    # Validate canonical URLs against the final in-memory bytes, before writes.
    for lang in c.LANGS:
        for url in c.canonical_script_urls(sources,lang):
            rel=c.shared_path(url);v=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get('v',[''])[0]
            data=plain.get(rel)
            if data is None:data=local_plain(root,rel)
            if data is None:raise ValueError('Missing canonical script '+str(rel))
            if re.fullmatch(r'[a-fA-F0-9]{64}',v) and sha(data)!=v.lower():raise ValueError('Script hash mismatch '+rel)
    for rel in deps:
        if rel in plain:continue
        p=c.path_under(root,rel)
        if rel.endswith('/'):
            if not p.is_dir() or (rel.rstrip('/').endswith('lab-panel') and not (p/'index.html').is_file()):raise ValueError('Missing shared directory '+rel)
        elif not p.is_file():raise ValueError('Missing shared file '+rel)
    for name,data in pages.items():
        rel='CoN_PT/'+name
        old=local_plain(root,rel)
        if old is not None and c.MARKER.encode() not in old:raise ValueError('Unmanaged existing CoN page '+rel)
        plain[rel]=data
    # Match the actual unconditional Apache encoding policy, not stale gzip signatures.
    files={}
    for rel,data in plain.items():
        p=target(root,rel);old=stored(p);want=requires_gzip(root,p)
        if old is not None and decoded(old)==data and is_gzip(old)==want:files[rel]=old
        else:files[rel]=gzip.compress(data,compresslevel=9,mtime=0) if want else data
    print('Six regenerated CoN pages passed strict JSON manifest checks.',flush=True)
    return files

def verify_incremental(root,m):
    verify_all(root,m)
    for rel in m['files']:
        if rel.endswith('/index.html') and (rel.startswith('CoN_PT/') or rel.endswith('lab/index.html') or rel.startswith('oes/')):
            verify_url(rel,m['decoded'][rel],literal=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    for a in ('preview','apply','verify'):group.add_argument('--'+a,action='store_true')
    group.add_argument('--rollback',metavar='BACKUP_BASENAME')
    a=parser.parse_args()
    import fcntl,signal
    os.umask(0o077)
    root,home=locate()
    def interrupted(*args):raise InterruptedError('Interrupted')
    signal.signal(signal.SIGHUP,interrupted);signal.signal(signal.SIGTERM,interrupted)
    with (home/'.jyu-full-sync.lock').open('a+b') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if a.rollback:
            if not re.fullmatch(r'jyu-oes-backup-[a-zA-Z0-9_]+',a.rollback):raise ValueError('Use exact backup basename')
            backup=home/a.rollback
            if backup.resolve()!=backup or not backup.is_dir():raise ValueError('Invalid backup directory')
            m=json.loads((backup/'manifest.json').read_text())
            if m['root']!=str(root):raise ValueError('Backup webroot mismatch')
            restore(root,backup,m['rows']);print('ROLLED BACK',backup);return
        report_quota()
        files=prepare_incremental(root)
        z,m=package(files)
        deploy(root,home,z,m,'--preview' if a.preview else '--verify' if a.verify else '--apply',verify_incremental)

if __name__=='__main__':
    try:main()
    except Exception as exc:raise SystemExit('STOPPED: '+str(exc))
