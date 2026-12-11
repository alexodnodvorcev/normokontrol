#!/usr/bin/env bash
# Проверка титульного листа: на первой странице отчёта должна быть строка
# «Рекомендованная руководителем НИР оценка».
# Usage: check-titulnik-ocenka.sh <report.pdf>
set -uo pipefail

pdf="${1:?usage: check-titulnik-ocenka.sh <report.pdf>}"
phrase='Рекомендованная руководителем НИР оценка'

page1="$(mktemp)"
trap 'rm -f "$page1"' EXIT

if ! pdftotext -f 1 -l 1 "$pdf" "$page1"; then
    echo "Ошибка: не удалось извлечь текст первой страницы из $pdf"
    exit 1
fi

# Схлопываем переносы строк, табы и повторные пробелы, чтобы фраза,
# разбитая на несколько строк в PDF, всё равно нашлась.
text="$(tr '\n\t\r' ' ' < "$page1" | sed 's/  */ /g')"

if printf '%s' "$text" | grep -qF "$phrase"; then
    echo "На титульном листе есть строка «$phrase»"
else
    echo "На титульном листе нет строки «$phrase»"
    exit 1
fi
