# JYU AME2026 reference preview — 2026-12-07

This is a non-production package built for the JYU base URL. It contains the reviewed-reference pilot from PR 5 (11 states, three mass input examples for 102Tc), not the full machine-extracted staging database. The stable release and deployed JYU site remain unchanged. Do not treat pilot coverage as complete. The preceding N/Z axes and fixed Figure 1 label corrections are separate review branches and are not included here.

## Preview locally (Mac or Linux, Python 3)

Extract the outer ZIP to JYU-reference-preview-20261207. Run from that directory:

    mkdir -p local-preview
    python3 -m zipfile -e site.zip local-preview
    mv local-preview/site 'local-preview/~zgexy'
    python3 -m http.server 8765 --bind 127.0.0.1 --directory local-preview

Open http://127.0.0.1:8765/~zgexy/lab/?nuclide=102Tc&state=0#nuclide-chart and select 102Tc or 102mTc. Local previews may not load third-party services, and live Daily data requires internet.

Stop the server with Ctrl+C. Do not apply to the production JYU account until the release is approved. The standard deployment instructions in JYU_DEPLOYMENT.md are retained for the production package. Current production download: https://github.com/gezhuang0717/gezhuang0717.github.io/actions/runs/47816294941/artifacts/16057269944

