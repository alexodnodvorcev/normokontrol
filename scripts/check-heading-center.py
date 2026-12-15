#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка, что заголовки отцентрированы относительно печатной области.

Печатная область — это прямоугольник, ограниченный полями (например,
30 мм слева и 15–20 мм справа), а не вся страница. Поэтому сравнивать
центр заголовка с центром листа нельзя: при несимметричных полях центры
не совпадают.

Границы печатной области берутся из самого PDF: для страниц того же
размера, что и страница с заголовком, собираются левая и правая границы
строк основного текста, затем берутся медианы. Медиана устойчива к
титульному листу, титульным надписям и отдельным широким элементам.

Заголовком считается одна или несколько подряд идущих строк, которые
после удаления пробелов и перевода в верхний регистр дают ровно
«СОДЕРЖАНИЕ», «ВВЕДЕНИЕ», «ЗАКЛЮЧЕНИЕ», «РЕФЕРАТ» или «СПИСОК
ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ». Строка содержания с отточием и номером
страницы не подходит.

Заголовок «СОДЕРЖАНИЕ» стоит на той же странице, что и сами записи
содержания, поэтому страницу целиком пропускать нельзя: строки с
отточием игнорируются, а поиск на странице содержания прекращается на
первой такой строке — ниже идут записи.

