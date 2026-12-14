# JYU scientific upgrade — R13.8 follow-up candidate, 2026-12-14

**Use the updated 1.494 MB ZIP.** It supersedes the package at a2f29f10107a0b627a6724b3eccaddefe310c27c, whose history is preserved.

- Archive: JYU-3D-R138.zip; bytes: 1,493,852; SHA-256: ae8f99a3e2e08f81e1b6d96851c376cd48911c4de61de811bfebf9cc8a428cbc
- Scientific source: 2163d4be0d7c4fd2a04181ca3c9aa046f3125607
- Payload manifest SHA-256: ee395e83220fe05f023b0e9da001f54e6a2532aa6afa12b527e550dbb10ba139
- 28 web files, 61 existing dependency hashes, 35 ZIP entries checked across the outer and inner ZIPs.
- Compared with the previous R13.8 package, 26 of 28 web payload files are byte-identical. Only the two JS files change (573 decoded bytes of additional payload in total). No new scientific CSV is added in this follow-up.
- Existing bundled and prior R13.8 baselines remain accepted, with unrecognized content refused. Reuse the earlier 49-dataset, 84,130-record inventory; not a new server count.
- Historical NuDat/AME2026 reference and external columns carry independent quality classifications. A missing historical systematics flag does not imply a measured value. The comparison difference has its own quality classification. G toggles the grid.
- 24 packaged scientific unit checks passed in an ECMAScript isolate; all payload SHA-256 hashes and ZIP CRCs checked. Native Node, browser and live JYU validation have not been performed. Cross-source covariance import remains outstanding.

## Mac / JYU installation

Download the ZIP and its checksum from this branch. In Terminal:

```bash
cd ~/Downloads
shasum -a 256 JYU-3D-R138.zip
# Must equal ae8f99a3e2e08f81e1b6d96851c376cd48911c4de61de811bfebf9cc8a428cbc
unzip JYU-3D-R138.zip
cd JYU-3D-R138
python3 verify_science.py && python3 jyu_sync.py --preview
```

Use a clean extraction folder (do not mix with older releases). Node.js and Python 3 are needed. Connect to JYU VPN when SSH requires it. Review quota and dependency output; apply only if the preview succeeds.

```bash
python3 jyu_sync.py --apply && python3 jyu_sync.py --verify
```

The installer retains private backups; use its printed exact backup name for rollback. Do not bypass unrecognized-baseline or dependency checks. Inspect the scientific controls and figure exports in a real browser after installation.

中文：此次继续更新仅修改两个 JavaScript 文件，其他 26 个网站文件保持原样，未新增核数据 CSV。保留现有 JYU 数据及依赖文件，检查各列独立的质量标记，恢复 G 键网格切换。24 项打包科学测试通过，仍须在本地 Node、实际浏览器和 JYU 服务器验证。先校验下载文件并预览，再执行上传；如依赖或基线检查失败，不要强制覆盖。
