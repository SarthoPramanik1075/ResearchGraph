"""Where a quote is drawn on its page, for the highlight in the PDF viewer.

Phase 2 saved every line of text with its rectangle and its place in the page's text
(paper_texts.lines: [page, x0, y0, x1, y1, start, end], in PDF points from the top left).
A quote's place in the page's text (quote_start, quote_end) then gives the rectangles.
"""

from collections.abc import Sequence

# A box as fractions of the page's width and height: [left, top, right, bottom]. Fractions
# work at any zoom of the viewer.
Box = list[float]


def boxes(
    lines: Sequence[Sequence[float]],
    page: int,
    start: int,
    end: int,
    width: float,
    height: float,
) -> list[Box]:
    """One box per line the quote touches. A quote that starts or ends inside a line gets
    only that part, estimated from the share of characters (letters differ in width)."""
    if width <= 0 or height <= 0 or end <= start:
        return []
    found = []
    for line_page, x0, y0, x1, y1, line_start, line_end in lines:
        if line_page != page or line_end <= start or line_start >= end:
            continue
        chars = line_end - line_start
        left, right = x0, x1
        if chars > 0:
            left = x0 + (x1 - x0) * (max(start, line_start) - line_start) / chars
            right = x0 + (x1 - x0) * (min(end, line_end) - line_start) / chars
        found.append(
            [
                round(left / width, 4),
                round(y0 / height, 4),
                round(right / width, 4),
                round(y1 / height, 4),
            ]
        )
    return found
