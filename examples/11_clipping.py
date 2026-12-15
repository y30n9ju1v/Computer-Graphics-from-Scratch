"""11장: 클리핑 — 경계 구(Bounding Sphere) 및 5개 절두체 평면 삼각형 클리핑.

카메라 공간(camera space)에서 근평면(near), 왼쪽(left), 오른쪽(right),
아래쪽(bottom), 위쪽(top)의 다섯 클리핑 평면으로 정의된 절두체(frustum)에 대해
장면을 클리핑합니다.

1단계: 인스턴스의 경계 구(bounding sphere)로 전체 채택·폐기 판정
2단계: 경계 구가 평면과 교차하는 경우 삼각형 단위로 정점 분류 및 분할

카메라 X/Y/Z 및 요(Yaw) 슬라이더로 정육면체들을 절두체 경계 안팎으로 자유롭게
움직여도 원근 투영 오류나 크래시 없이 깔끔하게 잘리는 모습을 확인할 수 있습니다.

실행 예시:
    uv run python examples/11_clipping.py
    uv run python examples/11_clipping.py --save /tmp/clipping.png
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
    """법선 벡터 N(단위 벡터)과 상수 D로 표현된 클리핑 평면 (<N, P> + D = 0)."""

    normal: Vec3
    d: float


@dataclass(frozen=True)
class Triangle:
    """정점 인덱스 세 개와 색상으로 이루어진 모델 삼각형."""

    v0: int
    v1: int
    v2: int
    color: tuple[int, int, int]


@dataclass(frozen=True)
class ClippedTriangle:
    """클리핑 과정에서 생성된 3D 정점 좌표 직접 보유 삼각형."""

    v0: Vec3
    v1: Vec3
    v2: Vec3
    color: tuple[int, int, int]


@dataclass(frozen=True)
class Model:
    """모델 공간 정점, 삼각형, 경계 구 정보를 담는 3D 모델."""

    name: str
    vertices: tuple[Vec3, ...]
    triangles: tuple[Triangle, ...]
    bounds_center: Vec3
    bounds_radius: float


@dataclass(frozen=True)
class Instance:
    """장면에 배치된 모델 인스턴스."""

    model: Model
    position: Vec3
    rotation_y_deg: float = 0.0
    scale: float = 1.0


def make_cube_model() -> Model:
    """표준 정육면체 모델과 경계 구(중심 원점, 반지름 sqrt(3))를 생성합니다."""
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
    """뷰포트 크기와 투영 평면 거리에 맞는 5개의 클리핑 평면을 생성합니다.

    시야각(FOV)이 90도일 때 좌·우·상·하 평면의 법선 성분은 +-1/sqrt(2)가 됩니다.
    """
    s = 1.0 / math.sqrt(2.0)
    return (
        Plane((0.0, 0.0, 1.0), -PROJECTION_PLANE_Z),  # 근평면(near): Z = d
        Plane((s, 0.0, s), 0.0),                      # 왼쪽(left)
        Plane((-s, 0.0, s), 0.0),                     # 오른쪽(right)
        Plane((0.0, s, s), 0.0),                      # 아래쪽(bottom)
        Plane((0.0, -s, s), 0.0),                     # 위쪽(top)
    )


# ---------------------------------------------------------------------------
# 4x4 동차 변환 행렬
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
# 11장 클리핑 알고리즘
# ---------------------------------------------------------------------------

def signed_distance(plane: Plane, point: Vec3) -> float:
    """평면에서 점까지의 부호 있는 거리 <N, P> + D 를 계산합니다."""
    nx, ny, nz = plane.normal
    return nx * point[0] + ny * point[1] + nz * point[2] + plane.d


def intersect_segment_plane(a: Vec3, b: Vec3, plane: Plane) -> Vec3:
    """선분 AB와 클리핑 평면의 교점 Q = A + t(B - A) 를 계산합니다."""
    nx, ny, nz = plane.normal
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    dz = b[2] - a[2]
    denom = nx * dx + ny * dy + nz * dz
    if abs(denom) < 1e-12:
        return a
    t = (-plane.d - (nx * a[0] + ny * a[1] + nz * a[2])) / denom
    return (a[0] + t * dx, a[1] + t * dy, a[2] + t * dz)


def clip_triangle(tri: ClippedTriangle, plane: Plane) -> list[ClippedTriangle]:
    """단일 클리핑 평면에 대해 삼각형을 채택·폐기·분할합니다.

    새로 생성되는 삼각형도 원래의 정점 감기 순서(winding order)를 유지합니다.
    """
    v0, v1, v2 = tri.v0, tri.v1, tri.v2
    d0 = signed_distance(plane, v0)
    d1 = signed_distance(plane, v1)
    d2 = signed_distance(plane, v2)

    in0 = d0 >= 0.0
    in1 = d1 >= 0.0
    in2 = d2 >= 0.0
    inside_count = int(in0) + int(in1) + int(in2)

    if inside_count == 3:
        return [tri]
    if inside_count == 0:
        return []

    if inside_count == 1:
        # 한 정점만 내부: 내부 정점이 첫 번째가 되도록 순환 정렬해 감기 순서 보존
        if in0:
            a, b, c = v0, v1, v2
        elif in1:
            a, b, c = v1, v2, v0
        else:
            a, b, c = v2, v0, v1
        b_prime = intersect_segment_plane(a, b, plane)
        c_prime = intersect_segment_plane(a, c, plane)
        return [ClippedTriangle(a, b_prime, c_prime, tri.color)]

    # 두 정점이 내부: 외부 정점이 세 번째(c)가 되도록 순환 정렬해 감기 순서 보존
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


def clip_triangles_against_plane(
    triangles: list[ClippedTriangle],
    plane: Plane,
) -> list[ClippedTriangle]:
    """삼각형 리스트 전체를 하나의 클리핑 평면에 대해 클리핑합니다."""
    result: list[ClippedTriangle] = []
    for tri in triangles:
        result.extend(clip_triangle(tri, plane))
    return result


def transform_and_clip_instance(
    instance: Instance,
    transform: np.ndarray,
    planes: tuple[Plane, ...],
) -> list[ClippedTriangle]:
    """인스턴스를 카메라 공간으로 변환한 뒤 경계 구와 삼각형 클리핑을 수행합니다."""
    model = instance.model
    cx, cy, cz = model.bounds_center
    center_h = transform @ np.array([cx, cy, cz, 1.0], dtype=np.float64)
    center_cam: Vec3 = (float(center_h[0]), float(center_h[1]), float(center_h[2]))
    radius = model.bounds_radius * instance.scale

    # 1단계: 경계 구로 완전 폐기 여부 먼저 판별
    intersecting_planes: list[Plane] = []
    for plane in planes:
        dist = signed_distance(plane, center_cam)
        if dist < -radius:
            return []  # 평면 완전히 뒤쪽 → 인스턴스 전체 폐기
        if dist <= radius:
            intersecting_planes.append(plane)

    # 모델 정점을 카메라 공간으로 변환
    cam_verts: list[Vec3] = []
    for vx, vy, vz in model.vertices:
        v_h = transform @ np.array([vx, vy, vz, 1.0], dtype=np.float64)
        cam_verts.append((float(v_h[0]), float(v_h[1]), float(v_h[2])))

    triangles = [
        ClippedTriangle(cam_verts[t.v0], cam_verts[t.v1], cam_verts[t.v2], t.color)
        for t in model.triangles
    ]

    # 2단계: 경계 구와 교차하는 평면에 대해서만 삼각형 단위 클리핑 수행
    for plane in intersecting_planes:
        triangles = clip_triangles_against_plane(triangles, plane)
        if not triangles:
            break

    return triangles


# ---------------------------------------------------------------------------
# 투영 및 와이어프레임 렌더링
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


def draw_line(
    canvas: Canvas,
    p0: tuple[float, float],
    p1: tuple[float, float],
    color: tuple[int, int, int],
) -> None:
    x0, y0 = p0
    x1, y1 = p1
    if abs(x1 - x0) > abs(y1 - y0):
        if x0 > x1:
            x0, y0, x1, y1 = x1, y1, x0, y0
        ix0, ix1 = int(round(x0)), int(round(x1))
        ys = interpolate(ix0, y0, ix1, y1)
        for x in range(ix0, ix1 + 1):
            canvas.put_pixel(x, ys[x - ix0], color)
    else:
        if y0 > y1:
            x0, y0, x1, y1 = x1, y1, x0, y0
        iy0, iy1 = int(round(y0)), int(round(y1))
        xs = interpolate(iy0, x0, iy1, x1)
        for y in range(iy0, iy1 + 1):
            canvas.put_pixel(xs[y - iy0], y, color)


def draw_wireframe_triangle(
    canvas: Canvas,
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    color: tuple[int, int, int],
) -> None:
    draw_line(canvas, p0, p1, color)
    draw_line(canvas, p1, p2, color)
    draw_line(canvas, p2, p0, color)


def project_vertex(canvas: Canvas, v: Vec3) -> tuple[float, float]:
    vx = v[0] * PROJECTION_PLANE_Z / v[2]
    vy = v[1] * PROJECTION_PLANE_Z / v[2]
    return (vx * canvas.width / VIEWPORT_SIZE, vy * canvas.height / VIEWPORT_SIZE)


# ---------------------------------------------------------------------------
# 장면 정의 (세 번째 정육면체는 카메라 뒤쪽/경계 테스트용)
# ---------------------------------------------------------------------------

CUBE_MODEL = make_cube_model()
CLIPPING_PLANES = make_clipping_planes()

SCENE_INSTANCES = (
    Instance(model=CUBE_MODEL, position=(-1.5, 0.0, 7.0), rotation_y_deg=0.0, scale=0.75),
    Instance(model=CUBE_MODEL, position=(1.25, 2.5, 7.5), rotation_y_deg=195.0, scale=1.0),
    # 오른쪽 절두체 경계에 일부 걸치는 정육면체(클리핑 효과를 바로 확인 가능)
    Instance(model=CUBE_MODEL, position=(2.2, -1.0, 5.0), rotation_y_deg=25.0, scale=1.0),
    # 카메라 뒤쪽에 놓인 정육면체(경계 구 단계에서 완전히 폐기됨)
    Instance(model=CUBE_MODEL, position=(0.0, 0.0, -10.0), rotation_y_deg=0.0, scale=1.0),
)


def render_scene(canvas: Canvas, params: dict[str, Any]) -> None:
    cam_pos: Vec3 = (float(params["cam_x"]), float(params["cam_y"]), float(params["cam_z"]))
    cam_yaw = float(params["cam_yaw"])
    m_camera = make_camera_matrix(cam_pos, cam_yaw)

    for instance in SCENE_INSTANCES:
        m_total = m_camera @ make_model_matrix(instance)
        clipped_tris = transform_and_clip_instance(instance, m_total, CLIPPING_PLANES)
        for tri in clipped_tris:
            p0 = project_vertex(canvas, tri.v0)
            p1 = project_vertex(canvas, tri.v1)
            p2 = project_vertex(canvas, tri.v2)
            draw_wireframe_triangle(canvas, p0, p1, p2, tri.color)


CONTROLS: dict[str, dict[str, Any]] = {
    "cam_x": {"type": "slider", "label": "카메라 X", "min": -6.0, "max": 6.0, "step": 0.25, "default": -3.0},
    "cam_y": {"type": "slider", "label": "카메라 Y", "min": -4.0, "max": 5.0, "step": 0.25, "default": 1.0},
    "cam_z": {"type": "slider", "label": "카메라 Z", "min": -4.0, "max": 10.0, "step": 0.25, "default": 2.0},
    "cam_yaw": {"type": "slider", "label": "카메라 요(Yaw, 도)", "min": -90, "max": 90, "step": 1, "default": -30},
}


def main() -> None:
    run_viewer(
        title="11장: 클리핑 (Clipping)",
        render_fn=render_scene,
        width=400,
        height=400,
        controls=CONTROLS,
    )


if __name__ == "__main__":
    main()
