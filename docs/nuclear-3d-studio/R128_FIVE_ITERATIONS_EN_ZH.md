# R12.8 — Five Studio iterations / 五轮科学绘图改进

1. Independent nuclear chain engine: isotopic, isotonic, isobaric and N=Z; raw identity and uncertainty preserved.
2. True 1D renderer: independent series, stable domains, error bars, separate legend.
3. Independent workspace, portable settings and exports; 3D settings remain dormant.
4. Reusable formats exclude physical filters and axes; irrelevant controls disabled without clearing values.
5. Independent numeric colour classes and colourbar CSV/SVG; missing colour is grey; extrapolation outline; guide line styles and physical log-height baseline; XLSX fix and previous true-chain session migration.

验证：三轮直接 V8 回归测试通过；覆盖科学计算、绘图几何、数据导出、会话迁移和界面契约。浏览器测试代码已新增，仍需针对精确提交运行 CI。未修改核数据原始表，未发布至正式网站。

Validation: see R128_ITERATION5_REPLAY.json. Browser and cross-site production qualification remain separate gates. The inactive 3D mode of old chain-only sessions is unavailable; migration defaults to scatter. New controls have English/Chinese labels; some options retain English fallback in other locales.
