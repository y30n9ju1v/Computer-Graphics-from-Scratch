"""10장. 모델과 인스턴스 (Models and Instances) — 다중 정육면체 인스턴스 예제.

『밑바닥부터 만드는 컴퓨터 그래픽스』 10장 '모델과 인스턴스' 절(코드 10-2)의
``Model``과 ``Instance`` 구조를 구현해, 하나의 정육면체 모델을 서로 다른
월드 공간(world space) 위치에 여러 개 배치하고 렌더링합니다.

실행 예시:
    uv run python examples/10_instances.py
    uv run python examples/10_instances.py --save /tmp/10_instances.png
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


@dataclass(frozen=True)
class Model:
    """모델 공간(model space)에서 정의된 정점과 삼각형 집합."""

    name: str
    vertices: list[Point3D]
    triangles: list[Triangle]


@dataclass(frozen=True)
class Instance:
    """장면 속 특정 위치에 배치된 모델의 인스턴스(instance)."""

    model: Model
    position: Point3D


# 표준 정육면체 모델 정의
CUBE_MODEL = Model(
    name="cube",
    vertices=[
        (1.0, 1.0, 1.0),
        (-1.0, 1.0, 1.0),
        (-1.0, -1.0, 1.0),
        (1.0, -1.0, 1.0),
        (1.0, 1.0, -1.0),
        (-1.0, 1.0, -1.0),
        (-1.0, -1.0, -1.0),
        (1.0, -1.0, -1.0),
    ],
    triangles=[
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
    ],
)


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


def render_instance(canvas: Canvas, instance: Instance) -> None:
    """모델 정점에 인스턴스 위치를 더해 월드 공간으로 옮긴 뒤 렌더링합니다(코드 10-2)."""
    px, py, pz = instance.position
    model = instance.model
    projected = [
        project_vertex(canvas, (vx + px, vy + py, vz + pz))
        for (vx, vy, vz) in model.vertices
    ]
    for tri in model.triangles:
        render_triangle(canvas, tri, projected)


def render_scene(canvas: Canvas, instances: list[Instance]) -> None:
    """장면에 포함된 모든 인스턴스를 순서대로 렌더링합니다."""
    for instance in instances:
        render_instance(canvas, instance)


def render(canvas: Canvas, params: dict[str, Any]) -> None:
    """정육면체 모델의 인스턴스 두 개를 장면에 배치해 렌더링합니다(그림 10-3)."""
    instances = [
        Instance(model=CUBE_MODEL, position=(-1.5, 0.0, 7.0)),
        Instance(
            model=CUBE_MODEL,
            position=(
                float(params["inst2_x"]),
                float(params["inst2_y"]),
                float(params["inst2_z"]),
            ),
        ),
    ]
    render_scene(canvas, instances)


CONTROLS: dict[str, dict[str, Any]] = {
    "inst2_x": {
        "type": "slider",
        "label": "두 번째 정육면체 X",
        "min": -4.0,
        "max": 4.0,
        "step": 0.1,
        "default": 1.25,
    },
    "inst2_y": {
        "type": "slider",
        "label": "두 번째 정육면체 Y",
        "min": -4.0,
        "max": 4.0,
        "step": 0.1,
        "default": 2.0,
    },
    "inst2_z": {
        "type": "slider",
        "label": "두 번째 정육면체 Z",
        "min": 2.5,
        "max": 12.0,
        "step": 0.1,
        "default": 7.5,
    },
}


def main() -> None:
    run_viewer(
        title="10장: 모델과 인스턴스 (Instances)",
        render_fn=render,
        width=400,
        height=400,
        controls=CONTROLS,
    )


if __name__ == "__main__":
    main()
