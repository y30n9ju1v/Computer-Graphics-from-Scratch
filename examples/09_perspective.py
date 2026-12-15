"""9장. 원근 투영 (Perspective Projection) — 3D 와이어프레임 정육면체 투영 예제.

『밑바닥부터 만드는 컴퓨터 그래픽스』 9장의 ``ViewportToCanvas``와
``ProjectVertex``를 구현해 3D 정육면체(cube)의 12개 모서리를 2D 캔버스에
원근 투영(perspective projection)합니다.

실행 예시:
    uv run python examples/09_perspective.py
    uv run python examples/09_perspective.py --save /tmp/09_perspective.png
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cgfs_canvas import Canvas, ColorLike, run_viewer

Point2D = tuple[float, float]
Point3D = tuple[float, float, float]

# 뷰포트 크기 (월드 단위)
VIEWPORT_WIDTH = 1.0
VIEWPORT_HEIGHT = 1.0

RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)


def interpolate(i0: int, d0: float, i1: int, d1: float) -> list[float]:
    """``i0``에서 ``i1``까지 종속 변수 ``d``를 선형 보간합니다."""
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
    """두 2D 점 ``p0``과 ``p1``을 잇는 선분을 캔버스에 그립니다."""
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


def viewport_to_canvas(canvas: Canvas, vx: float, vy: float) -> Point2D:
    """뷰포트(viewport) 좌표를 캔버스 픽셀 좌표로 변환합니다."""
    return (vx * canvas.width / VIEWPORT_WIDTH, vy * canvas.height / VIEWPORT_HEIGHT)


def project_vertex(canvas: Canvas, v: Point3D, d: float) -> Point2D:
    """3D 정점 ``v``를 투영 평면(``Z = d``)에 원근 투영한 뒤 캔버스 좌표로 변환합니다."""
    return viewport_to_canvas(canvas, v[0] * d / v[2], v[1] * d / v[2])


def render(canvas: Canvas, params: dict[str, Any]) -> None:
    """책 코드 9-1의 정육면체 정점을 원근 투영해 와이어프레임으로 렌더링합니다."""
    dx = float(params["x_offset"])
    dz = float(params["z_offset"])
    d = float(params["d"])

    # 앞면의 네 정점 (책 코드 9-1 기본 좌표에 오프셋 적용)
    v_af = (-2.0 + dx, -0.5, 5.0 + dz)
    v_bf = (-2.0 + dx, 0.5, 5.0 + dz)
    v_cf = (-1.0 + dx, 0.5, 5.0 + dz)
    v_df = (-1.0 + dx, -0.5, 5.0 + dz)

    # 뒷면의 네 정점
    v_ab = (-2.0 + dx, -0.5, 6.0 + dz)
    v_bb = (-2.0 + dx, 0.5, 6.0 + dz)
    v_cb = (-1.0 + dx, 0.5, 6.0 + dz)
    v_db = (-1.0 + dx, -0.5, 6.0 + dz)

    # 앞면 (파란색)
    draw_line(canvas, project_vertex(canvas, v_af, d), project_vertex(canvas, v_bf, d), BLUE)
    draw_line(canvas, project_vertex(canvas, v_bf, d), project_vertex(canvas, v_cf, d), BLUE)
    draw_line(canvas, project_vertex(canvas, v_cf, d), project_vertex(canvas, v_df, d), BLUE)
    draw_line(canvas, project_vertex(canvas, v_df, d), project_vertex(canvas, v_af, d), BLUE)

    # 뒷면 (빨간색)
    draw_line(canvas, project_vertex(canvas, v_ab, d), project_vertex(canvas, v_bb, d), RED)
    draw_line(canvas, project_vertex(canvas, v_bb, d), project_vertex(canvas, v_cb, d), RED)
    draw_line(canvas, project_vertex(canvas, v_cb, d), project_vertex(canvas, v_db, d), RED)
    draw_line(canvas, project_vertex(canvas, v_db, d), project_vertex(canvas, v_ab, d), RED)

    # 앞면과 뒷면을 잇는 모서리 (초록색)
    draw_line(canvas, project_vertex(canvas, v_af, d), project_vertex(canvas, v_ab, d), GREEN)
    draw_line(canvas, project_vertex(canvas, v_bf, d), project_vertex(canvas, v_bb, d), GREEN)
    draw_line(canvas, project_vertex(canvas, v_cf, d), project_vertex(canvas, v_cb, d), GREEN)
    draw_line(canvas, project_vertex(canvas, v_df, d), project_vertex(canvas, v_db, d), GREEN)


CONTROLS: dict[str, dict[str, Any]] = {
    "z_offset": {
        "type": "slider",
        "label": "정육면체 Z 오프셋",
        "min": -3.0,
        "max": 5.0,
        "step": 0.1,
        "default": 0.0,
    },
    "d": {
        "type": "slider",
        "label": "뷰포트 거리 (d)",
        "min": 0.5,
        "max": 2.5,
        "step": 0.1,
        "default": 1.0,
    },
    "x_offset": {
        "type": "slider",
        "label": "정육면체 X 오프셋",
        "min": -2.0,
        "max": 4.0,
        "step": 0.1,
        "default": 0.0,
    },
}


def main() -> None:
    run_viewer(
        title="9장: 원근 투영 (Perspective Projection)",
        render_fn=render,
        width=400,
        height=400,
        controls=CONTROLS,
    )


if __name__ == "__main__":
    main()
