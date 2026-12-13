#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Проверка заголовков из содержания: заголовок не может состоять только
# из латинских слов. Например, «2.2 YOLOv8» — плохо, «2.2 Нейросеть YOLOv8»
# — хорошо. Достаточно хотя бы одного слова на кириллице.
#
# Usage: check-toc-latin.py <report.pdf>
# Коды возврата: 0 — все заголовки содержат кириллицу; 1 — есть заголовки
# только из латиницы или не удалось разобрать содержание.
import re
import sys

from toc_common import find_toc_start, parse_toc, read_pages

CYRILLIC = re.compile(r'[А-Яа-яЁё]')
LATIN = re.compile(r'[A-Za-z]')


def main(pdf):
    pages, error = read_pages(pdf)
    if error:
        print(error)
        return 1

    toc_start = find_toc_start(pages)
    if toc_start is None:
        print('Ошибка: не найдено содержание с отточиями — нечего проверять')
        return 1

    _, entries = parse_toc(pages, toc_start)
    if not entries:
        print('Ошибка: не удалось разобрать записи содержания')
        return 1

    bad = [(title, page) for title, page in entries
           if LATIN.search(title) and not CYRILLIC.search(title)]

    if bad:
        print('Заголовки только из латинских слов:')
        for title, page in bad:
            print(f'  стр. {page}: «{title}»')
        print('\nДобавь в заголовок слово на кириллице: '
              'например, «Нейросеть YOLOv8» вместо «YOLOv8».')
        print(f'Проблем — {len(bad)}')
        return 1

    print(f'Все заголовки содержания ({len(entries)}) содержат кириллицу')
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print('usage: check-toc-latin.py <report.pdf>')
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
