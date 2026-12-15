"""8장. 셰이딩된 삼각형 (Shaded Triangles) — 정점 세기 보간 그라데이션 예제.

『밑바닥부터 만드는 컴퓨터 그래픽스』 8장의 ``DrawShadedTriangle`` 알고리즘을
구현하여, 세 정점의 세기(intensity) 값 ``h0``, ``h1``, ``h2``를 삼각형 변과
내부 수평 선분에 걸쳐 선형 보간합니다.

실행 예시:
    uv run python examples/08_shaded_triangles.py
    uv run python examples/08_shaded_triangles.py --save /tmp/08_shaded_triangles.png
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cgfs_canvas import Canvas, ColorLike, run_viewer

# (x, y, h) 형태의 세기 속성을 포함한 2D 정점
ShadedVertex = tuple[float, float, float]

# 책의 그림(600x600 기준) 좌표 스케일 기준값
BOOK_REF_SIZE = 600.0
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


def draw_shaded_triangle(
    canvas: Canvas,
    p0: ShadedVertex,
    p1: ShadedVertex,
    p2: ShadedVertex,
    color: ColorLike,
) -> None:
    """정점별 세기 값 ``h``를 보간해 셰이딩된 삼각형을 그립니다.

    책 8장의 코드 8-1(``DrawShadedTriangle``)을 그대로 따릅니다.
    """
    x0, y0, h0 = int(round(p0[0])), int(round(p0[1])), float(p0[2])
    x1, y1, h1 = int(round(p1[0])), int(round(p1[1])), float(p1[2])
    x2, y2, h2 = int(round(p2[0])), int(round(p2[1])), float(p2[2])

    # y0 <= y1 <= y2가 되도록 정점과 세기 속성 h를 함께 정렬한다
    if y1 < y0:
        x0, y0, h0, x1, y1, h1 = x1, y1, h1, x0, y0, h0
    if y2 < y0:
        x0, y0, h0, x2, y2, h2 = x2, y2, h2, x0, y0, h0
    if y2 < y1:
        x1, y1, h1, x2, y2, h2 = x2, y2, h2, x1, y1, h1

    # 삼각형 변의 x 좌표와 h 값을 계산한다
    x01 = interpolate(y0, x0, y1, x1)
    h01 = interpolate(y0, h0, y1, h1)

    x12 = interpolate(y1, x1, y2, x2)
    h12 = interpolate(y1, h1, y2, h2)

    x02 = interpolate(y0, x0, y2, x2)
    h02 = interpolate(y0, h0, y2, h2)

    # 두 짧은 변을 이어 붙인다
    x01.pop()
    x012 = x01 + x12

    h01.pop()
    h012 = h01 + h12

    # x 좌표를 기준으로 왼쪽과 오른쪽을 판별하고 h도 함께 맞춘다
    m = len(x012) // 2
    if x02[m] < x012[m]:
        x_left, h_left = x02, h02
        x_right, h_right = x012, h012
    else:
        x_left, h_left = x012, h012
        x_right, h_right = x02, h02

    base_r, base_g, base_b = float(color[0]), float(color[1]), float(color[2])

    # 수평 선분마다 h 값을 선형 보간하며 픽셀을 칠한다
    for y in range(y0, y2 + 1):
        idx = y - y0
        xl = int(round(x_left[idx]))
        xr = int(round(x_right[idx]))
        if xl > xr:
            continue

        h_segment = interpolate(xl, h_left[idx], xr, h_right[idx])
        for x in range(xl, xr + 1):
            h = h_segment[x - xl]
            shaded_color = (base_r * h, base_g * h, base_b * h)
            canvas.put_pixel(x, y, shaded_color)


def render(canvas: Canvas, params: dict[str, Any]) -> None:
    """책 그림 8-1의 셰이딩된 삼각형을 렌더링합니다."""
    sx = canvas.width / BOOK_REF_SIZE
    sy = canvas.height / BOOK_REF_SIZE

    # 책의 기본 정점 좌표 및 세기: (-200, -250, 0.3), (200, 50, 0.1), (20, 250, 1.0)
    p0 = (-200.0 * sx, -250.0 * sy, float(params["h0"]))
    p1 = (200.0 * sx, 50.0 * sy, float(params["h1"]))
    p2 = (20.0 * sx, 250.0 * sy, float(params["h2"]))

    draw_shaded_triangle(canvas, p0, p1, p2, params["base_color"])


CONTROLS: dict[str, dict[str, Any]] = {
    "h0": {
        "type": "slider",
        "label": "정점 P0 세기 (h0)",
        "min": 0.0,
        "max": 1.0,
        "step": 0.05,
        "default": 0.3,
    },
    "h1": {
        "type": "slider",
        "label": "정점 P1 세기 (h1)",
        "min": 0.0,
        "max": 1.0,
        "step": 0.05,
        "default": 0.1,
    },
    "h2": {
        "type": "slider",
        "label": "정점 P2 세기 (h2)",
        "min": 0.0,
        "max": 1.0,
        "step": 0.05,
        "default": 1.0,
    },
    "base_color": {
        "type": "rgb",
        "label": "기본 색상",
        "default": GREEN,
    },
}


def main() -> None:
    run_viewer(
        title="8장: 셰이딩된 삼각형 (Shaded Triangles)",
        render_fn=render,
        width=400,
        height=400,
        controls=CONTROLS,
    )


if __name__ == "__main__":
    main()
