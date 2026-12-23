#!/usr/bin/env python3
"""Create and safely install the standalone trap_funs sharing page.
Derived from the verified CoN_PT installer. Existing science assets are reused;
only six managed HTML pages are written. Python 3.8+ standard library.
"""
import argparse
import gzip
import hashlib
import html
import json
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import stat
import tempfile
import time
from urllib.parse import urljoin, urlsplit, unquote
from urllib.request import Request, urlopen

JYU_BASE = "https://users.jyu.fi/~zgexy/"
BASE = JYU_BASE
SITES = (
    JYU_BASE,
    "https://gezhuang0717.github.io/",
    "https://gezhuang0717.github.io/igisol.github.io/",
    "https://gezhuang0717.github.io/traps.github.io/",
)

def configure_site(base):
    global BASE
    base=base.rstrip("/")+"/"
    if base not in SITES:raise ValueError("Unsupported CoN_PT site base: "+base)
    BASE=base

def storage_scope():
    return "CoN-PT" if BASE==JYU_BASE else "CoN-PT-"+(urlsplit(BASE).path.strip("/").replace(".","-") or "main")
WEBROOT = Path("/autowebhome/home/zgexy/public_html")
FOLDER = "trap_funs"
MARKER = "<!-- trap_funs standalone mirror; managed by trap_funs_install.py -->"
SOURCE_PAGES = ("lab/index.html", "games/index.html", "lab-panel/index.html")
# code: (existing JYU prefix, HTML language, native name, selector label, two tab labels)
LANGS = {
    "en": ("", "en-US", "English", "Language", "Chart of nuclides", "Periodic table & origin of the elements"),
    "zh": ("zh-hans/", "zh-CN", "中文", "语言", "核素图", "元素周期表与元素的起源"),
    "fi": ("fi/", "fi-FI", "Suomi", "Kieli", "Nuklidikartta", "Jaksollinen järjestelmä ja alkuaineiden alkuperä"),
    "de": ("de/", "de-DE", "Deutsch", "Sprache", "Nuklidkarte", "Periodensystem & Herkunft der Elemente"),
    "ja": ("ja/", "ja-JP", "日本語", "言語", "核図表", "周期表と元素の起源"),
    "fr": ("fr/", "fr-FR", "Français", "Langue", "Carte des nucléides", "Tableau périodique et origine des éléments"),
}
def page_name(lang):
    return "index.html" if lang == "en" else lang + ".html"

def source_pages(lang):
    return tuple(LANGS[lang][0]+p for p in SOURCE_PAGES)

def mirror_url(lang):
    return BASE+FOLDER+"/"+("" if lang == "en" else page_name(lang))

ALL_SOURCES = tuple(p for lang in LANGS for p in source_pages(lang))
MAX_TOTAL_OUTPUT = 4 * 1024 * 1024
MAX_PAGE = 4 * 1024 * 1024
MAX_OUTPUT = 768 * 1024
def sha(data):
    return hashlib.sha256(data).hexdigest()

def decoded(raw):
    return gzip.decompress(raw) if raw.startswith(b"\x1f\x8b") else raw

def fetch(url):
    req=Request(url,headers={"Accept-Encoding":"identity","Cache-Control":"no-cache",
                            "User-Agent":"trap_funs-validation/1.0"})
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


TOPICS = {
    "en": ("Trap funs — interactive ion traps", "Penning trap", "MR-TOF", "TOF-ICR", "PI-ICR", "RFQ / Paul trap", "Laser cooling", "Trap zoo"),
    "zh": ("离子阱互动实验", "彭宁阱", "MR-TOF", "TOF-ICR", "PI-ICR", "RFQ / 保罗阱", "激光冷却", "离子阱图鉴"),
    "fi": ("Interaktiiviset ioniloukut", "Penning-loukku", "MR-TOF", "TOF-ICR", "PI-ICR", "RFQ / Paul-loukku", "Laserjäähdytys", "Loukkutyypit"),
    "de": ("Interaktive Ionenfallen", "Penning-Falle", "MR-TOF", "TOF-ICR", "PI-ICR", "RFQ / Paul-Falle", "Laserkühlung", "Fallentypen"),
    "ja": ("イオントラップのインタラクティブ実験", "ペニングトラップ", "MR-TOF", "TOF-ICR", "PI-ICR", "RFQ / ポールトラップ", "レーザー冷却", "トラップ図鑑"),
    "fr": ("Pièges à ions interactifs", "Piège de Penning", "MR-TOF", "TOF-ICR", "PI-ICR", "RFQ / piège de Paul", "Refroidissement laser", "Types de pièges"),
}
KEYS = ("penning","mr","tof","pi","rfq","laser")
META = ("zg-gloss-data","zg-figure-notes","zg-tool-steps","zg-cooling-i18n")
CORE_JS = set(("zg-ui.js glossary.js zg-export.js trap-motion.js trap2d.js trap3d.js physics.js "
               "calibration.js workbenches.js topic-navigation.js decimal-controls.js lab-calculators.js "
               "trap-zoo.js trap-design.js games.js research-data.js cyclotron-calculator.js cyclotron-ui.js "
               "setup-store.js page-words.js trap-ions.js wb-plot.js ame-reference.js lab-ame.js mathieu-core.js figure-style.js").split())
