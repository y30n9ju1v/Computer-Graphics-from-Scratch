"""4장: 그림자와 반사 — 재귀 반사 (Recursive Reflections) 예제.

『밑바닥부터 만드는 컴퓨터 그래픽스』 4장 후반부의 재귀적 반사(reflection)를
구현합니다. 각 구의 반사성(`reflective`)과 재귀 깊이(`recursion_depth`)에 따라
반사 광선을 추적해 국소 조명 색상과 반사 색상을 가중 평균으로 혼합합니다.

실행 예시:
    uv run python examples/04_reflections.py
    uv run python examples/04_reflections.py --save out.png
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
# 반사 효과를 선명하게 확인하기 위해 책의 그림 4-8과 동일하게 검은 배경 사용
BACKGROUND_COLOR: tuple[int, int, int] = (0, 0, 0)
CAMERA_ORIGIN: Vec3 = (0.0, 0.0, 0.0)
EPSILON: float = 0.001


@dataclass(frozen=True)
class Sphere:
    """중심, 반지름, 색상, 경면 지수, 반사성으로 정의된 구."""

    center: Vec3
    radius: float
    color: tuple[int, int, int]
    specular: int
    reflective: float


@dataclass(frozen=True)
class Light:
    """장면의 광원 정의 (`ambient`, `point`, `directional`)."""

    kind: str
    intensity: float
    position: Vec3 = (0.0, 0.0, 0.0)
    direction: Vec3 = (0.0, 0.0, 0.0)


# 4장 반사 장면 정의 (그림 4-8 배치 기준)
SCENE_SPHERES: tuple[Sphere, ...] = (
    Sphere(center=(0.0, -1.0, 3.0), radius=1.0, color=(255, 0, 0), specular=500, reflective=0.2),
    Sphere(center=(2.0, 0.0, 4.0), radius=1.0, color=(0, 0, 255), specular=500, reflective=0.3),
    Sphere(center=(-2.0, 0.0, 4.0), radius=1.0, color=(0, 255, 0), specular=10, reflective=0.4),
    Sphere(
        center=(0.0, -5001.0, 0.0),
        radius=5000.0,
        color=(255, 255, 0),
        specular=1000,
        reflective=0.5,
    ),
)

SCENE_LIGHTS: tuple[Light, ...] = (
    Light(kind="ambient", intensity=0.2),
    Light(kind="point", intensity=0.6, position=(2.0, 1.0, 0.0)),
    Light(kind="directional", intensity=0.2, direction=(1.0, 4.0, 4.0)),
)


def canvas_to_viewport(x: int, y: int, canvas_w: int, canvas_h: int) -> Vec3:
    """캔버스 좌표 `(x, y)`를 뷰포트 3D 좌표로 변환합니다."""
    return (
        x * VIEWPORT_WIDTH / canvas_w,
        y * VIEWPORT_HEIGHT / canvas_h,
        PROJECTION_PLANE_D,
    )


def reflect_ray(ray: Vec3, normal: Vec3) -> Vec3:
    """벡터 `ray`를 단위 법선 `normal`에 대해 대칭 반사한 벡터를 반환합니다."""
    two_n_dot_r = 2.0 * (normal[0] * ray[0] + normal[1] * ray[1] + normal[2] * ray[2])
    return (
        two_n_dot_r * normal[0] - ray[0],
        two_n_dot_r * normal[1] - ray[1],
        two_n_dot_r * normal[2] - ray[2],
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

            # 그림자 검사
            shadow_sphere, _ = closest_intersection(
                point,
                (lx, ly, lz),
                EPSILON,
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
                rx, ry, rz = reflect_ray((lx, ly, lz), normal)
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
    recursion_depth: int,
    reflectivity_scale: float,
    spheres: tuple[Sphere, ...],
    lights: tuple[Light, ...],
) -> Color:
    """광선을 추적하고, 반사성이 있는 표면에서는 재귀적으로 반사 색상을 혼합합니다."""
    closest_sphere, closest_t = closest_intersection(origin, direction, t_min, t_max, spheres)
    if closest_sphere is None:
        return BACKGROUND_COLOR

    dx, dy, dz = direction
    px = origin[0] + closest_t * dx
    py = origin[1] + closest_t * dy
    pz = origin[2] + closest_t * dz
    point = (px, py, pz)

    nx = px - closest_sphere.center[0]
    ny = py - closest_sphere.center[1]
    nz = pz - closest_sphere.center[2]
    n_len = math.sqrt(nx * nx + ny * ny + nz * nz)
    normal = (nx / n_len, ny / n_len, nz / n_len)

    view = (-dx, -dy, -dz)
    lighting = compute_lighting(point, normal, view, closest_sphere.specular, spheres, lights)
    sr, sg, sb = closest_sphere.color
    local_r = sr * lighting
    local_g = sg * lighting
    local_b = sb * lighting

    # 재귀 한도에 도달했거나 반사성이 0이면 국소 색상만 반환
    r = min(1.0, max(0.0, closest_sphere.reflective * reflectivity_scale))
    if recursion_depth <= 0 or r <= 0.0:
        return (local_r, local_g, local_b)

    # 반사 광선 추적
    reflected_dir = reflect_ray(view, normal)
    ref_r, ref_g, ref_b = trace_ray(
        point,
        reflected_dir,
        EPSILON,
        math.inf,
        recursion_depth - 1,
        reflectivity_scale,
        spheres,
        lights,
    )

    one_minus_r = 1.0 - r
    return (
        local_r * one_minus_r + ref_r * r,
        local_g * one_minus_r + ref_g * r,
        local_b * one_minus_r + ref_b * r,
    )


def render(canvas: Canvas, params: dict[str, Any]) -> None:
    """현재 재귀 깊이와 반사율 배율 설정으로 장면을 렌더링합니다."""
    recursion_depth = int(params["recursion_depth"])
    reflectivity_scale = float(params["reflectivity_scale"])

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
                recursion_depth,
                reflectivity_scale,
                SCENE_SPHERES,
                SCENE_LIGHTS,
            )
            canvas.put_pixel(x, y, color)


CONTROLS: dict[str, dict[str, Any]] = {
    "recursion_depth": {
        "type": "slider",
        "label": "재귀 깊이 (Recursion Depth)",
        "min": 0,
        "max": 5,
        "step": 1,
        "default": 3,
    },
    "reflectivity_scale": {
        "type": "slider",
        "label": "반사율 배율 (Reflectivity Scale)",
        "min": 0.0,
        "max": 2.0,
        "step": 0.05,
        "default": 1.0,
    },
}


def main() -> None:
    run_viewer(
        title="4장: 그림자와 반사 — 재귀 반사 (Reflections)",
        render_fn=render,
        width=240,
        height=240,
        controls=CONTROLS,
        bg_color=BACKGROUND_COLOR,
    )


if __name__ == "__main__":
    main()
