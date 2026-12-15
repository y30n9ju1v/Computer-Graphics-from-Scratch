"""10장. 장면 기술과 렌더링 (Scene Description) — 정점·삼각형 기반 정육면체 예제.

『밑바닥부터 만드는 컴퓨터 그래픽스』 10장 전반부(코드 10-1)의 정점(vertex)
리스트와 삼각형(triangle) 리스트 표현 방식을 사용해 정육면체를 평행 이동한 뒤
와이어프레임 삼각형으로 렌더링합니다.

실행 예시:
    uv run python examples/10_scene.py
    uv run python examples/10_scene.py --save /tmp/10_scene.png
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cgfs_canvas import Canvas, ColorLike, run_viewer

Point2D = tuple[float, float]
Point3D = tuple[float, float, float]

# 뷰포트 크기 및 투영 평면 거리 (월드 단위)
VIEWPORT_WIDTH = 1.0
VIEWPORT_HEIGHT = 1.0
PROJECTION_PLANE_Z = 1.0

RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
YELLOW = (255, 255, 0)
PURPLE = (255, 0, 255)
CYAN = (0, 255, 255)


@dataclass(frozen=True)
class Triangle:
    """정점 인덱스 세 개와 색상으로 이루어진 삼각형."""

    v0: int
    v1: int
    v2: int
    color: tuple[int, int, int]


# 원점을 중심으로 한 모서리 길이 2의 표준 정육면체 정점 목록 (책 그림 10-1)
CUBE_VERTICES: list[Point3D] = [
    (1.0, 1.0, 1.0),     # 0: A
    (-1.0, 1.0, 1.0),    # 1: B
    (-1.0, -1.0, 1.0),   # 2: C
    (1.0, -1.0, 1.0),    # 3: D
    (1.0, 1.0, -1.0),    # 4: E
    (-1.0, 1.0, -1.0),   # 5: F
    (-1.0, -1.0, -1.0),  # 6: G
    (1.0, -1.0, -1.0),   # 7: H
]

# 정육면체 6개 면을 구성하는 12개 삼각형 목록
CUBE_TRIANGLES: list[Triangle] = [
    Triangle(0, 1, 2, RED),
    Triangle(0, 2, 3, RED),
    Triangle(4, 0, 3, GREEN),
    Triangle(4, 3, 7, GREEN),
    Triangle(5, 4, 7, BLUE),
    Triangle(5, 7, 6, BLUE),
    Triangle(1, 5, 6, YELLOW),
    Triangle(1, 6, 2, YELLOW),
    Triangle(4, 5, 1, PURPLE),
    Triangle(4, 1, 0, PURPLE),
    Triangle(2, 6, 7, CYAN),
    Triangle(2, 7, 3, CYAN),
]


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


def draw_wireframe_triangle(
    canvas: Canvas,
    p0: Point2D,
    p1: Point2D,
    p2: Point2D,
    color: ColorLike,
) -> None:
    """세 2D 정점을 잇는 와이어프레임 삼각형을 그립니다."""
    draw_line(canvas, p0, p1, color)
    draw_line(canvas, p1, p2, color)
    draw_line(canvas, p2, p0, color)


def viewport_to_canvas(canvas: Canvas, vx: float, vy: float) -> Point2D:
    """뷰포트 좌표를 캔버스 픽셀 좌표로 변환합니다."""
    return (vx * canvas.width / VIEWPORT_WIDTH, vy * canvas.height / VIEWPORT_HEIGHT)


def project_vertex(canvas: Canvas, v: Point3D) -> Point2D:
    """3D 정점을 원근 투영해 캔버스 좌표로 변환합니다."""
    return viewport_to_canvas(
        canvas,
        v[0] * PROJECTION_PLANE_Z / v[2],
        v[1] * PROJECTION_PLANE_Z / v[2],
    )


def render_triangle(
    canvas: Canvas,
    triangle: Triangle,
    projected: list[Point2D],
) -> None:
    """투영된 정점 목록에서 삼각형을 꺼내 와이어프레임으로 그립니다."""
    draw_wireframe_triangle(
        canvas,
        projected[triangle.v0],
        projected[triangle.v1],
        projected[triangle.v2],
        triangle.color,
    )


def render_object(
    canvas: Canvas,
    vertices: list[Point3D],
    triangles: list[Triangle],
) -> None:
    """정점과 삼각형 리스트로 표현된 3D 물체를 렌더링합니다(코드 10-1)."""
    projected = [project_vertex(canvas, v) for v in vertices]
    for tri in triangles:
        render_triangle(canvas, tri, projected)


def render(canvas: Canvas, params: dict[str, Any]) -> None:
    """평행 이동 벡터 T를 적용한 정육면체를 렌더링합니다(그림 10-2)."""
    tx = float(params["tx"])
    ty = float(params["ty"])
    tz = float(params["tz"])

    translated_vertices = [(vx + tx, vy + ty, vz + tz) for (vx, vy, vz) in CUBE_VERTICES]
    render_object(canvas, translated_vertices, CUBE_TRIANGLES)


CONTROLS: dict[str, dict[str, Any]] = {
    "tx": {
        "type": "slider",
        "label": "평행 이동 X",
        "min": -4.0,
        "max": 4.0,
        "step": 0.1,
        "default": -1.5,
    },
    "ty": {
        "type": "slider",
        "label": "평행 이동 Y",
        "min": -4.0,
        "max": 4.0,
        "step": 0.1,
        "default": 0.0,
    },
    "tz": {
        "type": "slider",
        "label": "평행 이동 Z",
        "min": 2.5,
        "max": 12.0,
        "step": 0.1,
        "default": 7.0,
    },
}


def main() -> None:
    run_viewer(
        title="10장: 장면 기술과 렌더링 (Scene)",
        render_fn=render,
        width=400,
        height=400,
        controls=CONTROLS,
    )


if __name__ == "__main__":
    main()