OPTIONAL_PREFIXES=("rfq-","cooling-","laser-cooling","laser-lab","paul-cooling","neutral-cooling")
PANEL_VERSION="?v=20261227"
REQUIRED_JS={"zg-export.js","trap-motion.js","trap2d.js","trap3d.js","physics.js",
             "calibration.js","workbenches.js","trap-ions.js","topic-navigation.js","trap-design.js","games.js"}
TRACK={"div","section","script","details"}
def trap_site():
    return BASE.endswith("/traps.github.io/")

class Node:
    def __init__(self,tag,start,opening,attrs):
        self.tag=tag;self.start=start;self.opening=opening;self.end=None;self.attrs=attrs
        self.a=dict(attrs)
    def hasclass(self,k):
        return k in (self.a.get("class") or "").split()

class Parse(HTMLParser):
    """Only track explicitly closed structural tags; HTML optional p/li/option
    end tags are irrelevant. Preserve exact original ranges."""
    def __init__(self,s):
        super().__init__(convert_charrefs=False)
        self.s=s;self.lines=[0]+[m.end() for m in re.finditer("\n",s)]
        self.nodes=[];self.tags=[];self.stacks={k:[] for k in TRACK}
        self.feed(s);self.close()
        if any(self.stacks.values()):raise ValueError("Unclosed structural HTML tag")
    def pos(self):
        l,c=self.getpos();return self.lines[l-1]+c
    def handle_starttag(self,tag,attrs):
        p=self.pos();n=Node(tag,p,p+len(self.get_starttag_text()),attrs)
        self.tags.append(n)
        if tag in TRACK:
            self.stacks[tag].append(n);self.nodes.append(n)
        else:n.end=n.opening
    def handle_startendtag(self,tag,attrs):
        p=self.pos();n=Node(tag,p,p+len(self.get_starttag_text()),attrs);n.end=n.opening;self.tags.append(n)
    def handle_endtag(self,tag):
        if tag not in TRACK:return
        if not self.stacks[tag]:raise ValueError("Unmatched "+tag)
        n=self.stacks[tag].pop();n.end=self.s.index(">",self.pos())+1
    def one(self,pred,required=True):
        ns=[n for n in self.nodes if pred(n)]
        if len(ns)>1 or (required and not ns):raise ValueError("Expected one structural block, found "+str(len(ns)))
        return ns[0] if ns else None
    def byid(self,key,required=True):
        return self.one(lambda n:n.a.get("id")==key,required)
    def part(self,n):
        return self.s[n.start:n.end]

def tag_html(tag,attrs):
    return "<"+tag+"".join(" "+k if v is None else ' '+k+'="'+html.escape(v,quote=True)+'"' for k,v in attrs)+">"

def edited(s,changes):
    for start,end,value in sorted(changes,reverse=True):
        s=s[:start]+value+s[end:]
    return s

def local_rel(url):
    u=urlsplit(url);b=urlsplit(BASE)
    if (u.scheme,u.netloc)!=(b.scheme,b.netloc) or not u.path.startswith(b.path):return None
    rel=unquote(u.path[len(b.path):])
    if not rel or any(x in (".","..") for x in Path(rel).parts):return None
    return rel

def asset_url(v,source):
    return urljoin(BASE+source,v)

