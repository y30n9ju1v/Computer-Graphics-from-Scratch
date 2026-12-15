"""14장: 텍스처 — 원근 보정 텍스처 매핑(Perspective-Correct Texture Mapping).

나무 상자 텍스처(`images/crate-texture.jpg`)를 Pillow로 불러와 정육면체 각 면의
삼각형 정점에 UV 좌표를 매핑하고, 1/z 깊이 버퍼·후면 컬링·클리핑·고러드 셰이딩과
함께 렌더링합니다.

체크박스로 원근 보정 보간(`u/z, v/z` 보간 후 `1/z`로 나누기)과 단순 선형 보간
(`u, v` 직접 보간)을 전환하면서 14장 그림 14-3(왜곡 발생)과 그림 14-5(원근 보정)의
차이를 실시간으로 비교할 수 있습니다.

실행 예시:
    uv run python examples/14_textures.py
    uv run python examples/14_textures.py --save /tmp/textures.png
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

_EXAMPLES_DIR = str(Path(__file__).resolve().parent)
if _EXAMPLES_DIR not in sys.path:
    sys.path.insert(0, _EXAMPLES_DIR)

from cgfs_canvas import Canvas, run_viewer

VIEWPORT_SIZE = 1.0
PROJECTION_PLANE_Z = 1.0
TEXTURE_PATH = Path(__file__).resolve().parent.parent / "images" / "crate-texture.jpg"

Vec2 = tuple[float, float]
Vec3 = tuple[float, float, float]


@dataclass(frozen=True)
class Plane:
    normal: Vec3
    d: float


@dataclass(frozen=True)
class Light:
    kind: str
    intensity: float
    vector: Vec3 = (0.0, 0.0, 0.0)


@dataclass(frozen=True)
class Texture:
    """Pillow 이미지에서 로드한 2D 텍셀(texel) 배열."""

    width: int
    height: int
    pixels: list[list[tuple[int, int, int]]]

    @classmethod
    def load(cls, path: Path) -> Texture:
        img = Image.open(path).convert("RGB")
        w, h = img.size
        arr = np.asarray(img, dtype=np.uint8)
        # 내부 픽셀 루프에서 NumPy 스칼라 오버헤드를 줄이기 위해 1회 파이썬 튜플 테이블로 변환
        pixels = [
            [(int(r), int(g), int(b)) for r, g, b in arr[y]]
            for y in range(h)
        ]
        return cls(width=w, height=h, pixels=pixels)

    def get_texel(self, u: float, v: float) -> tuple[int, int, int]:
        """정규화 UV 좌표([0, 1])에 대응하는 최근접 텍셀 RGB를 반환합니다."""
        tx = int(u * (self.width - 1))
        ty = int(v * (self.height - 1))
        if tx < 0:
            tx = 0
        elif tx >= self.width:
            tx = self.width - 1
        if ty < 0:
            ty = 0
        elif ty >= self.height:
            ty = self.height - 1
        return self.pixels[ty][tx]


@dataclass(frozen=True)
class Triangle:
    """정점 인덱스, 면 법선, 그리고 세 정점의 UV 좌표를 갖는 삼각형."""

    v0: int
    v1: int
    v2: int
    normal: Vec3
    uv0: Vec2
    uv1: Vec2
    uv2: Vec2


@dataclass(frozen=True)
class TexturedTriangle:
    """카메라 공간에서 클리핑을 마친 정점·법선·UV 보유 삼각형."""

    v0: Vec3
    v1: Vec3
    v2: Vec3
    normal: Vec3
    uv0: Vec2
    uv1: Vec2
    uv2: Vec2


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


def make_textured_cube_model() -> Model:
    """각 면에 (0,0)-(1,0)-(1,1)-(0,1) UV 좌표를 매핑한 정육면체 모델을 생성합니다."""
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
    uv_tl, uv_tr, uv_br, uv_bl = (0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)
    triangles = (
        # +Z 면
        Triangle(0, 1, 2, (0.0, 0.0, 1.0), uv_tl, uv_tr, uv_br),
        Triangle(0, 2, 3, (0.0, 0.0, 1.0), uv_tl, uv_br, uv_bl),
        # +X 면
        Triangle(4, 0, 3, (1.0, 0.0, 0.0), uv_tl, uv_tr, uv_br),
        Triangle(4, 3, 7, (1.0, 0.0, 0.0), uv_tl, uv_br, uv_bl),
        # -Z 면
        Triangle(5, 4, 7, (0.0, 0.0, -1.0), uv_tl, uv_tr, uv_br),
        Triangle(5, 7, 6, (0.0, 0.0, -1.0), uv_tl, uv_br, uv_bl),
        # -X 면
        Triangle(1, 5, 6, (-1.0, 0.0, 0.0), uv_tl, uv_tr, uv_br),
        Triangle(1, 6, 2, (-1.0, 0.0, 0.0), uv_tl, uv_br, uv_bl),
        # +Y 면
        Triangle(4, 5, 1, (0.0, 1.0, 0.0), uv_tl, uv_tr, uv_br),
        Triangle(4, 1, 0, (0.0, 1.0, 0.0), uv_tl, uv_br, uv_bl),
        # -Y 면
        Triangle(2, 6, 7, (0.0, -1.0, 0.0), uv_tl, uv_tr, uv_br),
        Triangle(2, 7, 3, (0.0, -1.0, 0.0), uv_tl, uv_br, uv_bl),
    )
    return Model(
        name="crate",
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
# UV 좌표를 함께 보간하는 3D 클리핑 및 후면 컬링
# ---------------------------------------------------------------------------

def signed_distance(plane: Plane, point: Vec3) -> float:
    nx, ny, nz = plane.normal
    return nx * point[0] + ny * point[1] + nz * point[2] + plane.d


def intersect_vertex_uv(
    a: Vec3,
    uva: Vec2,
    b: Vec3,
    uvb: Vec2,
    plane: Plane,
) -> tuple[Vec3, Vec2]:
    """변 AB와 클리핑 평면의 교점 및 선형 보간된 UV 좌표를 계산합니다."""
    pnx, pny, pnz = plane.normal
    dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    denom = pnx * dx + pny * dy + pnz * dz
    if abs(denom) < 1e-12:
        return a, uva
    t = (-plane.d - (pnx * a[0] + pny * a[1] + pnz * a[2])) / denom
    pt = (a[0] + t * dx, a[1] + t * dy, a[2] + t * dz)
    uv = (uva[0] + t * (uvb[0] - uva[0]), uva[1] + t * (uvb[1] - uva[1]))
    return pt, uv


def clip_triangle(tri: TexturedTriangle, plane: Plane) -> list[TexturedTriangle]:
    v0, v1, v2 = tri.v0, tri.v1, tri.v2
    uv0, uv1, uv2 = tri.uv0, tri.uv1, tri.uv2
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
            a, uva, b, uvb, c, uvc = v0, uv0, v1, uv1, v2, uv2
        elif in1:
            a, uva, b, uvb, c, uvc = v1, uv1, v2, uv2, v0, uv0
        else:
            a, uva, b, uvb, c, uvc = v2, uv2, v0, uv0, v1, uv1
        bp, uvbp = intersect_vertex_uv(a, uva, b, uvb, plane)
        cp, uvcp = intersect_vertex_uv(a, uva, c, uvc, plane)
        return [TexturedTriangle(a, bp, cp, tri.normal, uva, uvbp, uvcp)]

    if not in2:
        a, uva, b, uvb, c, uvc = v0, uv0, v1, uv1, v2, uv2
    elif not in0:
        a, uva, b, uvb, c, uvc = v1, uv1, v2, uv2, v0, uv0
    else:
        a, uva, b, uvb, c, uvc = v2, uv2, v0, uv0, v1, uv1
    ap, uvap = intersect_vertex_uv(a, uva, c, uvc, plane)
    bp, uvbp = intersect_vertex_uv(b, uvb, c, uvc, plane)
    return [
        TexturedTriangle(a, b, ap, tri.normal, uva, uvb, uvap),
        TexturedTriangle(ap, b, bp, tri.normal, uvap, uvb, uvbp),
    ]


def transform_and_clip_instance(
    instance: Instance,
    m_total: np.ndarray,
    normal_rot: np.ndarray,
    planes: tuple[Plane, ...],
) -> list[TexturedTriangle]:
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

    triangles = [
        TexturedTriangle(
            cam_verts[t.v0],
            cam_verts[t.v1],
            cam_verts[t.v2],
            (
                r00 * t.normal[0] + r01 * t.normal[1] + r02 * t.normal[2],
                r10 * t.normal[0] + r11 * t.normal[1] + r12 * t.normal[2],
                r20 * t.normal[0] + r21 * t.normal[1] + r22 * t.normal[2],
            ),
            t.uv0,
            t.uv1,
            t.uv2,
        )
        for t in model.triangles
    ]

    for plane in intersecting_planes:
        next_tris: list[TexturedTriangle] = []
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
# 조명 및 텍스처 삼각형 래스터화
# ---------------------------------------------------------------------------

def compute_illumination(
    px: float,
    py: float,
    pz: float,
    nx: float,
    ny: float,
    nz: float,
    lights_cam: list[Light],
) -> float:
    """주변광과 확산 반사(diffuse reflection) 기반의 조명 세기를 계산합니다."""
    intensity = 0.0
    for light in lights_cam:
        if light.kind == "ambient":
            intensity += light.intensity
            continue
        if light.kind == "directional":
            lx, ly, lz = light.vector
        else:
            lx = light.vector[0] - px
            ly = light.vector[1] - py
            lz = light.vector[2] - pz
        l_len = math.sqrt(lx * lx + ly * ly + lz * lz)
        if l_len > 1e-12:
            n_dot_l = nx * lx + ny * ly + nz * lz
            if n_dot_l > 0.0:
                intensity += light.intensity * (n_dot_l / l_len)
    return intensity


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


def render_textured_triangle(
    canvas: Canvas,
    depth_buffer: list[list[float]],
    tri: TexturedTriangle,
    texture: Texture,
    lights_cam: list[Light],
    perspective_correct: bool,
) -> None:
    """텍스처가 입혀진 삼각형을 원근 보정 또는 단순 선형 UV 보간으로 래스터화합니다."""
    p0 = project_vertex(canvas, tri.v0)
    p1 = project_vertex(canvas, tri.v1)
    p2 = project_vertex(canvas, tri.v2)

    nx, ny, nz = tri.normal
    h0 = compute_illumination(tri.v0[0], tri.v0[1], tri.v0[2], nx, ny, nz, lights_cam)
    h1 = compute_illumination(tri.v1[0], tri.v1[1], tri.v1[2], nx, ny, nz, lights_cam)
    h2 = compute_illumination(tri.v2[0], tri.v2[1], tri.v2[2], nx, ny, nz, lights_cam)

    iz0 = 1.0 / tri.v0[2]
    iz1 = 1.0 / tri.v1[2]
    iz2 = 1.0 / tri.v2[2]

    # 원근 보정 시 (u/z, v/z)를, 단순 선형 모드 시 (u, v)를 그대로 보간합니다.
    if perspective_correct:
        au0, av0 = tri.uv0[0] * iz0, tri.uv0[1] * iz0
        au1, av1 = tri.uv1[0] * iz1, tri.uv1[1] * iz1
        au2, av2 = tri.uv2[0] * iz2, tri.uv2[1] * iz2
    else:
        au0, av0 = tri.uv0
        au1, av1 = tri.uv1
        au2, av2 = tri.uv2

    verts = [
        (p0[0], p0[1], iz0, h0, au0, av0),
        (p1[0], p1[1], iz1, h1, au1, av1),
        (p2[0], p2[1], iz2, h2, au2, av2),
    ]
    verts.sort(key=lambda item: item[1])
    (x0, y0, iz0, h0, au0, av0), (x1, y1, iz1, h1, au1, av1), (x2, y2, iz2, h2, au2, av2) = verts

    x02, x012 = edge_interpolate(y0, float(x0), y1, float(x1), y2, float(x2))
    iz02, iz012 = edge_interpolate(y0, iz0, y1, iz1, y2, iz2)
    h02, h012 = edge_interpolate(y0, h0, y1, h1, y2, h2)
    u02, u012 = edge_interpolate(y0, au0, y1, au1, y2, au2)
    v02, v012 = edge_interpolate(y0, av0, y1, av1, y2, av2)

    mid = len(x02) // 2
    left_is_02 = x02[mid] < x012[mid]
    x_left, x_right = (x02, x012) if left_is_02 else (x012, x02)
    iz_left, iz_right = (iz02, iz012) if left_is_02 else (iz012, iz02)
    h_left, h_right = (h02, h012) if left_is_02 else (h012, h02)
    u_left, u_right = (u02, u012) if left_is_02 else (u012, u02)
    v_left, v_right = (v02, v012) if left_is_02 else (v012, v02)

    half_w = canvas.width // 2
    half_h = canvas.height // 2
    width = canvas.width
    height = canvas.height
    get_texel = texture.get_texel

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
        u_seg = interpolate(xl, u_left[idx], xr, u_right[idx])
        v_seg = interpolate(xl, v_left[idx], xr, v_right[idx])
        depth_row = depth_buffer[sy]

        for x in range(xl, xr + 1):
            sx = half_w + x
            if 0 <= sx < width:
                k = x - xl
                inv_z = iz_seg[k]
                if inv_z > depth_row[sx]:
                    if perspective_correct:
                        u = u_seg[k] / inv_z
                        v = v_seg[k] / inv_z
                    else:
                        u = u_seg[k]
                        v = v_seg[k]
                    tr, tg, tb = get_texel(u, v)
                    h = h_seg[k]
                    canvas.put_pixel(x, y, (tr * h, tg * h, tb * h))
                    depth_row[sx] = inv_z


# ---------------------------------------------------------------------------
# 장면 정의 (나무 상자 3개: 14장 그림 14-5 구도)
# ---------------------------------------------------------------------------

CRATE_MODEL = make_textured_cube_model()
CLIPPING_PLANES = make_clipping_planes()
CRATE_TEXTURE = Texture.load(TEXTURE_PATH)

SCENE_INSTANCES = (
    Instance(model=CRATE_MODEL, position=(-1.5, 0.0, 7.0), rotation_y_deg=0.0, scale=0.75),
    Instance(model=CRATE_MODEL, position=(1.25, 2.5, 7.5), rotation_y_deg=195.0, scale=1.0),
    Instance(model=CRATE_MODEL, position=(1.75, -0.5, 5.0), rotation_y_deg=15.0, scale=1.0),
)

WORLD_LIGHTS = (
    Light(kind="ambient", intensity=0.25),
    Light(kind="directional", intensity=0.35, vector=(1.0, 0.5, -1.0)),
    Light(kind="point", intensity=0.55, vector=(-3.0, 2.0, -2.0)),
)


def transform_lights_to_camera(
    lights: tuple[Light, ...],
    m_camera: np.ndarray,
    cam_rot_inv: np.ndarray,
) -> list[Light]:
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
    perspective_correct = bool(params["perspective_correct"])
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
            render_textured_triangle(
                canvas,
                depth_buffer,
                tri,
                CRATE_TEXTURE,
                lights_cam,
                perspective_correct,
            )


CONTROLS: dict[str, dict[str, Any]] = {
    "perspective_correct": {
        "type": "checkbox",
        "label": "원근 보정 UV 보간 (u/z, v/z)",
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
        title="14장: 텍스처 매핑 (Textures)",
        render_fn=render_scene,
        width=360,
        height=360,
        controls=CONTROLS,
    )


if __name__ == "__main__":
    main()
