# JYU incremental update — OES49.7 (18 December 2026)

**Preferred JYU update: one Python file, no full website ZIP.** It targets 264 pinned scientific files (78,934,341 source bytes in scope, not the download size), including chart/Studio scripts, OES and LD labs, both figure atlas languages and the selected scientific examples and evaluated data. Files whose decoded bytes already match their pinned Git blob are reused. Only remaining files are downloaded individually from the pinned source commit `18875eb838b81d6112536df3418ea62a62d936f2`. Existing lab source script/style tags are parsed and refreshed, then the six CoN_PT pages are generated afresh, not regex-edited. The exact parsed module list is validated before any write. Unrelated paths are not copied or deleted. Gzip storage follows the existing unconditional Apache encoding policy; no .htaccess edit.

## Commands — JYU VPN, Bash terminal
Download [JYU_Incremental_OES49_7.py](JYU_Incremental_OES49_7.py) into your local working folder. On your computer run:

```bash
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --preview' < JYU_Incremental_OES49_7.py
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --apply' < JYU_Incremental_OES49_7.py
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --verify' < JYU_Incremental_OES49_7.py
```

Check preview first. It writes no public files, prints exact changed paths and estimated logical growth/temporary allocation/backup size. It does use JYU outbound HTTPS to download missing assets into memory. If network, quota, required Lab/Games markup, unsafe paths or hash checks fail, stop; no bypass. Apply takes the existing deployment lock, creates a private original-byte backup, uses atomic replacement per file and checks disk and HTTPS; automatically rolls back attempted changes on failure. Use the printed exact backup basename for explicit rollback:

```bash
ssh zgexy@jalava.cc.jyu.fi 'python3 -I -u - --rollback jyu-oes-backup-XXXXXXXX' < JYU_Incremental_OES49_7.py
```

Local test (no real SSH/network; uses synthetic fixture): `python3 -m unittest -v test_JYU_Incremental_OES49_7.py` from this folder. It passed rebuilding six deliberately malformed mirrors, missing menu injection, content-addressed unchanged-file reuse, preview, mock verification failure/rollback, apply, idempotence, unrelated-file preservation and manual restore. This is not a real JYU deployment. The existing remote Lab must contain the scientific chart and other required source blocks; this incremental script will reject unsupported pages rather than blindly replace them. The 264 static files do not mean 264 updates; the real change count is determined by preview. The full site package is not required for this targeted update.

## 中文
优先使用单个 Python 增量脚本，不下载网站全量压缩包。固定源版本 18875eb，比较 264 个科学文件的 Git blob，完全相同的文件复用，仅逐个下载变化或缺失文件。精确解析并更新现有 Lab 的脚本与样式引用，然后重新生成六语言 CoN_PT 页面，严格检查 3D JSON 模块清单。保留无关内容、备份、原子逐文件替换、磁盘及 HTTPS 校验和回滚。先 preview 核对配额与路径，再 apply、verify。脚本本地模拟测试通过，未连接或写入 JYU 主机。若网络或源页面结构不满足，停止并查看报告，不要强制绕过。 
