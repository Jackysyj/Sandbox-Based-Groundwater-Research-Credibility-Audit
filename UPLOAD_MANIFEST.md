# Zenodo Upload Manifest

Use this file as the upload checklist for the Zenodo record supporting *Auditing Sandbox-Based Groundwater Research from Field Claims to Field Validation*.

## Upload These Files and Folders

Upload the contents of `data/zenodo/` as the public archive:

- `README.md`
- `DATA_DICTIONARY.md`
- `UPLOAD_MANIFEST.md`
- `LICENSE_data.txt`
- `LICENSE_code.txt`
- `requirements.txt`
- `corpus_123.csv`
- `pool_paper_level.csv`
- `pool_outcome_level.csv`
- `statistics_summary.json`
- `analysis_results/`
- `figures/`
- `scripts/`

These are sufficient for readers to inspect the corpus metadata, reproduce the reported counts and diagnostic statistics, regenerate figures where possible, and audit the extraction/validation workflow.

## Do Not Upload

Do not upload these materials to Zenodo:

- `data/raw/` PDFs or downloaded publisher files.
- `data/processed/markdown/` full-text Markdown converted from copyrighted papers.
- `data/processed/_mineru_zips/` OCR/MinerU zip files.
- `data/processed/_mineru_state/` processing state files.
- `logs/` extraction logs.
- `__pycache__/` files.
- API keys, `.env` files, local credentials, or provider tokens.
- Internal scratch worksheets not needed for reproducibility, unless manually reviewed and intentionally released.
- Chinese translation drafts, skeleton drafts, or archived manuscript-planning files.

## Optional But Useful Metadata for Zenodo Form

Suggested title:

`Data and code for: Auditing Sandbox-Based Groundwater Research from Field Claims to Field Validation`

Suggested description:

`This record contains the corpus metadata, extraction tables, analysis outputs, validation reports, figure files, and reproducibility scripts supporting a critical review of field-claim credibility in sandbox-based groundwater research. The study audits 123 papers and a 45-paper quantitative pool, covering design-space occupancy, claim-validation matching, field-realism benchmarks, methodological rigor, meta-regression diagnostics, and structural-model diagnostics. Raw publisher PDFs and full-text Markdown converted from copyrighted articles are not redistributed.`

Suggested keywords:

- groundwater
- sandbox experiment
- sand tank
- physical aquifer model
- field validation
- contaminated groundwater
- remediation
- evidence synthesis
- research audit
- reproducibility

Suggested licenses:

- Data: Creative Commons Attribution 4.0 International (CC-BY-4.0)
- Code: MIT License

Suggested resource type:

- Dataset, with software/scripts included

## DOI Backfill After Upload

After Zenodo mints the DOI, replace `[ZENODO DOI TO BE INSERTED]` in:

- `data/zenodo/README.md`
- `manuscript/drafts/data_availability.md`

Also insert the final Zenodo citation in the manuscript package if required by the journal.

## Regeneration Warning

The script `scripts/prepare_zenodo.py` rebuilds `data/zenodo/` and may overwrite the manually polished `README.md` and this manifest. If you rerun that script, re-check the Zenodo README and upload manifest before uploading.
