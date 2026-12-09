# CoN_PT standalone share page

The target URL is https://users.jyu.fi/~zgexy/CoN_PT/. The only primary
navigation tabs are Chart of nuclides and Periodic table & origin of the
elements. The Author: Zhuang Ge link opens the original JYU homepage.
All original scientific controls remain within the respective tab.

The installer reads the three existing JYU HTML source pages, including legacy
gzip storage, and reuses their exact chart and periodic markup, stylesheet and
script references. It does not duplicate JS/CSS/data or alter the original
website. The English index plus five translated HTML siblings share one asset tree. Each file is bounded to 512 KiB and all six to 2 MiB; preview prints exact sizes. One global language selector controls both tools. Language changes reload the page; the active tab and URL selection are retained and unsaved data triggers a confirmation.
The shared main chart data-save key is namespaced for the mirror.

Run from Mac Terminal using the downloaded installer:

```bash
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --preview' < ~/Downloads/CoN_PT_install.py
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --apply' < ~/Downloads/CoN_PT_install.py
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --verify' < ~/Downloads/CoN_PT_install.py
```

The apply command only changes the six managed CoN_PT HTML files and verifies every public HTML response byte-for-byte, rolling back failed writes. No full ZIP is uploaded.
Future changes to original tool HTML require rerunning this small mirror
generator. Shared data and JavaScript URLs remain on JYU; no separate database
is needed. No original HTML or configuration file is modified.

This branch does not deploy GitHub Pages or JYU. The browser test intercepts
only the candidate document while requesting existing assets from the real
JYU server. It validates 116Sn, 96Ag, 208Pb, AME and model series and CSV,
all 118 periodic-table elements, Origins, author link, both tabs, persistence,
and three viewport sizes. Actual installation requires the user's JYU SSH.

The French mirror also supplies translations for inherited English chart controls without modifying the original scientific pages. The original periodic-table language dropdown is hidden only in CoN_PT to avoid two conflicting language controls.

Language guard regression: the existing measured-mass tool fills a read-only
example preview even for a clean page. This is intentionally excluded from
unsaved-data detection. Browser tests assert that clean language changes do
not prompt and that genuinely entered data produces a confirmation with
working Cancel (preserving input) and Continue behavior.
