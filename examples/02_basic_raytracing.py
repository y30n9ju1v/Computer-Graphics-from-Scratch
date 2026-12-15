"""2장: 기본 레이트레이싱 (Basic Raytracing) 예제.

『밑바닥부터 만드는 컴퓨터 그래픽스』 2장의 기본 레이트레이서(raytracer)를
밑바닥부터 구현합니다. 원점 `(0, 0, 0)`에 고정된 카메라에서 뷰포트(viewport)를
통과하는 광선(ray)을 쏘아, 장면(scene) 속 세 개의 구(sphere)와 가장 가까운
교점(intersection)을 찾고 해당 구의 색으로 캔버스(canvas) 픽셀을 칠합니다.

실행 예시:
    uv run python examples/02_basic_raytracing.py
    uv run python examples/02_basic_raytracing.py --save out.png
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# 저장소 루트에서 직접 실행할 수 있도록 경로 보정
if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from examples.cgfs_canvas import Canvas, run_viewer

Vec3 = tuple[float, float, float]
Color = tuple[int, int, int]

# 뷰포트 크기 및 기본 배경색 (2장 장면 정의)
VIEWPORT_WIDTH: float = 1.0
VIEWPORT_HEIGHT: float = 1.0
BACKGROUND_COLOR: Color = (255, 255, 255)
CAMERA_ORIGIN: Vec3 = (0.0, 0.0, 0.0)


@dataclass(frozen=True)
class Sphere:
    """중심, 반지름, 색상으로 정의된 구(sphere) 기본 도형."""

    center: Vec3
    radius: float
    color: Color


# 2장 기본 장면: 빨강·파랑·초록 세 개의 구
SCENE_SPHERES: tuple[Sphere, ...] = (
    Sphere(center=(0.0, -1.0, 3.0), radius=1.0, color=(255, 0, 0)),
    Sphere(center=(2.0, 0.0, 4.0), radius=1.0, color=(0, 0, 255)),
    Sphere(center=(-2.0, 0.0, 4.0), radius=1.0, color=(0, 255, 0)),
)


def canvas_to_viewport(
    x: int,
    y: int,
    canvas_w: int,
    canvas_h: int,
    projection_plane_d: float,
) -> Vec3:
    """캔버스 좌표 `(x, y)`에 대응하는 3D 뷰포트 좌표를 계산합니다."""
    return (
        x * VIEWPORT_WIDTH / canvas_w,
        y * VIEWPORT_HEIGHT / canvas_h,
        projection_plane_d,
    )


def intersect_ray_sphere(
    origin: Vec3,
    direction: Vec3,
    sphere: Sphere,
) -> tuple[float, float]:
    """광선 `O + t*D`와 구의 교차 매개변수 `(t1, t2)`를 이차방정식으로 구합니다."""
    r = sphere.radius
    cox = origin[0] - sphere.center[0]
    coy = origin[1] - sphere.center[1]
    coz = origin[2] - sphere.center[2]

    dx, dy, dz = direction
    a = dx * dx + dy * dy + dz * dz
    b = 2.0 * (cox * dx + coy * dy + coz * dz)
    c = (cox * cox + coy * coy + coz * coz) - r * r

    discriminant = b * b - 4.0 * a * c
    if discriminant < 0.0:
        return math.inf, math.inf

    sqrt_disc = math.sqrt(discriminant)
    inv_2a = 1.0 / (2.0 * a)
    t1 = (-b + sqrt_disc) * inv_2a
    t2 = (-b - sqrt_disc) * inv_2a
    return t1, t2


def trace_ray(
    origin: Vec3,
    direction: Vec3,
    t_min: float,
    t_max: float,
    spheres: tuple[Sphere, ...],
) -> Color:
    """광선과 교차하는 가장 가까운 구의 색상을 반환합니다."""
    closest_t = math.inf
    closest_sphere: Sphere | None = None

    for sphere in spheres:
        t1, t2 = intersect_ray_sphere(origin, direction, sphere)
        if t_min <= t1 <= t_max and t1 < closest_t:
            closest_t = t1
            closest_sphere = sphere
        if t_min <= t2 <= t_max and t2 < closest_t:
            closest_t = t2
            closest_sphere = sphere

    if closest_sphere is None:
        return BACKGROUND_COLOR
    return closest_sphere.color


def render(canvas: Canvas, params: dict[str, Any]) -> None:
    """캔버스의 모든 픽셀에 대해 광선을 추적해 장면을 렌더링합니다."""
    d = float(params["d"])
    cw, ch = canvas.width, canvas.height
    half_w, half_h = cw // 2, ch // 2

    for x in range(-half_w, cw - half_w):
        for y in range(-half_h, ch - half_h):
            direction = canvas_to_viewport(x, y, cw, ch, d)
            color = trace_ray(CAMERA_ORIGIN, direction, 1.0, math.inf, SCENE_SPHERES)
            canvas.put_pixel(x, y, color)


CONTROLS: dict[str, dict[str, Any]] = {
    "d": {
        "type": "slider",
        "label": "뷰포트 거리 (d)",
        "min": 0.3,
        "max": 3.0,
        "step": 0.05,
        "default": 1.0,
    },
}


def main() -> None:
    run_viewer(
        title="2장: 기본 레이트레이싱",
        render_fn=render,
        width=240,
        height=240,
        controls=CONTROLS,
        bg_color=BACKGROUND_COLOR,
    )


if __name__ == "__main__":
    main()
