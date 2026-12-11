#!/usr/bin/env bash
# Копия инлайн-проверки из ci-configs/shared/report.yml::check-report-new.
# Usage: check-report-new.sh <report.txt>
set -uo pipefail

report_txt="${1:?usage: check-report-new.sh <report.txt>}"
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT

ulimit -s unlimited 2>/dev/null || true
sed 's/  */ /g' "$report_txt" > "$tmp"

for pat in '≥' '≤' '•' '◦'; do
    if grep -qE "$pat" "$tmp"; then
        echo ""
        exit 1
    else
        echo ""
    fi
done

if grep -qE '\(\?\?\)' "$tmp"; then
    echo ""
    exit 1
else
    echo ""
fi

if grep -qE '\[\?\?\]' "$tmp"; then
    echo ""
    exit 1
else
    echo ""
fi

if [ "$(grep -c 'РЕФЕРАТ' "$tmp")" -ge 2 ]; then
    after_second="$(awk '/РЕФЕРАТ/{c++} c==2{print; next} c>2' "$tmp")"
else
    after_second=""
fi

for pat in 'рис\.' 'табл\.' 'табл ' 'рис '; do
    if echo "$after_second" | grep -qE "$pat"; then
        echo ""
        exit 1
    else
        echo ""
    fi
done
