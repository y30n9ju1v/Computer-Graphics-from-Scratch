"""12장: 은면 제거 — 1/z 깊이 버퍼(Depth Buffer)와 후면 컬링(Backface Culling).

채워진 삼각형을 3D 장면에서 올바른 앞뒤 순서로 렌더링하기 위해 두 가지 핵심 기법을
구현합니다.
1. `1/z` 깊이 버퍼(depth buffer): 화면 공간에서 선형적인 `1/z` 값을 보간해
   카메라에 더 가까운 픽셀만 캔버스에 기록합니다.
2. 후면 컬링(backface culling): 삼각형 법선 벡터와 시선 벡터의 내적 부호로
   카메라에서 등진 뒷면 삼각형을 투영 전에 미리 제거합니다.

체크박스로 깊이 버퍼와 후면 컬링을 각각 켜고 끄면서 12장 그림 12-1(깊이 버퍼 없음)과
그림 12-4(깊이 버퍼 적용)의 차이를 실시간으로 비교할 수 있습니다.

실행 예시:
    uv run python examples/12_depth.py
    uv run python examples/12_depth.py --save /tmp/depth.png
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

_EXAMPLES_DIR = str(Path(__file__).resolve().parent)
if _EXAMPLES_DIR not in sys.path:
    sys.path.insert(0, _EXAMPLES_DIR)

from cgfs_canvas import Canvas, run_viewer

RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
YELLOW = (255, 255, 0)
PURPLE = (255, 0, 255)
CYAN = (0, 255, 255)

VIEWPORT_SIZE = 1.0
PROJECTION_PLANE_Z = 1.0

Vec3 = tuple[float, float, float]


@dataclass(frozen=True)
class Plane:
    normal: Vec3
    d: float


@dataclass(frozen=True)
class Triangle:
    v0: int
    v1: int
    v2: int
    color: tuple[int, int, int]


@dataclass(frozen=True)
class ClippedTriangle:
    v0: Vec3
    v1: Vec3
    v2: Vec3
    color: tuple[int, int, int]


@dataclass(frozen=True)
class Model:
    name: str
    vertices: tuple[Vec3, ...]
    triangles: tuple[Triangle, ...]
    bounds_center: Vec3
    bounds_radius: float


@dataclass(frozen=True)
class Instance:
    model: Model
    position: Vec3
    rotation_y_deg: float = 0.0
    scale: float = 1.0


def make_cube_model() -> Model:
    """전면이 시계 방향 감기 순서를 따르는 표준 정육면체 모델을 생성합니다."""
    vertices = (
        (1.0, 1.0, 1.0),
        (-1.0, 1.0, 1.0),
        (-1.0, -1.0, 1.0),
        (1.0, -1.0, 1.0),
        (1.0, 1.0, -1.0),
        (-1.0, 1.0, -1.0),
        (-1.0, -1.0, -1.0),
        (1.0, -1.0, -1.0),
    )
    triangles = (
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
    )
    return Model(
        name="cube",
        vertices=vertices,
        triangles=triangles,
        bounds_center=(0.0, 0.0, 0.0),
        bounds_radius=math.sqrt(3.0),
    )


def make_clipping_planes() -> tuple[Plane, ...]:
    s = 1.0 / math.sqrt(2.0)
    return (
        Plane((0.0, 0.0, 1.0), -PROJECTION_PLANE_Z),
        Plane((s, 0.0, s), 0.0),
        Plane((-s, 0.0, s), 0.0),
        Plane((0.0, s, s), 0.0),
        Plane((0.0, -s, s), 0.0),
    )


# ---------------------------------------------------------------------------
# 동차 변환 행렬
# ---------------------------------------------------------------------------

def make_scaling_matrix(scale: float) -> np.ndarray:
    return np.array(
        [
            [scale, 0.0, 0.0, 0.0],
            [0.0, scale, 0.0, 0.0],
            [0.0, 0.0, scale, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )


def make_oy_rotation_matrix(degrees: float) -> np.ndarray:
    rad = math.radians(degrees)
    c = math.cos(rad)
    s = math.sin(rad)
    return np.array(
        [
            [c, 0.0, -s, 0.0],
            [0.0, 1.0, 0.0, 0.0],
            [s, 0.0, c, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )


def make_translation_matrix(tx: float, ty: float, tz: float) -> np.ndarray:
    return np.array(
        [
            [1.0, 0.0, 0.0, tx],
            [0.0, 1.0, 0.0, ty],
            [0.0, 0.0, 1.0, tz],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )


def make_model_matrix(instance: Instance) -> np.ndarray:
    return (
        make_translation_matrix(*instance.position)
        @ make_oy_rotation_matrix(instance.rotation_y_deg)
        @ make_scaling_matrix(instance.scale)
    )


def make_camera_matrix(position: Vec3, yaw_deg: float) -> np.ndarray:
    return (
        make_oy_rotation_matrix(yaw_deg).T
        @ make_translation_matrix(-position[0], -position[1], -position[2])
    )


# ---------------------------------------------------------------------------
# 클리핑 및 후면 컬링
# ---------------------------------------------------------------------------

def signed_distance(plane: Plane, point: Vec3) -> float:
    nx, ny, nz = plane.normal
    return nx * point[0] + ny * point[1] + nz * point[2] + plane.d


def intersect_segment_plane(a: Vec3, b: Vec3, plane: Plane) -> Vec3:
    nx, ny, nz = plane.normal
    dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    denom = nx * dx + ny * dy + nz * dz
    if abs(denom) < 1e-12:
        return a
    t = (-plane.d - (nx * a[0] + ny * a[1] + nz * a[2])) / denom
    return (a[0] + t * dx, a[1] + t * dy, a[2] + t * dz)


def clip_triangle(tri: ClippedTriangle, plane: Plane) -> list[ClippedTriangle]:
    v0, v1, v2 = tri.v0, tri.v1, tri.v2
    in0 = signed_distance(plane, v0) >= 0.0
    in1 = signed_distance(plane, v1) >= 0.0
    in2 = signed_distance(plane, v2) >= 0.0
    inside_count = int(in0) + int(in1) + int(in2)

    if inside_count == 3:
        return [tri]
    if inside_count == 0:
        return []

    if inside_count == 1:
        if in0:
            a, b, c = v0, v1, v2
        elif in1:
            a, b, c = v1, v2, v0
        else:
            a, b, c = v2, v0, v1
        return [
            ClippedTriangle(
                a,
                intersect_segment_plane(a, b, plane),
                intersect_segment_plane(a, c, plane),
                tri.color,
            )
        ]

    if not in2:
        a, b, c = v0, v1, v2
    elif not in0:
        a, b, c = v1, v2, v0
    else:
        a, b, c = v2, v0, v1
    a_prime = intersect_segment_plane(a, c, plane)
    b_prime = intersect_segment_plane(b, c, plane)
    return [
        ClippedTriangle(a, b, a_prime, tri.color),
        ClippedTriangle(a_prime, b, b_prime, tri.color),
    ]


def transform_and_clip_instance(
    instance: Instance,
    transform: np.ndarray,
    planes: tuple[Plane, ...],
) -> list[ClippedTriangle]:
    model = instance.model
    cx, cy, cz = model.bounds_center
    center_h = transform @ np.array([cx, cy, cz, 1.0], dtype=np.float64)
    center_cam: Vec3 = (float(center_h[0]), float(center_h[1]), float(center_h[2]))
    radius = model.bounds_radius * instance.scale

    intersecting_planes: list[Plane] = []
    for plane in planes:
        dist = signed_distance(plane, center_cam)
        if dist < -radius:
            return []
        if dist <= radius:
            intersecting_planes.append(plane)

    cam_verts: list[Vec3] = []
    for vx, vy, vz in model.vertices:
        v_h = transform @ np.array([vx, vy, vz, 1.0], dtype=np.float64)
        cam_verts.append((float(v_h[0]), float(v_h[1]), float(v_h[2])))

    triangles = [
        ClippedTriangle(cam_verts[t.v0], cam_verts[t.v1], cam_verts[t.v2], t.color)
        for t in model.triangles
    ]
    for plane in intersecting_planes:
        next_tris: list[ClippedTriangle] = []
        for tri in triangles:
            next_tris.extend(clip_triangle(tri, plane))
        triangles = next_tris
        if not triangles:
            break
    return triangles


def is_front_facing(v0: Vec3, v1: Vec3, v2: Vec3) -> bool:
    """카메라 공간(카메라 원점 (0, 0, 0))에서 삼각형이 전면인지 판별합니다.

    외적 N = (v1 - v0) x (v2 - v0)과 시선 벡터 V = -v0 의 내적이 양수이면 전면입니다.
    """
    e1x, e1y, e1z = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
    e2x, e2y, e2z = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
    nx = e1y * e2z - e1z * e2y
    ny = e1z * e2x - e1x * e2z
    nz = e1x * e2y - e1y * e2x
    # V = camera(0, 0, 0) - v0 = -v0
    return (nx * (-v0[0]) + ny * (-v0[1]) + nz * (-v0[2])) > 0.0


# ---------------------------------------------------------------------------
# 보간 및 1/z 깊이 버퍼링 삼각형 래스터화
# ---------------------------------------------------------------------------

def interpolate(i0: int, d0: float, i1: int, d1: float) -> list[float]:
    if i0 == i1:
        return [float(d0)]
    values: list[float] = []
    slope = (d1 - d0) / (i1 - i0)
    d = float(d0)
    for _ in range(i0, i1 + 1):
        values.append(d)
        d += slope
    return values


def edge_interpolate(
    y0: int,
    v0: float,
    y1: int,
    v1: float,
    y2: int,
    v2: float,
) -> tuple[list[float], list[float]]:
    """삼각형의 긴 변(v02)과 두 짧은 변을 이어 붙인 경로(v012)를 보간합니다."""
    v01 = interpolate(y0, v0, y1, v1)
    v12 = interpolate(y1, v1, y2, v2)
    v02 = interpolate(y0, v0, y2, v2)
    v012 = v01[:-1] + v12
    return v02, v012


def project_vertex(canvas: Canvas, v: Vec3) -> tuple[int, int]:
    vx = v[0] * PROJECTION_PLANE_Z / v[2]
    vy = v[1] * PROJECTION_PLANE_Z / v[2]
    return (
        int(round(vx * canvas.width / VIEWPORT_SIZE)),
        int(round(vy * canvas.height / VIEWPORT_SIZE)),
    )


def render_filled_triangle(
    canvas: Canvas,
    depth_buffer: list[list[float]],
    tri: ClippedTriangle,
    use_depth_buffer: bool,
) -> None:
    """삼각형을 채우면서 선택적으로 1/z 깊이 버퍼 검사를 수행합니다."""
    p0 = project_vertex(canvas, tri.v0)
    p1 = project_vertex(canvas, tri.v1)
    p2 = project_vertex(canvas, tri.v2)

    iz0 = 1.0 / tri.v0[2]
    iz1 = 1.0 / tri.v1[2]
    iz2 = 1.0 / tri.v2[2]

    # y0 <= y1 <= y2 순으로 정렬
    verts = [(p0[0], p0[1], iz0), (p1[0], p1[1], iz1), (p2[0], p2[1], iz2)]
    verts.sort(key=lambda item: item[1])
    (x0, y0, iz0), (x1, y1, iz1), (x2, y2, iz2) = verts

    x02, x012 = edge_interpolate(y0, float(x0), y1, float(x1), y2, float(x2))
    iz02, iz012 = edge_interpolate(y0, iz0, y1, iz1, y2, iz2)

    mid = len(x02) // 2
    if x02[mid] < x012[mid]:
        x_left, x_right = x02, x012
        iz_left, iz_right = iz02, iz012
    else:
        x_left, x_right = x012, x02
        iz_left, iz_right = iz012, iz02

    half_w = canvas.width // 2
    half_h = canvas.height // 2
    width = canvas.width
    height = canvas.height
    color = tri.color

    for y in range(y0, y2 + 1):
        sy = half_h - y
        if sy < 0 or sy >= height:
            continue
        row_idx = y - y0
        xl = int(round(x_left[row_idx]))
        xr = int(round(x_right[row_idx]))
        if xl > xr:
            continue

        iz_seg = interpolate(xl, iz_left[row_idx], xr, iz_right[row_idx])
        depth_row = depth_buffer[sy]

        for x in range(xl, xr + 1):
            sx = half_w + x
            if sx < 0 or sx >= width:
                continue
            inv_z = iz_seg[x - xl]
            if not use_depth_buffer or inv_z > depth_row[sx]:
                canvas.put_pixel(x, y, color)
                if use_depth_buffer:
                    depth_row[sx] = inv_z


# ---------------------------------------------------------------------------
# 장면 정의 및 렌더링
# ---------------------------------------------------------------------------

CUBE_MODEL = make_cube_model()
CLIPPING_PLANES = make_clipping_planes()

SCENE_INSTANCES = (
    Instance(model=CUBE_MODEL, position=(-1.5, 0.0, 7.0), rotation_y_deg=0.0, scale=0.75),
    Instance(model=CUBE_MODEL, position=(1.25, 2.5, 7.5), rotation_y_deg=195.0, scale=1.0),
)


def render_scene(canvas: Canvas, params: dict[str, Any]) -> None:
    use_depth_buffer = bool(params["use_depth_buffer"])
    use_backface_culling = bool(params["use_backface_culling"])
    cam_yaw = float(params["cam_yaw"])

    # 1/z 깊이 버퍼는 0.0(= 1 / +inf)으로 초기화합니다.
    depth_buffer = [[0.0] * canvas.width for _ in range(canvas.height)]
    m_camera = make_camera_matrix((-3.0, 1.0, 2.0), cam_yaw)

    for instance in SCENE_INSTANCES:
        m_total = m_camera @ make_model_matrix(instance)
        clipped_tris = transform_and_clip_instance(instance, m_total, CLIPPING_PLANES)
        for tri in clipped_tris:
            if use_backface_culling and not is_front_facing(tri.v0, tri.v1, tri.v2):
                continue
            render_filled_triangle(canvas, depth_buffer, tri, use_depth_buffer)


CONTROLS: dict[str, dict[str, Any]] = {
    "use_depth_buffer": {
        "type": "checkbox",
        "label": "1/z 깊이 버퍼 사용 (use_depth_buffer)",
        "default": True,
    },
    "use_backface_culling": {
        "type": "checkbox",
        "label": "후면 컬링 사용 (use_backface_culling)",
        "default": True,
    },
    "cam_yaw": {
        "type": "slider",
        "label": "카메라 요(Yaw, 도)",
        "min": -60,
        "max": 30,
        "step": 1,
        "default": -30,
    },
}


def main() -> None:
    run_viewer(
        title="12장: 은면 제거 — 깊이 버퍼와 후면 컬링 (Depth & Culling)",
        render_fn=render_scene,
        width=400,
        height=400,
        controls=CONTROLS,
    )


if __name__ == "__main__":
    main()
