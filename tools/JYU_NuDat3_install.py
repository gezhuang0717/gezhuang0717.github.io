#!/usr/bin/env python3
"""Targeted, quota-guarded JYU NuDat3 installation. Python 3.8+ stdlib.
Only data/examples/nudat3/ and exact example-base attributes in 18 chart
pages can change. Preserve old example files, scientific JS, HTML storage
encoding and all .htaccess files. No full website deployment.
"""
import argparse
import concurrent.futures
import csv
import gzip
import hashlib
import io
import os
from pathlib import Path
import pwd
import re
import stat
import subprocess
import tempfile
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

BASE = "https://users.jyu.fi/~zgexy/"
COMMIT = "5847ef001ce71e327569711f25ff9579082821e9"
RAW = "https://raw.githubusercontent.com/gezhuang0717/gezhuang0717.github.io/" + COMMIT + "/static/data/examples/nudat3/"
WEBROOT = Path("/autowebhome/home/zgexy/public_html")
DIRECTORY = "data/examples/nudat3/"
NEW = (BASE + DIRECTORY).encode()
OLD = (BASE + "data/examples/jyu-lab/").encode()
LANGS = ("", "zh-hans/", "fi/", "de/", "ja/", "fr/")
PAGES = tuple(l+p+"/index.html" for l in LANGS for p in ("lab","lab-panel")) + tuple("CoN_PT/"+n+".html" for n in ("index","zh","fi","de","ja","fr"))
MANIFEST = {
    "catalogue.csv": [
        8835,
        "c50a0cac35901370cf7ec15b006c1de710005e9e"
    ],
    "catalogue.txt": [
        8290,
        "66b71c28a2cedbce7dc2f629add259479b6f2e22"
    ],
    "JYFLTRAP_2021_2026_mass_excess.csv": [
        26355,
        "32b9b8c9cfed3c682cd73e2856af5924d3869fbe"
    ],
    "JYFLTRAP_2021_2026_scope.csv": [
        20290,
        "feac2f44c4467fa72fd4e44da55a5bc295c1febe"
    ],
    "JYFLTRAP_96mAg_excitation_energy_2024.csv": [
        66,
        "a43ddfce787ab98709cf6f9e1b9727990852e6c2"
    ],
    "JYFLTRAP_Ag95_96_96m_97_mass_excess_2024.csv": [
        172,
        "34e63c2c8eb81d8e9cc0b97821d1079d8097fa6c"
    ],
    "NUBASE2026_114Ag_known_states.csv": [
        108,
        "4b077512839318ce0350aa9cdd94c7c48a3e0279"
    ],
    "NuDat3_BE2_transition_ratio.csv": [
        25159,
        "7510b6ce591948955ba97cdadb52969af26d90f8"
    ],
    "NuDat3_binding_energy_LDM_fit_residual.csv": [
        333713,
        "98f8aa4256e00e374522996600d765b4700071be"
    ],
    "NuDat3_binding_energy_per_nucleon.csv": [
        260285,
        "d454b3b2e067d271e07a23fdb43df393b6b4e74a"
    ],
    "NuDat3_cumulative_fission_yield_Cf252.csv": [
        90537,
        "ccdf7ad050597826cc32943142ea272b16bc01f9"
    ],
    "NuDat3_cumulative_fission_yield_Pu239.csv": [
        89590,
        "ac6952d6e660c208db2e69745fa717bf08f4225d"
    ],
    "NuDat3_cumulative_fission_yield_Pu241.csv": [
        87013,
        "6590f2405c770d6a03a2c9dfd0b794ea7a5ea9d0"
    ],
    "NuDat3_cumulative_fission_yield_U235.csv": [
        89686,
        "485e5a66db0412200270cd572fbb875e80985796"
    ],
    "NuDat3_cumulative_fission_yield_U238.csv": [
        89884,
        "4532f1db387e677274804e8fefb28dc69faf2313"
    ],
    "NuDat3_delta_Q_alpha.csv": [
        332971,
        "02811fadad36fce9506ea18eebc132e70f6186ad"
    ],
    "NuDat3_E0plus_first.csv": [
        21186,
        "c301e8f3ea0369702b6a9e979b39c7ae7c894ede"
    ],
    "NuDat3_E2plus_first.csv": [
        38617,
        "1e8bf74c0d82301ab89d54d997995a797b5bf9d4"
    ],
    "NuDat3_E2plus_second.csv": [
        25967,
        "8ccccdd03a16ac38241766de95865d889372c210"
    ],
    "NuDat3_E3minus_first.csv": [
        19718,
        "a0c4d5b34b373eec66be73d2a8fea1b2f688e669"
    ],
    "NuDat3_E4plus_first.csv": [
        36172,
        "4c0b88a9bab6e88edf2e27ce4e48fc6d80f045f5"
    ],
    "NuDat3_first_excited_state_energy.csv": [
        126653,
        "d2ef2b4025577c6157f7065d3c6c07877e078dcf"
    ],
    "NuDat3_ground_state_half_life.csv": [
        203000,
        "5869c10bb9d32665b455b5fab6a52266237371f0"
    ],
    "NuDat3_ground_state_mass_excess.csv": [
        192018,
        "53dedb1ffded6f5029d61f5e0471abf415bcf622"
    ],
    "NuDat3_independent_fission_yield_Cf252.csv": [
        90591,
        "6658a4296c73375ee630308ed5771f2fcbf9e15c"
    ],
    "NuDat3_independent_fission_yield_Pu239.csv": [
        89698,
        "ca55558af8b8bb6ab0733517b54711194858e023"
    ],
    "NuDat3_independent_fission_yield_Pu241.csv": [
        86387,
        "7a7e0cb8372cf9911f911862dce97d042ff2ce1e"
    ],
    "NuDat3_independent_fission_yield_U235.csv": [
        89126,
        "646c2996afe0fbafd191229fca550d4d59f258b2"
    ],
    "NuDat3_independent_fission_yield_U238.csv": [
        89404,
        "f04eaaac58e883567d08c834c94e3622c2771af5"
    ],
    "NuDat3_neutron_pairing_gap.csv": [
        353060,
        "8054f7f2bf2b9a17a8e26f37737190276e0d05d7"
    ],
    "NuDat3_neutron_separation_energy.csv": [
        226940,
        "5e5ca5d6bdd2fb8390dc8ed3edbd9e8095247577"
    ],
    "NuDat3_proton_separation_energy.csv": [
        223403,
        "b988ec964afb0fdba5432865e29a67431a39cb80"
    ],
    "NuDat3_Q_alpha.csv": [
        229159,
        "2b813d03b367181cf82928128f1894a4718b3b95"
    ],
    "NuDat3_Q_beta_minus_1n.csv": [
        213437,
        "0f3c935a47c6dd3a7ff13b8d9c7701c0b86bc931"
    ],
    "NuDat3_Q_beta_minus_2n.csv": [
        323431,
        "ca74b65d8f2900138af9ab8d00d8d253012cbdf1"
    ],
    "NuDat3_Q_beta_minus.csv": [
        217859,
        "891ef7b4dc83a2c2a96dcf9e8d40cb9e603b981c"
    ],
    "NuDat3_Q_beta_plus.csv": [
        239209,
        "5fd35641bfabb9ab1ac5198b7a403e68ac47ae77"
    ],
    "NuDat3_Q_double_beta_minus.csv": [
        199813,
        "e6c97030d19c59248d5e2f87a363c6ad4a450fd3"
    ],
    "NuDat3_Q_double_EC.csv": [
        205955,
        "6d09fcf3ea45d169524d6c069eeb2e70a4f01c1f"
    ],
    "NuDat3_Q_EC_proton.csv": [
        208074,
        "f22a7fe056ec8c5aec39091461549792dac055a1"
    ],
    "NuDat3_Q_electron_capture.csv": [
        220411,
        "660730d898c0629dbbfb9c7de34aa80ba748e0f2"
    ],
    "NuDat3_quadrupole_deformation_beta2.csv": [
        45942,
        "86a7a6f1dea17aa9c5f43a0eb19b38ae0aa4a928"
    ],
    "NuDat3_R42_energy_ratio.csv": [
        66775,
        "4343967ad5dd29c1adb36afc9ae9477912cf5697"
    ],
    "NuDat3_source_excited_levels.csv": [
        34698,
        "c0eaba2a387d2df179eda6fe1c2518dcb6c7f1fc"
    ],
    "NuDat3_thermal_neutron_capture_cross_section.csv": [
        21409,
        "5099eceb1633b034feb7a7ad9491bf2cfc7cca6a"
    ],
    "NuDat3_thermal_neutron_fission_cross_section.csv": [
        3266,
        "03d72a9ef4529481f09936d037b3417a278de4e4"
    ],
    "NuDat3_two_neutron_separation_energy.csv": [
        223008,
        "9f4b9031a261588ea3a5bcaf1b5a7193539e5d9f"
    ],
    "NuDat3_two_proton_separation_energy.csv": [
        213457,
        "490e768e08c3ea132a8024d54d7322d17a37ec93"
    ],
    "README.txt": [
        939,
        "cc76df28cc150c7decf1fbbf6212dd6954823fc6"
    ]
}
MAX_HTML = 4*1024*1024
MIB = 1024*1024
# Conservative 16 KiB block estimate plus 2 MiB metadata/rounding margin.
BLOCK = 16*1024
RESERVE = 2*MIB

