"""10장: 장면 기술과 렌더링 — 동차 변환 행렬과 카메라 변환 (Transforms Demo).

4x4 동차 좌표(homogeneous coordinates) 변환 행렬을 사용해 모델의 크기 조절(scaling),
회전(rotation), 평행 이동(translation)과 카메라의 위치·방향 변환을 하나로 합성하고,
정육면체 인스턴스 두 개를 와이어프레임으로 렌더링합니다.

Viser 3D 뷰포트에는 월드 공간의 정육면체들과 카메라 절두체(frustum)도 함께
시각화하여 카메라 이동·회전과 2D 투영 결과의 관계를 직관적으로 확인할 수 있습니다.

실행 예시:
    uv run python examples/10_transforms.py
    uv run python examples/10_transforms.py --save /tmp/transforms.png
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

# 저장소 루트에서 `uv run python examples/10_transforms.py`로 실행할 때
# 같은 디렉터리의 `cgfs_canvas` 모듈을 안정적으로 불러옵니다.
_EXAMPLES_DIR = str(Path(__file__).resolve().parent)
if _EXAMPLES_DIR not in sys.path:
    sys.path.insert(0, _EXAMPLES_DIR)

from cgfs_canvas import Canvas, run_viewer

# 색상 상수 (RGB)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
YELLOW = (255, 255, 0)
PURPLE = (255, 0, 255)
CYAN = (0, 255, 255)

# 뷰포트(viewport) 및 투영 평면(projection plane) 설정
VIEWPORT_SIZE = 1.0
PROJECTION_PLANE_Z = 1.0


@dataclass(frozen=True)
class Triangle:
    """정점 인덱스 세 개와 색상으로 이루어진 삼각형."""

    v0: int
    v1: int
    v2: int
    color: tuple[int, int, int]


@dataclass(frozen=True)
class Model:
    """모델 공간(model space)의 정점과 삼각형 집합."""

    name: str
    vertices: tuple[tuple[float, float, float], ...]
    triangles: tuple[Triangle, ...]


@dataclass(frozen=True)
class Instance:
    """장면(scene)에 배치된 모델의 인스턴스(instance)."""

    model: Model
    position: tuple[float, float, float]
    rotation_y_deg: float = 0.0
    scale: float = 1.0


def make_cube_model() -> Model:
    """책 10장의 표준 정육면체 모델(중심 원점, 모서리 길이 2)을 생성합니다."""
    vertices = (
        (1.0, 1.0, 1.0),    # 0 (A)
        (-1.0, 1.0, 1.0),   # 1 (B)
        (-1.0, -1.0, 1.0),  # 2 (C)
        (1.0, -1.0, 1.0),   # 3 (D)
        (1.0, 1.0, -1.0),   # 4 (E)
        (-1.0, 1.0, -1.0),  # 5 (F)
        (-1.0, -1.0, -1.0), # 6 (G)
        (1.0, -1.0, -1.0),  # 7 (H)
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
    return Model(name="cube", vertices=vertices, triangles=triangles)


# ---------------------------------------------------------------------------
# 4x4 동차 변환 행렬
# ---------------------------------------------------------------------------

def make_scaling_matrix(scale: float) -> np.ndarray:
    """균일 크기 조절(scaling) 4x4 동차 행렬을 반환합니다."""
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
    """Y축 기준 회전(rotation) 4x4 동차 행렬을 반환합니다."""
    rad = math.radians(degrees)
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)
    return np.array(
        [
            [cos_a, 0.0, -sin_a, 0.0],
            [0.0, 1.0, 0.0, 0.0],
            [sin_a, 0.0, cos_a, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )


def make_translation_matrix(tx: float, ty: float, tz: float) -> np.ndarray:
    """평행 이동(translation) 4x4 동차 행렬을 반환합니다."""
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
    """모델 변환 행렬 M_model = I_T * I_R * I_S 를 계산합니다."""
    m_scale = make_scaling_matrix(instance.scale)
    m_rot = make_oy_rotation_matrix(instance.rotation_y_deg)
    m_trans = make_translation_matrix(*instance.position)
    return m_trans @ m_rot @ m_scale


def make_camera_matrix(
    position: tuple[float, float, float],
    yaw_deg: float,
) -> np.ndarray:
    """카메라 변환 행렬 M_camera = C_R^-1 * C_T^-1 를 계산합니다.

    회전 행렬은 직교 행렬이므로 역행렬이 전치 행렬(transpose)과 같습니다.
    """
    m_rot_inv = make_oy_rotation_matrix(yaw_deg).T
    m_trans_inv = make_translation_matrix(-position[0], -position[1], -position[2])
    return m_rot_inv @ m_trans_inv


# ---------------------------------------------------------------------------
# 선형 보간, 직선 및 와이어프레임 삼각형 래스터화
# ---------------------------------------------------------------------------

def interpolate(i0: int, d0: float, i1: int, d1: float) -> list[float]:
    """정수 구간 [i0, i1]에서 종속 변수 값을 선형 보간(linear interpolation)합니다."""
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
    """두 2D 캔버스 점 사이를 잇는 직선을 그립니다."""
    x0, y0 = p0
    x1, y1 = p1
    dx = x1 - x0
    dy = y1 - y0

    if abs(dx) > abs(dy):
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
    """세 2D 정점으로 이루어진 와이어프레임 삼각형을 그립니다."""
    draw_line(canvas, p0, p1, color)
    draw_line(canvas, p1, p2, color)
    draw_line(canvas, p2, p0, color)


def viewport_to_canvas(canvas: Canvas, vx: float, vy: float) -> tuple[float, float]:
    """뷰포트 좌표를 캔버스 픽셀 좌표로 변환합니다."""
    return (
        vx * canvas.width / VIEWPORT_SIZE,
        vy * canvas.height / VIEWPORT_SIZE,
    )


def project_vertex(canvas: Canvas, v: tuple[float, float, float]) -> tuple[float, float]:
    """카메라 공간의 3D 정점을 원근 투영(perspective projection)해 캔버스 좌표로 변환합니다."""
    return viewport_to_canvas(
        canvas,
        v[0] * PROJECTION_PLANE_Z / v[2],
        v[1] * PROJECTION_PLANE_Z / v[2],
    )


# ---------------------------------------------------------------------------
# 장면 정의 및 렌더링
# ---------------------------------------------------------------------------

CUBE_MODEL = make_cube_model()
SCENE_INSTANCES = (
    Instance(model=CUBE_MODEL, position=(-1.5, 0.0, 7.0), rotation_y_deg=0.0, scale=0.75),
    Instance(model=CUBE_MODEL, position=(1.25, 2.5, 7.5), rotation_y_deg=195.0, scale=1.0),
)


def render_model(canvas: Canvas, model: Model, transform: np.ndarray) -> None:
    """변환 행렬을 적용한 모델을 와이어프레임으로 렌더링합니다."""
    transformed: list[tuple[float, float, float]] = []
    projected: list[tuple[float, float] | None] = []

    for vx, vy, vz in model.vertices:
        v_cam = transform @ np.array([vx, vy, vz, 1.0], dtype=np.float64)
        cam_pt = (float(v_cam[0]), float(v_cam[1]), float(v_cam[2]))
        transformed.append(cam_pt)
        # 아직 11장 클리핑을 도입하기 전이므로 카메라 뒤쪽(z <= 0.1) 정점은 안전하게 건너뜁니다.
        if cam_pt[2] > 0.1:
            projected.append(project_vertex(canvas, cam_pt))
        else:
            projected.append(None)

    for tri in model.triangles:
        p0 = projected[tri.v0]
        p1 = projected[tri.v1]
        p2 = projected[tri.v2]
        if p0 is not None and p1 is not None and p2 is not None:
            draw_wireframe_triangle(canvas, p0, p1, p2, tri.color)


def render_scene(canvas: Canvas, params: dict[str, Any]) -> None:
    """현재 카메라 매개변수로 전체 장면을 렌더링합니다."""
    cam_pos = (float(params["cam_x"]), float(params["cam_y"]), float(params["cam_z"]))
    cam_yaw = float(params["cam_yaw"])
    m_camera = make_camera_matrix(cam_pos, cam_yaw)

    for instance in SCENE_INSTANCES:
        m_model = make_model_matrix(instance)
        m_total = m_camera @ m_model
        render_model(canvas, instance.model, m_total)


def update_3d_scene(server: Any, params: dict[str, Any]) -> None:
    """Viser 3D 뷰포트에 월드 공간 정육면체와 카메라 절두체(frustum)를 시각화합니다."""
    # 1. 월드 공간 정육면체 와이어프레임 선분 생성
    cube_segments: list[list[list[float]]] = []
    cube_colors: list[list[list[int]]] = []
    for instance in SCENE_INSTANCES:
        m_model = make_model_matrix(instance)
        world_verts = [
            (m_model @ np.array([vx, vy, vz, 1.0], dtype=np.float64))[:3]
            for vx, vy, vz in instance.model.vertices
        ]
        for tri in instance.model.triangles:
            c = list(tri.color)
            for a, b in ((tri.v0, tri.v1), (tri.v1, tri.v2), (tri.v2, tri.v0)):
                cube_segments.append([world_verts[a].tolist(), world_verts[b].tolist()])
                cube_colors.append([c, c])

    server.scene.add_line_segments(
        "/cgfs/cubes",
        points=np.asarray(cube_segments, dtype=np.float32),
        colors=np.asarray(cube_colors, dtype=np.uint8),
        line_width=2.0,
    )

    # 2. 카메라 위치 및 절두체(frustum) 시각화
    cam_pos = np.array(
        [float(params["cam_x"]), float(params["cam_y"]), float(params["cam_z"])],
        dtype=np.float64,
    )
    m_cam_world = make_translation_matrix(*cam_pos) @ make_oy_rotation_matrix(
        float(params["cam_yaw"])
    )

    half = VIEWPORT_SIZE / 2.0
    near_z = PROJECTION_PLANE_Z
    far_z = 9.0
    far_half = half * (far_z / near_z)

    def _to_world(pt: tuple[float, float, float]) -> list[float]:
        w = m_cam_world @ np.array([pt[0], pt[1], pt[2], 1.0], dtype=np.float64)
        return [float(w[0]), float(w[1]), float(w[2])]

    origin_w = _to_world((0.0, 0.0, 0.0))
    near_corners = [
        _to_world((-half, -half, near_z)),
        _to_world((half, -half, near_z)),
        _to_world((half, half, near_z)),
        _to_world((-half, half, near_z)),
    ]
    far_corners = [
        _to_world((-far_half, -far_half, far_z)),
        _to_world((far_half, -far_half, far_z)),
        _to_world((far_half, far_half, far_z)),
        _to_world((-far_half, far_half, far_z)),
    ]

    frustum_segments: list[list[list[float]]] = []
    frustum_colors: list[list[list[int]]] = []
    near_color = [30, 144, 255]
    ray_color = [120, 120, 120]

    for i in range(4):
        j = (i + 1) % 4
        # 근평면(뷰포트) 사각형
        frustum_segments.append([near_corners[i], near_corners[j]])
        frustum_colors.append([near_color, near_color])
        # 원평면 사각형
        frustum_segments.append([far_corners[i], far_corners[j]])
        frustum_colors.append([ray_color, ray_color])
        # 카메라 원점에서 네 모서리로 뻗는 절두체 모서리
        frustum_segments.append([origin_w, far_corners[i]])
        frustum_colors.append([ray_color, ray_color])

    server.scene.add_line_segments(
        "/cgfs/camera_frustum",
        points=np.asarray(frustum_segments, dtype=np.float32),
        colors=np.asarray(frustum_colors, dtype=np.uint8),
        line_width=1.5,
    )


CONTROLS: dict[str, dict[str, Any]] = {
    "cam_x": {"type": "slider", "label": "카메라 X", "min": -6.0, "max": 4.0, "step": 0.25, "default": -3.0},
    "cam_y": {"type": "slider", "label": "카메라 Y", "min": -3.0, "max": 5.0, "step": 0.25, "default": 1.0},
    "cam_z": {"type": "slider", "label": "카메라 Z", "min": -4.0, "max": 5.0, "step": 0.25, "default": 2.0},
    "cam_yaw": {"type": "slider", "label": "카메라 요(Yaw, 도)", "min": -60, "max": 60, "step": 1, "default": -30},
}


def main() -> None:
    run_viewer(
        title="10장: 변환 행렬과 카메라 변환 (Transforms)",
        render_fn=render_scene,
        width=400,
        height=400,
        controls=CONTROLS,
        on_3d_scene=update_3d_scene,
    )


if __name__ == "__main__":
    main()
