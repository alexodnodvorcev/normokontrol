#!/usr/bin/env python3
"""Проверка единой темы НИР.

Тема берётся из черновика задания nir/assignment_draft.pdf: на первой
странице это текст между «на тему» / «по теме» и словом «студент».
Кавычки вокруг темы необязательны. Затем эта же тема ищется на титульном
листе отчёта и на титульном слайде презентации.

Тема на всех трёх документах должна совпадать дословно, включая регистр
букв и ё/е. Переносы строк внутри темы допускаются только по границам
слов, поэтому сравниваются непрерывные последовательности слов.

Usage: check-topic.py <assignment.pdf> <report.pdf> <slides.pdf>
"""

import re
import subprocess
import sys

START_ANCHOR = re.compile(r"(?:на\s+тему|по\s+теме)\s*:?", re.IGNORECASE)
STUDENT_ANCHOR = re.compile(r"студент", re.IGNORECASE)
# Признаки того, что между «на тему» и «студент» попала шапка титульника,
# а не тема. Отдельные слова вроде «университет» здесь запрещать нельзя:
# тема может быть, например, «Университет Иннополис: ...». Поэтому ловим
# именно характерные фразы шапки.
HEADER_MARKERS = (
    "министерство науки",
    "федеральное государственное",
    "московский государственный технический университет",
    "национальный исследовательский университет",
    "расчетно-пояснительная записка",
)


def first_page(pdf, layout):
    """Текст первой страницы PDF или None, если прочитать не удалось."""
    cmd = ["pdftotext", "-f", "1", "-l", "1"]
    if layout:
        cmd.append("-layout")
    cmd += [pdf, "-"]
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace"
        )
    except FileNotFoundError:
        sys.exit("Ошибка: не найден pdftotext")
    if result.returncode != 0 and not result.stdout.strip():
        return None
    return result.stdout


def words(text):
    """Слова без пунктуации. Регистр и ё/е сохраняются: сравнение строгое."""
    return re.sub(r"[^0-9A-Za-zА-Яа-яЁё]+", " ", text).split()


def looks_like_header(topic):
    """Похож ли вырезанный кусок на шапку титульника, а не на тему."""
    lowered = topic.lower().replace("ё", "е")
    return any(marker in lowered for marker in HEADER_MARKERS)


def extract_topic(text):
    """Тема из текста задания: между «на/по тему» и «студент»."""
    flat = re.sub(r"\s+", " ", text)
    start = START_ANCHOR.search(flat)
    if not start:
        return None

    rest = flat[start.end():]
    student = STUDENT_ANCHOR.search(rest)
    if not student:
        return None

    topic = rest[:student.start()]
    topic = re.sub(r"\s+", " ", topic).strip()
    # Срезаем кавычки, двоеточия, точки и прочие разделители по краям.
    # Проверяем именно ASCII/кириллицу: в некоторых PDF «» извлекаются как
    # Ç/È, а \W считает их буквами и не убирает.
    topic = re.sub(
        r"^[^0-9A-Za-zА-Яа-яЁё]+|[^0-9A-Za-zА-Яа-яЁё]+$",
        "",
        topic,
    )
    topic = re.sub(r"\s+", " ", topic).strip()
    if not topic:
        return None

    topic_words = words(topic)
    if len(topic_words) < 2 or len("".join(topic_words)) < 10:
        return None
    if looks_like_header(topic):
        return None
    return topic


def topic_from_assignment(pdf):
    for layout in (True, False):
        text = first_page(pdf, layout)
        if text is None:
            continue
        topic = extract_topic(text)
        if topic:
            return topic
    return None


def contains_sequence(haystack, needle):
    size = len(needle)
    return any(haystack[i:i + size] == needle for i in range(len(haystack) - size + 1))


def topic_on_title_page(pdf, topic_words):
    """True/False, либо None если PDF не читается."""
    readable = False
    for layout in (True, False):
        text = first_page(pdf, layout)
        if text is None:
            continue
        readable = True
        if contains_sequence(words(text), topic_words):
            return True
    return False if readable else None


def main():
    if len(sys.argv) != 4:
        sys.exit("usage: check-topic.py <assignment.pdf> <report.pdf> <slides.pdf>")
    assignment, report, slides = sys.argv[1:]

    topic = topic_from_assignment(assignment)
    if not topic:
        sys.exit(
            "Ошибка: не удалось извлечь тему из задания. "
            "Ожидается текст между «на тему»/«по теме» и словом «студент»."
        )

    topic_words = words(topic)
    print(f"Тема из задания: {topic}")

    failed = False
    for label, pdf in (
        ("титульном листе отчёта", report),
        ("титульном слайде презентации", slides),
    ):
        found = topic_on_title_page(pdf, topic_words)
        if found is None:
            print(f"Ошибка: не удалось прочитать {pdf}")
            failed = True
        elif found:
            print(f"Тема найдена на {label}")
        else:
            print(f"Тема НЕ найдена на {label}")
            failed = True

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
