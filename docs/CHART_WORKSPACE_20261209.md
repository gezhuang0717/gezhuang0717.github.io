# Chart workspace / 核素图工作区 — 2026-12-09

Draft, additive UI only. Reuses the existing localized lab-panel route and the existing scientific chart / chain-plot renderer; no changes to mass calculations, datasets, colour constants, class boundaries or original eight shortcuts. New controls: pop out chart, independent plot, full screen, command palette, keyboard reference; arrows select an adjacent existing evaluated nucleus, numbers select quantities, X/Y/Shift+X open isotopic/isotonic/isobaric windows. W and Shift+W create independent windows. Imported measured masses and custom datasets are intentionally not copied. The unique panelId uses existing isolated measured-mass storage. Selected evaluation, nuclide and state, supported quantity/filter/parity and selected boolean display controls are passed to the new window. Manual colour edges, zoom/pan, model/overlay configuration and imported data are not full workspace snapshots; linked windows, custom bindings and arbitrary X/Y/colour scatter plotting remain future work. Browser popup blockers get a new-tab link. New controls have six locale translations. The class vocabulary in Chinese is 类 / 类别 / 颜色分类, not 等级.

## Validation / 验证
- Node tests: node --test tests/chart_workspace.test.cjs; full suite node --test tests/*.test.cjs.
- Browser: focus chart, try M/P/N/I/D/G/S/C, Shift+D, numbers 0–9, arrows, ?, /, W, X, Y, Shift+X, F. Test shortcut exclusion in text fields, popup blocked fallback, exact isomer and AME2020/2026, separate local measured-mass storage, all six locales, desktop and mobile, original colours and export regressions.
- Do not merge or deploy before CI and browser regression evidence.

中文：本补丁不改变核数据、物理公式、原配色或原快捷键。独立窗口沿用现有核素图与链图引擎。独立窗口不自动复制用户实验数据；手动色标边界、视图位置、模型和完整会话尚未同步。联动窗口、自定义快捷键、任意 X/Y/颜色散点图尚待开发。必须经过六语言及浏览器回归验证再发布。
