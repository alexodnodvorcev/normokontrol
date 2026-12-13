# -*- coding: utf-8 -*-
# Общий разбор содержания PDF для check-toc.py и check-toc-latin.py.
import re
import subprocess

HEADERS = ('СОДЕРЖАНИЕ', 'ОГЛАВЛЕНИЕ')
DOT_LINE = re.compile(r'^(?P<title>.*?)\s*(?:\.\s*){3,}\s*(?P<page>\d+)\s*$')
# Запись без отточий: длинный заголовок занял всю строку, и LaTeX не оставил
# места для точек, но номер страницы всё равно стоит в конце строки.
PLAIN_LINE = re.compile(r'^(?P<title>\d+(?:\.\d+)*\s+\S.*?)\s+(?P<page>\d+)\s*$')
DOT_LEADER = re.compile(r'\.\s*\.\s*\.')
DIGITS = re.compile(r'^\d+$')
ROMAN = re.compile(r'^[IVXLCDM]+$')
LETTERS = re.compile(r'[А-Яа-яЁёA-Za-z]')
NON_ALNUM = re.compile(r'[^0-9A-Za-zА-Яа-я]+')


def read_pages(pdf):
    """Возвращает список текстов страниц (страницы разделены \f)."""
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
    """Возвращает (индекс первой страницы после содержания, [(заголовок, стр.)])."""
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
            elif not DOT_LEADER.search(line) and \
                    (plain := PLAIN_LINE.match(line)) and \
                    LETTERS.search(plain.group('title')):
                entries.append((plain.group('title').strip(),
                                int(plain.group('page'))))
                pending = []
            elif DOT_LEADER.search(line):
                pending.append(
                    re.sub(r'(\s*\.\s*)+$', '', line).strip())
            elif LETTERS.search(line):
                pending.append(line)
        i += 1
    return i, entries