def gitsha(b):
    return hashlib.sha1(("blob "+str(len(b))+"\0").encode()+b).hexdigest()

def sha(b):
    return hashlib.sha256(b).hexdigest()

def decoded(b):
    p=gzip.decompress(b) if b.startswith(b"\x1f\x8b") else b
    if len(p)>MAX_HTML:raise ValueError("Oversized HTML")
    return p

def repack(old,plain):
    return gzip.compress(plain,compresslevel=9,mtime=0) if old.startswith(b"\x1f\x8b") else plain

def patch(old):
    body=decoded(old)
    pattern=rb'(data-nc-example-base\s*=\s*["\'])([^"\']+)(["\'])'
    matches=list(re.finditer(pattern,body))
    if len(matches)!=1:raise ValueError("Expected exactly one chart example-base attribute")
    m=matches[0]
    if m[2] not in (OLD,NEW):
        raise ValueError("Unexpected chart example base: "+repr(m[2]))
    if m[2]==NEW:return old
    revised=body[:m.start(2)]+NEW+body[m.end(2):]
    assert revised.replace(NEW,OLD,1)==body
    return repack(old,revised)

def target(root,rel):
    p=root.joinpath(*rel.split("/"))
    if root not in p.parents or p.resolve()!=p:
        raise ValueError("Unsafe path or symlink: "+rel)
    if p.exists() and (not p.is_file() or p.stat().st_uid!=os.getuid()):
        raise ValueError("Not an owned regular file: "+rel)
    return p

