#!/usr/bin/env python3
"""Сравнивает отрендеренное содержимое двух PDF постранично.

Байтовое сравнение PDF ненадёжно: локальная и CI-сборки одного и того же
исходника отличаются метаданными и сжатием, а LaTeX на разных машинах
(разные версии TeX Live, шрифтов) может собрать документ немного иначе,
поэтому сравнение идёт по растровому рендеру с запасом на шум.

Оба файла рендерятся Ghostscript в 100 DPI, затем страницы усредняются в
блоки BLOCK_SIZE x BLOCK_SIZE пикселей (фактически сравнение идёт на
~12 DPI). Усреднение гасит шум на кромках глифов и небольшие отличия
шрифтов. Дополнительно допускается вертикальный сдвиг блока на
SHIFT_BLOCKS — он поглощает небольшие различия межстрочных интервалов.
Смена кегля, вёрстки, картинок или пропажа текста при этом всё равно
заметно меняют блоки. Процент отличий считается от непустых блоков
страницы, чтобы титульники и другие разреженные страницы не «размывали»
разницу по пустому полю.
"""
import argparse
import os
import subprocess
import sys
import tempfile
from itertools import accumulate

DPI = 100
# Блок усреднения пикселей: гасит шум сглаживания и небольшие отличия
# глифов между версиями шрифтов/TeX Live.
BLOCK_SIZE = 8
# Максимальная разница средних яркостей блока (0..255), которая считается
# шумом рендеринга, а не реальным отличием содержимого.
BLOCK_DELTA = 20
# Допустимый вертикальный сдвиг при сравнении (в блоках; 1 блок = 8 px
# при 100 DPI). Горизонтальный сдвиг не допускается: строки текста
# однородны вдоль строки, и допуск по X снизил бы чувствительность к
# реальным изменениям.
SHIFT_BLOCKS = 1
# Блок считается непустым (содержащим содержимое), если его средняя
# яркость меньше этого порога (0..255).
INK_THRESHOLD = 250
# Допустимый процент отличающихся непустых блоков на странице.
DEFAULT_MAX_DIFF_PERCENT = 15.0


