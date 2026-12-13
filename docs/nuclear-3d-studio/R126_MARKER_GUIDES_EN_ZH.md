# R12.6 marker and shell-guide follow-up / 幻数及标记改进

**Status:** implementation and synthetic pure-renderer replay; production browser acceptance remains open. See [replay receipt](R126_MARKER_GUIDE_REPLAY.json) and [regression tests](../../tests/nuclear_3d_marker_guides_r126.test.cjs).

## Use / 使用方法

Open **Markers and guides** in the Studio quick controls. Keep the **Magic-number guides** switch enabled for an ordinary nuclear landscape, then choose neutron, proton or both. Select dashed, solid or double lines; width and opacity are separate from data-marker size. Use the optional membership outlines only when needed. The all-view membership switch includes 2D; the 2D-only switch is for projections without 3D membership. Overlapping categories share a perimeter. The separate scientific legend and colour bar retain their own switches.

For N–A coordinates the proton guide is A−N=Z_magic; for Z–A the neutron guide is A−Z=N_magic. These are exact coordinate constraints, not new measurements or inferred shell gaps. The standard guide set is 2, 8, 20, 28, 50, 82, 126. Experimental evidence and extrapolation flags are unchanged.

在快速控制栏打开“标记与参考线”。普通核素图优先采用细参考线，可独立选择中子/质子幻数、虚线/实线/双线、线宽和透明度。点轮廓为可选功能；重叠类别共用轮廓，不应放大为多个同心圆。N–A 图中的质子幻数满足 A−N=Z_magic；Z–A 图中的中子幻数满足 A−Z=N_magic。仅修改显示方式，不修改核数据。

## Reproduce / 重现

From the repository root:

    node --test tests/nuclear_3d_marker_guides_r126.test.cjs

The replay used 320×560, 850×620 and 1440×760 logical pixels and checked scatter, heatmaps, 3D columns, three nuclear planes, popup settings and unchanged bin statistics. Full browser QA and synchronization across the other websites are separate gates. The canonical asset manifest must be reconciled after integration; do not bypass its gate.