def payload(name,b):
    size,digest=MANIFEST[name]
    if len(b)!=size or gitsha(b)!=digest:
        raise ValueError("Pinned Git blob mismatch: "+name)
    if b.startswith(b"\x1f\x8b"):raise ValueError("Expected original plain CSV/TXT: "+name)
    return b

def read_url(url,limit,expected_origin,exact_path=True):
    req=Request(url,headers={"Accept-Encoding":"identity","Cache-Control":"no-cache"})
    with urlopen(req,timeout=45) as r:
        if r.status!=200 or urlsplit(r.geturl()).netloc!=expected_origin:
            raise ValueError("Unexpected HTTP response: "+url)
        if exact_path and urlsplit(r.geturl()).path!=urlsplit(url).path:
            raise ValueError("Unexpected HTTP redirect: "+url)
        data=r.read(limit+1)
        if len(data)>limit:raise ValueError("Oversized response: "+url)
        enc=(r.headers.get("Content-Encoding") or "").lower().strip()
        if enc=="gzip" and data.startswith(b"\x1f\x8b"):data=gzip.decompress(data)
        elif enc not in ("","identity") or data.startswith(b"\x1f\x8b"):
            raise ValueError("Incorrect HTTP encoding: "+url)
        if len(data)>limit:raise ValueError("Oversized decoded response: "+url)
        return data

def fetch_one(name):
    return payload(name,read_url(RAW+name,MANIFEST[name][0],"raw.githubusercontent.com"))

def validate_catalogue(b):
    entries=list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"))))
    names=[r["filename"] for r in entries]
    expected=set(n for n in MANIFEST if n.endswith(".csv") and n!="catalogue.csv")
    if len(names)!=len(set(names)) or set(names)!=expected:
        raise ValueError("Catalogue does not match pinned dataset set")
    return len(names)

def public(rel,expected):
    urls=[rel]
    if rel.endswith("/index.html"):urls.append(rel[:-len("index.html")])
    for p in urls:
        b=read_url(BASE+p+"?nudatcheck="+str(time.time_ns()),MAX_HTML,"users.jyu.fi")
        if b!=expected:raise ValueError("HTTPS content mismatch: "+p)

