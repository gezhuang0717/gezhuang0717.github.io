# Nuclear Data Studio — publication figure archive / 科研绘图归档

**2026-12-12 · R11.8.2 · 32 editable vector SVG figures.** Source: [pinned scientific release](https://github.com/gezhuang0717/gezhuang0717.github.io/commit/e5d5b76b28ec816a120558134f8f158f66fc681d). The figures are newly generated from the exact source rows and Studio numerical/renderer modules, not screenshots, publisher-artwork copies, or a new mass evaluation. They preserve the original scientific examples and both hypothetical scenarios. This archive is separate from the website deployment branch.

## Figure links

Click the SVG files for a full-resolution, editable vector plot. The composite figures contain a 3D panel and three separate 2D views. For the two scatter examples, the projections include N–Z, N–observable, and Z–observable so coincident nuclear states are not averaged. Other composites use N–Z, N–A and Z–A physical-coordinate maps. Individual panel colourbars are intentionally retained. The hypothetical values are explicitly labelled, with separate comparison figures showing the original evaluated and supplied uncertainties. Extrapolation markers and source records are retained; no interpolation or reassignment of nuclear states is performed.

| ID | Observable / target | Individual 3D | Four-panel composite | Uncertainty comparison |
|---|---|---|---|---|
| ni78_nature | ⁷⁸Ni · Nature paper · E(2₁⁺) | [SVG](ni78_nature_3d.svg) | [SVG](ni78_nature_composite.svg) | — |
| sn100_s2n | ¹⁰⁰Sn · two-neutron separation S₂ₙ | [SVG](sn100_s2n_3d.svg) | [SVG](sn100_s2n_composite.svg) | — |
| ag94_isomer | ⁹⁴Ag · first long-lived isomer Eₓ | [SVG](ag94_isomer_3d.svg) | [SVG](ag94_isomer_composite.svg) | — |
| cu78_mu | ⁷⁸Cu · magnetic moment μ | [SVG](cu78_mu_3d.svg) | [SVG](cu78_mu_composite.svg) | — |
| sn132_radius | ¹³²Sn · RMS charge radius | [SVG](sn132_radius_3d.svg) | [SVG](sn132_radius_composite.svg) | — |
| pb208_shell | ²⁰⁸Pb · N=126 shell closure · S₂ₙ | [SVG](pb208_shell_3d.svg) | [SVG](pb208_shell_composite.svg) | — |
| li11_halo | ¹¹Li · weak binding · S₂ₙ | [SVG](li11_halo_3d.svg) | [SVG](li11_halo_composite.svg) | — |
| sm154_r42 | ¹⁵⁴Sm · collective structure · R₄₂ | [SVG](sm154_r42_3d.svg) | [SVG](sm154_r42_composite.svg) | — |
| u238_qa | ²³⁸U · α-decay Q value | [SVG](u238_qa_3d.svg) | [SVG](u238_qa_composite.svg) | — |
| fe56_bea | ⁵⁶Fe · binding energy per nucleon | [SVG](fe56_bea_3d.svg) | [SVG](fe56_bea_composite.svg) | — |
| al22_qbeta | ²²Al · signed Q(β⁻) | [SVG](al22_qbeta_3d.svg) | [SVG](al22_qbeta_composite.svg) | — |
| ag96_states | ⁹⁶ᵐAg · resolved ground and isomer masses | [SVG](ag96_states_3d.svg) | [SVG](ag96_states_composite.svg) | — |
| sm154_beta2 | ¹⁵⁴Sm · quadrupole deformation β₂ | [SVG](sm154_beta2_3d.svg) | [SVG](sm154_beta2_composite.svg) | — |
| sn100_s2n_user | ¹⁰⁰Sn · S₂ₙ · user-defined scenario (not measured) | [SVG](sn100_s2n_user_3d.svg) | [SVG](sn100_s2n_user_composite.svg) | [SVG](sn100_s2n_user_comparison.svg) |
| ag94_isomer_user | ⁹⁴ᵐAg · Eₓ · user-defined scenario (not measured) | [SVG](ag94_isomer_user_3d.svg) | [SVG](ag94_isomer_user_composite.svg) | [SVG](ag94_isomer_user_comparison.svg) |

## Scientific and numerical acceptance

- All 15 target values and uncertainties were checked against the pinned source catalogue, including the independent value and sigma extrapolation flags where declared.
- 3D single-cell height and its source uncertainty were checked for every histogram preset; each 2D panel and 3D figure was required to have positive rendered coverage and finite SVG geometry.
- The two scenario comparisons use a common physical axis for each pair and marginal uncertainty error bars. They do not assign a significance or covariance.
- The ¹⁰⁰Sn landscape uses the existing even–even preset, so it displays 117 selected rows from its 429-row scenario source. The ⁹⁴Ag landscape uses all parities, retaining 176 selected source rows. This distinction is explicit in the figures and manifest.
- ⁹⁴ᵐAg is the original source m/index 1, tentative (7+), not a new state assignment. The hypothetical values are not measurements. The original source tables are unchanged.
- The literature ⁷⁸Ni example uses the reported/proposed E(2₁⁺) value and is a source-derived plot, not a reconstruction of the Nature artwork.
- Source filenames and Git blob identities are recorded in [figure-index.json](figure-index.json), [CSV](figure-index.csv) and [TXT](figure-index.txt). SVG metadata contains the full preset and exact target value/sigma.
- Publication-style vector exports use the existing Studio renderer. These generated SVGs have numerical/geometry checks, not a separate visual typesetting review for a specific journal. Previous browser evidence validates the underlying renderer, not every new figure.

## Reproduction

From a checkout of this figure branch:

```bash
node tools/build_studio_publication_figures.cjs --check
```

The generator reads the original CSVs in this checkout, verifies their Git blob hashes against the figure index, and checks byte-for-byte regeneration of all 32 SVG files. Use the same Node runtime as the website tests (Node 24) for the recorded acceptance path. Use the SVGs directly in vector editing software, or convert to the target journal's PDF/PNG format with Inkscape. No raster conversion, printer calibration or journal-specific size compliance is claimed by this archive.

## 中文说明

本归档包括 15 个独立三维图、15 个四面板组合图和 2 个原始评价值与用户假设值的误差比较图，共 32 个可编辑 SVG 矢量文件。所有图基于已固定的 R11.8.2 源数据和原网站绘图模块，并保留原始外推标志、误差、核态及数据来源。¹⁰⁰Sn 的假设双中子分离能为 32100 ± 32 keV；⁹⁴ᵐAg 的假设激发能为 950 ± 45 keV。两者均不是新实验测量，不修改 AME/NUBASE 评价数据。图中明确标注假设性质，误差比较不推断协方差或测量显著性。⁷⁸Ni 图是根据原数据重绘，并非复制 Nature 原图。

使用 Node 命令可检查 32 个 SVG 文件的逐字节重现性。文件清单、原数据路径及 Git 哈希见上述 JSON/CSV/TXT。独立归档分支不改变网站生产发布流程。
