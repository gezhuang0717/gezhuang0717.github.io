# Website audit | 六组三维核质量图

Keep static/oes/atlas.html as a self-contained HTML file. Preserve the oes-six link in static/oes/figures.html. Include both paths in incremental JYU deployments. Avoid raw gzip payloads under an HTML filename. Verify decoded HTTPS bytes after deployment. The standalone viewer SHA-256 is 982466974eb63c3781039c58bf0d7b1085d4edb92842b722a03aae06b1a24ba8.

The public chart should link to ../oes/atlas.html?fig=1&lang=en and the Chinese page to ../oes/atlas.html?fig=1&lang=zh. Check figures 1–6 with 2151, 2136, 1992, 326, 425 and 130 observations. Each accepts view=walls, mesh, scatter, chains or columns and Z for chain selection. Regenerate the standalone viewer from the paper sources when values change. Never deploy the private manual or repository links on the chart.

增量部署时保留上述两个文件以及图集链接，核对解码后的 HTTPS 内容与源文件一致。英文、中文各检查六个示例。网页无需读取私人仓库。