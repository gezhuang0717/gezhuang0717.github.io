# CoN_PT standalone share page

The target URL is https://users.jyu.fi/~zgexy/CoN_PT/. The only primary
navigation tabs are Chart of nuclides and Periodic table & origin of the
elements. The Author: Zhuang Ge link opens the original JYU homepage.
All original scientific controls remain within the respective tab.

The installer reads the three existing JYU HTML source pages, including legacy
gzip storage, and reuses their exact chart and periodic markup, stylesheet and
script references. It does not duplicate JS/CSS/data or alter the original
website. Output is bounded to 512 KiB; the actual size is printed in preview.
The shared main chart data-save key is namespaced for the mirror.

Run from Mac Terminal using the downloaded installer:

```bash
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --preview' < ~/Downloads/CoN_PT_install.py
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --apply' < ~/Downloads/CoN_PT_install.py
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --verify' < ~/Downloads/CoN_PT_install.py
```

The apply command only changes CoN_PT/index.html and performs two exact-byte
public HTTPS checks, rolling back a failed write. No full ZIP is uploaded.
Future changes to original tool HTML require rerunning this small mirror
generator. Shared data and JavaScript URLs remain on JYU; no separate database
is needed. No original HTML or configuration file is modified.

This branch does not deploy GitHub Pages or JYU. The browser test intercepts
only the candidate document while requesting existing assets from the real
JYU server. It validates 116Sn, 96Ag, 208Pb, AME and model series and CSV,
all 118 periodic-table elements, Origins, author link, both tabs, persistence,
and three viewport sizes. Actual installation requires the user's JYU SSH.
