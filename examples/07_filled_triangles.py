"""7장. 채워진 삼각형 (Filled Triangles) — 수평 선분 기반 삼각형 래스터화 예제.

『밑바닥부터 만드는 컴퓨터 그래픽스』 7장의 ``DrawWireframeTriangle``과
``DrawFilledTriangle`` 알고리즘을 ``canvas.put_pixel(x, y, color)``만으로 구현합니다.

실행 예시:
    uv run python examples/07_filled_triangles.py
    uv run python examples/07_filled_triangles.py --save /tmp/07_filled_triangles.png
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cgfs_canvas import Canvas, ColorLike, run_viewer

Point2D = tuple[float, float]

# 책의 그림(600x600 기준) 좌표 스케일 기준값
BOOK_REF_SIZE = 600.0
BLACK = (0, 0, 0)
GREEN = (0, 255, 0)


def interpolate(i0: int, d0: float, i1: int, d1: float) -> list[float]:
    """``i0``에서 ``i1``까지 종속 변수 ``d``를 선형 보간(linear interpolation)합니다."""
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
    """두 점 ``p0``과 ``p1``을 잇는 선분을 캔버스에 그립니다."""
    x0, y0 = int(round(p0[0])), int(round(p0[1]))
    x1, y1 = int(round(p1[0])), int(round(p1[1]))

    if abs(x1 - x0) > abs(y1 - y0):
        if x0 > x1:
            x0, y0, x1, y1 = x1, y1, x0, y0
        ys = interpolate(x0, y0, x1, y1)
        for x in range(x0, x1 + 1):
            canvas.put_pixel(x, ys[x - x0], color)
    else:
        if y0 > y1:
            x0, y0, x1, y1 = x1, y1, x0, y0
        xs = interpolate(y0, x0, y1, x1)
        for y in range(y0, y1 + 1):
            canvas.put_pixel(xs[y - y0], y, color)


def draw_wireframe_triangle(
    canvas: Canvas,
    p0: Point2D,
    p1: Point2D,
    p2: Point2D,
    color: ColorLike,
) -> None:
    """세 정점을 잇는 와이어프레임(wireframe) 삼각형을 그립니다."""
    draw_line(canvas, p0, p1, color)
    draw_line(canvas, p1, p2, color)
    draw_line(canvas, p2, p0, color)


def draw_filled_triangle(
    canvas: Canvas,
    p0: Point2D,
    p1: Point2D,
    p2: Point2D,
    color: ColorLike,
) -> None:
    """세 정점으로 이루어진 채워진 삼각형을 수평 선분으로 래스터화합니다.

    책 7장의 코드 7-1(``DrawFilledTriangle``)을 그대로 따릅니다.
    """
    x0, y0 = int(round(p0[0])), int(round(p0[1]))
    x1, y1 = int(round(p1[0])), int(round(p1[1]))
    x2, y2 = int(round(p2[0])), int(round(p2[1]))

    # y0 <= y1 <= y2가 되도록 정점을 정렬한다
    if y1 < y0:
        x0, y0, x1, y1 = x1, y1, x0, y0
    if y2 < y0:
        x0, y0, x2, y2 = x2, y2, x0, y0
    if y2 < y1:
        x1, y1, x2, y2 = x2, y2, x1, y1

    # 삼각형 세 변의 x 좌표를 계산한다
    x01 = interpolate(y0, x0, y1, x1)
    x12 = interpolate(y1, x1, y2, x2)
    x02 = interpolate(y0, x0, y2, x2)

    # 두 짧은 변을 이어 붙인다 (중복되는 y1 위치의 마지막 원소 제거)
    x01.pop()
    x012 = x01 + x12

    # 어느 쪽이 왼쪽 변이고 어느 쪽이 오른쪽 변인지 판별한다
    m = len(x012) // 2
    if x02[m] < x012[m]:
        x_left = x02
        x_right = x012
    else:
        x_left = x012
        x_right = x02

    # 수평 선분들을 바닥(y0)부터 꼭대기(y2)까지 그린다
    for y in range(y0, y2 + 1):
        xl = int(round(x_left[y - y0]))
        xr = int(round(x_right[y - y0]))
        for x in range(xl, xr + 1):
            canvas.put_pixel(x, y, color)


def render(canvas: Canvas, params: dict[str, Any]) -> None:
    """책 그림 7-3의 채워진 삼각형과 선택적 검증용 와이어프레임을 렌더링합니다."""
    sx = canvas.width / BOOK_REF_SIZE
    sy = canvas.height / BOOK_REF_SIZE

    # 책의 기본 정점: (-200, -250), (200, 50), (20, 250)
    p0 = (-200.0 * sx, -250.0 * sy)
    p1 = (200.0 * sx, 50.0 * sy)
    p2 = (float(params["p2_x"]) * sx, float(params["p2_y"]) * sy)

    draw_filled_triangle(canvas, p0, p1, p2, params["fill_color"])
    if params["show_wireframe"]:
        draw_wireframe_triangle(canvas, p0, p1, p2, BLACK)


CONTROLS: dict[str, dict[str, Any]] = {
    "show_wireframe": {
        "type": "checkbox",
        "label": "검증용 와이어프레임 표시",
        "default": True,
    },
    "p2_x": {
        "type": "slider",
        "label": "상단 정점 P2 X",
        "min": -250,
        "max": 250,
        "step": 5,
        "default": 20,
    },
    "p2_y": {
        "type": "slider",
        "label": "상단 정점 P2 Y",
        "min": -250,
        "max": 250,
        "step": 5,
        "default": 250,
    },
    "fill_color": {
        "type": "rgb",
        "label": "채우기 색상",
        "default": GREEN,
    },
}


def main() -> None:
    run_viewer(
        title="7장: 채워진 삼각형 (Filled Triangles)",
        render_fn=render,
        width=400,
        height=400,
        controls=CONTROLS,
    )


if __name__ == "__main__":
    main()
