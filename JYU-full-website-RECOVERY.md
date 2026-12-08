# JYU full website — recovery record / 恢复索引

Last checked: 2026-12-08 (GitHub release and Actions metadata).
Purpose: keep a lightweight searchable pointer in GitHub and ChatGPT Library instead of duplicating large website installation archives.

## Current release / 当前安装包

- Repository: https://github.com/gezhuang0717/gezhuang0717.github.io
- Release tag: jyu-current
- Release page: https://github.com/gezhuang0717/gezhuang0717.github.io/releases/tag/jyu-current
- Exact filename: JYU-full-website.zip
- Download: https://github.com/gezhuang0717/gezhuang0717.github.io/releases/download/jyu-current/JYU-full-website.zip
- Checksum file: https://github.com/gezhuang0717/gezhuang0717.github.io/releases/download/jyu-current/JYU-full-website.sha256
- Release asset ID: 848215211
- Size: 164400140 bytes (164.4 MB, approximately 156.78 MiB)
- GitHub-reported SHA-256: ed7fa9b71e2e99a2765ad1f0f44739975ff943a77dc0211c496b54ba639d9bc3
- Asset updated: 2026-12-08 01:36:41 UTC
- Source build commit: ee3e5adf5c5503c69e8faacc87ed65035d408044
- Build run: https://github.com/gezhuang0717/gezhuang0717.github.io/actions/runs/47963058982
- Matching current Actions artifact: https://github.com/gezhuang0717/gezhuang0717.github.io/actions/runs/47963058982/artifacts/16124926286
- Actions artifact expiry: 2027-01-07 01:36:15 UTC. Prefer the release asset, not the temporary artifact.

The release is published (not draft) and marked prerelease. Its tag is a moving pointer: verify the current asset size, date and digest whenever downloading. The source commit and archived digest above identify the checked version; a commit alone does not guarantee byte-identical rebuilds. Release metadata was checked; a fresh complete binary download was not performed. The user's browser previously could not download the archive, so this is not a claim that the user's download succeeded. Inclusion of every latest scientific-reference correction and successful JYU server deployment remain unverified.

## Windows recovery / Windows 恢复步骤

Open PowerShell in the desired download directory. Sign into GitHub if using the release page or Actions artifact and authentication is required.

```powershell
curl.exe -fL --retry 5 -o JYU-full-website.zip "https://github.com/gezhuang0717/gezhuang0717.github.io/releases/download/jyu-current/JYU-full-website.zip"
Get-FileHash .\JYU-full-website.zip -Algorithm SHA256
(Get-Item .\JYU-full-website.zip).Length
```

Compare against the current published checksum and size. If either differs from this historical record, recheck the release before installation; never use a partial or corrupt ZIP. Extract into a staging directory and inspect the built site before replacing the JYU W: drive installation. Follow the repository's deployment documentation; do not overwrite existing unrelated W: drive content.

## Older copies / 历史副本

Two ChatGPT Library ZIP entries were located and materialized for verification:
- /JYU-full-website.zip — 160093694 bytes; moved to Trash on 2026-12-08.
- /personal websites/JYU-full-website.zip — 160093694 bytes; retained as the historical recovery copy.

Both ZIPs were compared byte-for-byte (identical) and independently hashed. Both SHA-256 values matched the GitHub-reported digest of the historical Actions artifact below. A fresh complete remote binary readback was not performed. After moving the root-level duplicate to Trash, the size-sorted Library listing showed only the retained copy within the inspected large-ZIP range.

Matching historical artifact:
- https://github.com/gezhuang0717/gezhuang0717.github.io/actions/runs/47674596822/artifacts/15998980841
- Build commit: 8c4eb894a4d7b2cc2bec67091908107af361b1c5
- GitHub artifact size: 160093694 bytes
- GitHub-reported SHA-256: 98a1cc208b71d8e21f95fc5cb0c541e552cedec1d2d7b471f4047e6219d52a57
- Expiry: 2027-01-05 16:48:36 UTC

The historical ZIP differs from the current release. The historical Actions artifact expires, so the remaining Library copy is deliberately retained. The verified redundant root-level copy was moved to Trash (160093694 bytes); this is not permanent deletion or a verified quota reduction. Before removing the last historical copy, establish a durable GitHub release or other permanent archive of its exact bytes and verify remote readback SHA-256.

## Future retrieval policy / 后续查找规则

Search for "JYU-full-website-RECOVERY.md", "JYU-full-website.zip", or "jyu-current". Keep the lightweight recovery record both in GitHub and ChatGPT Library. Prefer GitHub releases for large installation ZIP files; do not re-upload redundant big copies to ChatGPT. Retain distinct versions and unverified originals until a durable, byte-verified backup exists. Record the pinned commit, asset URL, date, exact size, checksum and cleanup status.

中文摘要：JYU 网站安装包优先从 GitHub 的 jyu-current Release 下载。上述记录包含文件名、直达链接、大小、SHA-256、构建提交及 PowerShell 下载校验命令。当前发布包与历史压缩包不同。已对两份历史压缩包逐字节比较并验证 SHA-256，与历史 Actions 文件的公布校验值一致；根目录重复副本已移入回收站，另一份暂保留，直到永久 GitHub 备份及远程读取校验完成。回收站操作不等于永久删除或已释放配额。今后只在 GPT 空间保留小型恢复索引，已核验且持久备份的大型重复文件才可移入回收站。
