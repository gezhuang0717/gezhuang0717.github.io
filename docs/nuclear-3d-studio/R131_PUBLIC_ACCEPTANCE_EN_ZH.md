# R13.1 three-round release audit / 三轮发布验收

Pinned production source cf436a0408abe0ddd791060c8f1e08d574d7bc82. All three exact candidates passed complete browser acceptance before merging. Personal 640/640, Traps 1045/1045, IGISOL 638/638 automated tests; each tested desktop English Lab, Chinese mobile Lab, standalone CoN_PT, plus six language smoke tests. All 759 shared-asset identities and 965 existing data files verified after merge.

## Independent public check

{
  "https://gezhuang0717.github.io/": {
    "pass": 9,
    "total": 14
  },
  "https://gezhuang0717.github.io/traps.github.io/": {
    "pass": 9,
    "total": 14
  },
  "https://gezhuang0717.github.io/igisol.github.io/": {
    "pass": 9,
    "total": 14
  },
  "https://users.jyu.fi/~zgexy/": {
    "pass": 1,
    "total": 14
  }
}

Run the included Python standard-library verifier with `python3 tools/verify_studio_public_release_r131.py --self-test` and `python3 tools/verify_studio_public_release_r131.py --csv R131-live.csv --json R131-live.json`. All 12 local fixtures passed in the execution environment. This snapshot checks response identity and page bindings, not interactive behavior or university disk installation. A failed gate does not imply the validated source failed: deployment may not yet be complete. Re-run after Pages and after JYU installation. Original production source unchanged by this audit.

中文：三个候选版本均通过真实浏览器测试后合并；合并后验证 759 项共享资源与 965 个原有数据文件。公开 HTTP 验收检查七个资源及七个页面的完整性。HTTP 失败可能表明发布尚未完成；必须在 Pages 部署及 JYU 实际安装之后复核。该验收不替代交互浏览器或服务器安装检查。
