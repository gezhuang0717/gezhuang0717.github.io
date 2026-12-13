# R13.2 five-pass plot and action acceptance / 五轮绘图与操作验收

Baseline: 88c5d3cd458554c722f0a6ec531326469f69a5b1. Production remains R13.1. This isolated branch preserves all original AME/NUBASE, NuDat and literature example tables.

## Implemented corrections
- Signed ticks retain negative, zero and positive values; physical nonnegative N/Z/A coordinates do not acquire a spurious negative tick. Raw 2D endpoints have visual padding; fitting extrema uses streaming iteration instead of large spread arguments; source-point lookup for histograms uses an indexed map. Highlight labels are rendered above foreground walls. Mobile composite main panels have compact default height. Background opacity applies to appended legends.
- A homogeneous explicit pairing quantity is accepted for imported value tables; mixed quantities and ambiguous/uncertainty/residual aliases are not inferred.
- Studio file selection, draft, applied local source and linked Chart My Data remain distinct. Pending file reads are cancelled on newer input or active-source clearing; stale file failures do not override newer reads. File input and worksheet receipts identify the actual applied source. Linked Chart My Data updates preserve axes only on identical column keys, names and units.
- Learning actions are enabled only by their learning checkbox; output readiness is checked against the selected view and actual data, not merely the plot mode. Full-source, plot, bin and colour-map exports are independent. Weight selection enables its checkbox, unchecking retains its column but uses unit weights. Missing weight selection disables the checkbox. Prior action errors are cleared at the next action.
- No changes to evaluated data; no promotion until exact-head acceptance.

## Acceptance standard
A button is PASS only after its advertised operation is observed in an actual browser. A download must be retrieved and parsed; a download event alone is insufficient. Five independent sequences in tests/nuclear_3d_action_browser.py exercise empty-state gating, teaching example controls, real CSV/UTF-16/XLSX file picker, draft/explicit apply, invalid file preservation, exact export bytes, weight toggle, My Data focus/replacement/clear, four individual pairing filters and both five-point filters, selected hidden projection readiness, controlled asynchronous file cancellation and recovery. Each sequence uses an independent browser context and captures actual screenshots and a machine-readable action ledger. The existing complete browser suite still runs afterward. The additional five numerical plot/source replays test 16 modes x three views on five real/synthetic catalogue datasets; all 100 catalogue files undergo exact row-count census.

Initial CI run 49130051191: 330/331 passed; all five new numerical plot/source tests, edge-case tests and catalogue census passed. Only stale shared-manifest hash failed. This candidate regenerates the manifest deliberately. Final actual browser and deployment gates are separate; report exact-head evidence, never infer completion from source or syntax checks.

## 中文
五轮绘图数值测试覆盖核素图、任意坐标、配对、锂同位素链和文献质量滤波示例；核查全部100个目录数据文件的行数。修复有符号坐标刻度、非负N/Z/A坐标、端点留白、投影计算内存、前景遮挡、移动端组合图。输入与应用源分离，取消过时文件读取，核图My Data同步且仅在列名、键及单位完全相同的情况下保留坐标选择。权重开关关闭后使用单位权重并保留列；无权重列时禁用开关。学习示例开关和实际输出可用性一致。每个按钮必须通过真实浏览器操作及结果检查；下载需读取并解析实际文件字节。新增五轮独立浏览器测试、截图及CSV/JSON验收记录。原始评价数据不改变，未通过最终验收不发布正式站点。
