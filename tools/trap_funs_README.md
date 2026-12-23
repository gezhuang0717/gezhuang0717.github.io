# trap_funs standalone interactive ion-trap website

One common generator, six small localized HTML pages per site, no copy of
scientific datasets, JS or CSS. Five primary tabs: Penning trap, MR-TOF,
TOF-ICR, PI-ICR, RFQ / Paul trap. Only the Traps repository has the sixth
Laser cooling tab and its existing extended RFQ workbench. Penning includes
the original calculators and a collapsible trap zoo. The original modes
and scripts remain in place. The unrelated legacy half-life and quiz nodes
are hidden only because the unchanged games initializer requires them.
No nuclear chart or element table is included. The Contaminants (with the trap
simulation) and Bonding sub-tabs of the MR-TOF, TOF-ICR, PI-ICR and Penning tools
reuse the shared periodic-table.js, loaded only when one of them is opened
(static/js/trap-ions.js).

Author: Zhuang Ge links to the hosting site's own homepage. One six-language
selector preserves the selected topic; changing language reloads the simulations.
The scientific implementations and data are the original site-specific versions.

The standard-library installer uses the verified CoN_PT transaction pattern.
JYU usage:

```bash
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --preview' < trap_funs_install.py
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --apply' < trap_funs_install.py
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --verify' < trap_funs_install.py
```

Only six managed HTML files under trap_funs/ are written. No .htaccess
or existing Lab/Games files are touched. On GitHub build-tree mode:
`python tools/trap_funs_install.py --build-tree --root public --base-url "$SITE_BASE_URL"`.
Browser acceptance supports candidate, built and live modes. Candidates must
pass before production integration.

After installing the JYU trap_funs pages, add the direct Blog link without a full site upload:

```bash
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --apply' < trap_funs_blog_install.py
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --verify' < trap_funs_blog_install.py
```

The Blog updater preserves all original HTML and the existing CoN_PT card, inserts exactly one localized trap_funs card after it, retains existing gzip/plain storage, backs up originals privately and rolls back if exact live response verification fails.
