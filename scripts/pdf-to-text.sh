#!/usr/bin/env bash
# Копия инлайн-шага из ci-configs/shared/report.yml::pdf-to-text.
# Usage: pdf-to-text.sh <in.pdf> <out.txt> <out2.txt>
set -euo pipefail

pdf="${1:?usage: pdf-to-text.sh <in.pdf> <out.txt> <out2.txt>}"
out_txt="${2:?usage: pdf-to-text.sh <in.pdf> <out.txt> <out2.txt>}"
out_py="${3:?usage: pdf-to-text.sh <in.pdf> <out.txt> <out2.txt>}"

pdftotext "$pdf" "$out_txt"
python -c "import sys, PyPDF2; open(sys.argv[1], 'w', encoding='utf-8').write(''.join([page.extract_text() for page in PyPDF2.PdfReader(sys.argv[2]).pages]))" "$out_py" "$pdf"