Usage: check-heading-center.py <report.pdf> [ЗАГОЛОВОК ...]
Коды возврата: 0 — заголовки отцентрированы; 1 — есть смещение или
заголовок не найден.
"""
import re
import statistics
import subprocess
import sys
import xml.etree.ElementTree as ET

DEFAULT_HEADINGS = (
    'СОДЕРЖАНИЕ',
    'РЕФЕРАТ',
    'ВВЕДЕНИЕ',
    'ЗАКЛЮЧЕНИЕ',
    'СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ',
)
TOL_MM = 1.0
PT_PER_MM = 72.0 / 25.4
CONTROL_CHARS = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]')
SPACES = re.compile(r'\s+')
DOT_LEADER = re.compile(r'\.\s*(?:\.\s*){2,}\d+\s*$')


def local_name(tag):
    return tag.rsplit('}', 1)[-1]


def read_layout(pdf):
    """Возвращает список страниц: (width, height, [строки]).

    Каждая строка — словарь {'text', 'x0', 'x1'}. Координаты в пунктах.
    """
    try:
        proc = subprocess.run(['pdftotext', '-bbox-layout', pdf, '-'],
                              capture_output=True)
    except OSError as exc:
        return None, f'Ошибка: не удалось запустить pdftotext: {exc}'
    if proc.returncode != 0:
        return None, f'Ошибка: pdftotext не смог прочитать {pdf}'

    raw = proc.stdout.decode('utf-8', errors='replace')
    # pdftotext иногда выдаёт управляющие символы (например, \x08), из-за
    # которых стандартный XML-парсер падает.
    raw = CONTROL_CHARS.sub('', raw)
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        return None, f'Ошибка: не удалось разобрать вывод pdftotext: {exc}'

    pages = []
    for page in root.iter():
        if local_name(page.tag) != 'page':
            continue
        width = float(page.get('width', '0'))
        height = float(page.get('height', '0'))
        lines = []
        for line in page.iter():
            if local_name(line.tag) != 'line':
                continue
            words = [w for w in line if local_name(w.tag) == 'word']
            if not words:
                continue
            x0 = min(float(w.get('xMin')) for w in words)
            x1 = max(float(w.get('xMax')) for w in words)
            text = ' '.join((w.text or '') for w in words)
            lines.append({'text': text, 'x0': x0, 'x1': x1})
        pages.append({'width': width, 'height': height, 'lines': lines})
    return pages, None


def text_area(pages, sample_page):
    """Возвращает (left, right) печатной области в пунктах.

    sample_page — страница с заголовком; поля ищем по страницам того же
    размера, чтобы не смешивать книжную и альбомную ориентации.
    """
    same_size = [p for p in pages
                 if abs(p['width'] - sample_page['width']) < 1.0
                 and abs(p['height'] - sample_page['height']) < 1.0]
    lefts = []
    rights = []
    for page in same_size:
        # Страницы без нормального текста (пустые, только рисунок) не дают
        # достоверных границ.
        if len(page['lines']) < 3:
            continue
        lefts.append(min(line['x0'] for line in page['lines']))
        rights.append(max(line['x1'] for line in page['lines']))
    if not lefts or not rights:
        return None

    return statistics.median(lefts), statistics.median(rights)


def is_heading_line(text):
    """Строка похожа на часть заголовка: буквы есть и все заглавные."""
    letters = [char for char in text if char.isalpha()]
    return bool(letters) and all(char.isupper() for char in letters)


def is_toc_page(page):
    """Страница похожа на содержание: несколько строк с отточиями."""
    dotted = sum(1 for line in page['lines']
                 if DOT_LEADER.search(line['text']))
    return dotted >= 3


def find_heading(pages, heading):
    """Возвращает (номер pdf-страницы, страница, [строки заголовка]).

    Заголовок может занимать несколько строк: длинное «СПИСОК
    ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ» часто переносится на вторую строку.
    Страницы содержания не пропускаются целиком: на них стоит заголовок
    «СОДЕРЖАНИЕ». Вместо этого строки с отточием (записи содержания) не
    рассматриваются, а на странице содержания поиск обрывается на первой
    такой строке — всё, что ниже, это уже записи, а не заголовки.
    """
    target = SPACES.sub('', heading).upper()
    for page_number, page in enumerate(pages, 1):
        toc_page = is_toc_page(page)
        lines = page['lines']
        for i, line in enumerate(lines):
            if DOT_LEADER.search(line['text']):
                if toc_page:
                    break
                continue
            if not is_heading_line(line['text']):
                continue
            candidate = SPACES.sub('', line['text']).upper()
            if not target.startswith(candidate):
                continue
            matched = [line]
            j = i + 1
            while candidate != target and j < len(lines) \
                    and len(candidate) < len(target):
                nxt = lines[j]
                if not is_heading_line(nxt['text']):
                    break
                part = SPACES.sub('', nxt['text']).upper()
                if not target.startswith(candidate + part):
                    break
                candidate += part
                matched.append(nxt)
                j += 1
            if candidate == target:
                return page_number, page, matched
    return None


def main(argv):
    if len(argv) < 2:
        print(f'usage: {argv[0]} <report.pdf> [ЗАГОЛОВОК ...]',
              file=sys.stderr)
        return 2
    pdf = argv[1]
    headings = argv[2:] or list(DEFAULT_HEADINGS)

    pages, error = read_layout(pdf)
    if error:
        print(error)
        return 1

    problems = 0
    for heading in headings:
        found = find_heading(pages, heading)
        if found is None:
            print(f'Не найден заголовок «{heading}»')
            problems += 1
            continue

        page_number, page, lines = found
        area = text_area(pages, page)
        if area is None:
            print(f'Не удалось определить печатную область для «{heading}»')
            problems += 1
            continue

        left, right = area
        area_center = (left + right) / 2
        x0 = min(line['x0'] for line in lines)
        x1 = max(line['x1'] for line in lines)
        heading_center = (x0 + x1) / 2
        offset_pt = heading_center - area_center
        offset_mm = offset_pt / PT_PER_MM
        left_gap = (x0 - left) / PT_PER_MM
        right_gap = (right - x1) / PT_PER_MM

        print(f'«{heading}» (pdf-страница {page_number}): '
              f'центр {heading_center:.2f} pt, '
              f'центр печатной области {area_center:.2f} pt, '
              f'смещение {offset_mm:+.2f} мм')

        if abs(offset_mm) > TOL_MM:
            print(f'  [!] Смещение больше допуска {TOL_MM:g} мм: '
                  f'слева от заголовка {left_gap:.1f} мм, '
                  f'справа {right_gap:.1f} мм')
            problems += 1

    if problems:
        print(f'\nЗаголовки не отцентрированы или не найдены: '
              f'проблем — {problems}')
        return 1

    print('\nЗаголовки отцентрированы относительно печатной области')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
