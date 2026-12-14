# JYU scientific upgrade — R13.8 candidate, 2026-12-14

Package: JYU-3D-R138.zip; SHA-256 30d4896d958a1f475c90c2322b8a816628ef3ebf6e58202f5b68acc345aa887d; bytes 2049403.
Original JYU package: e1b7c6d2225e9a29915d872cd3df4a53105f7414.
Scientific source: a0dd1befd4aa5e24c9f5cc02d233e2cfbcba3f90.
28 web payload files, 24 byte-identical to previous bundled package; only 4 JS differ.
Existing 61 dependency hashes enforced. No full website upload, no duplicate full AME/NUBASE datasets, no force overwrites. The three example CSVs are identical to the earlier bundle. The final package accepts original or previous bundled file checksums and will refuse unrecognized baselines.
The four decoded JS size changes total 35,263 bytes; actual disk usage depends on compression and quota.
23 scientific assertions passed against packaged JS in an ECMAScript isolate; all 28 payload SHA-256 hashes checked; native Node/browser/JYU tests remain outstanding.
The comparison CSV reports 12 observable pairs against pinned repository inputs. Counts of flags are recorded flags, not proof of measured status. Blank historical NuDat systematics flags are unknown; no cross-edition significance assigned without covariance.

## Mac / JYU
Unzip the outer ZIP. Keep site.zip intact.
```bash
cd ~/Downloads/JYU-3D-R138
python3 verify_science.py
python3 jyu_sync.py --preview
python3 jyu_sync.py --apply
python3 jyu_sync.py --verify
```
Only apply if local test and preview succeed. Connect JYU VPN; password only in terminal. Backups and rollback remain enabled. Do not retry blindly on a mismatch.
中文：保留原始数据库、现有网页和压缩方式，只有四个 JavaScript 文件的内容发生变化。先本地测试、预览，再上传；若校验失败，不要强行覆盖。真实浏览器和服务器仍需验证。
