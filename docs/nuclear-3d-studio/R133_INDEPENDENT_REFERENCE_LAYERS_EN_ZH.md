# R13.3 — independent evaluated/theoretical reference backgrounds and local comparisons

## Scientific contract

The existing Select and load dataset control continues to choose the foreground dataset, including AME/NUBASE, theory, named examples, Chart My Data or an imported CSV/TXT/XLSX. An independent reference control does not replace that source. This separates (1) immutable evaluated/theoretical source, (2) active local or published data, (3) editable draft, (4) visual background and (5) derived comparison table.

Choose the reference source (strict AME ground states, NUBASE states, or available model), the SAME physical observable as the current foreground quantity, reference ground/all-named-state scope, colour (grey by default) and opacity. Load independent reference explicitly. The source selection and reference selection are independent; after a new source or physical quantity is selected, explicitly re-bind the reference. This avoids inferring physical identity from matching units or a generic value column. Energy conversion is limited to eV/keV/MeV, with energy-per-nucleon separate; identical nonempty units also work. Unknown/incompatible units fail closed. Model uncertainty is not invented.

## User workflow

1. Select an example or import a source table through the existing input editor. Use the existing row editor or full-table editor, then Apply draft. Export the complete original input separately.
2. Select a physical observable and two distinct N/Z/A coordinate axes for a raw nuclear 3D/2D view, or select a physical 1D isotope/isotone/isobar/N=Z chain. Open Independent AME / NUBASE / theory background and comparison.
3. Choose matching reference observable (e.g. ME, S2n, d5n, Ex or finite half-life where the selected source provides it). Set grey colour and opacity. Select ground or all named states, then Load independent reference. The reference marks have their own legend and do not enter foreground row counts, weights, histogram bins, or foreground colour mapping. They do affect raw display extent, as needed to show the reference. Original axis bounds and shared N/Z gate constrain reference geometry. No interpolation or inferred reference uncertainty.
4. Save reference and comparison tables independently as CSV/TXT/XLSX. The comparison covers all currently loaded foreground records (not merely the displayed filtered cohort), preserving unmatched records and comparison status. Create comparison in input editor prepares a NEW DRAFT; Apply is explicit. Plot reference_value or delta, or use the existing three-panel comparison action for local/reference/difference. Preserve the original full-source table separately. Portable sessions store the reference recipe; reload only if the foreground descriptor and evaluation are compatible, otherwise request explicit re-binding.
5. For a new mass, use the existing New masses / AME comparison editor. Enter neutral atomic mass in u or ground-state mass excess in keV/MeV, its uncertainty, state and reference. Mark hypothetical versus reported; a reported input requires a reference. Choose the mass observable to recalculate (including three-/five-point pairing indicators and other implemented mass filters). Recalculate with AME, selecting affected or all complete stencils. The AME evaluation remains unchanged. Then use the independent reference mapping for the chosen output observable.

## Identity, signs and uncertainties

The comparison is foreground minus reference in the foreground unit. A NUBASE isomer is matched only to the same named state at the same Z,N,A; inconsistent explicit catalogue-state identities or duplicate reference candidates fail closed. Coordinate-only rows are unresolved unless the user explicitly chooses the ground-state assumption. Repeated external measurements remain separate records. Unknown cross-source covariance means delta_sigma remains blank; no significance is inferred. Reference marginal uncertainties and source raw tokens are retained, with original and converted units distinct.

## Current support and boundaries

This increment provides ONE independent reference source at a time in raw nuclear scatter/lines/stems/surface/wireframe and physical nuclear chains, including independent side views. It does not merge multiple references or place absolute energies on a count/mean histogram axis. Binned plots intentionally retain their original foreground-only statistics and do not draw this reference layer. Arbitrary Cartesian XY tables cannot be assigned nuclear-coordinate geometry by guessing. Future binned reference visualization needs a separately defined physical-height or coverage representation. User-supplied hypothetical masses do not become an official evaluation or globally adopted mass table.

## Validation

Source parent aaeb922ca5b0a5646bea9281954938811a478726 is the validated personal R13.2 release. Two new executed numerical/renderer test groups, 52 assertions, passed and were repeated against remote readback of 93e5f42841aa44f3e37e83c5e761501340b94ff9. They cover MeV-to-keV conversion, uncertainty and flag preservation, ground/all-state scope, exact state comparison, unmatched rows, independent 3D/2D and 1D marks, unchanged source rows and unchanged bins. JS syntax checks passed. Browser tests add AME mass-filter reference comparisons, NUBASE ground/isomer state-resolved comparisons, actual exported files, colour, visibility, chain reference and session recipe. Full built-site Chromium/WebKit acceptance is required and not claimed here. Production remains R13.2.

## 中文说明

主数据源选择仍支持 AME/NUBASE、理论模型、示例、核图 My Data 和导入 CSV/TXT/XLSX。新增独立参考背景控制，不再用背景替换主数据。先导入或编辑草稿并明确应用，选择物理量及 N/Z/A 两轴或核素链，再在独立参考区域选择相同物理量、AME 基态 / NUBASE 核态 / 理论模型、核态范围、灰色等颜色及透明度，点击载入。更换主数据或物理量后需明确重新绑定，避免仅凭 keV 等单位猜测物理量。

参考点与前景共享物理坐标但不进入前景记录、权重、分箱统计及色标。独立保存参考表和比较表 CSV/TXT/XLSX；比较包含当前载入的全部源记录，未匹配记录保留并标记。基态和异能态严格区分，未知态不自动视为基态，重复制表不平均。差值 = 输入 − 参考；跨源协方差未知时差值误差留空，不推断显著性。生成比较表到编辑器仅改变草稿，需明确应用；可选择 reference_value / delta 或原有三图对比。

新增质量仍使用既有质量输入区，输入中性原子质量或基态质量过剩及误差、参考文献，区分假设值与报道值；选择 S2n、三点/五点配对等已有质量滤波重算，再独立对照 AME。原评价数据不修改。当前支持一个独立参考源、核素散点/线/表面等原始图和物理核素链；直方图与热图保持前景统计不变，不强行画绝对质量作为计数高度。当前新分支两组 52 条断言回读复验通过，完整双浏览器验证仍需完成，不能称为生产部署。
