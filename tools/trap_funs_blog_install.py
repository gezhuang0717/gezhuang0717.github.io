#!/usr/bin/env python3
"""Add one localized direct trap_funs entry to each existing blog index.
Only six blog HTML files are touched. JYU mode preserves original storage
encoding, uses a private verified backup and shared lock, and rolls back if
any HTTPS check fails. No data assets, .htaccess, old articles or other pages
are changed. Requires Python 3.8+ standard library only.
"""
import argparse
import gzip
import hashlib
import html
from html.parser import HTMLParser
import os
from pathlib import Path
import pwd
import re
import stat
import tempfile
import time
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

JYU = "https://users.jyu.fi/~zgexy/"
SITES = (JYU, "https://gezhuang0717.github.io/",
         "https://gezhuang0717.github.io/igisol.github.io/",
         "https://gezhuang0717.github.io/traps.github.io/")
LANGS = {
    "en": ("", "Blog", "trap_funs — Interactive ion traps",
           "Explore Penning-trap motion, MR-TOF, TOF-ICR, PI-ICR and RFQ / Paul-trap simulations in one interactive website. Available in six languages.",
           "Open trap_funs"),
    "zh": ("zh-hans/", "博客", "trap_funs — 离子阱互动实验",
           "在同一个交互式网页中探索彭宁阱运动、MR-TOF、TOF-ICR、PI-ICR 和 RFQ / 保罗阱模拟。支持六种语言。",
           "打开 trap_funs"),
    "fi": ("fi/", "Blogi", "trap_funs — Interaktiiviset ioniloukut",
           "Tutustu Penning-loukun liikkeeseen sekä MR-TOF-, TOF-ICR-, PI-ICR- ja RFQ / Paul-loukun simulaatioihin yhdessä sivustossa. Saatavilla kuudella kielellä.",
           "Avaa trap_funs"),
    "de": ("de/", "Blog", "trap_funs — Interaktive Ionenfallen",
           "Entdecken Sie Penning-Fallenbewegung sowie MR-TOF-, TOF-ICR-, PI-ICR- und RFQ / Paul-Fallen-Simulationen auf einer Website. In sechs Sprachen verfügbar.",
           "trap_funs öffnen"),
    "ja": ("ja/", "ブログ", "trap_funs — イオントラップのインタラクティブ実験",
           "ペニングトラップ内の運動、MR-TOF、TOF-ICR、PI-ICR、RFQ / ポールトラップのシミュレーションを一つのウェブサイトで探索できます。6言語に対応しています。",
           "trap_funs を開く"),
    "fr": ("fr/", "Blog", "trap_funs — Pièges à ions interactifs",
           "Explorez le mouvement dans un piège de Penning et les simulations MR-TOF, TOF-ICR, PI-ICR et RFQ / piège de Paul sur un même site interactif. Disponible en six langues.",
           "Ouvrir trap_funs"),
}
LASER = {
    "en":" Includes laser cooling and the advanced RFQ workbench.",
    "zh":" 另含激光冷却和高级 RFQ 工作台。",
    "fi":" Sisältää myös laserjäähdytyksen ja RFQ-työpajan.",
    "de":" Mit Laserkühlung und erweitertem RFQ-Arbeitsbereich.",
    "ja":" レーザー冷却と高度な RFQ ワークベンチも含まれます。",
    "fr":" Comprend aussi le refroidissement laser et l’atelier RFQ avancé.",
}
BEGIN = "<!-- trap_funs blog entry: managed start -->"
END = "<!-- trap_funs blog entry: managed end -->"
ID = "trapfuns-blog-entry"
MAX_BYTES = 2 * 1024 * 1024
MAX_GROWTH = 64 * 1024

def base_url(s):
    s = s.rstrip("/") + "/"
    if s not in SITES:
        raise ValueError("Unsupported hosting base: " + s)
    return s

def blog_rel(lang):
    return LANGS[lang][0] + "posts/index.html"

def target_rel(lang):
    return "trap_funs/index.html" if lang == "en" else "trap_funs/" + lang + ".html"

def target_url(base, lang):
    return base + ("trap_funs/" if lang == "en" else target_rel(lang))

def sha(b):
    return hashlib.sha256(b).hexdigest()

def is_gzip(b):
    return b.startswith(b"\x1f\x8b")

def plain(b):
    p = gzip.decompress(b) if is_gzip(b) else b
    if len(p) > MAX_BYTES:
        raise ValueError("Oversized HTML")
    return p

def store_like(old, body):
    return gzip.compress(body, compresslevel=9, mtime=0) if is_gzip(old) else body

