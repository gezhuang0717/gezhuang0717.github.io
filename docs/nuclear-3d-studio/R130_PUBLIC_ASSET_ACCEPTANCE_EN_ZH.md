# R13.0 public asset acceptance / 公开资源验收

Production source: 5c9fd41585d0f9706fb19cc438fdd2986cfe7b21. This read-only audit is pinned to 20261213-r13.0-xy-consolidated, not a new Studio implementation or a replacement for the production branches. The three GitHub repositories have passed candidate browser validation and were merged into main. Their new deployment workflows must finish independently. JYU requires a separate complete installation.

Run with Python (standard library only):

```bash
python3 tools/verify_studio_public_release.py --self-test
python3 tools/verify_studio_public_release.py --csv R130-live.csv --json R130-live.json
python3 tools/verify_studio_public_release.py --base 'https://users.jyu.fi/~zgexy/' --csv JYU-R130-live.csv
```

The verifier checks seven public source assets by Git blob identity, detects missing or incorrectly encoded responses, checks MIME type and same-site chart bindings on six Lab languages and CoN_PT, and compares any SHA-256 HTML cache-busting token with the actual chart file. It returns nonzero on any failed gate. It writes no public files, performs no login and does not deploy. The live receipt is a point-in-time network observation; repeat it after Pages and after JYU installation. An HTTP pass alone is not interactive-browser acceptance. Original source/evaluation files and existing production branches are unchanged by this audit.

Fixture test: 12 local checks passed in a Python execution environment. Live observation: {"https://gezhuang0717.github.io/":{"pass":8,"total":14},"https://gezhuang0717.github.io/traps.github.io/":{"pass":8,"total":14},"https://gezhuang0717.github.io/igisol.github.io/":{"pass":8,"total":14},"https://users.jyu.fi/~zgexy/":{"pass":1,"total":14}}. See the accompanying CSV/JSON for exact evidence and failures.

中文：脚本只读检查七个关键公开资源的 Git blob 校验值、HTTP 状态、MIME 类型及 gzip 编码，并核对六种语言 Lab 与 CoN_PT 的核图脚本引用和缓存指纹。出现任何失败即返回非零。它不登录、不上传、不修改网站。GitHub Pages 发布及 JYU 安装后需分别再次执行，不能用源代码合并或 HTTP 验证代替实际交互浏览器验收。
