#!/usr/bin/env python3
"""Проверяет кегль основного текста PDF по размерам текстовых спанов.

Скрипт выводит таблицу «размер шрифта — число символов», отсортированную по
размеру, и оценивает долю символов в допустимых диапазонах:

* зелёная галка (код 0): не менее 65% символов имеют размер от 14 до 15 pt
  включительно;
* предупреждение (код 66): большинство (> 50%) символов имеют размер от
  13.5 до 14 pt или от 15 до 15.5 pt (близко к норме, но не 14–15 pt);
* красный крест (код 1): всё остальное.

Код 66 удобно использовать в GitLab CI с allow_failure: exit_codes: [66],
чтобы джоб был жёлтым с восклицательным знаком, а не красным.

Размеры спанов берутся через PyMuPDF (уже эффективный размер с учётом
масштабирования PDF). Важно: класс LaTeX с опцией 14pt даёт \normalsize =
14.4 pt, поэтому диапазон 14–15 pt выбран так, чтобы такая сборка проходила.
"""
import argparse
import os
import sys
from collections import Counter

OK_MIN = 14.0
OK_MAX = 15.0
OK_SHARE = 0.65

WARN_LOW_MIN = 13.5
WARN_LOW_MAX = 14.0
WARN_HIGH_MIN = 15.0
WARN_HIGH_MAX = 15.5
WARN_MAJORITY = 0.5


def font_size_counts(pdf_path):
    """Возвращает Counter: размер шрифта (pt, округлённый до 0.01) -> число символов."""
    try:
        try:
            import pymupdf as fitz
        except ImportError:
            import fitz
    except (ImportError, OSError) as exc:
        raise RuntimeError(f"не удалось импортировать PyMuPDF: {exc}") from exc

    counts = Counter()
    doc = fitz.open(pdf_path)
    try:
        for page in doc:
            data = page.get_text("dict")
            for block in data.get("blocks", []):
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text = span.get("text", "")
                        # Считаем только непробельные символы (глифы).
                        glyphs = len("".join(text.split()))
                        if glyphs:
                            size = round(float(span["size"]), 2)
                            counts[size] += glyphs
    finally:
        doc.close()
    return counts


def classify(counts):
    """Возвращает (статус, доля_ok, доля_около_нормы, всего_символов)."""
    total = sum(counts.values())
    if total == 0:
        return "empty", 0.0, 0.0, 0
    ok = sum(
        number
        for size, number in counts.items()
        if OK_MIN <= size <= OK_MAX
    )
    near = sum(
        number
        for size, number in counts.items()
        if WARN_LOW_MIN <= size <= WARN_LOW_MAX
        or WARN_HIGH_MIN <= size <= WARN_HIGH_MAX
    )
    ok_share = ok / total
    near_share = near / total
    if ok_share >= OK_SHARE:
        status = "ok"
    elif near_share > WARN_MAJORITY:
        status = "warn"
    else:
        status = "bad"
    return status, ok_share, near_share, total


def format_table(counts, total):
    """Строит таблицу «размер — число символов», отсортированную по размеру."""
    size_width = max(
        [len("Размер, pt")]
        + [len(f"{size:g}") for size in counts]
    )
    count_width = max(
        [len("Символов")]
        + [len(str(number)) for number in counts.values()]
    )
    lines = [
        f"{'Размер, pt':>{size_width}} | {'Символов':>{count_width}} | Доля"
    ]
    lines.append(
        f"{'-' * size_width}-+-{'-' * count_width}-+--------"
    )
    for size in sorted(counts):
        number = counts[size]
        share = number * 100.0 / total if total else 0.0
        lines.append(
            f"{f'{size:g}':>{size_width}} | {number:>{count_width}} | {share:6.2f}%"
        )
    return "\n".join(lines)


def main():
    # На Windows консольный Python может использовать cp1251/cp866, из-за чего
    # русский текст и символы вроде ❌ падают с UnicodeEncodeError.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description="Проверяет кегль основного текста PDF по размерам спанов"
    )
    parser.add_argument("pdf")
    args = parser.parse_args()

    if not os.path.isfile(args.pdf):
        print(f"Ошибка: файл '{args.pdf}' не существует", file=sys.stderr)
        return 1

    try:
        counts = font_size_counts(args.pdf)
    except RuntimeError as exc:
        print(f"❌ {exc}")
        return 1
    except Exception as exc:  # ошибки PyMuPDF при открытии/чтении PDF
        print(f"❌ Не удалось прочитать {args.pdf}: {exc}")
        return 1

    status, ok_share, near_share, total = classify(counts)
    if total == 0:
        print("❌ В PDF не найден текст — нечего проверять")
        return 1

    print(format_table(counts, total))
    print()
    print(
        f"Всего символов: {total}; "
        f"в диапазоне {OK_MIN:g}–{OK_MAX:g} pt: {ok_share * 100:.1f}% "
        f"(требуется ≥ {OK_SHARE * 100:.0f}%); "
        f"в диапазоне {WARN_LOW_MIN:g}–{WARN_LOW_MAX:g} или "
        f"{WARN_HIGH_MIN:g}–{WARN_HIGH_MAX:g} pt: {near_share * 100:.1f}%"
    )

    if status == "ok":
        print(
            f"✅ Кегль основного текста в норме: {ok_share * 100:.1f}% символов "
            f"размером от {OK_MIN:g} до {OK_MAX:g} pt"
        )
        return 0
    if status == "warn":
        print(
            f"⚠️ Большинство символов ({near_share * 100:.1f}%) имеют размер "
            f"от {WARN_LOW_MIN:g} до {WARN_LOW_MAX:g} или от "
            f"{WARN_HIGH_MIN:g} до {WARN_HIGH_MAX:g} pt — близко к норме, "
            f"но не {OK_MIN:g}–{OK_MAX:g} pt"
        )
        return 66
    print(
        f"❌ Кегль не соответствует: в диапазоне {OK_MIN:g}–{OK_MAX:g} pt "
        f"только {ok_share * 100:.1f}% символов (требуется ≥ "
        f"{OK_SHARE * 100:.0f}%), а близких к норме — {near_share * 100:.1f}% "
        f"(нужно большинство)"
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
