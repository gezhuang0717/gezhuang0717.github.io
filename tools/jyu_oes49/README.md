> Current preferred replacement: [OES49.7 single-file incremental updater](../jyu_incremental_oes49_7/README.md). Historical notes below are retained for provenance; do not use the historical patch against current JYU.

> **Superseded for live recovery (2026-12-18).** The old CoN_PT HTML lacks a required script and cannot safely be repaired by changing query strings. Do not apply this historical OES49 patch to the currently broken JYU mirror. Use the reviewed `tools/CoN_PT_install.py` six-page repair first; afterwards use the complete validated JYU artifact for the new manuscript features. The previous patch predates the local figure atlas.

# JYU university-server incremental deployment OES49
Pinned source: https://github.com/gezhuang0717/gezhuang0717.github.io/commit/495d0adee2bb659f199daf924740684bffc618fb
The JYU CoN/PT live site is independently hosted; on Dec 18 it still lacked the 16 OES filters. This patch is a compact alternative to the full site release and retains the previously used gzip-aware preview, verified atomic update and private rollback workflow. It includes the LD laboratory and figure atlas in addition to the earlier OES scripts.
Download the three individual files in this folder: build.py, jyu_patch.template.py, test_patch.py. Put them alongside each other and execute:
```bash
python3 build.py
cd JYU-OES49
python3 jyu_patch.py --test
python3 jyu_patch.py --preview
```
Review quota and changed paths; only if acceptable:
```bash
python3 jyu_patch.py --apply
python3 jyu_patch.py --verify
python3 jyu_patch.py --preview
```
Use JYU VPN if necessary; verify Jalava SSH host key before first connection. Requires JYU account zgexy access, not supplied to the website source build. No upload is performed by build.py. The installer will reject changed files or unsupported pages rather than erase them. The 21 public assets are checked against Git object IDs; a complete existing covariance matrix is reused, otherwise the pinned matrix is fetched and verified. Keep the original private backup basename. Run --rollback BACKUP_BASENAME if restoration is needed. No .htaccess edit.
Chinese: 下载本目录三个单独文件，运行 build.py 生成完整小补丁，先 --test 和 --preview，确认配额与路径后 --apply、--verify。GitHub 提交本身不代表 JYU 已部署。预览不写公开网页，保留私有回滚目录。