def transform(fragment,source,lang,deps,drop=(),section_ids=(),embedded_ids=()):
    doc=Parse(fragment)
    remove=[]
    for n in doc.nodes:
        if n.a.get("id") in drop or (n.tag=="script" and (n.a.get("src") or n.a.get("id") in META)):
            remove.append((n.start,n.end,""))
    # Remove nested edits within an already removed ancestor.
    remove=[x for x in remove if not any(y[0]<=x[0] and x[1]<=y[1] and x!=y for y in remove)]
    changes=list(remove)
    for n in doc.tags:
        if any(a<=n.start<b for a,b,_ in remove):continue
        if n.tag=="link" and (n.a.get("href") or "").split("?")[0].endswith(".css"):
            changes.append((n.start,n.opening,""));continue
        attrs=list(n.attrs);out=[];changed=False
        for k,v in attrs:
            if v and k in ("href","src","poster") or (v and k.startswith("data-") and (
                v.startswith(("/","https://","http://","../","./")) and
                ("/data/" in v or v.endswith("/") or k.endswith(("-url","-base"))))):
                if not v.startswith(("mailto:","tel:","data:","javascript:","blob:")):
                    if v.startswith("#"):
                        key=v[1:]
                        if key in embedded_ids:pass
                        else:v=asset_url(v,source);changed=True
                    else:
                        u=asset_url(v,source)
                        rel=local_rel(u)
                        if rel and (k in ("src","poster") or k.startswith("data-")) and rel.startswith(("data/","js/","css/","img/","vendor/")):
                            deps.add(rel)
                        # Relative URLs in the extracted markup refer to the
                        # original document's directory, never trap_funs/.
                        if not v.startswith(("/","https://","http://")):
                            v=u;changed=True
                        if k=="href" and "data-rfq-workbench-link" in n.a and trap_site():
                            v=mirror_url(lang)+"#rfq-workbench";changed=True
            out.append((k,v))
        if n.a.get("id") in section_ids:
            out=[(k,v) for k,v in out if k!="hidden"]
            out.append(("data-tf-tool",n.a["id"].removeprefix("g-") if hasattr(str,"removeprefix") else n.a["id"][2:]))
            out.append(("hidden",None));changed=True
        if changed:changes.append((n.start,n.opening,tag_html(n.tag,out)))
    return edited(fragment,changes)

