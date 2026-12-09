#!/usr/bin/env python3
"""Independent JYU two-tab share page. Python 3.8+. No third-party packages.

Preview: ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --preview' < CoN_PT_install.py
Apply:   ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --apply'   < CoN_PT_install.py
Verify:  ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --verify'  < CoN_PT_install.py

Only CoN_PT/index.html is published. Existing website assets are read, never
copied or modified. Any previous page created by this utility is backed up
privately; unrelated files or configurations are not overwritten.
"""
import argparse
import gzip
import hashlib
import html
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import stat
import tempfile
import time
from urllib.parse import urljoin, urlsplit, unquote
from urllib.request import Request, urlopen

BASE = "https://users.jyu.fi/~zgexy/"
WEBROOT = Path("/autowebhome/home/zgexy/public_html")
FOLDER = "CoN_PT"
MARKER = "<!-- CoN_PT standalone mirror; managed by CoN_PT_install.py -->"
SOURCE_PAGES = ("lab/index.html", "games/index.html", "lab-panel/index.html")
MAX_PAGE = 4 * 1024 * 1024
MAX_OUTPUT = 512 * 1024
CHART_JS = (
    "zg-ui.js", "glossary.js", "zg-export.js", "physics.js", "independent-panels.js",
    "chain-plot.js", "figure-style.js", "mass-quantity-menu.js", "ame-evaluated.js",
    "mass-surface.js", "measured-masses.js", "measured-masses-ui.js",
    "chart-user-data.js", "chart-typed-data.js", "chart-classes.js", "chart-stats.js",
    "chart-export.js", "nuclear-card-expansion.js", "nuclear-reference-evidence.js",
    "ame-display-precision.js", "nuclide-chart.js", "chart-workspace.js",
    "decimal-controls.js",
)
PT_JS = ("periodic-table-core.js", "periodic-table.js")
URL_DATA = {
    "data-child","data-lab","data-workspace-route","data-reference-index","data-aux",
    "data-mass-full","data-mass-rounded","data-discovery","data-catalogue","data-ame",
    "data-src","data-reactions","data-ame-2020","data-src-2020","data-catalogue-2020",
    "data-reactions-2020","data-models","data-nc-example-base","data-nc-example-remote-base",
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def decoded(raw):
    return gzip.decompress(raw) if raw.startswith(b"\x1f\x8b") else raw

def fetch(url):
    req=Request(url,headers={"Accept-Encoding":"identity","Cache-Control":"no-cache",
                            "User-Agent":"CoN_PT-validation/1.0"})
    with urlopen(req,timeout=45) as r:
        if not r.geturl().startswith(BASE):
            raise ValueError("Unexpected redirect: "+r.geturl())
        raw=r.read(MAX_PAGE+1)
        enc=(r.headers.get("Content-Encoding") or "").strip().lower()
        if len(raw)>MAX_PAGE: raise ValueError("Oversized response: "+url)
        if enc=="gzip":
            if not raw.startswith(b"\x1f\x8b"): raise ValueError("Invalid gzip: "+url)
            raw=gzip.decompress(raw)
        elif enc not in ("","identity") or raw.startswith(b"\x1f\x8b"):
            raise ValueError("Incorrect HTTP encoding: "+url)
        if len(raw)>MAX_PAGE: raise ValueError("Oversized decoded response: "+url)
        return raw

class Extract(HTMLParser):
    """Preserve exact source ranges; don't serialize or simplify tool markup."""
    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.source=source
        self.lines=[0]+[m.end() for m in re.finditer("\n",source)]
        self.blocks={};self.active=[];self.links=[];self.scripts={};self.tags=[]
        self.feed(source);self.close()
        if self.active: raise ValueError("Unclosed source section/script")
    def pos(self):
        line,col=self.getpos();return self.lines[line-1]+col
    def handle_starttag(self,tag,attrs):
        a=dict(attrs);start=self.pos();end=start+len(self.get_starttag_text())
        self.tags.append((start,end,tag,attrs))
        for item in self.active:
            if item[0]==tag:item[3]+=1
        key=None
        if tag=="section":
            if a.get("id") in ("nuclide-chart","g-ptable"):key=a["id"]
            elif "data-independent-panels" in a:key="independent"
        elif tag=="script" and a.get("id") in ("zg-gloss-data","zg-figure-notes","zg-tool-steps"):
            key=a["id"]
        if key:self.active.append([tag,key,start,1])
        if tag=="link" and a.get("href") and urlsplit(a["href"]).path.endswith(".css"):
            self.links.append(a)
        if tag=="script" and a.get("src"):
            name=urlsplit(a["src"]).path.rsplit("/",1)[-1]
            self.scripts[name]=a
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
    def handle_endtag(self,tag):
        end=self.source.index(">",self.pos())+1
        for item in self.active[:]:
            if item[0]==tag:
                item[3]-=1
                if item[3]==0:
                    if item[1] in self.blocks:raise ValueError("Duplicate tool: "+item[1])
                    self.blocks[item[1]]=self.source[item[2]:end]
                    self.active.remove(item)

def attr_url(url, source):
    return urljoin(BASE+source,url)

def shared_path(url):
    u=urlsplit(url)
    b=urlsplit(BASE)
    if (u.scheme,u.netloc)!=(b.scheme,b.netloc) or not u.path.startswith(b.path):
        return None
    rel=unquote(u.path[len(b.path):])
    if not rel or any(p in (".","..") for p in Path(rel).parts):return None
    return rel

def asset_tag(tag,attrs):
    return "<"+tag+"".join(" "+k if v is None else ' '+k+'="'+html.escape(v,quote=True)+'"' for k,v in attrs)+">"

def normalize(fragment, source, deps):
    doc=Extract(fragment)
    changes=[]
    for start,end,tag,attrs in doc.tags:
        new=[];changed=False
        for k,v in attrs:
            if v and k in ({"href","src","poster"}|URL_DATA) and not v.startswith(("#","mailto:","tel:","data:","javascript:","blob:")):
                resolved=attr_url(v,source)
                if k=="data-lab" and tag=="section" and "data-independent-panels" in dict(attrs):
                    resolved=BASE+FOLDER+"/"
                if k in URL_DATA or k in ("src","poster"):
                    rel=shared_path(resolved)
                    if rel and not rel.startswith(FOLDER+"/"):deps.add(rel)
                # Retain exact original markup unless the URL is actually relative,
                # or a panel's full-view link should remain in the standalone mirror.
                if (not v.startswith(("/","https://","http://"))) or (k=="data-lab" and resolved==BASE+FOLDER+"/"):
                    v=resolved;changed=True
            new.append((k,v))
        if changed:changes.append((start,end,asset_tag(tag,new)))
    for start,end,markup in reversed(changes):fragment=fragment[:start]+markup+fragment[end:]
    return fragment

CSS = """
*{box-sizing:border-box}
html{scroll-behavior:auto}
body{margin:0;color:var(--zg-ink,#172334);background:var(--zg-soft,#f7f9fc);font:16px/1.5 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
button,input,select,textarea{font:inherit;max-width:100%}
a{color:var(--zg-blue,#2457a5)}
[hidden]{display:none!important}
.conpt-shell{max-width:1500px;margin:auto;padding:0 clamp(8px,2.4vw,36px) 28px}
.conpt-author{text-align:right;font-size:.88rem;margin:10px 0 8px}
.conpt-author a{color:inherit;text-decoration:underline;text-underline-offset:3px}
#conpt-tabs{display:grid;grid-template-columns:1fr 1fr;gap:4px;padding:4px;border:1px solid var(--zg-line,#cbd5e1);border-radius:11px;background:var(--zg-card,#fff);margin-bottom:14px}
#conpt-tabs button{border:0;border-radius:8px;padding:12px 8px;cursor:pointer;background:transparent;color:inherit;font-weight:650;line-height:1.3}
#conpt-tabs button[aria-selected="true"]{background:#2457a5;color:white}
#conpt-tabs button:focus-visible{outline:2px solid #2563eb;outline-offset:3px}
.conpt-view{min-width:0;max-width:100%}
.conpt-view>.zg-card{margin:0 0 12px;width:100%;max-width:100%}
#nuclide-chart{max-width:100%}
h2{font-size:clamp(1.2rem,2.2vw,1.65rem);line-height:1.25}
canvas,svg,img{max-width:100%}
table{border-collapse:collapse}
th,td{text-align:left;padding:.3rem}
@media(max-width:480px){body{font-size:15px}#conpt-tabs button{padding:10px 5px;font-size:.89rem}.conpt-shell{padding-inline:7px}.conpt-author{margin-top:7px}}
"""
# The regular chart and popup code share same-origin storage. Give the
# standalone main panel a separate namespace without rewriting the share URL.
INIT = """
Object.defineProperty(window,'ZGIndependentPanels',{configurable:true,set(api){
 const original=api.storageKey;
 if(typeof original==='function')api.storageKey=function(search){
  const u=new URLSearchParams(search);if(!u.has('panelId'))u.set('panelId','CoN-PT');
  return original.call(this,u.toString());
 };
 Object.defineProperty(window,'ZGIndependentPanels',{value:api,writable:true,configurable:true});
}});
"""
TABS = """
(function(){
 const tabs=[document.getElementById('conpt-tab-chart'),document.getElementById('conpt-tab-periodic')];
 const views=[document.getElementById('conpt-chart'),document.getElementById('conpt-periodic')];
 const hashes=['#nuclide-chart','#g-ptable'];
 function select(i,changeHash){
  tabs.forEach((b,j)=>{b.setAttribute('aria-selected',String(j===i));b.tabIndex=j===i?0:-1;views[j].hidden=j!==i;});
  if(changeHash){const u=new URL(location.href);u.hash=hashes[i];history.replaceState(null,'',u);}
  requestAnimationFrame(()=>{window.dispatchEvent(new Event('resize'));requestAnimationFrame(()=>window.dispatchEvent(new Event('resize')));});
 }
 function fromHash(){select(location.hash==='#g-ptable'||location.hash==='#periodic-table'?1:0,false);}
 tabs.forEach((b,i)=>{
  b.addEventListener('click',()=>select(i,true));
  b.addEventListener('keydown',e=>{let n;if(e.key==='ArrowRight'||e.key==='ArrowLeft')n=1-i;else if(e.key==='Home')n=0;else if(e.key==='End')n=1;
   if(n!==undefined){e.preventDefault();select(n,true);tabs[n].focus();}});
 });
 window.addEventListener('hashchange',fromHash);
 fromHash();
})();
"""

def make_page(sources):
    docs={r:Extract(sources[r].decode("utf-8-sig")) for r in SOURCE_PAGES}
    lab,games,panel=(docs[r] for r in SOURCE_PAGES)
    if not {"nuclide-chart","independent"}<=lab.blocks.keys() or "g-ptable" not in games.blocks:
        raise ValueError("Existing site lacks one of the requested tools")
    deps=set()
    chart=normalize(lab.blocks["independent"],SOURCE_PAGES[0],deps)+normalize(lab.blocks["nuclide-chart"],SOURCE_PAGES[0],deps)
    periodic=normalize(games.blocks["g-ptable"],SOURCE_PAGES[1],deps)
    styles=[];seen=set()
    # The existing standalone chart page supplies the fingerprinted rainbow
    # stylesheet containing both chart and periodic-table styles.
    for source,doc in ((SOURCE_PAGES[2],panel),(SOURCE_PAGES[0],lab),(SOURCE_PAGES[1],games)):
        for a in doc.links:
            url=attr_url(a["href"],source);rel=shared_path(url)
            if not rel or rel in seen:continue
            if source!=SOURCE_PAGES[2] and "/main.bundle." in rel:continue
            seen.add(rel);deps.add(rel)
            attrs=[("rel","stylesheet"),("href",url)]
            if a.get("integrity"):attrs.append(("integrity",a["integrity"]))
            styles.append(asset_tag("link",attrs))
    if not any("zg-rainbow" in x for x in seen):raise ValueError("Shared standalone tool stylesheet missing")
    scripts=[]
    for name in CHART_JS+PT_JS:
        source=SOURCE_PAGES[1] if name in PT_JS else SOURCE_PAGES[0]
        doc=docs[source];a=doc.scripts.get(name)
        if not a:
            if name=="glossary.js":continue
            raise ValueError("Required shared script missing from source: "+name)
        url=attr_url(a["src"],source);rel=shared_path(url)
        if not rel:raise ValueError("Shared script outside JYU webroot: "+url)
        deps.add(rel)
        attrs=[("defer",None),("src",url)]
        if a.get("integrity"):attrs.append(("integrity",a["integrity"]))
        scripts.append(asset_tag("script",attrs)+"</script>")
    metadata="".join(lab.blocks.get(k,"") for k in ("zg-gloss-data","zg-figure-notes","zg-tool-steps"))
    result=("\n".join((
        "<!doctype html>",MARKER,'<html lang="en-US"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        '<meta name="author" content="Zhuang Ge">',
        '<meta name="description" content="Interactive chart of nuclides and periodic table, with nuclear data, element origins and scientific plots.">',
        '<title>Chart of nuclides | Periodic table</title>',
        '<link rel="canonical" href="'+BASE+FOLDER+'/">',
        *styles,'<style>'+CSS+'</style>','<script>'+INIT+'</script>',*scripts,
        '</head><body><main class="conpt-shell">',
        '<p class="conpt-author"><a href="'+BASE+'" target="_blank" rel="noopener">Author: Zhuang Ge</a></p>',
        '<div id="conpt-tabs" role="tablist" aria-label="Scientific tools">',
        '<button type="button" id="conpt-tab-chart" role="tab" aria-controls="conpt-chart" aria-selected="true">Chart of nuclides</button>',
        '<button type="button" id="conpt-tab-periodic" role="tab" aria-controls="conpt-periodic" aria-selected="false" tabindex="-1">Periodic table &amp; origin of the elements</button></div>',
        '<div id="conpt-chart" class="conpt-view" role="tabpanel" aria-labelledby="conpt-tab-chart">'+chart+'</div>',
        '<div id="conpt-periodic" class="conpt-view" role="tabpanel" aria-labelledby="conpt-tab-periodic" hidden>'+periodic+'</div>',
        '<noscript>JavaScript is required for these interactive scientific tools.</noscript>',
        metadata,'<script>'+TABS+'</script>','</main></body></html>',''
    ))).encode("utf-8")
    if len(result)>MAX_OUTPUT:raise ValueError("Standalone page exceeds 512 KiB budget")
    return result,sorted(deps)

def path_under(root,rel):
    path=root.joinpath(*Path(rel).parts)
    if root not in path.resolve().parents and path.resolve()!=root:raise ValueError("Path outside webroot: "+rel)
    if path.is_symlink():raise ValueError("Refusing symlink: "+rel)
    return path

def check_shared(root,deps):
    for rel in deps:
        p=path_under(root,rel)
        if rel.endswith("/"):
            if not p.is_dir():raise ValueError("Missing shared directory: "+rel)
            if rel.rstrip("/").endswith("lab-panel") and not (p/"index.html").is_file():raise ValueError("Missing shared popup page")
        elif not p.is_file():raise ValueError("Missing shared file: "+rel)

def disk_sources(root):
    sources={}
    for rel in SOURCE_PAGES:
        b=path_under(root,rel).read_bytes()
        if len(b)>MAX_PAGE:raise ValueError("Oversized source: "+rel)
        plain=decoded(b)
        if len(plain)>MAX_PAGE:raise ValueError("Oversized decoded source: "+rel)
        sources[rel]=plain
    return sources

def verify_public(expected):
    for suffix in ("","index.html"):
        url=BASE+FOLDER+"/"+suffix+"?conptcheck="+str(time.time_ns())
        got=fetch(url)
        if got!=expected:raise ValueError("Public byte mismatch: "+url)
        print("PASS HTTPS",url.split("?")[0],sha(got),flush=True)

def atomic(path,data,mode=0o644):
    fd,tmp=tempfile.mkstemp(prefix=".conpt-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data);f.flush();os.fsync(f.fileno());os.fchmod(f.fileno(),mode)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    for m in ("preview","apply","verify","public-build"):
        mode.add_argument("--"+m,action="store_true")
    parser.add_argument("--output",type=Path,help="Local output file, only for --public-build")
    a=parser.parse_args()
    if a.public_build:
        if not a.output:parser.error("--public-build requires --output")
        sources={r:fetch(BASE+r) for r in SOURCE_PAGES}
        data,deps=make_page(sources)
        a.output.parent.mkdir(parents=True,exist_ok=True)
        a.output.write_bytes(data)
        print("CANDIDATE ONLY:",a.output,len(data),"bytes;",len(deps),"shared assets; SHA-256",sha(data))
        return
    if a.output:parser.error("--output is only for --public-build")
    root=WEBROOT.resolve(strict=True)
    if not (root/"lab/index.html").is_file():raise ValueError("Unexpected webroot")
    # Python 3.8-compatible containment check is used by path_under below.
    folder=path_under(root,FOLDER)
    if folder.exists() and not folder.is_dir():raise ValueError("CoN_PT is not a directory")
    dest=path_under(root,FOLDER+"/index.html")
    if a.verify:
        data=dest.read_bytes()
        if MARKER.encode() not in data:raise ValueError("Not a managed CoN_PT page")
        verify_public(data);print("VERIFIED; no files written");return
    sources=disk_sources(root)
    data,deps=make_page(sources)
    check_shared(root,deps)
    old=dest.read_bytes() if dest.exists() else None
    if old is not None and MARKER.encode() not in old:raise ValueError("Existing unrelated CoN_PT/index.html will not be overwritten")
    print("Source files:",*(r+" "+sha(b) for r,b in sources.items()),sep="\n")
    print("Output:",dest,"bytes:",len(data),"SHA-256:",sha(data))
    print("Shared existing files/directories:",len(deps))
    print("Additional logical bytes:",len(data)-(len(old) if old is not None else 0))
    print("No duplicated JS, CSS or scientific data. Only CoN_PT/index.html can be written.")
    if a.preview:
        print("PREVIEW COMPLETE; no files written");return
    # The only lock and backup writes are private; no parent .htaccess edit.
    import fcntl
    home=Path.home().resolve()
    with (home/".conpt-mirror.lock").open("a+b") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if disk_sources(root)!=sources:raise ValueError("Source changed during preview; retry")
        if (dest.read_bytes() if dest.exists() else None)!=old:raise ValueError("Destination changed concurrently")
        if old==data:
            verify_public(data);print("UNCHANGED AND VERIFIED");return
        if old is not None:
            backup=Path(tempfile.mkdtemp(prefix="conpt-backup-",dir=home))/"index.html"
            backup.write_bytes(old)
            if backup.read_bytes()!=old:raise ValueError("Backup readback failed")
            print("Private rollback backup:",backup)
        made=not folder.exists()
        if made:
            folder.mkdir(mode=0o755)
            folder.chmod(0o755)  # Ensure Apache traversal even with a restrictive login umask.
        try:
            atomic(dest,data)
            if dest.read_bytes()!=data:raise ValueError("Disk readback failed")
            verify_public(data)
            if disk_sources(root)!=sources:raise ValueError("Source changed concurrently")
        except BaseException:
            if dest.exists() and dest.read_bytes()==data:
                if old is None:dest.unlink()
                else:atomic(dest,old)
            if made:
                try:folder.rmdir()
                except OSError:pass
            raise
        print("PUBLISHED AND VERIFIED:",BASE+FOLDER+"/")
        print("Original website source pages unchanged.")

if __name__=="__main__":
    try:main()
    except Exception as e:raise SystemExit("STOPPED: "+str(e))
