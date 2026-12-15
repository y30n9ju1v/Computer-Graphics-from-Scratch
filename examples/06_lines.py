"""6장. 직선 (Lines) — 선형 보간과 직선 그리기 예제.

『밑바닥부터 만드는 컴퓨터 그래픽스』 6장의 ``Interpolate``와 ``DrawLine``
알고리즘을 ``canvas.put_pixel(x, y, color)``만으로 구현합니다.

실행 예시:
    uv run python examples/06_lines.py
    uv run python examples/06_lines.py --save /tmp/06_lines.png
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cgfs_canvas import Canvas, ColorLike, run_viewer

Point2D = tuple[float, float]

# 책의 그림(600x600 기준)에서 사용한 두 데모 선분의 끝점 좌표
BOOK_REF_SIZE = 600.0
BLACK = (0, 0, 0)


def interpolate(i0: int, d0: float, i1: int, d1: float) -> list[float]:
    """독립 변수 ``i``가 ``i0``에서 ``i1``까지 1씩 증가할 때 종속 변수 ``d``를 선형 보간합니다.

    책 6장의 ``Interpolate(i0, d0, i1, d1)`` 의사코드를 그대로 구현합니다.
    """
    if i0 == i1:
        return [float(d0)]

    values: list[float] = []
    slope = (d1 - d0) / (i1 - i0)
    d = float(d0)
    for _ in range(i0, i1 + 1):
        values.append(d)
        d += slope
    return values


def draw_line(canvas: Canvas, p0: Point2D, p1: Point2D, color: ColorLike) -> None:
    """두 점 ``p0``과 ``p1``을 잇는 선분을 캔버스에 그립니다.

    선분이 가로에 가까우면 ``x``를 독립 변수로, 세로에 가까우면 ``y``를
    독립 변수로 선택해 모든 기울기와 수직선·수평선을 끊김 없이 그립니다.
    """
    x0, y0 = int(round(p0[0])), int(round(p0[1]))
    x1, y1 = int(round(p1[0])), int(round(p1[1]))

    if abs(x1 - x0) > abs(y1 - y0):
        # 직선이 가로에 가까운 경우: x0 <= x1이 되도록 정렬한다
        if x0 > x1:
            x0, y0, x1, y1 = x1, y1, x0, y0
        ys = interpolate(x0, y0, x1, y1)
        for x in range(x0, x1 + 1):
            canvas.put_pixel(x, ys[x - x0], color)
    else:
        # 직선이 세로에 가까운 경우: y0 <= y1이 되도록 정렬한다
        if y0 > y1:
            x0, y0, x1, y1 = x1, y1, x0, y0
        xs = interpolate(y0, x0, y1, x1)
        for y in range(y0, y1 + 1):
            canvas.put_pixel(xs[y - y0], y, color)


def _rotate_point(p: Point2D, angle_deg: float) -> Point2D:
    """원점을 기준으로 2D 점을 반시계 방향으로 ``angle_deg``도 회전합니다."""
    if angle_deg == 0:
        return p
    rad = math.radians(angle_deg)
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)
    return (p[0] * cos_a - p[1] * sin_a, p[0] * sin_a + p[1] * cos_a)


def render(canvas: Canvas, params: dict[str, Any]) -> None:
    """매개변수에 따라 6장 데모 선분들을 캔버스에 렌더링합니다."""
    sx = canvas.width / BOOK_REF_SIZE
    sy = canvas.height / BOOK_REF_SIZE
    angle = float(params["angle"])

    # 첫 번째 선분: (-200, -100) -- (240, 120) (가로에 가까운 직선)
    p0 = _rotate_point((-200.0 * sx, -100.0 * sy), angle)
    p1 = _rotate_point((float(params["p1_x"]) * sx, float(params["p1_y"]) * sy), angle)
    draw_line(canvas, p0, p1, BLACK)

    # 두 번째 선분: (-50, -200) -- (60, 240) (기울기가 가파른 직선)
    if params["show_second_line"]:
        q0 = _rotate_point((-50.0 * sx, -200.0 * sy), angle)
        q1 = _rotate_point((60.0 * sx, 240.0 * sy), angle)
        draw_line(canvas, q0, q1, BLACK)


CONTROLS: dict[str, dict[str, Any]] = {
    "angle": {
        "type": "slider",
        "label": "회전 각도 (도)",
        "min": -180,
        "max": 180,
        "step": 5,
        "default": 0,
    },
    "p1_x": {
        "type": "slider",
        "label": "선분 끝점 X",
        "min": -250,
        "max": 250,
        "step": 5,
        "default": 240,
    },
    "p1_y": {
        "type": "slider",
        "label": "선분 끝점 Y",
        "min": -250,
        "max": 250,
        "step": 5,
        "default": 120,
    },
    "show_second_line": {
        "type": "checkbox",
        "label": "가파른 선분 함께 표시",
        "default": True,
    },
}


def main() -> None:
    run_viewer(
        title="6장: 직선 (Lines)",
        render_fn=render,
        width=400,
        height=400,
        controls=CONTROLS,
    )


if __name__ == "__main__":
    main()
