"""3장: 빛 — 확산 반사 (Diffuse Reflection) 예제.

『밑바닥부터 만드는 컴퓨터 그래픽스』 3장 전반부의 조명 모델을 구현합니다.
주변광(ambient light), 점광원(point light), 방향성 광원(directional light)과
표면 법선(normal)을 이용한 확산 반사(diffuse reflection)를 계산하며,
바닥 역할을 하는 거대한 노란색 구를 장면에 추가합니다.

실행 예시:
    uv run python examples/03_diffuse.py
    uv run python examples/03_diffuse.py --save out.png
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
Color = tuple[float, float, float]

VIEWPORT_WIDTH: float = 1.0
VIEWPORT_HEIGHT: float = 1.0
PROJECTION_PLANE_D: float = 1.0
BACKGROUND_COLOR: tuple[int, int, int] = (255, 255, 255)
CAMERA_ORIGIN: Vec3 = (0.0, 0.0, 0.0)


@dataclass(frozen=True)
class Sphere:
    """중심, 반지름, 색상으로 정의된 구."""

    center: Vec3
    radius: float
    color: tuple[int, int, int]


@dataclass(frozen=True)
class Light:
    """장면의 광원 정의 (`ambient`, `point`, `directional`)."""

    kind: str
    intensity: float
    position: Vec3 = (0.0, 0.0, 0.0)
    direction: Vec3 = (0.0, 0.0, 0.0)


# 3장 장면: 세 개의 구 + 바닥 역할을 하는 거대한 노란색 구
SCENE_SPHERES: tuple[Sphere, ...] = (
    Sphere(center=(0.0, -1.0, 3.0), radius=1.0, color=(255, 0, 0)),
    Sphere(center=(2.0, 0.0, 4.0), radius=1.0, color=(0, 0, 255)),
    Sphere(center=(-2.0, 0.0, 4.0), radius=1.0, color=(0, 255, 0)),
    Sphere(center=(0.0, -5001.0, 0.0), radius=5000.0, color=(255, 255, 0)),
)


def canvas_to_viewport(x: int, y: int, canvas_w: int, canvas_h: int) -> Vec3:
    """캔버스 좌표 `(x, y)`를 뷰포트 3D 좌표로 변환합니다."""
    return (
        x * VIEWPORT_WIDTH / canvas_w,
        y * VIEWPORT_HEIGHT / canvas_h,
        PROJECTION_PLANE_D,
    )


def intersect_ray_sphere(
    origin: Vec3,
    direction: Vec3,
    sphere: Sphere,
) -> tuple[float, float]:
    """광선 `O + t*D`와 구의 교차 매개변수 `(t1, t2)`를 구합니다."""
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
    return (-b + sqrt_disc) * inv_2a, (-b - sqrt_disc) * inv_2a


def compute_lighting(point: Vec3, normal: Vec3, lights: tuple[Light, ...]) -> float:
    """교점 `point`와 단위 법선 `normal`에서의 확산 반사 조명 세기를 계산합니다."""
    intensity = 0.0
    px, py, pz = point
    nx, ny, nz = normal

    for light in lights:
        if light.kind == "ambient":
            intensity += light.intensity
        else:
            if light.kind == "point":
                lx = light.position[0] - px
                ly = light.position[1] - py
                lz = light.position[2] - pz
            else:
                lx, ly, lz = light.direction

            n_dot_l = nx * lx + ny * ly + nz * lz
            if n_dot_l > 0.0:
                l_len = math.sqrt(lx * lx + ly * ly + lz * lz)
                if l_len > 0.0:
                    intensity += light.intensity * n_dot_l / l_len

    return intensity


def trace_ray(
    origin: Vec3,
    direction: Vec3,
    t_min: float,
    t_max: float,
    spheres: tuple[Sphere, ...],
    lights: tuple[Light, ...],
) -> Color:
    """광선과 가장 가까운 교점을 찾고 확산 반사 조명을 적용한 색을 반환합니다."""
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

    # 교점 P와 정규화된 표면 법선 N 계산
    px = origin[0] + closest_t * direction[0]
    py = origin[1] + closest_t * direction[1]
    pz = origin[2] + closest_t * direction[2]

    nx = px - closest_sphere.center[0]
    ny = py - closest_sphere.center[1]
    nz = pz - closest_sphere.center[2]
    n_len = math.sqrt(nx * nx + ny * ny + nz * nz)
    normal = (nx / n_len, ny / n_len, nz / n_len)

    lighting = compute_lighting((px, py, pz), normal, lights)
    r, g, b = closest_sphere.color
    return (r * lighting, g * lighting, b * lighting)


def render(canvas: Canvas, params: dict[str, Any]) -> None:
    """현재 광원 세기 설정으로 장면을 렌더링합니다."""
    lights = (
        Light(kind="ambient", intensity=float(params["ambient_intensity"])),
        Light(
            kind="point",
            intensity=float(params["point_intensity"]),
            position=(2.0, 1.0, 0.0),
        ),
        Light(
            kind="directional",
            intensity=float(params["directional_intensity"]),
            direction=(1.0, 4.0, 4.0),
        ),
    )

    cw, ch = canvas.width, canvas.height
    half_w, half_h = cw // 2, ch // 2

    for x in range(-half_w, cw - half_w):
        for y in range(-half_h, ch - half_h):
            direction = canvas_to_viewport(x, y, cw, ch)
            color = trace_ray(CAMERA_ORIGIN, direction, 1.0, math.inf, SCENE_SPHERES, lights)
            canvas.put_pixel(x, y, color)


CONTROLS: dict[str, dict[str, Any]] = {
    "ambient_intensity": {
        "type": "slider",
        "label": "주변광 세기 (Ambient)",
        "min": 0.0,
        "max": 1.0,
        "step": 0.05,
        "default": 0.2,
    },
    "point_intensity": {
        "type": "slider",
        "label": "점광원 세기 (Point)",
        "min": 0.0,
        "max": 1.0,
        "step": 0.05,
        "default": 0.6,
    },
    "directional_intensity": {
        "type": "slider",
        "label": "방향성 광원 세기 (Directional)",
        "min": 0.0,
        "max": 1.0,
        "step": 0.05,
        "default": 0.2,
    },
}


def main() -> None:
    run_viewer(
        title="3장: 빛 — 확산 반사 (Diffuse)",
        render_fn=render,
        width=240,
        height=240,
        controls=CONTROLS,
        bg_color=BACKGROUND_COLOR,
    )


if __name__ == "__main__":
    main()
