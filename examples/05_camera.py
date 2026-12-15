"""5장: 레이트레이서 확장하기 — 임의의 카메라 배치 (Arbitrary Camera) 예제.

『밑바닥부터 만드는 컴퓨터 그래픽스』 5장의 임의 카메라 위치와 방향(회전 행렬)
확장을 구현합니다. 카메라 위치 `(X, Y, Z)`와 요(yaw)·피치(pitch) 회전을 실시간으로
조절할 수 있으며, Viser 3D 뷰포트에서 장면 속 구들과 카메라 절두체(frustum)의
실제 공간 배치도 함께 확인할 수 있습니다.

실행 예시:
    uv run python examples/05_camera.py
    uv run python examples/05_camera.py --save out.png
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

# 저장소 루트에서 직접 실행할 수 있도록 경로 보정
if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from examples.cgfs_canvas import Canvas, run_viewer

Vec3 = tuple[float, float, float]
Mat3 = tuple[Vec3, Vec3, Vec3]
Color = tuple[float, float, float]

VIEWPORT_WIDTH: float = 1.0
VIEWPORT_HEIGHT: float = 1.0
PROJECTION_PLANE_D: float = 1.0
BACKGROUND_COLOR: tuple[int, int, int] = (0, 0, 0)
RECURSION_DEPTH: int = 3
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


def make_camera_rotation(yaw_deg: float, pitch_deg: float) -> Mat3:
    """요(yaw, Y축 회전)와 피치(pitch, X축 회전) 각도로 3x3 카메라 회전 행렬을 만듭니다.

    - `yaw_deg`: 양수일 때 `+Z` 시선이 `+X`(오른쪽) 방향으로 회전합니다.
    - `pitch_deg`: 양수일 때 `+Z` 시선이 `+Y`(위쪽) 방향으로 기울어집니다.
    """
    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)

    # R = R_y(yaw) @ R_pitch(pitch)
    return (
        (cy, -sy * sp, sy * cp),
        (0.0, cp, sp),
        (-sy, -cy * sp, cy * cp),
    )


def mat3_mul_vec3(m: Mat3, v: Vec3) -> Vec3:
    """3x3 행렬과 3차원 벡터의 곱 `M * v`를 계산합니다."""
    vx, vy, vz = v
    r0, r1, r2 = m
    return (
        r0[0] * vx + r0[1] * vy + r0[2] * vz,
        r1[0] * vx + r1[1] * vy + r1[2] * vz,
        r2[0] * vx + r2[1] * vy + r2[2] * vz,
    )


def rotation_matrix_to_wxyz(m: Mat3) -> tuple[float, float, float, float]:
    """3x3 직교 회전 행렬을 단위 쿼터니언 `(w, x, y, z)`로 변환합니다."""
    m00, m01, m02 = m[0]
    m10, m11, m12 = m[1]
    m20, m21, m22 = m[2]
    trace = m00 + m11 + m22

    if trace > 0.0:
        s = math.sqrt(trace + 1.0) * 2.0
        return (0.25 * s, (m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s)
    if m00 > m11 and m00 > m22:
        s = math.sqrt(1.0 + m00 - m11 - m22) * 2.0
        return ((m21 - m12) / s, 0.25 * s, (m01 + m10) / s, (m02 + m20) / s)
    if m11 > m22:
        s = math.sqrt(1.0 + m11 - m00 - m22) * 2.0
        return ((m02 - m20) / s, (m01 + m10) / s, 0.25 * s, (m12 + m21) / s)
    s = math.sqrt(1.0 + m22 - m00 - m11) * 2.0
    return ((m10 - m01) / s, (m02 + m20) / s, (m12 + m21) / s, 0.25 * s)


def canvas_to_viewport(x: int, y: int, canvas_w: int, canvas_h: int) -> Vec3:
    """캔버스 좌표 `(x, y)`를 뷰포트 3D 좌표로 변환합니다."""
    return (
        x * VIEWPORT_WIDTH / canvas_w,
        y * VIEWPORT_HEIGHT / canvas_h,
        PROJECTION_PLANE_D,
    )


def reflect_ray(ray: Vec3, normal: Vec3) -> Vec3:
    """벡터 `ray`를 단위 법선 `normal`에 대해 대칭 반사합니다."""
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
    """`[t_min, t_max]` 구간에서 가장 가까운 교점의 구와 `t`를 반환합니다."""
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

            shadow_sphere, _ = closest_intersection(
                point,
                (lx, ly, lz),
                EPSILON,
                t_max,
                spheres,
            )
            if shadow_sphere is not None:
                continue

            n_dot_l = nx * lx + ny * ly + nz * lz
            if n_dot_l > 0.0:
                l_len = math.sqrt(lx * lx + ly * ly + lz * lz)
                if l_len > 0.0:
                    intensity += light.intensity * n_dot_l / l_len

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
    spheres: tuple[Sphere, ...],
    lights: tuple[Light, ...],
) -> Color:
    """광선을 추적하고 그림자 및 재귀 반사가 반영된 색상을 반환합니다."""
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

    r = closest_sphere.reflective
    if recursion_depth <= 0 or r <= 0.0:
        return (local_r, local_g, local_b)

    reflected_dir = reflect_ray(view, normal)
    ref_r, ref_g, ref_b = trace_ray(
        point,
        reflected_dir,
        EPSILON,
        math.inf,
        recursion_depth - 1,
        spheres,
        lights,
    )

    one_minus_r = 1.0 - r
    return (
        local_r * one_minus_r + ref_r * r,
        local_g * one_minus_r + ref_g * r,
        local_b * one_minus_r + ref_b * r,
    )


# 3D 카메라 절두체에 최신 렌더링 이미지를 표시하기 위한 공유 상태
_SCENE_STATE: dict[str, Any] = {"frame": None, "static_added": False}


def render(canvas: Canvas, params: dict[str, Any]) -> None:
    """임의의 카메라 위치와 회전 행렬로 장면을 렌더링합니다."""
    cam_pos: Vec3 = (
        float(params["cam_x"]),
        float(params["cam_y"]),
        float(params["cam_z"]),
    )
    cam_rot = make_camera_rotation(float(params["yaw"]), float(params["pitch"]))

    cw, ch = canvas.width, canvas.height
    half_w, half_h = cw // 2, ch // 2

    for x in range(-half_w, cw - half_w):
        for y in range(-half_h, ch - half_h):
            # 코드 5-1: D = camera.rotation * CanvasToViewport(x, y)
            direction = mat3_mul_vec3(cam_rot, canvas_to_viewport(x, y, cw, ch))
            color = trace_ray(
                cam_pos,
                direction,
                1.0,
                math.inf,
                RECURSION_DEPTH,
                SCENE_SPHERES,
                SCENE_LIGHTS,
            )
            canvas.put_pixel(x, y, color)

    _SCENE_STATE["frame"] = canvas.buffer.copy()


def on_3d_scene(server: Any, params: dict[str, Any]) -> None:
    """Viser 3D 뷰포트에 장면 속 구들과 카메라 절두체(frustum)를 시각화합니다."""
    if not _SCENE_STATE["static_added"]:
        # 세 개의 주요 구 추가
        for idx, sphere in enumerate(SCENE_SPHERES[:3]):
            server.scene.add_icosphere(
                f"/cgfs/spheres/sphere_{idx}",
                radius=sphere.radius,
                color=sphere.color,
                subdivisions=4,
                position=sphere.center,
            )

        # 거대한 노란색 바닥 구의 접평면(y = -1)을 격자로 표시
        server.scene.add_grid(
            "/cgfs/ground",
            width=16.0,
            height=16.0,
            plane="xz",
            position=(0.0, -1.0, 3.0),
            cell_color=(210, 195, 50),
            section_color=(160, 145, 30),
        )

        # 점광원 위치 표시
        server.scene.add_icosphere(
            "/cgfs/point_light",
            radius=0.14,
            color=(255, 250, 180),
            subdivisions=2,
            position=(2.0, 1.0, 0.0),
        )
        _SCENE_STATE["static_added"] = True

    cam_pos = (
        float(params["cam_x"]),
        float(params["cam_y"]),
        float(params["cam_z"]),
    )
    cam_rot = make_camera_rotation(float(params["yaw"]), float(params["pitch"]))

    # Viser 카메라 절두체는 OpenCV 규약(+Z 전방, +Y 하향)을 따르므로
    # 로컬 X, Y 축을 180도 회전(diag(-1, -1, 1))해 CGFS 카메라 방향과 일치시킴
    frustum_rot: Mat3 = (
        (-cam_rot[0][0], -cam_rot[0][1], cam_rot[0][2]),
        (-cam_rot[1][0], -cam_rot[1][1], cam_rot[1][2]),
        (-cam_rot[2][0], -cam_rot[2][1], cam_rot[2][2]),
    )
    wxyz = rotation_matrix_to_wxyz(frustum_rot)
    fov = 2.0 * math.atan((VIEWPORT_HEIGHT * 0.5) / PROJECTION_PLANE_D)
    aspect = VIEWPORT_WIDTH / VIEWPORT_HEIGHT
    frame: np.ndarray | None = _SCENE_STATE.get("frame")

    server.scene.add_camera_frustum(
        "/cgfs/camera",
        fov=fov,
        aspect=aspect,
        scale=0.65,
        color=(255, 255, 255),
        image=frame,
        format="png",
        wxyz=wxyz,
        position=cam_pos,
    )


CONTROLS: dict[str, dict[str, Any]] = {
    "cam_x": {
        "type": "slider",
        "label": "카메라 X",
        "min": -6.0,
        "max": 6.0,
        "step": 0.2,
        "default": 3.0,
    },
    "cam_y": {
        "type": "slider",
        "label": "카메라 Y",
        "min": -0.8,
        "max": 5.0,
        "step": 0.2,
        "default": 0.0,
    },
    "cam_z": {
        "type": "slider",
        "label": "카메라 Z",
        "min": -5.0,
        "max": 5.0,
        "step": 0.2,
        "default": 1.0,
    },
    "yaw": {
        "type": "slider",
        "label": "카메라 요 (Yaw, °)",
        "min": -180.0,
        "max": 180.0,
        "step": 2.0,
        "default": -45.0,
    },
    "pitch": {
        "type": "slider",
        "label": "카메라 피치 (Pitch, °)",
        "min": -60.0,
        "max": 60.0,
        "step": 2.0,
        "default": 0.0,
    },
}


def main() -> None:
    run_viewer(
        title="5장: 임의의 카메라 배치 (Arbitrary Camera)",
        render_fn=render,
        width=240,
        height=240,
        controls=CONTROLS,
        on_3d_scene=on_3d_scene,
        bg_color=BACKGROUND_COLOR,
    )


if __name__ == "__main__":
    main()
