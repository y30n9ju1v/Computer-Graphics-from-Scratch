"""13장: 셰이딩 — 플랫(Flat) · 고러드(Gouraud) · 퐁(Phong) 셰이딩 비교.

주변광(ambient light), 방향성 광원(directional light), 점광원(point light)이
비추는 정육면체 두 개와 구 모델(420개 삼각형)에 대해 세 가지 셰이딩 기법을
구현하고 실시간으로 전환해 비교합니다.

- Flat: 삼각형 중심에서 조명을 1회 계산해 삼각형 전체에 동일하게 적용
- Gouraud: 세 정점에서 조명을 계산한 뒤 밝기(intensity)를 삼각형 내부로 선형 보간
- Phong: 1/z과 정점 법선(Nx, Ny, Nz)을 픽셀마다 보간하고 3D 위치 복원 후 조명 계산

실행 예시:
    uv run python examples/13_shading.py
    uv run python examples/13_shading.py --save /tmp/shading.png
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
class Light:
    """광원 정의 (`ambient`, `directional`, `point`)."""

    kind: str
    intensity: float
    vector: Vec3 = (0.0, 0.0, 0.0)  # directional: 방향, point: 위치


@dataclass(frozen=True)
class Triangle:
    """정점 인덱스, 정점별 법선 벡터, 색상을 담은 모델 삼각형."""

    v0: int
    v1: int
    v2: int
    color: tuple[int, int, int]
    n0: Vec3
    n1: Vec3
    n2: Vec3


@dataclass(frozen=True)
class ShadedTriangle:
    """카메라 공간에서 클리핑을 마친 정점·법선 보유 삼각형."""

    v0: Vec3
    v1: Vec3
    v2: Vec3
    n0: Vec3
    n1: Vec3
    n2: Vec3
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
    specular: float = 50.0


# ---------------------------------------------------------------------------
# 벡터 보조 연산
# ---------------------------------------------------------------------------

def _normalize(v: Vec3) -> Vec3:
    length = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if length < 1e-12:
        return (0.0, 0.0, 1.0)
    inv = 1.0 / length
    return (v[0] * inv, v[1] * inv, v[2] * inv)


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


# ---------------------------------------------------------------------------
# 모델 생성: 정육면체(평면 법선) & 구(부드러운 정점 법선, 420 삼각형)
# ---------------------------------------------------------------------------

def make_cube_model() -> Model:
    """각 면의 각진 모서리를 유지하도록 삼각형별 면 법선을 지정한 정육면체 모델."""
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
    nz_pos = (0.0, 0.0, 1.0)
    nz_neg = (0.0, 0.0, -1.0)
    nx_pos = (1.0, 0.0, 0.0)
    nx_neg = (-1.0, 0.0, 0.0)
    ny_pos = (0.0, 1.0, 0.0)
    ny_neg = (0.0, -1.0, 0.0)

    triangles = (
        Triangle(0, 1, 2, RED, nz_pos, nz_pos, nz_pos),
        Triangle(0, 2, 3, RED, nz_pos, nz_pos, nz_pos),
        Triangle(4, 0, 3, GREEN, nx_pos, nx_pos, nx_pos),
        Triangle(4, 3, 7, GREEN, nx_pos, nx_pos, nx_pos),
        Triangle(5, 4, 7, BLUE, nz_neg, nz_neg, nz_neg),
        Triangle(5, 7, 6, BLUE, nz_neg, nz_neg, nz_neg),
        Triangle(1, 5, 6, YELLOW, nx_neg, nx_neg, nx_neg),
        Triangle(1, 6, 2, YELLOW, nx_neg, nx_neg, nx_neg),
        Triangle(4, 5, 1, PURPLE, ny_pos, ny_pos, ny_pos),
        Triangle(4, 1, 0, PURPLE, ny_pos, ny_pos, ny_pos),
        Triangle(2, 6, 7, CYAN, ny_neg, ny_neg, ny_neg),
        Triangle(2, 7, 3, CYAN, ny_neg, ny_neg, ny_neg),
    )
    return Model(
        name="cube",
        vertices=vertices,
        triangles=triangles,
        bounds_center=(0.0, 0.0, 0.0),
        bounds_radius=math.sqrt(3.0),
    )


def make_sphere_model(divs: int = 15, color: tuple[int, int, int] = GREEN) -> Model:
    """단위 구를 근사하는 삼각형 모델(divs=15일 때 420개 삼각형)을 생성합니다.

    각 정점의 법선 벡터는 단위 구의 표면 법선인 정점 좌표 자체로 설정합니다.
    """
    vertices: list[Vec3] = []
    # 0번 정점: 남극 (0, -1, 0)
    vertices.append((0.0, -1.0, 0.0))

    # 중간 위도 링 (divs - 1 개)
    for lat in range(1, divs):
        phi = -math.pi / 2.0 + lat * math.pi / divs
        y = math.sin(phi)
        r = math.cos(phi)
        for lon in range(divs):
            theta = lon * 2.0 * math.pi / divs
            x = r * math.cos(theta)
            z = r * math.sin(theta)
            vertices.append((x, y, z))

    # 마지막 정점: 북극 (0, +1, 0)
    north_pole_idx = len(vertices)
    vertices.append((0.0, 1.0, 0.0))

    triangles: list[Triangle] = []

    def _add_outward_tri(i0: int, i1: int, i2: int) -> None:
        v0, v1, v2 = vertices[i0], vertices[i1], vertices[i2]
        e1 = (v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2])
        e2 = (v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2])
        n = _cross(e1, e2)
        center = (v0[0] + v1[0] + v2[0], v0[1] + v1[1] + v2[1], v0[2] + v1[2] + v2[2])
        # 법선이 구 바깥쪽을 향하도록 감기 순서를 보장합니다.
        if _dot(n, center) < 0.0:
            i1, i2 = i2, i1
            v1, v2 = v2, v1
        triangles.append(Triangle(i0, i1, i2, color, v0, v1, v2))

    # 남극 캡
    for lon in range(divs):
        next_lon = (lon + 1) % divs
        _add_outward_tri(0, 1 + next_lon, 1 + lon)

    # 중간 위도 띠
    for lat in range(divs - 2):
        ring_a = 1 + lat * divs
        ring_b = 1 + (lat + 1) * divs
        for lon in range(divs):
            next_lon = (lon + 1) % divs
            a0, a1 = ring_a + lon, ring_a + next_lon
            b0, b1 = ring_b + lon, ring_b + next_lon
            _add_outward_tri(a0, a1, b1)
            _add_outward_tri(a0, b1, b0)

    # 북극 캡
    top_ring = 1 + (divs - 2) * divs
    for lon in range(divs):
        next_lon = (lon + 1) % divs
        _add_outward_tri(north_pole_idx, top_ring + lon, top_ring + next_lon)

    return Model(
        name="sphere",
        vertices=tuple(vertices),
        triangles=tuple(triangles),
        bounds_center=(0.0, 0.0, 0.0),
        bounds_radius=1.0,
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
# 법선 속성을 함께 보간하는 3D 클리핑
# ---------------------------------------------------------------------------

def signed_distance(plane: Plane, point: Vec3) -> float:
    nx, ny, nz = plane.normal
    return nx * point[0] + ny * point[1] + nz * point[2] + plane.d


def intersect_vertex_normal(
    a: Vec3,
    na: Vec3,
    b: Vec3,
    nb: Vec3,
    plane: Plane,
) -> tuple[Vec3, Vec3]:
    """변 AB와 클리핑 평면의 교점 및 보간된 법선 벡터를 계산합니다."""
    pnx, pny, pnz = plane.normal
    dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    denom = pnx * dx + pny * dy + pnz * dz
    if abs(denom) < 1e-12:
        return a, na
    t = (-plane.d - (pnx * a[0] + pny * a[1] + pnz * a[2])) / denom
    pt = (a[0] + t * dx, a[1] + t * dy, a[2] + t * dz)
    n = _normalize(
        (
            na[0] + t * (nb[0] - na[0]),
            na[1] + t * (nb[1] - na[1]),
            na[2] + t * (nb[2] - na[2]),
        )
    )
    return pt, n


def clip_triangle(tri: ShadedTriangle, plane: Plane) -> list[ShadedTriangle]:
    v0, v1, v2 = tri.v0, tri.v1, tri.v2
    n0, n1, n2 = tri.n0, tri.n1, tri.n2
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
            a, na, b, nb, c, nc = v0, n0, v1, n1, v2, n2
        elif in1:
            a, na, b, nb, c, nc = v1, n1, v2, n2, v0, n0
        else:
            a, na, b, nb, c, nc = v2, n2, v0, n0, v1, n1
        bp, nbp = intersect_vertex_normal(a, na, b, nb, plane)
        cp, ncp = intersect_vertex_normal(a, na, c, nc, plane)
        return [ShadedTriangle(a, bp, cp, na, nbp, ncp, tri.color)]

    if not in2:
        a, na, b, nb, c, nc = v0, n0, v1, n1, v2, n2
    elif not in0:
        a, na, b, nb, c, nc = v1, n1, v2, n2, v0, n0
    else:
        a, na, b, nb, c, nc = v2, n2, v0, n0, v1, n1
    ap, nap = intersect_vertex_normal(a, na, c, nc, plane)
    bp, nbp = intersect_vertex_normal(b, nb, c, nc, plane)
    return [
        ShadedTriangle(a, b, ap, na, nb, nap, tri.color),
        ShadedTriangle(ap, b, bp, nap, nb, nbp, tri.color),
    ]


def transform_and_clip_instance(
    instance: Instance,
    m_total: np.ndarray,
    normal_rot: np.ndarray,
    planes: tuple[Plane, ...],
) -> list[ShadedTriangle]:
    model = instance.model
    cx, cy, cz = model.bounds_center
    center_h = m_total @ np.array([cx, cy, cz, 1.0], dtype=np.float64)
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
        v_h = m_total @ np.array([vx, vy, vz, 1.0], dtype=np.float64)
        cam_verts.append((float(v_h[0]), float(v_h[1]), float(v_h[2])))

    r00, r01, r02 = float(normal_rot[0, 0]), float(normal_rot[0, 1]), float(normal_rot[0, 2])
    r10, r11, r12 = float(normal_rot[1, 0]), float(normal_rot[1, 1]), float(normal_rot[1, 2])
    r20, r21, r22 = float(normal_rot[2, 0]), float(normal_rot[2, 1]), float(normal_rot[2, 2])

    def _rot_n(n: Vec3) -> Vec3:
        return (
            r00 * n[0] + r01 * n[1] + r02 * n[2],
            r10 * n[0] + r11 * n[1] + r12 * n[2],
            r20 * n[0] + r21 * n[1] + r22 * n[2],
        )

    triangles = [
        ShadedTriangle(
            cam_verts[t.v0],
            cam_verts[t.v1],
            cam_verts[t.v2],
            _rot_n(t.n0),
            _rot_n(t.n1),
            _rot_n(t.n2),
            t.color,
        )
        for t in model.triangles
    ]

    for plane in intersecting_planes:
        next_tris: list[ShadedTriangle] = []
        for tri in triangles:
            next_tris.extend(clip_triangle(tri, plane))
        triangles = next_tris
        if not triangles:
            break
    return triangles


def is_front_facing(v0: Vec3, v1: Vec3, v2: Vec3) -> bool:
    e1x, e1y, e1z = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
    e2x, e2y, e2z = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
    nx = e1y * e2z - e1z * e2y
    ny = e1z * e2x - e1x * e2z
    nz = e1x * e2y - e1y * e2x
    return (nx * (-v0[0]) + ny * (-v0[1]) + nz * (-v0[2])) > 0.0


# ---------------------------------------------------------------------------
# 조명 방정식 (주변광 + 확산 반사 + 경면 반사)
# ---------------------------------------------------------------------------

def compute_illumination(
    px: float,
    py: float,
    pz: float,
    nx: float,
    ny: float,
    nz: float,
    lights_cam: list[Light],
    specular: float,
    use_diffuse: bool,
    use_specular: bool,
) -> float:
    """카메라 공간의 한 점 P와 단위 법선 N에서의 조명 세기(intensity)를 계산합니다."""
    intensity = 0.0
    # 카메라 공간에서 카메라 위치는 원점이므로 시선 벡터 V = -P
    vx, vy, vz = -px, -py, -pz
    v_len = math.sqrt(vx * vx + vy * vy + vz * vz)

    for light in lights_cam:
        if light.kind == "ambient":
            intensity += light.intensity
            continue

        if light.kind == "directional":
            lx, ly, lz = light.vector
        else:  # point light
            lx = light.vector[0] - px
            ly = light.vector[1] - py
            lz = light.vector[2] - pz

        l_len = math.sqrt(lx * lx + ly * ly + lz * lz)
        if l_len < 1e-12:
            continue

        n_dot_l = nx * lx + ny * ly + nz * lz

        # 확산 반사(diffuse reflection)
        if use_diffuse and n_dot_l > 0.0:
            intensity += light.intensity * (n_dot_l / l_len)

        # 경면 반사(specular reflection)
        if use_specular and specular > 0.0 and n_dot_l > 0.0 and v_len > 1e-12:
            rx = 2.0 * nx * n_dot_l - lx
            ry = 2.0 * ny * n_dot_l - ly
            rz = 2.0 * nz * n_dot_l - lz
            r_dot_v = rx * vx + ry * vy + rz * vz
            if r_dot_v > 0.0:
                r_len = math.sqrt(rx * rx + ry * ry + rz * rz)
                if r_len > 1e-12:
                    intensity += light.intensity * ((r_dot_v / (r_len * v_len)) ** specular)

    return intensity


# ---------------------------------------------------------------------------
# 보간 및 셰이딩 삼각형 래스터화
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
    v01 = interpolate(y0, v0, y1, v1)
    v12 = interpolate(y1, v1, y2, v2)
    v02 = interpolate(y0, v0, y2, v2)
    return v02, v01[:-1] + v12


def project_vertex(canvas: Canvas, v: Vec3) -> tuple[int, int]:
    vx = v[0] * PROJECTION_PLANE_Z / v[2]
    vy = v[1] * PROJECTION_PLANE_Z / v[2]
    return (
        int(round(vx * canvas.width / VIEWPORT_SIZE)),
        int(round(vy * canvas.height / VIEWPORT_SIZE)),
    )


def render_shaded_triangle(
    canvas: Canvas,
    depth_buffer: list[list[float]],
    tri: ShadedTriangle,
    lights_cam: list[Light],
    specular: float,
    shading_mode: str,
    use_diffuse: bool,
    use_specular: bool,
) -> None:
    """선택된 셰이딩 모드(Flat / Gouraud / Phong)로 삼각형을 래스터화합니다."""
    p0 = project_vertex(canvas, tri.v0)
    p1 = project_vertex(canvas, tri.v1)
    p2 = project_vertex(canvas, tri.v2)

    verts = [
        (p0[0], p0[1], 1.0 / tri.v0[2], tri.v0, tri.n0),
        (p1[0], p1[1], 1.0 / tri.v1[2], tri.v1, tri.n1),
        (p2[0], p2[1], 1.0 / tri.v2[2], tri.v2, tri.n2),
    ]
    verts.sort(key=lambda item: item[1])
    (x0, y0, iz0, v0, n0), (x1, y1, iz1, v1, n1), (x2, y2, iz2, v2, n2) = verts

    x02, x012 = edge_interpolate(y0, float(x0), y1, float(x1), y2, float(x2))
    iz02, iz012 = edge_interpolate(y0, iz0, y1, iz1, y2, iz2)

    mid = len(x02) // 2
    left_is_02 = x02[mid] < x012[mid]
    x_left, x_right = (x02, x012) if left_is_02 else (x012, x02)
    iz_left, iz_right = (iz02, iz012) if left_is_02 else (iz012, iz02)

    cr, cg, cb = tri.color
    half_w = canvas.width // 2
    half_h = canvas.height // 2
    width = canvas.width
    height = canvas.height

    if shading_mode == "Flat":
        # 삼각형 중심과 기하학적 면 법선으로 1회만 조명 계산
        cx = (v0[0] + v1[0] + v2[0]) / 3.0
        cy = (v0[1] + v1[1] + v2[1]) / 3.0
        cz = (v0[2] + v1[2] + v2[2]) / 3.0
        e1 = (tri.v1[0] - tri.v0[0], tri.v1[1] - tri.v0[1], tri.v1[2] - tri.v0[2])
        e2 = (tri.v2[0] - tri.v0[0], tri.v2[1] - tri.v0[1], tri.v2[2] - tri.v0[2])
        fn = _normalize(_cross(e1, e2))
        illum = compute_illumination(
            cx, cy, cz, fn[0], fn[1], fn[2],
            lights_cam, specular, use_diffuse, use_specular,
        )
        flat_color = (cr * illum, cg * illum, cb * illum)

        for y in range(y0, y2 + 1):
            sy = half_h - y
            if sy < 0 or sy >= height:
                continue
            idx = y - y0
            xl = int(round(x_left[idx]))
            xr = int(round(x_right[idx]))
            if xl > xr:
                continue
            iz_seg = interpolate(xl, iz_left[idx], xr, iz_right[idx])
            depth_row = depth_buffer[sy]
            for x in range(xl, xr + 1):
                sx = half_w + x
                if 0 <= sx < width:
                    inv_z = iz_seg[x - xl]
                    if inv_z > depth_row[sx]:
                        canvas.put_pixel(x, y, flat_color)
                        depth_row[sx] = inv_z
        return

    if shading_mode == "Gouraud":
        # 세 정점에서 조명 세기를 계산한 뒤 선형 보간
        h0 = compute_illumination(
            v0[0], v0[1], v0[2], n0[0], n0[1], n0[2],
            lights_cam, specular, use_diffuse, use_specular,
        )
        h1 = compute_illumination(
            v1[0], v1[1], v1[2], n1[0], n1[1], n1[2],
            lights_cam, specular, use_diffuse, use_specular,
        )
        h2 = compute_illumination(
            v2[0], v2[1], v2[2], n2[0], n2[1], n2[2],
            lights_cam, specular, use_diffuse, use_specular,
        )
        h02, h012 = edge_interpolate(y0, h0, y1, h1, y2, h2)
        h_left, h_right = (h02, h012) if left_is_02 else (h012, h02)

        for y in range(y0, y2 + 1):
            sy = half_h - y
            if sy < 0 or sy >= height:
                continue
            idx = y - y0
            xl = int(round(x_left[idx]))
            xr = int(round(x_right[idx]))
            if xl > xr:
                continue
            iz_seg = interpolate(xl, iz_left[idx], xr, iz_right[idx])
            h_seg = interpolate(xl, h_left[idx], xr, h_right[idx])
            depth_row = depth_buffer[sy]
            for x in range(xl, xr + 1):
                sx = half_w + x
                if 0 <= sx < width:
                    k = x - xl
                    inv_z = iz_seg[k]
                    if inv_z > depth_row[sx]:
                        h = h_seg[k]
                        canvas.put_pixel(x, y, (cr * h, cg * h, cb * h))
                        depth_row[sx] = inv_z
        return

    # Phong 셰이딩: 법선 성분을 픽셀마다 보간하고 3D 좌표를 역투영해 조명 계산
    nx02, nx012 = edge_interpolate(y0, n0[0], y1, n1[0], y2, n2[0])
    ny02, ny012 = edge_interpolate(y0, n0[1], y1, n1[1], y2, n2[1])
    nz02, nz012 = edge_interpolate(y0, n0[2], y1, n1[2], y2, n2[2])

    nx_left, nx_right = (nx02, nx012) if left_is_02 else (nx012, nx02)
    ny_left, ny_right = (ny02, ny012) if left_is_02 else (ny012, ny02)
    nz_left, nz_right = (nz02, nz012) if left_is_02 else (nz012, nz02)

    inv_scale_x = VIEWPORT_SIZE / (width * PROJECTION_PLANE_Z)
    inv_scale_y = VIEWPORT_SIZE / (height * PROJECTION_PLANE_Z)

    for y in range(y0, y2 + 1):
        sy = half_h - y
        if sy < 0 or sy >= height:
            continue
        idx = y - y0
        xl = int(round(x_left[idx]))
        xr = int(round(x_right[idx]))
        if xl > xr:
            continue

        iz_seg = interpolate(xl, iz_left[idx], xr, iz_right[idx])
        nx_seg = interpolate(xl, nx_left[idx], xr, nx_right[idx])
        ny_seg = interpolate(xl, ny_left[idx], xr, ny_right[idx])
        nz_seg = interpolate(xl, nz_left[idx], xr, nz_right[idx])
        depth_row = depth_buffer[sy]

        for x in range(xl, xr + 1):
            sx = half_w + x
            if 0 <= sx < width:
                k = x - xl
                inv_z = iz_seg[k]
                if inv_z > depth_row[sx]:
                    # 1/z 값으로 카메라 공간의 3D 점 P = (px, py, pz) 복원
                    pz = 1.0 / inv_z
                    px = x * inv_scale_x * pz
                    py = y * inv_scale_y * pz
                    nx, ny, nz = nx_seg[k], ny_seg[k], nz_seg[k]
                    n_len = math.sqrt(nx * nx + ny * ny + nz * nz)
                    if n_len > 1e-12:
                        inv_n = 1.0 / n_len
                        nx *= inv_n
                        ny *= inv_n
                        nz *= inv_n
                    illum = compute_illumination(
                        px, py, pz, nx, ny, nz,
                        lights_cam, specular, use_diffuse, use_specular,
                    )
                    canvas.put_pixel(x, y, (cr * illum, cg * illum, cb * illum))
                    depth_row[sx] = inv_z


# ---------------------------------------------------------------------------
# 장면 정의 (정육면체 2개 + 초록색 구 1개 + 3종 광원)
# ---------------------------------------------------------------------------

CUBE_MODEL = make_cube_model()
SPHERE_MODEL = make_sphere_model(divs=15, color=GREEN)
CLIPPING_PLANES = make_clipping_planes()

SCENE_INSTANCES = (
    Instance(model=CUBE_MODEL, position=(-1.5, 0.0, 7.0), rotation_y_deg=0.0, scale=0.75, specular=50.0),
    Instance(model=CUBE_MODEL, position=(1.25, 2.5, 7.5), rotation_y_deg=195.0, scale=1.0, specular=50.0),
    Instance(model=SPHERE_MODEL, position=(1.75, -0.5, 7.0), rotation_y_deg=0.0, scale=1.5, specular=50.0),
)

WORLD_LIGHTS = (
    Light(kind="ambient", intensity=0.2),
    Light(kind="directional", intensity=0.2, vector=(1.0, 0.5, -1.0)),
    Light(kind="point", intensity=0.6, vector=(-3.0, 2.0, -2.0)),
)


def transform_lights_to_camera(
    lights: tuple[Light, ...],
    m_camera: np.ndarray,
    cam_rot_inv: np.ndarray,
) -> list[Light]:
    """월드 공간 광원을 카메라 공간으로 변환합니다."""
    transformed: list[Light] = []
    for light in lights:
        if light.kind == "ambient":
            transformed.append(light)
        elif light.kind == "directional":
            v = cam_rot_inv @ np.array(light.vector, dtype=np.float64)
            transformed.append(Light("directional", light.intensity, (float(v[0]), float(v[1]), float(v[2]))))
        else:
            p = m_camera @ np.array([*light.vector, 1.0], dtype=np.float64)
            transformed.append(Light("point", light.intensity, (float(p[0]), float(p[1]), float(p[2]))))
    return transformed


def render_scene(canvas: Canvas, params: dict[str, Any]) -> None:
    shading_mode = str(params["shading_mode"])
    use_diffuse = bool(params["use_diffuse"])
    use_specular = bool(params["use_specular"])
    cam_yaw = float(params["cam_yaw"])

    depth_buffer = [[0.0] * canvas.width for _ in range(canvas.height)]
    m_camera = make_camera_matrix((-3.0, 1.0, 2.0), cam_yaw)
    cam_rot_inv = make_oy_rotation_matrix(cam_yaw).T[:3, :3]
    lights_cam = transform_lights_to_camera(WORLD_LIGHTS, m_camera, cam_rot_inv)

    for instance in SCENE_INSTANCES:
        m_total = m_camera @ make_model_matrix(instance)
        normal_rot = cam_rot_inv @ make_oy_rotation_matrix(instance.rotation_y_deg)[:3, :3]
        clipped_tris = transform_and_clip_instance(instance, m_total, normal_rot, CLIPPING_PLANES)
        for tri in clipped_tris:
            if not is_front_facing(tri.v0, tri.v1, tri.v2):
                continue
            render_shaded_triangle(
                canvas,
                depth_buffer,
                tri,
                lights_cam,
                instance.specular,
                shading_mode,
                use_diffuse,
                use_specular,
            )


CONTROLS: dict[str, dict[str, Any]] = {
    "shading_mode": {
        "type": "dropdown",
        "label": "셰이딩 모드",
        "options": ["Flat", "Gouraud", "Phong"],
        "default": "Phong",
    },
    "use_diffuse": {
        "type": "checkbox",
        "label": "확산 반사 (Diffuse)",
        "default": True,
    },
    "use_specular": {
        "type": "checkbox",
        "label": "경면 반사 (Specular)",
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
        title="13장: 셰이딩 — Flat · Gouraud · Phong (Shading)",
        render_fn=render_scene,
        width=360,
        height=360,
        controls=CONTROLS,
    )


if __name__ == "__main__":
    main()