def round_alloc(n):
    return ((n+BLOCK-1)//BLOCK)*BLOCK

def plan(root):
    data=[];pages=[]
    for name,(size,digest) in MANIFEST.items():
        p=target(root,DIRECTORY+name)
        if p.exists():
            # Never overwrite divergent existing scientific evidence.
            payload(name,p.read_bytes())
        else:data.append((name,p,size))
    for rel in PAGES:
        p=target(root,rel)
        if not p.is_file():raise ValueError("Missing chart page: "+rel)
        old=p.read_bytes()
        new=patch(old)
        pages.append((rel,p,old,new,stat.S_IMODE(p.stat().st_mode)))
    added=sum(round_alloc(n) for _,_,n in data)
    # Include simultaneous old/new HTML during atomic replacements. Never
    # infer that re-encoding frees quota; negative savings are not credited.
    grows=sum(max(0,round_alloc(len(n))-round_alloc(len(o))) for _,_,o,n,_ in pages)
    peak=max((round_alloc(len(n)) for _,_,o,n,_ in pages if n!=o),default=0)
    needed=added+grows+peak+RESERVE if data or any(o!=n for _,_,o,n,_ in pages) else 0
    return data,pages,needed

def quota_info():
    # JYU quota -v reports blocks (1 KiB), or a wrapped filesystem name.
    # Fail closed for any unknown format. Soft quota is reported separately.
    q=subprocess.run(["quota","-v"],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=30)
    text=q.stdout
    print("SERVER QUOTA:\n"+text.rstrip(),flush=True)
    lines=text.splitlines()
    matches=[]
    for i,line in enumerate(lines):
        if "karahka2.cc.jyu.fi:/home" not in line:continue
        remainder=line.split("karahka2.cc.jyu.fi:/home",1)[1].strip()
        if not remainder and i+1<len(lines):remainder=lines[i+1].strip()
        tokens=remainder.split()
        if len(tokens)<3:continue
        try:used,soft,hard=(int(x.rstrip("*"))*1024 for x in tokens[:3])
        except ValueError:continue
        if hard>0 and used>=0:matches.append((used,soft,hard))
    if len(matches)!=1:
        raise ValueError("Cannot establish exact web quota from quota -v; no writes authorized")
    return matches[0]

def quota_gate(need):
    used,soft,hard=quota_info()
    free=hard-used
    print("Hard quota headroom:",free,"bytes; conservative incremental requirement:",need,"bytes",flush=True)
    if soft and used+need>soft:
        print("WARNING: above soft quota; grace expiry still requires storage reduction.",flush=True)
    if need and free<need:
        raise ValueError("Insufficient hard-quota headroom. Do not apply; use lightweight deployment or remote examples.")
    return free

def atomic(p,old,new,mode=0o644):
    actual=p.read_bytes() if p.exists() else None
    if actual!=old:raise ValueError("Concurrent change: "+str(p))
    p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".nudat3-",dir=p.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(new);f.flush();os.fsync(f.fileno());os.fchmod(f.fileno(),mode)
        if (p.read_bytes() if p.exists() else None)!=old:
            raise ValueError("Concurrent change: "+str(p))
        if old is None:os.link(tmp,p)
        else:os.replace(tmp,p)
        if p.read_bytes()!=new:raise ValueError("Disk readback mismatch: "+str(p))
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def verify(root):
    for name in MANIFEST:
        p=target(root,DIRECTORY+name);b=payload(name,p.read_bytes());public(DIRECTORY+name,b)
    n=validate_catalogue(target(root,DIRECTORY+"catalogue.csv").read_bytes())
    for rel in PAGES:
        p=target(root,rel);b=p.read_bytes()
        if patch(b)!=b:raise ValueError("Old example-base still present: "+rel)
        public(rel,decoded(b))
    print("VERIFIED:",len(MANIFEST),"exact datasets/metadata files;",n,"catalogue entries;",len(PAGES),"chart pages; directory and literal HTTPS routes",flush=True)

def apply(root,home):
    import fcntl
    with (home/".jyu-full-sync.lock").open("a+b") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        missing,pages,need=plan(root)
        quota_gate(need)
        # Fetch to memory only (about 6 MiB). Validate pinned identity before
        # any writes. No ZIP or staging data are placed in the webroot.
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            fetched=dict(zip([x[0] for x in missing],pool.map(fetch_one,[x[0] for x in missing])))
        cat=fetched.get("catalogue.csv")
        if cat is None:cat=target(root,DIRECTORY+"catalogue.csv").read_bytes()
        validate_catalogue(cat)
        if any(p.read_bytes()!=old for _,p,old,_,_ in pages):
            raise ValueError("Chart source changed during fetch")
        # Confirm actual HTTP transport of existing source pages before editing.
        for rel,p,old,new,mode in pages:public(rel,decoded(old))
        quota_gate(need)
        changed=[r for r in pages if r[2]!=r[3]]
        backup=Path(tempfile.mkdtemp(prefix="jyu-nudat3-backup-",dir=home))
        for rel,p,old,new,mode in changed:
            b=backup/rel;b.parent.mkdir(parents=True,exist_ok=True);b.write_bytes(old)
            if b.read_bytes()!=old:raise ValueError("Backup readback failed")
        print("Verified private backup:",backup,flush=True)
        created=[];attempted=[];newdirs=[]
        try:
            dest=root/DIRECTORY
            absent=[];p=dest
            while not p.exists():absent.append(p);p=p.parent
            for d in reversed(absent):
                d.mkdir(mode=0o755);d.chmod(0o755);newdirs.append(d)
            # Catalogue last, only once all its CSV payloads exist.
            for name,p,size in sorted(missing,key=lambda x:x[0]=="catalogue.csv"):
                created.append((p,fetched[name]))
                atomic(p,None,fetched[name])
            for rel,p,old,new,mode in changed:
                attempted.append((p,old,new,mode))
                atomic(p,old,new,mode)
            verify(root)
        except BaseException:
            for p,old,new,mode in reversed(attempted):
                if p.exists() and p.read_bytes()==new:atomic(p,new,old,mode)
            for p,b in reversed(created):
                if p.exists() and p.read_bytes()==b:p.unlink()
            for d in reversed(newdirs):
                try:d.rmdir()
                except OSError:pass
            print("Installation failed; rollback attempted. Backup retained:",backup,flush=True)
            raise
        print("ACCEPTED; original examples, JavaScript and .htaccess unchanged.",flush=True)

def self_test():
    sample=b'<section data-nc-example-base="'+OLD+b'"><p>science</p></section>'
    assert patch(sample)==sample.replace(OLD,NEW)
    z=gzip.compress(sample)
    assert decoded(patch(z))==sample.replace(OLD,NEW)
    assert patch(patch(z))==patch(z)
    assert patch(patch(sample))==patch(sample)
    for wrong in (b"<p>no chart</p>",sample+sample,sample.replace(OLD,b"https://example.org/")):
        try:patch(wrong)
        except ValueError:pass
        else:raise AssertionError("Unrecognized page was accepted")
    assert len(MANIFEST)==49 and sum(v[0] for v in MANIFEST.values())==6041736
    assert len(set(PAGES))==18
    print("SELF TEST PASS: plain/gzip preservation, idempotency, exact attribute scope, unknown-source rejection and pinned manifest.")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group(required=True)
    for name in ("preview","apply","verify","self-test","source-check"):
        modes.add_argument("--"+name,action="store_true")
    a=parser.parse_args()
    if a.self_test:self_test();return
    if a.source_check:
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            b=dict(zip(MANIFEST,pool.map(fetch_one,MANIFEST)))
        print("SOURCE CHECK PASS:",len(b),"Git blob identities;",validate_catalogue(b["catalogue.csv"]),"catalogue entries",flush=True)
        return
    if pwd.getpwuid(os.getuid()).pw_name!="zgexy":raise ValueError("Expected zgexy JYU account")
    root=WEBROOT.resolve(strict=True);home=Path.home().resolve()
    if root==home or root in home.parents:raise ValueError("Unsafe private backup location")
    if a.preview:
        data,pages,need=plan(root)
        print("Pinned source:",COMMIT)
        print("Missing files:",len(data),"bytes:",sum(x[2] for x in data))
        print("Chart references to update:",sum(o!=n for _,_,o,n,_ in pages),"/",len(pages))
        for rel,p,old,new,mode in pages:print("UPDATE" if new!=old else "UNCHANGED",rel,"gzip" if old.startswith(b"\x1f\x8b") else "plain")
        print("Required conservative additional headroom:",need,"bytes",flush=True)
        quota_gate(need)
        print("PREVIEW PASS; no files written.")
    elif a.verify:verify(root)
    else:apply(root,home)

if __name__=="__main__":
    try:main()
    except Exception as e:raise SystemExit("STOPPED: "+str(e))