CSS = """
*{box-sizing:border-box}
body{margin:0;color:var(--zg-ink,#172334);background:var(--zg-soft,#f7f9fc);font:16px/1.5 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
button,input,select,textarea{font:inherit;max-width:100%}a{color:var(--zg-blue,#2457a5)}
[hidden]{display:none!important}.tf-shell{max-width:1500px;margin:auto;padding:0 clamp(8px,2.4vw,36px) 28px}
.tf-top{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:10px 0 8px;font-size:.88rem}
.tf-author a{color:inherit;text-decoration:underline;text-underline-offset:3px}
.tf-top label{display:flex;align-items:center;gap:8px}.tf-top select{padding:5px 8px;border:1px solid var(--zg-line,#cbd5e1);border-radius:7px;background:var(--zg-card,#fff);color:var(--zg-ink,#172334)}
#tf-tabs{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:4px;padding:4px;border:1px solid var(--zg-line,#cbd5e1);border-radius:11px;background:var(--zg-card,#fff);margin-bottom:14px}
#tf-tabs button{border:0;border-radius:8px;padding:12px 8px;cursor:pointer;background:transparent;color:inherit;font-weight:650;line-height:1.3}
#tf-tabs button[aria-selected="true"]{background:#2457a5;color:#fff}
#tf-tabs button:focus-visible{outline:2px solid #2563eb;outline-offset:3px}
.tf-content,.zg-games,.zg-lab{min-width:0;max-width:100%}
.tf-shell .zg-topic-nav,.tf-shell #g-hl,.tf-shell #g-quiz{display:none!important}
.tf-shell canvas,.tf-shell img{max-width:100%}
.tf-shell h2{line-height:1.3}.tf-zoo{margin:1rem 0}.tf-zoo summary{cursor:pointer;font-weight:600}
@media(max-width:480px){body{font-size:15px}#tf-tabs{grid-template-columns:repeat(2,minmax(0,1fr))}#tf-tabs button{padding:9px 5px;font-size:.9rem}.tf-shell{padding-inline:7px}}
"""
JS = """
(function(){
 const tabs=[...document.querySelectorAll('#tf-tabs [role=tab]')];
 const lab=document.getElementById('tf-penning'),games=document.querySelector('[data-games]');
 const rfq=document.getElementById('tf-rfq-workbench');
 const sections=[...document.querySelectorAll('[data-tf-tool]')];
 const hashes={penning:'#penning-motion',mr:'#g-mr',tof:'#g-tof',pi:'#g-pi',rfq:'#g-rfq',laser:'#g-laser'};
 const subHashes={
   penning:{classic:'#penning-motion',advanced:'#penning-motion-advanced',fancier:'#penning-motion-fancier',contaminants:'#penning-contaminants',bonding:'#penning-bonding',measure:'#penning-measure'},
   mr:{classic:'#g-mr',advanced:'#g-mr-workbench',contaminants:'#g-mr-contaminants',bonding:'#g-mr-bonding',measure:'#g-mr-measure'},
   tof:{classic:'#g-tof',advanced:'#g-tof-workbench',fancier:'#g-tof-fancier',contaminants:'#g-tof-contaminants',bonding:'#g-tof-bonding',measure:'#g-tof-measure'},
   pi:{classic:'#g-pi',fancier:'#g-pi-fancier',contaminants:'#g-pi-contaminants',bonding:'#g-pi-bonding',measure:'#g-pi-measure'}
 };
 const rootFor=key=>key==='penning'?lab.querySelector('[data-local-tabs]'):sections.find(s=>s.dataset.tfTool===key);
 const keyForHash=h=>Object.keys(hashes).find(k=>hashes[k]===h||Object.values(subHashes[k]||{}).includes(h))
   ||(h==='#rfq-workbench'?'rfq':null)
   ||(h&&document.getElementById(h.slice(1))?.closest('#tf-penning')?'penning':null)
   ||(h?document.getElementById(h.slice(1))?.closest('[data-tf-tool]')?.dataset.tfTool:null);
 function selectedHash(key){
   const selected=rootFor(key)?.querySelector('[data-local-tab][aria-selected="true"]')?.dataset.localTab;
   return subHashes[key]?.[selected]||hashes[key];
 }
 function saveHash(key){
   const u=new URL(location.href);u.hash=selectedHash(key);history.replaceState(null,'',u);
 }

 function activate(key,write){
   if(!tabs.some(t=>t.dataset.tfTab===key))key='penning';
   tabs.forEach(b=>{const on=b.dataset.tfTab===key;b.setAttribute('aria-selected',String(on));b.tabIndex=on?0:-1;});
   lab.hidden=key!=='penning';games.hidden=key==='penning';
   sections.forEach(s=>s.hidden=s.dataset.tfTool!==key);
   if(rfq)rfq.hidden=key!=='rfq';
   if(write)saveHash(key);
   document.documentElement.dataset.tfActive=key;
   requestAnimationFrame(()=>{window.dispatchEvent(new Event('resize'));requestAnimationFrame(()=>window.dispatchEvent(new Event('resize')));});
 }
 function fromHash(){
   activate(keyForHash(location.hash)||'penning',false);
 }
 tabs.forEach((b,i)=>{
   b.addEventListener('click',()=>activate(b.dataset.tfTab,true));
   b.addEventListener('keydown',e=>{let j;if(e.key==='ArrowRight')j=(i+1)%tabs.length;else if(e.key==='ArrowLeft')j=(i+tabs.length-1)%tabs.length;else if(e.key==='Home')j=0;else if(e.key==='End')j=tabs.length-1;
   if(j!==undefined){e.preventDefault();activate(tabs[j].dataset.tfTab,true);tabs[j].focus();}});
 });
 // Local tabs update their selected state before these delegated listeners run.
 function saveSubtab(e){
   if(!e.target.closest('[data-local-tab]'))return;
   const key=document.documentElement.dataset.tfActive;
   if(key&&subHashes[key])saveHash(key);
 }
 document.addEventListener('click',saveSubtab);
 document.addEventListener('keydown',e=>{if(['ArrowRight','ArrowLeft','Home','End'].includes(e.key))saveSubtab(e);});
 const lang=document.getElementById('tf-language');
 lang.addEventListener('change',()=>{const u=new URL(lang.value,location.href);u.search=location.search;u.hash=selectedHash(document.documentElement.dataset.tfActive)||hashes.penning;location.assign(u.href);});
 window.addEventListener('hashchange',fromHash);
 window.addEventListener('load',()=>window.dispatchEvent(new Event('resize')));
 fromHash();
})();
"""

def page_script():
    """The Traps site gives the ID penning-motion to its Advanced workbench, so its tabs need other links."""
    if not trap_site():return JS
    js=JS
    for old,new in (("hashes={penning:'#penning-motion'","hashes={penning:'#penning-tools'"),
                    ("penning:{classic:'#penning-motion',advanced:'#penning-motion-advanced',fancier:'#penning-motion-fancier'",
                     "penning:{classic:'#penning-tools',advanced:'#penning-motion',fancier:'#calibrated-frequencies'")):
        if js.count(old)!=1:raise ValueError("Unexpected page script")
        js=js.replace(old,new)
    return js

