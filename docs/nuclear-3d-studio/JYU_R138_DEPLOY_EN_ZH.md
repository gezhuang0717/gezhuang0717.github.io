# JYU scientific upgrade — R13.8 candidate, 2026-12-14

**Use this corrected, compressed ZIP, not the superseded 2.05 MB packaging attempt.**

Package: JYU-3D-R138.zip; SHA-256 8ffd4075bf3bf978c471c9b5f13636a90b3dd57a9b8bc040be62d3017a43bb4c; bytes 1488854 (1.49 MB).
Original JYU package: e1b7c6d2225e9a29915d872cd3df4a53105f7414.
Scientific source: a0dd1befd4aa5e24c9f5cc02d233e2cfbcba3f90.

28 web payload files, 24 byte-identical to previous bundled package; only 4 JS differ.
Existing 61 dependency hashes enforced. No full website upload, no duplicate full AME/NUBASE datasets, no force overwrites. The three example CSVs are identical to the earlier bundle. The final package accepts original or previous bundled file checksums and will refuse unrecognized baselines.
The four decoded JS size changes total 35,263 bytes; actual disk usage depends on compression and quota. The earlier 49-dataset, 84,130-record inventory is reused, not freshly measured on the server.

Validation: 23 scientific assertions passed against packaged JS in an ECMAScript isolate; all 28 payload SHA-256 hashes and all 35 archive entry CRCs checked. The installer manifest SHA-256 is now correctly pinned to f5163b364781a6daa64990581307716ce472c19653918bb4ba5c1bc6346141e6. Native Node/browser/JYU tests remain outstanding.
The comparison CSV reports 12 observable pairs (39,310 matched quantity records, not unique nuclei) against pinned repository inputs. Counts of flags are recorded flags, not proof of measured status. Blank historical NuDat systematics flags are unknown; no cross-edition significance assigned without covariance.

## Mac / JYU

Unzip the outer ZIP. Keep site.zip intact. Node.js is required for the local scientific tests.
```bash
cd ~/Downloads/JYU-3D-R138
python3 verify_science.py && python3 jyu_sync.py --preview
```
Only after both commands succeed:
```bash
python3 jyu_sync.py --apply && python3 jyu_sync.py --verify
```
Connect JYU VPN; password only in terminal. Backups and rollback remain enabled. Do not retry blindly on a mismatch.
中文：保留原始数据库、现有网页和压缩方式，只有四个 JavaScript 文件的内容发生变化。先本地测试、预览，再上传；若校验失败，不要强行覆盖。真实浏览器和服务器仍需验证。
