#!/usr/bin/env bash
# Копия инлайн-проверки из ci-configs/shared/report.yml::check-ottochia.
# Usage: check-ottochia.sh <report.txt>
set -uo pipefail

report_txt="${1:?usage: check-ottochia.sh <report.txt>}"
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT

sed 's/  */ /g' "$report_txt" > "$tmp"

check() {
    if grep -qE "$1" "$tmp"; then
        echo ""
    else
        echo ""
        exit 1
    fi
}

check 'ВВЕДЕНИЕ(\s.){6,}'
check 'ЗАКЛЮЧЕНИЕ(\s.){6,}'
check 'РЕФЕРАТ(\s.){6,}'
check 'СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ(\s.){3,}'
check 'ПРИЛОЖЕНИЕ А(\s.){6,}'
