# Frontend architecture

The server returns one page per module. ES modules use a shared Fetch wrapper. The storefront renders filters, catalog cards and comparison panels. The dashboards use hash-based navigation, responsive tables, Chart.js and shared motion icons. Dark mode stores a display preference locally. Dynamic review copy is escaped before interpolation. The browser harness in `tools` covers native interactions at multiple viewport sizes.
