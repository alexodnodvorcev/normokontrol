#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Копия инлайн-скрипта из ci-configs/shared/report.yml::checkeeruy-ramkee-glazamee.

Режимы:
    plain      — только красная рамка (report-ramki.pdf)
    highlight  — рамка + подсветка блоков, вылезающих за неё (report-hltd.pdf)

Usage: add-red-border.py {plain|highlight} <input.pdf> <output.pdf>
"""

import os
import sys

import fitz  # PyMuPDF


def add_red_border(input_pdf, output_pdf, border_mm=10):
    # Конвертируем мм в пункты (1 мм = 2.83465 пунктов)
    border_pt = border_mm * 2.83465
    doc = fitz.open(input_pdf)
    for page in doc:
        # Получаем размеры страницы
        rect = page.rect
        # Создаем прямоугольник рамки (немного меньше страницы)
        border_rect = fitz.Rect(
            30 * 2.83465,  # слева
            20 * 2.83465,  # сверху
            rect.width - 10 * 2.83465,  # справа
            rect.height - 20 * 2.83465,  # снизу
        )
        # Рисуем красную рамку
        page.draw_rect(border_rect, color=(1, 0, 0), width=1.5)

    doc.save(output_pdf)
    doc.close()
    print(f"Готово! Файл сохранен как: {output_pdf}")


def add_red_border_with_highlight(input_pdf, output_pdf, border_mm=10):
    # Конвертируем мм в пункты
    border_pt_left = 30 * 2.83465  # 30мм слева
    border_pt_top = 20 * 2.83465  # 20мм сверху
    border_pt_right = 10 * 2.83465  # 10мм справа
    border_pt_bottom = 20 * 2.83465  # 20мм снизу

    doc = fitz.open(input_pdf)
    overflow_blocks = []

    for page_num, page in enumerate(doc, 1):
        rect = page.rect

        # Рамка с разными отступами
        border_rect = fitz.Rect(
            border_pt_left,  # слева
            border_pt_top,  # сверху
            rect.width - border_pt_right,  # справа
            rect.height - border_pt_bottom,  # снизу
        )

        # Рисуем основную красную рамку
        page.draw_rect(border_rect, color=(1, 0, 0), width=1.5)

        # Получаем текстовые блоки
        text_blocks = page.get_text("blocks")

        for block in text_blocks:
            block_rect = fitz.Rect(block[0], block[1], block[2], block[3])

            # Проверяем пересечение с рамкой (более точная проверка)
            if not border_rect.contains(block_rect):
                # Определяем, какая сторона вылезает
                overflow_sides = []
                if block_rect.x0 < border_rect.x0 - 1.5:
                    overflow_sides.append("слева")
                if block_rect.x1 > border_rect.x1 + 1.5:
                    overflow_sides.append("справа")
                if block_rect.y0 < border_rect.y0 - 1.5:
                    overflow_sides.append("сверху")
                if block_rect.y1 > border_rect.y1 + 1.5:
                    overflow_sides.append("снизу")

                # Сохраняем информацию о блоке
                overflow_blocks.append(
                    {
                        "page": page_num,
                        "rect": block_rect,
                        "text": block[4][:100],  # первые 100 символов
                        "sides": overflow_sides,
                    }
                )

                # Раскрашиваем в зависимости от количества вылезающих сторон
                if len(overflow_sides) >= 2:
                    # Если вылезает с нескольких сторон - оранжевый
                    page.draw_rect(
                        block_rect, color=(1, 0.5, 0), width=1, fill=(1, 0.5, 0, 0.4)
                    )
                else:
                    # Если с одной стороны - в зависимости от стороны
                    if "слева" in overflow_sides:
                        page.draw_rect(
                            block_rect, color=(1, 0, 0), width=1, fill=(1, 0, 0, 0.3)
                        )
                    elif "справа" in overflow_sides:
                        page.draw_rect(
                            block_rect, color=(0, 0, 1), width=1, fill=(0, 0, 1, 0.3)
                        )
                    elif "сверху" in overflow_sides:
                        page.draw_rect(
                            block_rect, color=(0, 1, 0), width=1, fill=(0, 1, 0, 0.3)
                        )
                    elif "снизу" in overflow_sides:
                        page.draw_rect(
                            block_rect, color=(1, 1, 0), width=1, fill=(1, 1, 0, 0.3)
                        )

    doc.save(output_pdf)
    doc.close()

    # Выводим отчет
    print(f"✓ Файл сохранен: {output_pdf}")
    print(f"✓ Найдено блоков за рамкой: {len(overflow_blocks)}")

    if overflow_blocks:
        print("\n📋 Детальный отчет:")
        print("=" * 80)
        for i, block in enumerate(overflow_blocks, 1):
            print(f"{i}. Страница {block['page']}:")
            print(
                f"   Позиция: [{block['rect'].x0:.1f}, {block['rect'].y0:.1f}] - "
                f"[{block['rect'].x1:.1f}, {block['rect'].y1:.1f}]"
            )
            print(f"   Вылезает: {', '.join(block['sides'])}")
            print(f"   Текст: {block['text'].replace(chr(10), ' ')}")
            print("-" * 80)


def main():
    if len(sys.argv) != 4:
        print(
            "usage: add-red-border.py {plain|highlight} <input.pdf> <output.pdf>",
            file=sys.stderr,
        )
        return 2

    mode, input_pdf, output_pdf = sys.argv[1:4]

    if not os.path.exists(input_pdf):
        print(f"ОШИБКА: Файл {input_pdf} не найден!", file=sys.stderr)
        return 1

    if mode == "plain":
        add_red_border(input_pdf, output_pdf)
    elif mode == "highlight":
        add_red_border_with_highlight(input_pdf, output_pdf)
    else:
        print(f"unknown mode: {mode}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
