#!/usr/bin/env python3
"""Сравнивает текст двух PDF, извлечённый Ghostscript (txtwrite).

Текст не зависит от растеризации и особенностей сборки LaTeX на разных
машинах, поэтому правки содержимого ловятся надёжно. Извлечённый текст
нормализуется: склеиваются переносы слов со знаком дефиса на конце строки,
приводится к нижнему регистру и разбивается на слова, чтобы различия в
разбиении на строки и вёрстке не влияли на сравнение.

Из-за переносов и особенностей извлечения допускается небольшой процент
расхождений (по умолчанию 0.5% слов); при большем расхождении выводится
первый отличающийся фрагмент.
"""
import argparse
import difflib
import os
import re
import subprocess
import sys

# Минимальная доля совпавших слов текста (0..1).
DEFAULT_MIN_TEXT_SIMILARITY = 0.995


def extract_text(pdf):
    """Извлекает текст PDF через Ghostscript (txtwrite) в UTF-8."""
    proc = subprocess.run(
        [
            "gs",
            "-q",
            "-dNOPAUSE",
            "-dBATCH",
            "-dSAFER",
            "-sDEVICE=txtwrite",
            "-sOutputFile=-",
            pdf,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if proc.returncode != 0:
        stderr = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(
            f"Ghostscript не смог извлечь текст из {pdf} "
            f"(код {proc.returncode}): {stderr}"
        )
    return proc.stdout.decode("utf-8", errors="replace")


def normalized_words(text):
    """Нормализует извлечённый текст в список слов."""
    text = re.sub(r"(\w)-\s*\r?\n\s*(\w)", r"\1\2", text)
    return re.findall(r"\w+", text.casefold())


def text_similarity(words1, words2):
    if words1 == words2:
        return 1.0
    if not words1 or not words2:
        return 0.0
    matcher = difflib.SequenceMatcher(None, words1, words2, autojunk=False)
    return matcher.ratio()


def first_text_difference(words1, words2, context=5):
    """Возвращает (номер_слова, фрагмент1, фрагмент2) первого расхождения."""
    for index, (first, second) in enumerate(zip(words1, words2)):
        if first != second:
            start = max(0, index - context)
            end = index + context + 1
            return (
                index,
                " ".join(words1[start:min(end, len(words1))]),
                " ".join(words2[start:min(end, len(words2))]),
            )
    if len(words1) != len(words2):
        index = min(len(words1), len(words2))
        start = max(0, index - context)
        return (
            index,
            " ".join(words1[start:index + context]) or "<конец текста>",
            " ".join(words2[start:index + context]) or "<конец текста>",
        )
    return None


def main():
    # На Windows консольный Python может использовать cp1251/cp866, из-за чего
    # русский текст и символы вроде ❌ падают с UnicodeEncodeError.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")

    default_similarity = float(
        os.environ.get("MIN_TEXT_SIMILARITY", str(DEFAULT_MIN_TEXT_SIMILARITY))
    )

    parser = argparse.ArgumentParser(
        description="Сравнивает текст двух PDF (через Ghostscript txtwrite)"
    )
    parser.add_argument("pdf1")
    parser.add_argument("pdf2")
    parser.add_argument(
        "--min-text-similarity",
        type=float,
        default=default_similarity,
        help=(
            "минимальная доля совпавших слов текста, 0..1 "
            f"(по умолчанию {DEFAULT_MIN_TEXT_SIMILARITY:g})"
        ),
    )
    args = parser.parse_args()

    for pdf in (args.pdf1, args.pdf2):
        if not os.path.isfile(pdf):
            print(f"Ошибка: файл '{pdf}' не существует", file=sys.stderr)
            return 1

    try:
        words1 = normalized_words(extract_text(args.pdf1))
        words2 = normalized_words(extract_text(args.pdf2))
    except RuntimeError as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1

    similarity = text_similarity(words1, words2)
    if similarity < args.min_text_similarity:
        print(
            f"❌ Текст документов не совпадает: совпадение слов "
            f"{similarity * 100:.1f}% (требуется "
            f"{args.min_text_similarity * 100:.1f}%)"
        )
        difference = first_text_difference(words1, words2)
        if difference is not None:
            index, fragment1, fragment2 = difference
            print(f"   первое расхождение около слова {index}:")
            print(f"   {args.pdf1}: …{fragment1}…")
            print(f"   {args.pdf2}: …{fragment2}…")
        return 1

    print(
        f"✅ Текст PDF совпадает: слов в {args.pdf1} — {len(words1)}, "
        f"в {args.pdf2} — {len(words2)}, совпадение {similarity * 100:.1f}% "
        f"(допустимо от {args.min_text_similarity * 100:.1f}%)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