def make_page(sources,lang):
    pages=source_pages(lang)
    lab,game,style=(Parse(sources[p].decode("utf-8-sig")) for p in pages)
    deps=set()
    labroot=lab.one(lambda n:n.tag=="div" and n.hasclass("zg-lab") and not n.hasclass("zg-lab-more"))
    game_root=game.one(lambda n:n.tag=="div" and "data-games" in n.a)
    periodic=game.byid("g-ptable")
    cooling=game.byid("g-laser",False)
    if (cooling is not None)!=trap_site():
        raise ValueError("Unexpected laser-cooling availability for "+BASE)
    math=lab.byid("rfq-workbench",False)
    if trap_site() and not math:raise ValueError("Traps RFQ workbench missing")
    ids=["g-mr","g-tof","g-pi","g-rfq"]+(["g-laser"] if trap_site() else [])
    for k in ids:game.byid(k)
    # Preserve the trap zoo under Penning, not as an unrelated visible game.
    zoo=game.one(lambda n:n.tag=="div" and n.hasclass("zg-trapzoo"))
    zoosec=[n for n in game.nodes if n.tag=="section" and n.start<zoo.start and zoo.end<=n.end and game_root.start<n.start<game_root.end]
    if not zoosec:raise ValueError("Missing trap-zoo section")
    zoosec=min(zoosec,key=lambda n:n.end-n.start)
    # Extract the original game root, minus the periodic table and trap zoo.
    # The invisible half-life and quiz nodes are needed by unmodified games.js.
    gr=game.part(game_root)
    removals=[(n.start-game_root.start,n.end-game_root.start,"") for n in (periodic,zoosec)]
    gr=edited(gr,removals)
    original_parts=[lab.part(labroot),gr,game.part(zoosec)]+([lab.part(math)] if math else [])
    embedded_ids={n.a["id"] for p in original_parts for n in Parse(p).tags if n.a.get("id")}
    lp=transform(original_parts[0],pages[0],lang,deps,embedded_ids=embedded_ids)
    gp=transform(gr,pages[1],lang,deps,section_ids=ids,embedded_ids=embedded_ids)
    zp=transform(original_parts[2],pages[1],lang,deps,embedded_ids=embedded_ids)
    mp=transform(lab.part(math),pages[0],lang,deps,embedded_ids=embedded_ids) if math else ""
    if not any(n.a.get("id")=="penning-motion" for n in Parse(lp).tags):
        # The Traps source uses this ID inside its Advanced mode; the outer
        # top-level share link still selects Penning by the URL hash.
        lp='<div id="penning-motion">'+lp+'</div>'
    styles=[];seen=set()
    for doc,source in ((style,pages[2]),(lab,pages[0]),(game,pages[1])):
        for n in doc.tags:
            if n.tag!="link" or not n.a.get("href"):continue
            u=asset_url(n.a["href"],source);rel=local_rel(u)
            if not rel or not rel.endswith(".css") or rel in seen:continue
            name=rel.rsplit("/",1)[-1]
            if not ("zg-rainbow" in name or name in ("workbenches.css","figure-style.css") or name.startswith(("rfq-","cooling-"))):continue
            deps.add(rel);seen.add(rel);styles.append(tag_html("link",[("rel","stylesheet"),("href",u)]))
    if not any("zg-rainbow" in x for x in seen):raise ValueError("Missing shared tool CSS")
    scripts=[];seen=set()
    # Use original per-site dependencies and order. The export library was
    # non-deferred on Lab, so place it before any deferred tool script.
    found={}
    for doc,source in ((lab,pages[0]),(game,pages[1])):
        for n in doc.nodes:
            if n.tag!="script" or not n.a.get("src"):continue
            u=asset_url(n.a["src"],source);rel=local_rel(u)
            if not rel:continue
            name=rel.rsplit("/",1)[-1]
            if name not in CORE_JS and not (trap_site() and name.startswith(OPTIONAL_PREFIXES)):continue
            found.setdefault(name,(u,rel,n,source))
    if "trap-ions.js" not in found:
        # Pre-rendered Games/Lab pages (JYU) predate this script: address it and the panel it
        # loads through the periodic-table files of the same Games page.
        urls={}
        for n in game.nodes:
            if n.tag=="script" and n.a.get("src"):
                name=n.a["src"].split("?")[0].rsplit("/",1)[-1]
                if name in ("periodic-table-core.js","periodic-table.js"):urls[name]=asset_url(n.a["src"],pages[1])
        if len(urls)!=2 or not periodic.a.get("data-src"):raise ValueError("Missing periodic-table scripts")
        panel=urls["periodic-table.js"].split("?")[0]
        src=panel.rsplit("/",1)[0]+"/trap-ions.js"
        # The files may be newer than the page, so do not reuse the page's cache keys.
        attrs=[("data-core",urls["periodic-table-core.js"].split("?")[0]+PANEL_VERSION),("data-panel",panel+PANEL_VERSION),
               ("data-src",asset_url(periodic.a["data-src"],pages[1]))]
        # "Measure the mass" needs two more scripts beside the panel; without them the sub-tab is left out.
        folder=panel.rsplit("/",1)[0]+"/"
        attrs+=[(k,folder+name+PANEL_VERSION) for k,name in (("data-measure-core","measure-lab-core.js"),("data-measure","measure-lab.js"))]
        entry=(src+PANEL_VERSION,local_rel(src),Node("script",0,0,attrs),pages[1])
        found={k:v for name,old in found.items() for k,v in (((("trap-ions.js"),entry),(name,old)) if name=="topic-navigation.js" else ((name,old),))}
    # Same case: saving and loading, and the words for the translated pages, beside the panel.
    folder=found["trap-ions.js"][0].split("?")[0].rsplit("/",1)[0]+"/"
    for name in ("setup-store.js",)+(("page-words.js",) if lang!="en" else ()):
        if name not in found:url=folder+name;found[name]=(url+PANEL_VERSION,local_rel(url),Node("script",0,0,[]),pages[1])
    order=list(found)
    if "zg-export.js" in order:
        order.remove("zg-export.js");order.insert(0,"zg-export.js")
    if not REQUIRED_JS<=set(order):raise ValueError("Missing shared scripts: "+str(sorted(REQUIRED_JS-set(order))))
    if trap_site() and not {"laser-cooling.js","paul-cooling.js","neutral-cooling.js","rfq-mathieu.js"}<=set(order):
        raise ValueError("Incomplete Traps advanced dependencies")
    for name in order:
        u,rel,n,source=found[name];deps.add(rel)
        a=[("defer",None),("src",u)]
        for k,v in n.attrs:
            if k.startswith("data-") and v:
                if v.startswith(("/","https://","http://","../","./")):
                    v=asset_url(v,source)
                    dr=local_rel(v)
                    if dr and dr.startswith(("data/","js/")):deps.add(dr)
                    if dr=="data/periodic-table.json":deps.update(("data/ame2026.json","data/nubase2026.json","data/ionization-energies.json"))
                a.append((k,v))
            elif k=="integrity":a.append((k,v))
        scripts.append(tag_html("script",a)+"</script>")
    metadata=[]
    for k in META:
        n=lab.byid(k,False)
        doc=lab
        if not n:n=game.byid(k,False);doc=game
        if n:metadata.append(doc.part(n))
    if trap_site() and not any("zg-cooling-i18n" in x for x in metadata):raise ValueError("Missing cooling translations")
    _,locale,_,language_label,*_=LANGS[lang]
    title,*labels=TOPICS[lang]
    count=6 if trap_site() else 5
    options="".join('<option value="'+html.escape(mirror_url(k),quote=True)+'"'+(" selected" if lang==k else "")+'>'+html.escape(v[2])+'</option>' for k,v in LANGS.items())
    buttons=[]
    for i,k in enumerate(KEYS[:count]):
        panel="tf-penning" if k=="penning" else "g-"+k
        buttons.append('<button type="button" role="tab" id="tf-tab-'+k+'" data-tf-tab="'+k+'" aria-controls="'+panel+'" aria-selected="'+("true" if i==0 else "false")+'"'+(' tabindex="-1"' if i else '')+'>'+html.escape(labels[i])+'</button>')
    markup="\n".join((
        "<!doctype html>",MARKER,'<html lang="'+locale+'"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        '<meta name="author" content="Zhuang Ge"><title>'+html.escape(title)+'</title>',
        '<link rel="canonical" href="'+mirror_url(lang)+'">',*styles,'<style>'+CSS+'</style>',*scripts,
        '</head><body><main class="tf-shell"><div class="tf-top"><label for="tf-language">'+html.escape(language_label)+'<select id="tf-language">'+options+'</select></label><div class="tf-author"><a href="'+html.escape(BASE,quote=True)+'" target="_blank" rel="noopener">Author: Zhuang Ge</a></div></div>',
        '<h1 style="font-size:1.35rem;margin:.5rem 0">'+html.escape(title)+'</h1>',
        '<div id="tf-tabs" role="tablist" aria-label="'+html.escape(title,quote=True)+'">'+"".join(buttons)+'</div>',
        '<div class="tf-content"><div id="tf-penning" role="tabpanel" aria-labelledby="tf-tab-penning">'+lp+'<details class="tf-zoo"><summary>'+html.escape(labels[-1])+'</summary>'+zp+'</details></div>',
        gp,
        ('<div id="tf-rfq-workbench" hidden>'+mp+'</div>') if mp else "",
        '</div>',*metadata,'<script>'+page_script()+'</script>','</main></body></html>',''
    ))
    # The old source has no duplicate IDs between independent tool roots.
    # Reject unexpected collisions rather than silently breaking selectors.
    parsed=Parse(markup)
    names=[n.a["id"] for n in parsed.tags if n.a.get("id")]
    duplicates=sorted({n for n in names if names.count(n)>1})
    if duplicates:raise ValueError("Duplicate tool IDs: "+str(duplicates))
    # Strong site-specific restriction, also checked in browser acceptance.
    if not trap_site() and any(n.a.get("id")=="g-laser" for n in parsed.tags):
        raise ValueError("Laser cooling leaked into a non-Traps site")
    result=markup.encode("utf-8")
    if len(result)>MAX_OUTPUT:raise ValueError("Standalone page exceeds 768 KiB")
    return result,sorted(deps)

