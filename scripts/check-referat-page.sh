#!/usr/bin/env bash
# Проверка, что РЕФЕРАТ стоит строго на третьей странице отчёта и что
# внизу этой страницы напечатан номер 3.
#   титульный лист — 1, задание — 2, реферат — 3.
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
expected_page=3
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

if [ "$heading_page" -ne "$expected_page" ]; then
    echo "РЕФЕРАТ находится на pdf-странице $heading_page, а должен быть строго на $expected_page-й"
    echo "Ожидается: 1 — титульный лист, 2 — задание, 3 — реферат"
    exit 1
fi

footer="$(awk 'NF {line=$0} END {print line}' "$heading_file" | tr -d '[:space:]')"
if ! printf '%s' "$footer" | grep -qE '^[0-9]+$'; then
    echo "Не удалось найти номер страницы внизу страницы с РЕФЕРАТОМ"
    echo "Последняя строка страницы: «$footer»"
    exit 1
fi

if [ "$footer" -ne "$expected_page" ]; then
    echo "Внизу страницы с РЕФЕРАТОМ номер $footer, а должен быть $expected_page"
    exit 1
fi

echo "РЕФЕРАТ строго на 3-й странице, номер внизу — 3"
