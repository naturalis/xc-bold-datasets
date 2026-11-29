Guidance for coding agents and engineers working in this repo. Read README.md for the dataset itself.

What this repo is

A dataset linking xeno-canto bird recordings (Argentina) with BOLD DNA barcodes, both via GBIF. It ships Parquet tables, croissant.json (Croissant 1.0) and ro-crate-metadata.json (RO-Crate 1.1). Audio is referenced by URL; embeddings are computed by scripts, not shipped.

Layout
scripts/build.py: builds all tables from unzipped GBIF Darwin Core Archives (DuckDB).
scripts/make_metadata.py: writes croissant.json and ro-crate-metadata.json.
scripts/qc_report.py: writes QC_ISSUES.md from data/qc_issues.parquet.
scripts/embed_dna.py: DNABERT-S embeddings (COI-5P by default).
scripts/embed_audio.py: Perch v2 embeddings via perch-hoplite.
data/: generated Parquet tables. build_report.json: counts and parameters of the last build.
