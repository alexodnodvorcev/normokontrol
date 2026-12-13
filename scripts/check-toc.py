#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Проверка, что содержание (оглавление) соответствует реальным страницам
# заголовков в PDF. Ловит ситуацию «LaTeX собрали один раз»: страницы
# в содержании остались от предыдущей сборки.
#
# Как считается «реальная» страница: pdftotext делит вывод на страницы
# символом \f, поэтому физический номер страницы в PDF известен точно.
# Для корректного содержания разность «номер из содержания − физическая
# страница» одинакова для всех записей (она равна числу непронумерованных
# страниц, например титульника). Если у части записей разность другая —
# содержание устарело.
#
# Usage: check-toc.py <report.pdf>
# Коды возврата: 0 — всё совпало; 1 — есть расхождения или не удалось
# разобрать содержание.
import re
import subprocess
import sys
from collections import Counter

HEADERS = ('СОДЕРЖАНИЕ', 'ОГЛАВЛЕНИЕ')
DOT_LINE = re.compile(r'^(?P<title>.*?)\s*(?:\.\s*){3,}\s*(?P<page>\d+)\s*$')
DOT_LEADER = re.compile(r'\.\s*\.\s*\.')
DIGITS = re.compile(r'^\d+$')
ROMAN = re.compile(r'^[IVXLCDM]+$')
LETTERS = re.compile(r'[А-Яа-яЁёA-Za-z]')
NON_ALNUM = re.compile(r'[^0-9A-Za-zА-Яа-я]+')


def read_pages(pdf):
    try:
        proc = subprocess.run(['pdftotext', '-layout', pdf, '-'],
                              capture_output=True)
    except OSError as exc:
        return None, f'Ошибка: не удалось запустить pdftotext: {exc}'
    if proc.returncode != 0:
        return None, f'Ошибка: pdftotext не смог прочитать {pdf}'
    text = proc.stdout.decode('utf-8', errors='replace')
    pages = text.split('\f')
    if pages and not pages[-1].strip():
        pages.pop()
    return pages, None


def norm(text, lower=True):
    text = text.replace('Ё', 'Е').replace('ё', 'е')
    if lower:
        text = text.lower()
    return NON_ALNUM.sub('', text)


def find_toc_start(pages):
    for i, page in enumerate(pages):
        lines = [line.strip() for line in page.splitlines()]
        if any(line in HEADERS for line in lines) and \
                any(DOT_LINE.match(line) for line in lines):
            return i
    return None


def parse_toc(pages, start):
    entries = []
    pending = []
    i = start
    while i < len(pages):
        lines = pages[i].splitlines()
        has_dots = any(DOT_LINE.match(line.strip()) for line in lines)
        if i > start and not has_dots:
            break
        for raw in lines:
            line = ' '.join(raw.split())
            if not line or DIGITS.match(line) or ROMAN.match(line):
                continue
            if line in HEADERS:
                continue
            match = DOT_LINE.match(line)
            if match:
                title = ' '.join(pending + [match.group('title')]).strip()
                entries.append((title, int(match.group('page'))))
                pending = []
            elif DOT_LEADER.search(line):
                pending.append(
                    re.sub(r'(\s*\.\s*)+$', '', line).strip())
            elif LETTERS.search(line):
                pending.append(line)
        i += 1
    return i, entries


def find_heading(pages, title, first, last, skip_from, skip_to, lower):
    target = norm(title, lower=lower)
    if not target:
        return None
    for i in range(first, last):
        if skip_from <= i < skip_to:
            continue
        lines = [line.strip() for line in pages[i].splitlines()]
        for j in range(len(lines)):
            joined = ' '.join(lines[j:j + 4])
            if norm(joined, lower=lower).startswith(target):
                return i
    return None


def locate_heading(pages, title, cursor, toc_start, toc_end):
    # Сначала ищем после содержания (по порядку), затем — до него
    # (РЕФЕРАТ стоит раньше СОДЕРЖАНИЯ).
    for lower in (False, True):
        found = find_heading(pages, title, cursor, len(pages),
                             toc_start, toc_end, lower)
        if found is not None:
            return found
        found = find_heading(pages, title, 0, toc_start,
                             toc_start, toc_end, lower)
        if found is not None:
            return found
    return None


def main(pdf):
    pages, error = read_pages(pdf)
    if error:
        print(error)
        return 1

    toc_start = find_toc_start(pages)
    if toc_start is None:
        print('Ошибка: не найдено содержание с отточиями — нечего проверять')
        return 1

    toc_end, entries = parse_toc(pages, toc_start)
    if not entries:
        print('Ошибка: не удалось разобрать записи содержания')
        return 1

    print(f'Содержание: pdf-страницы {toc_start + 1}..{toc_end}, '
          f'записей: {len(entries)}')

    cursor = toc_end
    found = []
    missing = []
    for title, toc_page in entries:
        page = locate_heading(pages, title, cursor, toc_start, toc_end)
        if page is None:
            missing.append(title)
            continue
        if page >= toc_end:
            cursor = page
        found.append((title, toc_page, page))

    deltas = Counter(toc_page - (page + 1)
                     for _, toc_page, page in found)
    shift = deltas.most_common(1)[0][0] if deltas else 0

    mismatches = []
    for title, toc_page, page in found:
        delta = toc_page - (page + 1)
        if delta == shift:
            continue
        actual = page + 1 + shift
        mismatches.append(
            f'  «{title}»: в содержании стр. {toc_page}, '
            f'а заголовок на стр. {actual} (pdf-страница {page + 1})')

    problems = 0
    if mismatches:
        print('Страницы в содержании не совпадают с заголовками:')
        for line in mismatches:
            print(line)
        problems += len(mismatches)
    if missing:
        print('Заголовки из содержания не найдены в тексте:')
        for title in missing:
            print(f'  «{title}»')
        problems += len(missing)

    if problems:
        print(f'\nСодержание устарело или не соответствует тексту: '
              f'проблем — {problems}')
        return 1

    print('Содержание соответствует заголовкам в тексте')
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print('usage: check-toc.py <report.pdf>')
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
