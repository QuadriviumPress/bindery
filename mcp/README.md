# Bindery and Curriculum MCP

Run `npm ci` in this directory with Node 26. Register two stdio commands with absolute paths to
`node bindery.mjs` and `node curriculum.mjs`. Each expects sibling book checkouts alongside
Bindery. Curriculum looks for OpenLyceum beside QuadriviumPress. Set OPENLYCEUM_ROOT to
override its location. Restart after catalog changes. No credentials are required.

Bindery lists books, runs the shared MyST drift and compliance scripts, screens local
references and image paths, inventories exports and sends HTTP HEAD requests to public
catalog URLs. A successful response does not identify the deployed revision. The shared
scripts require the usual Bindery Python and shell dependencies. Inspect exit codes and
output for findings.

Curriculum locates simulation uses, audits embeds, reports coverage and suggests
simulations from heading keywords. Try `find_simulation_uses` with simulation
`DiffractionLab` and screen 1. Coverage counts Markdown directives in local checkouts,
including uncommitted files. It excludes README files, fixtures and tooling. It does
not resolve the published TOC, render MyST, inspect remote image contents or judge
whether a screenshot is current. Missing checkouts are reported separately.
Only active public simulations are indexed. Treat recommendations and link warnings
as review candidates.

Run `npm test` for stdio integration tests using the local Modern Physics and
OpenLyceum checkouts. The deployment test contacts the Modern Physics site.