def path_under(root,rel):
    path=root.joinpath(*Path(rel).parts)
    if root not in path.resolve().parents and path.resolve()!=root:raise ValueError("Path outside webroot: "+rel)
    if path.resolve()!=path:raise ValueError("Refusing symlink: "+rel)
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
    for rel in ALL_SOURCES:
        b=path_under(root,rel).read_bytes()
        if len(b)>MAX_PAGE:raise ValueError("Oversized source: "+rel)
        plain=decoded(b)
        if len(plain)>MAX_PAGE:raise ValueError("Oversized decoded source: "+rel)
        sources[rel]=plain
    return sources

def build_all(sources):
    pages={};deps=set()
    for lang in LANGS:
        data,shared=make_page(sources,lang)
        pages[page_name(lang)]=data;deps.update(shared)
    if sum(map(len,pages.values()))>MAX_TOTAL_OUTPUT:
        raise ValueError("Six-language mirror exceeds 4 MiB budget")
    return pages,sorted(deps)

def verify_public(expected):
    for name,data in expected.items():
        suffixes=("","index.html") if name=="index.html" else (name,)
        for suffix in suffixes:
            url=BASE+FOLDER+"/"+suffix+"?trapfunscheck="+str(time.time_ns())
            got=fetch(url)
            if got!=data:raise ValueError("Public byte mismatch: "+url)
            print("PASS HTTPS",url.split("?")[0],sha(got),flush=True)

