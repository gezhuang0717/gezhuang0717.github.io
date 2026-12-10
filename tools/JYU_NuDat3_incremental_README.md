# JYU NuDat3 small incremental update

Pinned scientific source: 5847ef001ce71e327569711f25ff9579082821e9. 49 files, 6,041,736 bytes, 46 catalogue entries. No changes to the underlying data, including units, uncertainties, flags and provenance. The example catalogue remains independent of AME2026.

The installer updates only missing exact data files and the one known example-base attribute in the six Lab, six Lab panel and six CoN_PT pages. It preserves the original plain/gzip storage of each HTML page and refuses to replace conflicting scientific files or unknown HTML sources. It never writes .htaccess or modifies JavaScript, and does not delete old examples.

Run --preview first. The actual JYU quota -v output must identify the exact karahka2.cc.jyu.fi:/home numeric block row. The conservative estimate includes 16 KiB allocation, maximum transient HTML replacement, and 2 MiB reserve. A failed quota check blocks writes. The soft quota and its grace period are still separate constraints. Apply downloads only missing pinned files to memory, verifies their Git blob hashes and catalogue membership, checks the existing public responses, backs up affected HTML privately, publishes data then chart references and verifies all public bytes. A failure attempts exact rollback.

```bash
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --preview' < JYU_NuDat3_install.py
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --apply' < JYU_NuDat3_install.py
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --verify' < JYU_NuDat3_install.py
```

This branch is independent; no production deployment or JYU full-package promotion is triggered. Browser candidate tests intercept only the changed HTML and newly supplied dataset files; all other scientific resources are fetched from the live JYU server. Actual authenticated JYU installation and quota verification remain local-server operations.
