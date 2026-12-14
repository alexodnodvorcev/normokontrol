#!/usr/bin/env bash
# Проверка, что внизу страницы с заголовком «РЕФЕРАТ» напечатан номер 3.
# Физическая позиция страницы в PDF не важна: из-за отдельного титула,
# задания или пустых страниц реферат может оказаться 2-й или 4-й
# pdf-страницей, но напечатанный внизу номер всё равно должен быть 3.
# Заголовком считается отдельная строка «РЕФЕРАТ» заглавными буквами,
# поэтому строка содержания с отточием и номером страницы не засчитывается.
# Номер страницы внизу — последняя непустая строка страницы.
# Usage: check-referat-page.sh <report.pdf>
set -uo pipefail

pdf="${1:?usage: check-referat-page.sh <report.pdf>}"

workdir="$(mktemp -d)"
trap 'rm -rf "$workdir"' EXIT

if ! pdftotext -layout "$pdf" "$workdir/report.txt"; then
    echo "Ошибка: не удалось извлечь текст из $pdf"
    exit 1
fi

# pdftotext разделяет страницы символом перевода страницы (\f), а awk
# с RS="\f" режет вывод на отдельные страницы.
awk -v dir="$workdir" 'BEGIN{RS="\f"} {f=sprintf("%s/page-%04d.txt", dir, NR); printf "%s", $0 > f; close(f)}' "$workdir/report.txt"

pattern='^[[:space:]]*РЕФЕРАТ[[:space:]]*$'
expected_number=3
heading_page=0
heading_file=""
page_number=0
for page in "$workdir"/page-*.txt; do
    page_number=$((page_number + 1))
    if grep -qE "$pattern" "$page"; then
        heading_page="$page_number"
        heading_file="$page"
        break
    fi
done

if [ -z "$heading_file" ]; then
    echo "Не найден заголовок «РЕФЕРАТ» в $pdf"
    exit 1
fi

footer="$(awk 'NF {line=$0} END {print line}' "$heading_file" | tr -d '[:space:]')"
if ! printf '%s' "$footer" | grep -qE '^[0-9]+$'; then
    echo "Не удалось найти номер страницы внизу страницы с РЕФЕРАТОМ (pdf-страница $heading_page)"
    echo "Последняя строка страницы: «$footer»"
    exit 1
fi

if [ "$footer" -ne "$expected_number" ]; then
    echo "Внизу страницы с РЕФЕРАТОМ (pdf-страница $heading_page) номер $footer, а должен быть $expected_number"
    exit 1
fi

echo "РЕФЕРАТ на pdf-странице $heading_page, номер внизу — $expected_number"
