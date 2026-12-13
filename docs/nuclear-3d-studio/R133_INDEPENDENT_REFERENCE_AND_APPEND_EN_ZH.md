# R13.3 candidate — independent reference background, comparisons and append / 独立参考背景、比较与追加数据

Baseline: production R13.2 aaeb922ca5b0a5646bea9281954938811a478726. Original 2D chart background is unchanged. The new Studio feature is an additive development candidate, not an already deployed feature.

## Separate inputs

The foreground selector selects AME/NUBASE ground states, NUBASE nuclear-state catalogue, available theoretical models, example datasets, Chart My Data or a local import. The independent Reference background / comparison panel does not replace that source.

1. Choose a foreground dataset or import CSV/TXT/XLSX. Edit or append in the draft editor; Apply is explicit. To append an additional file, uncheck automatic application, load it as an unapplied draft, press Append draft to active local data, inspect the combined draft and Apply. Only compatible local scientific columns, unit tokens and declared quantity codes are accepted. Existing rows/tokens are preserved; an absent source column is added with batch provenance. Original evaluation files are never modified.
2. Choose AME/NUBASE ground-state coverage, NUBASE states, or an available theoretical model in Reference dataset. Choose coverage or same-observable values, ground/excited/all states, grey or another fixed colour, opacity, and whether to extend the display range.
3. Coverage indicates nuclear coordinates only. In 3D it appears on the floor/baseline; in N/Z/A maps it is deduplicated by coordinate. No reference value is invented. When using same-observable values, explicitly select a corresponding reference and foreground numeric column. Known incompatible physical quantities and units are rejected. Energy conversions preserve per-nucleon dimensions. Units not supplied are not guessed.
4. Supported views: two physical nuclear coordinates plus one observable in 3D scatter/line/surface and XY/XZ/YZ projections, heat maps, and 3D histograms with XY base. A value-height histogram can show reference markers at the actual observable heights. Count/mean/other aggregate heights use reference coverage instead. Non-XY reordered histograms and 1D frequency histograms have no reference layer in this candidate. 1D nuclear chains and XY plots with a physical N/Z/A horizontal coordinate support matched reference values; unrelated arbitrary XY axes do not. Reference markers do not add foreground error bars, data picks, series, bins, counts, weights or colour-scale values. Reference range expansion affects display geometry only, after binning.
5. The shared N/Z gate and relevant manual coordinate windows apply; foreground weights, quality and measured-only filters do not redefine the reference evaluation. Reference state selection is independent. Clear reference only leaves foreground rows and controls intact.

## Compare and recalculate

Existing New masses / AME comparison supports neutral atomic mass in u or neutral ground-state mass excess in keV/MeV, selected mass filters and affected stencils, original and recalculated values, and central differences. It is not a new AME evaluation; constants are locked. To directly compare a measured/edited observable to the selected independent AME, NUBASE or theory reference, use same-observable mode and Create foreground − reference comparison draft. Every original row is kept. Added columns identify the reference value and marginal uncertainty, difference, match status and source provenance. Select reference_difference [unit] to plot after Apply. Explicit Z,N,A and ground/excited state identities are required; ambiguous/missing identities are not guessed. If both catalogue state indices exist, a mismatch is rejected. Unknown covariance leaves difference uncertainty blank. No significance inferred; model uncertainty remains missing where unavailable.

## Save and reproduce

Save reference CSV/TXT/XLSX separately from foreground source and selected plot exports. Figure SVG/PNG/PDF includes the drawn reference and legend. Portable sessions save the foreground and reference selection/colour/opacity/extent settings; public reference data are reloaded from the same selected evaluation on restoration, not embedded as frozen official bytes. For exact offline reproduction retain the separate reference-data export with source/edition/original/converted tokens; a settings file alone is not an immutable reference snapshot.

## Validation

Six direct test groups, 112 assertions passed before commit and against the GitHub readback. The renderer test matrix verifies unchanged bins/weights/colour/foreground picks and counts in scatter, heat, weighted, value/count histogram and chain views; unit mismatch, missing state, duplicate reference state, raw tokens, local append, and same-unit different-quantity rejection. These use exact JS functions with an isolated assertion adapter, not actual browser interaction. New browser acceptance has 12 sequences per engine, including real AME coverage, theory, NUBASE values, separate reference downloads, rendered SVG colour/legend, immutable foreground and bin bytes, comparison draft, chain reference and portable session, plus append. It also retains the prior strengthened format-control and byte checks. Exact-head full CI and screenshots remain required. No production or mirror promotion for this new feature.

## 中文说明

当前数据与参考数据独立。前景可选择 AME/NUBASE、理论模型、示例或本地数据；参考栏单独载入 AME 基态、NUBASE 核态或理论模型。支持灰色及其它颜色、透明度、参考核态及显示范围。坐标覆盖仅表示核素分布，不伪造物理量；同物理量参考值须明确匹配列并检查单位。前景分箱、加权统计、颜色映射、数据记录和导出不混入参考记录。支持核坐标三维图、二维投影、热图及 XY 底面直方图；统计型柱图使用坐标覆盖。一维核链及以 N/Z/A 为 X 的图可显示匹配参考值。其他任意 XY 与频数直方图不自动叠加不相容数据。

追加本地数据：关闭自动应用，载入第二个文件为草稿，选择追加，再应用。要求兼容列、单位与已声明物理量；保留原始字符串及来源，不能向官方评价表写入。新质量重算使用现有 AME 编辑器，选择中性基态质量与质量滤波量，保留原始评价与受影响组合。直接比较可使用独立参考：按明确 Z,N,A 与核态匹配，重复参考或核态索引不一致不猜测；保留全部前景记录，附参考值、边际误差、差值、匹配状态与来源。未知协方差不计算差值误差。

分别保存前景与参考 CSV/TXT/XLSX；图件包含参考标记与图例。可移植会话保留前景及参考配置，恢复时重新载入相同评价版本的公开参考，非嵌入固定参考原始字节。精确离线复现须另存参考表。六组 112 条直接数值与几何断言通过；完整真实双浏览器测试仍需验收。本分支尚未部署，不修改原始科学数据或生产版本。
