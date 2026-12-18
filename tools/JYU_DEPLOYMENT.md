> **For CoN, mass filters, OES, the LD laboratory, manuscript atlas and Studio updates, use the [standalone incremental updater](jyu_incremental_oes49_7/README.md). A full website archive is not required for those targeted changes.** The full-site procedure below is reserved for explicit whole-site replacement.

# Complete JYU website deployment

This replaces the Lab-only patch. The personal website repository is canonical.
GitHub Actions builds all six languages, the complete Hugo website and React using
the JYU base URL, validates internal links, and packages only generated public files.

Download the [current validated JYU-full-website.zip](https://github.com/gezhuang0717/gezhuang0717.github.io/releases/download/jyu-current/JYU-full-website.zip). Check the release notes for the source commit and SHA-256. Sign in to GitHub first. Unzip the outer ZIP;
keep site.zip, jyu_sync.py and JYU_Full_Website_Sync.sh together.

Connect JYU VPN, then in Terminal (adjust the folder name if necessary):

```bash
cd ~/Downloads/JYU-full-website
bash JYU_Full_Website_Sync.sh --preview
bash JYU_Full_Website_Sync.sh --apply
bash JYU_Full_Website_Sync.sh --verify
```

Preview compares exact file SHA-256 values and writes no public files. It lists
new/changed files. Apply creates a private exact-byte backup, uses atomic replacement
per file, writes the exact uncompressed artifact bytes, and repairs legacy gzip
stored under ordinary HTML/JS/CSV filenames. HTTP compression is valid only when
Content-Encoding is correctly declared. Unrelated files and .htaccess are not modified.
All manifest files are checked on disk and critical home/Lab/Daily/data endpoints
are checked via HTTPS. If a check fails, attempted changes are rolled back; unrelated
concurrent edits are never overwritten. This is not a globally atomic site switch.
Backups are incremental and intentionally retained. New empty directories may remain
after rollback. For explicit rollback use the printed private backup basename:

```bash
bash JYU_Full_Website_Sync.sh --rollback jyu-full-backup-XXXXXXXX
```

Do not rerun the previous Lab-only patch or edit HTML manually.
Daily fetches the GitHub-hosted live database automatically after deployment;
no daily SSH update is necessary. A local archive is retained as a fallback.
Future static software/data changes require a new artifact and apply.
No SSH passwords are stored in GitHub or in this package.

## 9 December 2026 — French page and constants recovery

Live checks found gzip signatures in French HTML and constants responses even though HTTP status was 200. The installer no longer accepts equivalent decoded bytes as a successful disk check, and rejects gzip responses without a matching Content-Encoding. Verify both `/fr/lab/` and `/fr/lab/index.html`, plus `/constants/index.html`. A GitHub build is not evidence that JYU has been updated. Reapply using the corrected installer after the new release passes CI; no manual bulk decompression or .htaccess edit is required.

中文：此前法语页面与常数页面返回 200，但响应体出现 gzip 压缩数据。新版部署工具写入未压缩的原始构建文件，校验磁盘精确字节与 HTTP 编码，保留备份与回滚。必须在 JYU 实际部署并验证后才能认定修复完成。

## Web quota and incremental replacement (9 December 2026)

A successful preview does not guarantee sufficient W-drive quota for apply.
If apply reports Errno 122 / Disk quota exceeded, do not repeat it blindly.
Run `ssh zgexy@jalava.cc.jyu.fi 'quota -s; du -sh /autowebhome/home/zgexy/public_html'`.
The server's user quota is authoritative; shared-filesystem free space is not.
JYU documents a standard 500 MB quota / 600 MB hard limit for users.jyu.fi:
https://help.jyu.fi/jp?id=kb_article_view&sysparm_article=KB0014075

The updated installer reports estimated permanent growth and peak extra allocation
for one-file-at-a-time replacement, applies shrinking files first, retains exact
private backups and validates the final manifest. The estimate excludes filesystem
metadata, concurrent writes and server-specific allocation differences. No old
public files outside the manifest are deleted. Do not remove unrelated files or
disable rollback. If the full new site exceeds the actual quota, obtain a quota
increase or separately inventory and back up confirmed obsolete generated files
before removal. Downloading a smaller compressed ZIP alone does not solve the
uncompressed web-directory limit.

中文：网站W盘与私人U盘配额独立。Errno 122 是服务器配额不足。
新版安装器先替换体积缩小的文件，报告永久增长与临时峰值空间估算，
保留私有备份、原子替换和回滚，不自动删除旧文件。若完整站点超出配额，
须申请扩容或核实、备份后清理已废弃的生成文件。