class Scan(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.source = source
        self.offsets = [0]
        self.offsets.extend(m.end() for m in re.finditer("\n", source))
        self.in_main = False
        self.in_h1 = False
        self.heading = []
        self.after_heading = None
        self.after_header = None
        self.h1_count = 0
        self.main_count = 0
        self.links = []
        self.ids = []
        self.feed(source)
        self.close()

    def end_offset(self):
        line, col = self.getpos()
        pos = self.offsets[line - 1] + col
        return self.source.index(">", pos) + 1

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.append(a["id"])
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag == "main":
            self.main_count += 1
            self.in_main = True
        if tag == "h1" and self.in_main:
            self.h1_count += 1
            self.in_h1 = True

    def handle_endtag(self, tag):
        if tag == "h1" and self.in_h1:
            self.in_h1 = False
            self.after_heading = self.end_offset()
        if tag == "header" and self.in_main and self.after_heading is not None and self.after_header is None:
            self.after_header = self.end_offset()
        if tag == "main":
            self.in_main = False

    def handle_data(self, data):
        if self.in_h1:
            self.heading.append(data)

def remove_managed(text):
    if BEGIN not in text and END not in text:
        return text
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
        raise ValueError("Ambiguous existing managed entry; refusing update")
    start = text.index(BEGIN)
    end = text.index(END) + len(END)
    # The insertion has no bytes outside its two markers.
    return text[:start] + text[end:]

def card(base, lang):
    _, _, title, desc, cta = LANGS[lang]
    if base.endswith("/traps.github.io/"):desc += LASER[lang]
    href = html.escape(target_url(base, lang), quote=True)
    return (BEGIN +
            '<article id="' + ID + '" class="zg-card" aria-labelledby="trapfuns-blog-title" '
            'style="margin:1rem 0 1.5rem;padding:1rem;border:1px solid var(--zg-line,#cbd5e1);border-radius:12px;max-width:48rem">'
            '<h2 id="trapfuns-blog-title" style="font-size:1.2rem;font-weight:650;margin:0 0 .45rem">'
            '<a href="' + href + '" style="color:inherit;text-decoration:underline;text-underline-offset:3px">'
            + html.escape(title) + '</a></h2><p style="margin:.4rem 0 .75rem;line-height:1.55">'
            + html.escape(desc) + '</p><p style="margin:0"><a class="zg-btn" href="' + href + '">'
            + html.escape(cta) + ' &rarr;</a></p></article>' + END)

def patch(body, base, lang):
    original = remove_managed(body.decode("utf-8"))
    before = Scan(original)
    expected = "Carnet" if lang == "fr" and base.endswith("/traps.github.io/") else LANGS[lang][1]
    if before.main_count != 1 or before.h1_count != 1 or "".join(before.heading).strip() != expected:
        raise ValueError("Not the expected " + lang + " blog index")
    if ID in before.ids or "trapfuns-blog-title" in before.ids:
        raise ValueError("Unmanaged duplicate entry ID")
    # Prefer immediately after the heading's containing header, keeping
    # every existing article and all other original HTML bytes intact.
    pos = before.after_header or before.after_heading
    # Keep the existing CoN_PT card first; do not modify any of its bytes.
    conpt_end = "<!-- CoN_PT blog entry: managed end -->"
    if original.count(conpt_end)==1:
        pos=original.index(conpt_end)+len(conpt_end)
    if pos is None:
        raise ValueError("Missing blog heading")
    result = original[:pos] + card(base, lang) + original[pos:]
    after = Scan(result)
    if remove_managed(result) != original or after.ids.count(ID) != 1:
        raise ValueError("Failed preservation/uniqueness check")
    expected_links = list(before.links)
    actual_links = list(after.links)
    for _ in range(2):
        actual_links.remove(target_url(base, lang))
    if actual_links != expected_links:
        raise ValueError("Existing links changed")
    return result.encode("utf-8")

def under(root, rel):
    p = root.joinpath(*rel.split("/"))
    if p.resolve() != p or root not in p.parents:
        raise ValueError("Unsafe or symbolic path: " + rel)
    if not p.is_file():
        raise ValueError("Missing existing file: " + rel)
    return p

def check_destination(body, base):
    text = plain(body).decode("utf-8")
    scan = Scan(text)
    expected={"tf-tab-penning","tf-tab-mr","tf-tab-tof","tf-tab-pi","tf-tab-rfq","tf-language"}
    if not expected.issubset(scan.ids):
        raise ValueError("trap_funs destination is missing required scientific tools")
    if ("tf-tab-laser" in scan.ids)!=base.endswith("/traps.github.io/"):
        raise ValueError("Incorrect laser-cooling availability")
    if base not in scan.links:
        raise ValueError("trap_funs destination is missing its hosting homepage link")

def read_url(url):
    req = Request(url, headers={"Accept-Encoding": "identity", "Cache-Control": "no-cache",
                               "User-Agent": "trap_funs-blog-validation/1.0"})
    with urlopen(req, timeout=30) as resp:
        if resp.status != 200 or urlsplit(resp.geturl()).path != urlsplit(url).path or urlsplit(resp.geturl()).netloc != urlsplit(url).netloc:
            raise ValueError("Unexpected HTTP response: " + url)
        b = resp.read(MAX_BYTES + 1)
        if len(b) > MAX_BYTES:
            raise ValueError("Oversized HTTP response")
        enc = (resp.headers.get("Content-Encoding") or "").lower().strip()
        if enc == "gzip" and is_gzip(b):
            return plain(b)
        if enc in ("", "identity") and not is_gzip(b):
            return plain(b)
        raise ValueError("Incorrect HTTP encoding: " + url)

def fresh(url):
    return url + "?trapfunsblogcheck=" + str(time.time_ns())

def public_blog(base, lang, literal=False):
    rel = blog_rel(lang)
    return read_url(fresh(base + (rel if literal else rel[:-len("index.html")])))

def public_target(base, lang):
    check_destination(read_url(fresh(target_url(base, lang))), base)

def verify_public(base, lang, expected):
    for literal in (False, True):
        got = public_blog(base, lang, literal)
        if got != expected:
            raise ValueError("HTTPS content mismatch: " + blog_rel(lang) +
                             " expected " + sha(expected) + ", got " + sha(got))
    print("PASS HTTPS directory + literal:", blog_rel(lang), sha(expected), flush=True)

def atomic(path, expected, data, mode):
    if path.read_bytes() != expected:
        raise ValueError("Concurrent change: " + str(path))
    fd, tmp = tempfile.mkstemp(prefix=".trapfuns-blog-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            os.fchmod(f.fileno(), mode)
        if path.read_bytes() != expected:
            raise ValueError("Concurrent change: " + str(path))
        os.replace(tmp, path)
        if path.read_bytes() != data:
            raise ValueError("Disk readback failed: " + str(path))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def rows_for(root, base, preserve_encoding):
    rows = []
    for lang in LANGS:
        path = under(root, blog_rel(lang))
        old = path.read_bytes()
        if len(old) > MAX_BYTES:
            raise ValueError("Oversized source: " + str(path))
        check_destination(under(root, target_rel(lang)).read_bytes(), base)
        old_plain = plain(old)
        new_plain = patch(old_plain, base, lang)
        new = old if old_plain == new_plain else (store_like(old, new_plain) if preserve_encoding else new_plain)
        rows.append((lang, path, old, new, stat.S_IMODE(path.stat().st_mode), new_plain))
    if sum(max(0, len(new)-len(old)) for _,_,old,new,_,_ in rows) > MAX_GROWTH:
        raise ValueError("Unexpected additional storage above 64 KiB")
    return rows

def report(rows):
    for lang, _, old, new, _, _ in rows:
        print(("UPDATE" if new != old else "UNCHANGED"), blog_rel(lang),
              "gzip" if is_gzip(new) else "plain", len(old), "->", len(new), "bytes")
    print("Net additional logical bytes:", sum(len(r[3])-len(r[2]) for r in rows), flush=True)

def jyu_run(action):
    if pwd.getpwuid(os.getuid()).pw_name != "zgexy":
        raise ValueError("JYU installation requires the zgexy account")
    root = Path("/autowebhome/home/zgexy/public_html").resolve(strict=True)
    home = Path.home().resolve()
    if root == home or root in home.parents:
        raise ValueError("Unsafe private backup location")
    import fcntl
    # Preview is strictly read-only; apply and verify serialize with the
    # full website installer and the trap_funs mirror installer.
    if action == "preview":
        rows = rows_for(root, JYU, True)
        report(rows)
        print("PREVIEW COMPLETE: six existing blog pages only; no files written.")
        return
    with (home/".jyu-full-sync.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        rows = rows_for(root, JYU, True)
        report(rows)
        for lang, path, old, new, mode, new_plain in rows:
            if path.stat().st_uid != os.getuid():
                raise ValueError("Not an owned file: " + str(path))
            public_target(JYU, lang)
            verify_public(JYU, lang, plain(old))
        if action == "verify":
            if any(old != new for _,_,old,new,_,_ in rows):
                raise ValueError("Blog entry needs installation")
            print("VERIFIED: all six blog entries and direct links.")
            return
        changed = [r for r in rows if r[2] != r[3]]
        if not changed:
            print("UP TO DATE AND VERIFIED")
            return
        backup = Path(tempfile.mkdtemp(prefix="trapfuns-blog-backup-", dir=home))
        for lang, path, old, new, mode, new_plain in changed:
            p = backup/(lang+".html")
            p.write_bytes(old)
            if p.read_bytes() != old:
                raise ValueError("Backup readback failed")
        print("Verified private backup:", backup, flush=True)
        attempted = []
        try:
            for row in sorted(changed, key=lambda r: len(r[3])-len(r[2])):
                lang, path, old, new, mode, new_plain = row
                attempted.append(row)
                atomic(path, old, new, mode)
            for lang, path, old, new, mode, new_plain in rows:
                verify_public(JYU, lang, new_plain)
        except BaseException:
            for lang, path, old, new, mode, _ in reversed(attempted):
                if path.read_bytes() == new:
                    atomic(path, new, old, mode)
                elif path.read_bytes() != old:
                    print("MANUAL RECOVERY REQUIRED:", path, "backup", backup/(lang+".html"), flush=True)
            print("Installation failed; rollback attempted. Backup retained:", backup, flush=True)
            raise
        print("PUBLISHED AND VERIFIED: all six JYU blog entries; original article HTML preserved.")

def self_test():
    for base in SITES:
        for lang, (_, title, _, _, _) in LANGS.items():
            if lang == "fr" and base.endswith("/traps.github.io/"):
                title = "Carnet"
            b = ('<!doctype html><html><body><main id=main-content><header><h1>'+title+
                 '</h1></header><section><article><a href="'+base+
                 'posts/welcome/">Previous article</a></article></section></main></body></html>').encode()
            p = patch(b, base, lang)
            assert remove_managed(p.decode()).encode() == b
            assert patch(p, base, lang) == p
            assert Scan(p.decode()).ids.count(ID) == 1
            assert Scan(p.decode()).links.count(target_url(base, lang)) == 2
            assert plain(store_like(gzip.compress(b), p)) == p
            assert store_like(b, p) == p
            assert patch(p, base, lang).count(BEGIN.encode()) == 1
    try:
        patch(b"<main><h1>Wrong</h1></main>", JYU, "en")
    except ValueError:
        pass
    else:
        raise AssertionError("Wrong page accepted")
    # Existing CoN_PT card stays first and byte-identical.
    c=b'<main><header><h1>Blog</h1></header><!-- CoN_PT blog entry: managed start --><article>Existing CoN_PT</article><!-- CoN_PT blog entry: managed end --></main>'
    q=patch(c,JYU,"en")
    assert remove_managed(q.decode()).encode()==c
    assert q.index(b"Existing CoN_PT")<q.index(BEGIN.encode())
    print("SELF TEST PASS: 24 localized site cases; exact preservation including CoN_PT; idempotency; gzip/plain storage; wrong-page rejection.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    for name in ("preview", "apply", "verify", "build-tree", "public-preview", "live-check", "self-test"):
        mode.add_argument("--"+name, action="store_true")
    parser.add_argument("--base-url", default=JYU)
    parser.add_argument("--root", type=Path)
    a = parser.parse_args()
    base = base_url(a.base_url)
    if a.self_test:
        self_test()
        return
    if a.build_tree:
        if a.root is None:
            parser.error("--build-tree requires --root")
        rows = rows_for(a.root.resolve(strict=True), base, False)
        report(rows)
        for _, path, old, new, mode, _ in rows:
            if new != old:
                atomic(path, old, new, mode)
        print("BLOG BUILD PASS: six direct links; existing blog articles preserved.")
        return
    if a.public_preview or a.live_check:
        for lang in LANGS:
            old = public_blog(base, lang)
            new = patch(old, base, lang)
            if a.live_check:
                if new != old:
                    raise ValueError("Expected entry not yet published: "+blog_rel(lang))
                public_target(base, lang)
                verify_public(base, lang, old)
            else:
                print("CANDIDATE PASS", blog_rel(lang), "->", target_url(base, lang), "bytes", len(new)-len(old))
        print("SIX-LANGUAGE BLOG ACCEPTANCE PASS", base)
        return
    if base != JYU or a.root is not None:
        parser.error("SSH installation modes are restricted to the existing JYU webroot")
    jyu_run("preview" if a.preview else "apply" if a.apply else "verify")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit("STOPPED: " + str(exc))
