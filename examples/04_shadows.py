"""4장: 그림자와 반사 — 그림자 (Hard Shadows) 예제.

『밑바닥부터 만드는 컴퓨터 그래픽스』 4장 전반부의 그림자(shadow) 알고리즘을
구현합니다. 가장 가까운 교점을 찾는 `closest_intersection` 함수를 분리하고,
교점 `P`에서 각 광원 방향 `L`로 그림자 광선을 쏘아(자기 교차 방지를 위해
`t_min = 0.001` 엡실론 적용) 다른 구에 가려진 광원의 기여를 제외합니다.

실행 예시:
    uv run python examples/04_shadows.py
    uv run python examples/04_shadows.py --save out.png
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
SHADOW_EPSILON: float = 0.001


@dataclass(frozen=True)
class Sphere:
    """중심, 반지름, 색상, 경면 지수로 정의된 구."""

    center: Vec3
    radius: float
    color: tuple[int, int, int]
    specular: int


@dataclass(frozen=True)
class Light:
    """장면의 광원 정의 (`ambient`, `point`, `directional`)."""

    kind: str
    intensity: float
    position: Vec3 = (0.0, 0.0, 0.0)
    direction: Vec3 = (0.0, 0.0, 0.0)


SCENE_SPHERES: tuple[Sphere, ...] = (
    Sphere(center=(0.0, -1.0, 3.0), radius=1.0, color=(255, 0, 0), specular=500),
    Sphere(center=(2.0, 0.0, 4.0), radius=1.0, color=(0, 0, 255), specular=500),
    Sphere(center=(-2.0, 0.0, 4.0), radius=1.0, color=(0, 255, 0), specular=10),
    Sphere(center=(0.0, -5001.0, 0.0), radius=5000.0, color=(255, 255, 0), specular=1000),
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


def closest_intersection(
    origin: Vec3,
    direction: Vec3,
    t_min: float,
    t_max: float,
    spheres: tuple[Sphere, ...],
) -> tuple[Sphere | None, float]:
    """`[t_min, t_max]` 구간에서 광선과 가장 먼저 교차하는 구와 `t`를 반환합니다."""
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

    return closest_sphere, closest_t


def compute_lighting(
    point: Vec3,
    normal: Vec3,
    view: Vec3,
    specular: int,
    spheres: tuple[Sphere, ...],
    lights: tuple[Light, ...],
    enable_shadows: bool,
) -> float:
    """그림자 검사를 포함한 확산·경면 조명 세기를 계산합니다."""
    intensity = 0.0
    px, py, pz = point
    nx, ny, nz = normal
    vx, vy, vz = view
    v_len = math.sqrt(vx * vx + vy * vy + vz * vz)

    for light in lights:
        if light.kind == "ambient":
            intensity += light.intensity
        else:
            if light.kind == "point":
                lx = light.position[0] - px
                ly = light.position[1] - py
                lz = light.position[2] - pz
                t_max = 1.0
            else:
                lx, ly, lz = light.direction
                t_max = math.inf

            # 그림자 검사: 엡실론(0.001)으로 자기 교차(self-intersection) 방지
            if enable_shadows:
                shadow_sphere, _ = closest_intersection(
                    point,
                    (lx, ly, lz),
                    SHADOW_EPSILON,
                    t_max,
                    spheres,
                )
                if shadow_sphere is not None:
                    continue

            # 확산 반사
            n_dot_l = nx * lx + ny * ly + nz * lz
            if n_dot_l > 0.0:
                l_len = math.sqrt(lx * lx + ly * ly + lz * lz)
                if l_len > 0.0:
                    intensity += light.intensity * n_dot_l / l_len

            # 경면 반사
            if specular != -1:
                two_n_dot_l = 2.0 * n_dot_l
                rx = two_n_dot_l * nx - lx
                ry = two_n_dot_l * ny - ly
                rz = two_n_dot_l * nz - lz
                r_dot_v = rx * vx + ry * vy + rz * vz
                if r_dot_v > 0.0:
                    r_len = math.sqrt(rx * rx + ry * ry + rz * rz)
                    if r_len > 0.0 and v_len > 0.0:
                        intensity += light.intensity * ((r_dot_v / (r_len * v_len)) ** specular)

    return intensity


def trace_ray(
    origin: Vec3,
    direction: Vec3,
    t_min: float,
    t_max: float,
    spheres: tuple[Sphere, ...],
    lights: tuple[Light, ...],
    enable_shadows: bool,
) -> Color:
    """광선을 추적해 그림자와 조명이 적용된 색상을 반환합니다."""
    closest_sphere, closest_t = closest_intersection(origin, direction, t_min, t_max, spheres)
    if closest_sphere is None:
        return BACKGROUND_COLOR

    dx, dy, dz = direction
    px = origin[0] + closest_t * dx
    py = origin[1] + closest_t * dy
    pz = origin[2] + closest_t * dz

    nx = px - closest_sphere.center[0]
    ny = py - closest_sphere.center[1]
    nz = pz - closest_sphere.center[2]
    n_len = math.sqrt(nx * nx + ny * ny + nz * nz)
    normal = (nx / n_len, ny / n_len, nz / n_len)

    lighting = compute_lighting(
        (px, py, pz),
        normal,
        (-dx, -dy, -dz),
        closest_sphere.specular,
        spheres,
        lights,
        enable_shadows,
    )
    r, g, b = closest_sphere.color
    return (r * lighting, g * lighting, b * lighting)


def render(canvas: Canvas, params: dict[str, Any]) -> None:
    """현재 점광원 위치와 그림자 토글 설정으로 장면을 렌더링합니다."""
    point_pos = (
        float(params["light_x"]),
        float(params["light_y"]),
        float(params["light_z"]),
    )
    enable_shadows = bool(params["enable_shadows"])

    lights = (
        Light(kind="ambient", intensity=0.2),
        Light(kind="point", intensity=0.6, position=point_pos),
        Light(kind="directional", intensity=0.2, direction=(1.0, 4.0, 4.0)),
    )

    cw, ch = canvas.width, canvas.height
    half_w, half_h = cw // 2, ch // 2

    for x in range(-half_w, cw - half_w):
        for y in range(-half_h, ch - half_h):
            direction = canvas_to_viewport(x, y, cw, ch)
            color = trace_ray(
                CAMERA_ORIGIN,
                direction,
                1.0,
                math.inf,
                SCENE_SPHERES,
                lights,
                enable_shadows,
            )
            canvas.put_pixel(x, y, color)


CONTROLS: dict[str, dict[str, Any]] = {
    "light_x": {
        "type": "slider",
        "label": "점광원 X",
        "min": -6.0,
        "max": 6.0,
        "step": 0.2,
        "default": 2.0,
    },
    "light_y": {
        "type": "slider",
        "label": "점광원 Y",
        "min": -2.0,
        "max": 8.0,
        "step": 0.2,
        "default": 1.0,
    },
    "light_z": {
        "type": "slider",
        "label": "점광원 Z",
        "min": -4.0,
        "max": 6.0,
        "step": 0.2,
        "default": 0.0,
    },
    "enable_shadows": {
        "type": "checkbox",
        "label": "그림자 켜기 (Shadows)",
        "default": True,
    },
}


def main() -> None:
    run_viewer(
        title="4장: 그림자와 반사 — 그림자 (Shadows)",
        render_fn=render,
        width=240,
        height=240,
        controls=CONTROLS,
        bg_color=BACKGROUND_COLOR,
    )


if __name__ == "__main__":
    main()
