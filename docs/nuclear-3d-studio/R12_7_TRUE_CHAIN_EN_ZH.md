# R12.7: True 1D scientific chains / 真实一维核素链

Parent: f5c183317e6cd2661c2759450210de1136443384 (independent-colour candidate, PR #35). No evaluated or example data changed.

- New plot mode: **1D scientific chain**. Isotopes (fixed Z, A or N), isotones (fixed N, Z or A), isobars (fixed A, Z or N), N=Z (A, N or Z). Automatic A for isotopes and N=Z, Z otherwise.
- Selection uses physical integer Z,N,A and only the selected vertical observable. Unrelated third-axis values cannot remove a point. Unknown coordinate identity is not inferred.
- Preserve exact source, state, measurement ID, missing/zero uncertainty and extrapolation flags. The default is all source states; ground or known excited states can be selected. Connections are source/state specific; duplicate coordinates in one series remain points and are not used as arbitrary line endpoints. With gaps disabled, N=Z plotted by A connects only ΔA=2.
- Colour variable and manual classes are independent. Standard 3D settings are disabled, not erased, while in 1D mode. Normal TXT sessions preserve both modes. Portable sessions preserve the loaded columns; inactive 3D columns absent from the source snapshot cannot be recovered from that snapshot.
- Export CSV/TXT/XLSX with actual X and Y only; no fabricated Z. Figure export uses the existing Canvas/SVG pipeline. Axis-specific 3D captions are not silently applied to 1D chains.

Validation: 3 repeated V8 source replays: 6 new scientific tests and 5 independent-colour regressions per pass, 33/33 test invocations passed; UI JavaScript parsed successfully. Tests exercised exact cohorts, state and duplicate handling, flags and uncertainties, 320/850/1440 logical-pixel vector geometry, colour classes, data export and popup privacy. Not a complete Node run or browser test. The existing Playwright suite has been extended for local data with a missing third observable, mode switching, settings and exact CSV round trip. Full CI, real browser acceptance, reconciliation with parallel marker/legend candidates, cross-site deployment and JYU upload are required before promotion.

中文：新增独立一维科学核素链模式，支持固定 Z、N、A 以及 N=Z，横坐标可选择物理变化的核子数或质量数。只需核素身份及所选物理量；不会因无关第三列缺失而丢弃数据。保留误差、外推标记、核态及来源；重复测量点不被任意合并或连线。颜色与纵坐标独立，切换模式不清除原三维设置。CSV/TXT/XLSX 只导出真实 X/Y 数据；原始评价数据不修改。三轮纯模块测试共 33/33 通过；完整 CI、真实浏览器与跨站点发布仍需验收。
