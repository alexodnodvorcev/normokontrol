#!/usr/bin/env bash
# Проверка объёма отчёта: сколько страниц в PDF идёт до заголовка
# «Приложение А».
#   не больше 30 страниц — успех (код возврата 0);
#   31–40 страниц — предупреждение (код возврата 66);
#   41 страница и больше — ошибка (код возврата 1).
# Заголовком считается отдельная строка «ПРИЛОЖЕНИЕ А» заглавными буквами,
# поэтому строка содержания с отточием и номером страницы не засчитывается.
# Usage: check-prilozhenie-a-pages.sh <report.pdf>
set -uo pipefail

pdf="${1:?usage: check-prilozhenie-a-pages.sh <report.pdf>}"

workdir="$(mktemp -d)"
trap 'rm -rf "$workdir"' EXIT

if ! pdftotext "$pdf" "$workdir/report.txt"; then
    echo "Ошибка: не удалось извлечь текст из $pdf"
    exit 1
fi

# pdftotext разделяет страницы символом перевода страницы (\f), а awk
# с RS="\f" режет вывод на отдельные страницы.
awk -v dir="$workdir" 'BEGIN{RS="\f"} {f=sprintf("%s/page-%04d.txt", dir, NR); printf "%s", $0 > f; close(f)}' "$workdir/report.txt"

# Заголовок приложения — отдельная строка «ПРИЛОЖЕНИЕ А» заглавными
# буквами. Литерал (без bracket-классов) безопасен при любой локали;
# строка содержания с отточием и номером страницы не засчитывается.
pattern='^[[:space:]]*ПРИЛОЖЕНИЕ[[:space:]]+А[[:space:]]*$'

heading_page=""
page_number=0
for page in "$workdir"/page-*.txt; do
    page_number=$((page_number + 1))
    if grep -qE "$pattern" "$page"; then
        heading_page="$page_number"
        break
    fi
done

if [ -z "$heading_page" ]; then
    echo "Не найден заголовок «Приложение А» в $pdf — не удалось посчитать страницы"
    exit 1
fi

pages_before=$((heading_page - 1))

if [ "$pages_before" -le 30 ]; then
    echo "До «Приложение А» $pages_before стр. (не больше 30) — ок"
    exit 0
elif [ "$pages_before" -le 40 ]; then
    echo "До «Приложение А» $pages_before стр. (31–40) — нужно сократить до 30"
    exit 66
else
    echo "До «Приложение А» $pages_before стр. (41 и больше) — объём превышен"
    exit 1
fi
