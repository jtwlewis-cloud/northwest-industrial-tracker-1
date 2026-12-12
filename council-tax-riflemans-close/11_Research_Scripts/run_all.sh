#!/usr/bin/env bash
# Re-run the whole investigation from public sources. Requires: python3, requests, pandas,
# openpyxl, python-docx, matplotlib, LibreOffice (soffice) for PDF conversion.
# Network hosts needed: tax.service.gov.uk, find-energy-certificate.service.gov.uk,
# landregistry.data.gov.uk, api.postcodes.io, legislation.gov.uk, gov.uk, cheshireeast.gov.uk
set -euo pipefail
cd "$(dirname "$0")"
CACHE=${CACHE:-/tmp/riflemans_survey}
export VOAD_CACHE=${VOAD_CACHE:-$CACHE/voad}
python3 voa_band_lookup.py "SK9 6DU" > "$CACHE.voa_sk96du.csv"
for w in 0 1 2; do python3 area_survey.py "$CACHE" 1700 $w 3 & done; wait
python3 compile_comparables.py "$CACHE" ../08_Supporting_Evidence/area_survey/area_comparables_compiled.csv
python3 analysis.py ..
python3 repeat_sales.py "$CACHE"
python3 select_top5.py
python3 build_map.py
python3 build_xlsx.py
python3 build_docs.py
