#!/usr/bin/env python3
"""Проверка единой темы НИР.

Тема берётся из черновика задания nir/assignment_draft.pdf: на первой
странице это текст между «на тему» / «по теме» и словом «студент».
Кавычки вокруг темы необязательны. Затем эта же тема ищется на титульном
листе отчёта и на титульном слайде презентации.

Тема на всех трёх документах должна совпадать дословно; переносы строк
внутри темы допускаются только по границам слов, поэтому сравниваются
непрерывные последовательности слов.

Usage: check-topic.py <assignment.pdf> <report.pdf> <slides.pdf>
"""

import re
import subprocess
import sys

START_ANCHOR = re.compile(r"(?:на\s+тему|по\s+теме)\s*:?", re.IGNORECASE)
STUDENT_ANCHOR = re.compile(r"студент", re.IGNORECASE)
BOILERPLATE = ("университет", "факультет", "кафедра", "задание", "министерство")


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
    if result.returncode != 0:
        return None
    return result.stdout


def tokens(text):
    """Нормализованные слова: регистр, ё и пунктуация не важны."""
    text = text.lower().replace("ё", "е")
    return re.sub(r"[^0-9a-zа-я]+", " ", text).split()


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
    # Срезаем кавычки, двоеточия, точки и прочие разделители по краям.
    topic = re.sub(r"^[\W_]+|[\W_]+$", "", topic, flags=re.UNICODE)
    topic = re.sub(r"\s+", " ", topic).strip()
    if not topic:
        return None

    words = tokens(topic)
    if len(words) < 2 or len("".join(words)) < 10:
        return None
    if any(bad in topic.lower() for bad in BOILERPLATE):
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
        if contains_sequence(tokens(text), topic_words):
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

    words = tokens(topic)
    print(f"Тема из задания: {topic}")

    failed = False
    for label, pdf in (
        ("титульном листе отчёта", report),
        ("титульном слайде презентации", slides),
    ):
        found = topic_on_title_page(pdf, words)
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
