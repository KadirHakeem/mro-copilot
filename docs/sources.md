# Document sources

All documents are U.S. government (FAA) publications, free to download from the
[FAA Aviation Handbooks & Manuals page](https://www.faa.gov/regulations_policies/handbooks_manuals/aviation).

| Save as (in `data/raw/`) | Document | Size |
|---|---|---|
| `amt_general.pdf` | FAA-H-8083-30B, Aviation Maintenance Technician Handbook – General (2023) | ~91 MB |
| `amt_airframe.pdf` | FAA-H-8083-31B, Aviation Maintenance Technician Handbook – Airframe (2023) | ~110 MB |
| `amt_powerplant.pdf` | FAA-H-8083-32B, Aviation Maintenance Technician Handbook – Powerplant (2023) | ~205 MB |

**Start small:** ingest only the General handbook first (embedding hundreds of pages on a CPU takes a while).
Add the others once the pipeline works.

## Rules for this repo

- Public documents only. No employer documents, drawings, routers, costing data or anything export-controlled.
- PDFs are not committed (`data/raw/` is git-ignored); this file tells others how to get them.
- No secrets in the repo: keys go in `.env`, which is git-ignored.
