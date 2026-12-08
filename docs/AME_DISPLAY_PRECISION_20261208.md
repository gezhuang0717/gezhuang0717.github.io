# AME display precision / AME 显示精度 (2026-12-08)

Candidate only: not deployed. Default unchecked = full precision. A single chart display setting synchronizes toolbar and open popup. It uses both official AME2026 files, verified against the archived Git blobs 599310803ed9103db03ebd3c133d8b5320ded417 and 7014a722b8fd379c80cc8a2ab2a9bd8fade7ab29, 3723 matching ground-state identities. The underlying data, mass surface, classification, uncertainty propagation, plot coordinates and CSV exports are untouched.

Implemented in this candidate: ground-state popup mass excess, B/A, atomic mass, applicable beta channel, chart cell mass labels, published mass/reaction section and AME chain point table/hover. NUBASE states, user data and model data retain their own precision. The rounded file supplies B+ (neutral-atomic QEC) or B−, not interchangeable; other reaction quantities stay on the original source precision. Historical AME2020 currently disables the rounded toggle; its independent rounded file has not been imported. No claim that every separate website/widget is integrated. 

中文：候选分支，未部署。默认完整精度；图表工具栏及弹窗勾选同步。直接读取 2026 年官方两张质量表，匹配 3723 个基态。保持计算、误差传播、绘图坐标及导出完整精度不变。NUBASE 核态、模型和用户输入保持原有精度。未导入 2020 舍入表，故历史评价暂禁用此选项；其他网站尚未集成验证。

Run: node --test tests/ame_display_precision.test.cjs and full site/browser regression before merge. Source: https://amdc.impcas.ac.cn/web/masseval.html . AME2026 Part II, CPC 50 120003, Table I explanation.
