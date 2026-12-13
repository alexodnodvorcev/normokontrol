#!/usr/bin/env bash
# Проверка отданной PDF-версии презентации: в ней должны быть текущий год
# работы (по умолчанию 2026 или 2027) и номер группы.
# Список лет можно переопределить: SLIDES_ALLOWED_YEARS="2027 2028".
# Usage: check-slides-title.sh <slides.pdf>
set -uo pipefail

pdf="${1:?usage: check-slides-title.sh <slides.pdf>}"
allowed_years="${SLIDES_ALLOWED_YEARS:-2026 2027}"

tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT

if ! pdftotext "$pdf" "$tmp"; then
    echo "Ошибка: не удалось извлечь текст из $pdf"
    exit 1
fi

# Год: проверяем отдельные четырёхзначные числа, чтобы 12026 не считалось
# за 2026, а 20260 — за 2026.
found_years=""
for year in $allowed_years; do
    if grep -qE "(^|[^0-9])${year}([^0-9]|$)" "$tmp"; then
        found_years="${found_years:+$found_years }${year}"
    fi
done

if [ -z "$found_years" ]; then
    echo "В презентации не найден текущий год."
    echo "Ожидается один из: $(printf '%s' "$allowed_years" | sed 's/ /, /g')"
    exit 1
fi
echo "В презентации найден год: $found_years"

# Регистронезависимо и без зависимости от локали: для каждой буквы явно
# перечислены строчный и заглавный варианты.
group_pattern='([иИ][уУ]7-7[1-6][бБ])|([иИ][уУ]7[иИ]-73[бБ])'

found_group="$(grep -oE "$group_pattern" "$tmp" | head -n 1 || true)"
if [ -n "$found_group" ]; then
    echo "В презентации найдена группа: $found_group"
else
    echo "В презентации нет допустимой группы."
    echo "Ожидается одна из:"
    echo "  ИУ7-71Б, ИУ7-72Б, ИУ7-73Б, ИУ7-74Б, ИУ7-75Б, ИУ7-76Б"
    echo "  ИУ7И-73Б"
    exit 1
fi