def atomic(path,data,mode=0o644):
    fd,tmp=tempfile.mkstemp(prefix=".trapfuns-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data);f.flush();os.fsync(f.fileno());os.fchmod(f.fileno(),mode)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    for m in ("preview","apply","verify","public-build","build-tree"):
        mode.add_argument("--"+m,action="store_true")
    parser.add_argument("--output",type=Path,help="Local English index.html for --public-build; siblings contain translations")
    parser.add_argument("--base-url",default=JYU_BASE,help="Existing site base for candidate/build-tree only")
    parser.add_argument("--root",type=Path,help="Completed public build directory, only for --build-tree")
    a=parser.parse_args()
    configure_site(a.base_url)
    if a.build_tree:
        if a.root is None or a.output is not None:parser.error("--build-tree requires --root and no --output")
        root=a.root.resolve(strict=True)
        sources=disk_sources(root)
        pages,deps=build_all(sources)
        check_shared(root,deps)
        folder=path_under(root,FOLDER)
        # Never replace an unrelated route or copy any dependency.
        destinations={n:path_under(root,FOLDER+"/"+n) for n in pages}
        for n,p in destinations.items():
            if p.exists() and MARKER.encode() not in p.read_bytes():
                raise ValueError("Existing unrelated file: "+n)
        folder.mkdir(exist_ok=True)
        for n,b in pages.items():
            atomic(destinations[n],b)
            if destinations[n].read_bytes()!=b:raise ValueError("Build readback failed: "+n)
            print("trap_funs BUILT",n,len(b),"bytes",sha(b))
        if disk_sources(root)!=sources:raise ValueError("Source HTML changed")
        print("trap_funs TOTAL",sum(map(len,pages.values())),"bytes;",len(deps),"existing shared assets; no duplicated data",flush=True)
        return
    if a.root is not None:parser.error("--root is only for --build-tree")
    if a.public_build:
        if not a.output:parser.error("--public-build requires --output")
        sources={r:fetch(BASE+r) for r in ALL_SOURCES}
        pages,deps=build_all(sources)
        a.output.parent.mkdir(parents=True,exist_ok=True)
        for name,data in pages.items():
            dest=a.output.parent/name
            dest.write_bytes(data)
            print("CANDIDATE ONLY:",dest,len(data),"bytes; SHA-256",sha(data))
        print("TOTAL:",sum(map(len,pages.values())),"bytes;",len(deps),"shared assets")
        return
    if a.output:parser.error("--output is only for --public-build")
    if BASE!=JYU_BASE:parser.error("SSH deployment modes are JYU-only")
    root=WEBROOT.resolve(strict=True)
    import pwd
    if pwd.getpwuid(os.getuid()).pw_name != "zgexy":raise ValueError("Unexpected JYU account")
    if not (root/"lab/index.html").is_file():raise ValueError("Unexpected webroot")
    folder=path_under(root,FOLDER)
    if folder.exists() and not folder.is_dir():raise ValueError("trap_funs is not a directory")
    destinations={page_name(k):path_under(root,FOLDER+"/"+page_name(k)) for k in LANGS}
    old={name:p.read_bytes() if p.exists() else None for name,p in destinations.items()}
    for name,data in old.items():
        if data is not None and MARKER.encode() not in data:
            raise ValueError("Existing unrelated file will not be overwritten: "+name)
    if a.verify:
        if any(b is None for b in old.values()):raise ValueError("One or more language pages have not been installed")
        verify_public(old);print("VERIFIED; no files written");return
    sources=disk_sources(root)
    pages,deps=build_all(sources)
    check_shared(root,deps)
    for name,data in pages.items():
        print("Output:",destinations[name],"bytes:",len(data),"SHA-256:",sha(data))
    print("Shared existing files/directories:",len(deps))
    print("Total HTML bytes:",sum(map(len,pages.values())))
    print("Additional logical bytes:",sum(len(data)-len(old[name] or b"") for name,data in pages.items()))
    print("No duplicated JS, CSS or scientific data. Only six managed trap_funs HTML files can be written.")
    if a.preview:
        print("PREVIEW COMPLETE; no files written");return
    import fcntl
    home=Path.home().resolve()
    # Use the same deployment lock as the full-site updater, plus the old mirror lock.
    with (home/".jyu-full-sync.lock").open("a+b") as global_lock, (home/".trapfuns-mirror.lock").open("a+b") as lock:
        fcntl.flock(global_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if disk_sources(root)!=sources:raise ValueError("Source changed during preview; retry")
        if any((p.read_bytes() if p.exists() else None)!=old[n] for n,p in destinations.items()):
            raise ValueError("Destination changed concurrently")
        changed=[name for name in pages if pages[name]!=old[name]]
        if not changed:
            verify_public(pages);print("UNCHANGED AND VERIFIED");return
        if any(old[n] is not None for n in changed):
            backup=Path(tempfile.mkdtemp(prefix="trapfuns-backup-",dir=home))
            for n in changed:
                if old[n] is not None:
                    (backup/n).write_bytes(old[n])
                    if (backup/n).read_bytes()!=old[n]:raise ValueError("Backup readback failed")
            print("Private rollback backup:",backup)
        made=not folder.exists()
        if made:
            folder.mkdir(mode=0o755)
            folder.chmod(0o755)
        attempted=[]
        try:
            # Write English last so its selector points to existing translations.
            for n in sorted(changed,key=lambda n:n=="index.html"):
                if (destinations[n].read_bytes() if destinations[n].exists() else None)!=old[n]:
                    raise ValueError("Concurrent destination change: "+n)
                atomic(destinations[n],pages[n]);attempted.append(n)
                if destinations[n].read_bytes()!=pages[n]:raise ValueError("Disk readback failed: "+n)
            verify_public(pages)
            if disk_sources(root)!=sources:raise ValueError("Source changed concurrently")
        except BaseException:
            for n in reversed(attempted):
                p=destinations[n]
                if p.exists() and p.read_bytes()==pages[n]:
                    if old[n] is None:p.unlink()
                    else:atomic(p,old[n])
            if made:
                try:folder.rmdir()
                except OSError:pass
            raise
        print("PUBLISHED AND VERIFIED:",BASE+FOLDER+"/")
        print("Original website source pages unchanged.")

if __name__=="__main__":
    try:main()
    except Exception as e:raise SystemExit("STOPPED: "+str(e))