def render_pdf(pdf, out_dir):
    """Рендерит PDF в набор PGM-страниц page-0001.pgm, page-0002.pgm, ..."""
    pattern = os.path.join(out_dir, "page-%04d.pgm")
    proc = subprocess.run(
        [
            "gs",
            "-q",
            "-dNOPAUSE",
            "-dBATCH",
            "-dSAFER",
            "-sDEVICE=pgmraw",
            f"-r{DPI}",
            "-dTextAlphaBits=4",
            "-dGraphicsAlphaBits=4",
            f"-sOutputFile={pattern}",
            pdf,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if proc.returncode != 0:
        stderr = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(
            f"Ghostscript не смог отрендерить {pdf} (код {proc.returncode}): {stderr}"
        )
    pages = sorted(
        os.path.join(out_dir, name)
        for name in os.listdir(out_dir)
        if name.startswith("page-") and name.endswith(".pgm")
    )
    if not pages:
        raise RuntimeError(f"Ghostscript не выдал ни одной страницы для {pdf}")
    return pages


def read_pgm(path):
    """Читает бинарный PGM (P5), возвращает (ширина, высота, пиксели)."""
    with open(path, "rb") as handle:
        data = handle.read()

    pos = 0
    tokens = []
    length = len(data)

    def next_token():
        nonlocal pos
        while pos < length:
            byte = data[pos:pos + 1]
            if byte == b"#":
                while pos < length and data[pos:pos + 1] not in (b"\n", b"\r"):
                    pos += 1
            elif byte in b" \t\r\n":
                pos += 1
            else:
                break
        start = pos
        while pos < length and data[pos:pos + 1] not in b" \t\r\n#":
            pos += 1
        return data[start:pos]

    for _ in range(4):
        tokens.append(next_token())

    if tokens[0] != b"P5":
        raise RuntimeError(f"{path}: ожидался бинарный PGM (P5)")
    try:
        width = int(tokens[1])
        height = int(tokens[2])
        maxval = int(tokens[3])
    except ValueError as exc:
        raise RuntimeError(f"{path}: некорректный заголовок PGM") from exc
    if maxval != 255:
        raise RuntimeError(f"{path}: поддерживается только 8-битный PGM")
    # После maxval идёт ровно один пробельный символ, затем бинарные данные.
    pixels = data[pos + 1:]
    expected = width * height
    if len(pixels) != expected:
        raise RuntimeError(
            f"{path}: размер данных {len(pixels)} не совпадает с {width}x{height}"
        )
    return width, height, pixels


def block_sums(width, height, pixels):
    """Считает суммы яркостей по блокам BLOCK_SIZE x BLOCK_SIZE.

    Возвращает (число_блоков_по_x, число_блоков_по_y, матрица_сумм).
    Неполные блоки у краёв страницы отбрасываются.
    """
    bs = BLOCK_SIZE
    bw, bh = width // bs, height // bs
    result = []
    for by in range(bh):
        acc = None
        for dy in range(bs):
            y = by * bs + dy
            row = pixels[y * width:(y + 1) * width]
            pref = list(accumulate(row, initial=0))
            values = [pref[(bx + 1) * bs] - pref[bx * bs] for bx in range(bw)]
            if acc is None:
                acc = values
            else:
                acc = [a + b for a, b in zip(acc, values)]
        result.append(acc)
    return bw, bh, result


# Порядок смещений: сначала без сдвига, потом соседние по вертикали блоки.
SHIFTS = [(0, 0)] + [
    (0, dy)
    for dy in range(-SHIFT_BLOCKS, SHIFT_BLOCKS + 1)
    if dy != 0
]


def page_diff_percent(first_path, second_path):
    w1, h1, first = read_pgm(first_path)
    w2, h2, second = read_pgm(second_path)
    if (w1, h1) != (w2, h2):
        return None, f"размер страницы {w1}x{h1} != {w2}x{h2}"
    bw1, bh1, blocks1 = block_sums(w1, h1, first)
    bw2, bh2, blocks2 = block_sums(w2, h2, second)
    if (bw1, bh1) != (bw2, bh2):
        return None, f"размер сетки блоков {bw1}x{bh1} != {bw2}x{bh2}"
    if bw1 == 0 or bh1 == 0:
        return 0.0, None

    # Сравниваем суммы, а не средние: площадь блоков одинакова.
    area = BLOCK_SIZE * BLOCK_SIZE
    threshold = BLOCK_DELTA * area
    ink_threshold = INK_THRESHOLD * area
    changed = 0
    ink = 0
    for y in range(bh1):
        row1 = blocks1[y]
        row2 = blocks2[y]
        for x in range(bw1):
            value = row1[x]
            if value < ink_threshold or row2[x] < ink_threshold:
                ink += 1
            different = True
            for dx, dy in SHIFTS:
                nx, ny = x + dx, y + dy
                if 0 <= nx < bw1 and 0 <= ny < bh1:
                    if abs(value - blocks2[ny][nx]) <= threshold:
                        different = False
                        break
            if different:
                changed += 1
    if ink == 0:
        return 0.0, None
    return changed * 100.0 / ink, None


def main():
    # На Windows консольный Python может использовать cp1251/cp866, из-за чего
    # русский текст и символы вроде ❌ падают с UnicodeEncodeError.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")

    default_diff = float(
        os.environ.get(
            "MAX_VISUAL_DIFF_PERCENT",
            os.environ.get("MAX_PIXEL_DIFF_PERCENT", str(DEFAULT_MAX_DIFF_PERCENT)),
        )
    )

    parser = argparse.ArgumentParser(
        description="Постранично сравнивает PDF по растровому рендеру"
    )
    parser.add_argument("pdf1")
    parser.add_argument("pdf2")
    parser.add_argument(
        "--max-diff-percent",
        type=float,
        default=default_diff,
        help=(
            "допустимый процент отличающихся непустых блоков "
            "(блок 8x8 px при 100 DPI) на странице "
            f"(по умолчанию {DEFAULT_MAX_DIFF_PERCENT:g})"
        ),
    )
    args = parser.parse_args()

    for pdf in (args.pdf1, args.pdf2):
        if not os.path.isfile(pdf):
            print(f"Ошибка: файл '{pdf}' не существует", file=sys.stderr)
            return 1

    with tempfile.TemporaryDirectory(prefix="same-pdfki-") as tmp:
        dir1 = os.path.join(tmp, "a")
        dir2 = os.path.join(tmp, "b")
        os.makedirs(dir1)
        os.makedirs(dir2)

        try:
            pages1 = render_pdf(args.pdf1, dir1)
            pages2 = render_pdf(args.pdf2, dir2)
        except RuntimeError as exc:
            print(f"❌ {exc}", file=sys.stderr)
            return 1

        if len(pages1) != len(pages2):
            print(
                f"❌ Разное количество страниц: "
                f"{args.pdf1} — {len(pages1)}, {args.pdf2} — {len(pages2)}"
            )
            return 1

        max_diff = 0.0
        for index, (page1, page2) in enumerate(zip(pages1, pages2), start=1):
            diff, error = page_diff_percent(page1, page2)
            if error is not None:
                print(f"❌ Страница {index}: {error}")
                return 1
            max_diff = max(max_diff, diff)
            if diff > args.max_diff_percent:
                print(
                    f"❌ Страница {index}: отличаются {diff:.3f}% непустых блоков "
                    f"(допустимо {args.max_diff_percent:g}%): "
                    f"отрендеренное содержимое PDF не совпадает"
                )
                return 1

        print(
            f"✅ Отрендеренное содержимое PDF совпадает: страниц {len(pages1)}, "
            f"максимальное отличие {max_diff:.3f}% непустых блоков "
            f"(допустимо {args.max_diff_percent:g}%)"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
