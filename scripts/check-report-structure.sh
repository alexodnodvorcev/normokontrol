#!/usr/bin/env bash
# Копия инлайн-проверки из ci-configs/shared/report.yml::check-report-structure.
# Usage: check-report-structure.sh <report.txt>
set -uo pipefail

report_txt="${1:?usage: check-report-structure.sh <report.txt>}"
tmp="$(mktemp)"
tmp2="$(mktemp)"
trap 'rm -f "$tmp" "$tmp2"' EXIT

tr '\n' ' ' < "$report_txt" | sed 's/  */ /g' > "$tmp"

ff=$'\x0c'

check_ff() {
    if grep -q "$ff$1" "$tmp"; then
        echo ""
    else
        echo "Заголовок '$1' не найден или не начинается с новой страницы"
        exit 1
    fi
}

check_ff 'ВВЕДЕНИЕ'
check_ff 'ЗАКЛЮЧЕНИЕ'
check_ff 'РЕФЕРАТ'
check_ff 'СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ'
check_ff 'ПРИЛОЖЕНИЕ А'
check_ff 'СОДЕРЖАНИЕ'

tr $'\x0c' ' ' < "$tmp" | sed 's/  */ /g' > "$tmp2"

count_word() {
    local word="$1" expected="$2" count
    count=$(grep -o "$word" "$tmp2" | wc -l)
    if [ "$count" -eq "$expected" ]; then
        echo "Слово '$word' найдено ровно $expected раз"
    else
        echo "Слово '$word' найдено $count раз"
        exit 1
    fi
}

count_word 'ВВЕДЕНИЕ' 2
count_word 'ЗАКЛЮЧЕНИЕ' 2
count_word 'СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ' 2
count_word 'РЕФЕРАТ' 2
count_word 'ПРИЛОЖЕНИЕ А' 2
count_word 'СОДЕРЖАНИЕ' 1
