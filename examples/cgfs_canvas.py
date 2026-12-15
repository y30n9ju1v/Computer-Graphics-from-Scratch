"""『밑바닥부터 만드는 컴퓨터 그래픽스』 공통 캔버스(canvas) 및 Viser 뷰어 모듈.

이 모듈은 책 전체의 레이트레이서(raytracer)와 래스터라이저(rasterizer) 예제가
공통으로 사용하는 픽셀 버퍼 기반 캔버스(`Canvas`)와, 실시간 매개변수 조절 및
3D 장면(scene) 시각화를 지원하는 Viser 웹 뷰어(`run_viewer`)를 제공합니다.

캔버스 좌표계는 책의 정의를 그대로 따릅니다.
- 원점 `(0, 0)`은 캔버스 정중앙입니다.
- `x` 축은 오른쪽이 양수(`[-width/2, width/2)`),
- `y` 축은 위쪽이 양수(`[-height/2, height/2)`)입니다.
"""

from __future__ import annotations

import argparse
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image


ColorLike = Sequence[int | float] | np.ndarray


def _clamp_rgb(color: ColorLike) -> tuple[int, int, int]:
    """RGB 색 성분을 `[0, 255]` 범위의 정수로 클램핑(clamping)합니다."""
    r, g, b = color[0], color[1], color[2]
    ri = 0 if r < 0 else (255 if r > 255 else int(round(float(r))))
    gi = 0 if g < 0 else (255 if g > 255 else int(round(float(g))))
    bi = 0 if b < 0 else (255 if b > 255 else int(round(float(b))))
    return (ri, gi, bi)


class Canvas:
    """책의 `PutPixel(x, y, color)` 인터페이스를 구현하는 2D 픽셀 캔버스.

    내부적으로 `(height, width, 3)` 형태의 `uint8` NumPy 배열(`self.buffer`)을
    유지하며, 중앙 원점·`+y` 상향 좌표계를 화면 버퍼 좌표계(좌상단 원점·`+y` 하향)로
    자동 변환합니다.

    Args:
        width: 캔버스 가로 픽셀 수.
        height: 캔버스 세로 픽셀 수.
        bg_color: 배경색 `(R, G, B)` 튜플. 기본값은 흰색 `(255, 255, 255)`.
    """

    def __init__(
        self,
        width: int = 400,
        height: int = 400,
        bg_color: ColorLike = (255, 255, 255),
    ) -> None:
        self.width: int = int(width)
        self.height: int = int(height)
        self._half_w: int = self.width // 2
        self._half_h: int = self.height // 2
        self.bg_color: tuple[int, int, int] = _clamp_rgb(bg_color)
        self.buffer: np.ndarray = np.empty((self.height, self.width, 3), dtype=np.uint8)
        self.clear()

    def put_pixel(self, x: int | float, y: int | float, color: ColorLike) -> None:
        """중앙 원점 좌표 `(x, y)`에 색 `color`를 찍습니다.

        책의 좌표 변환 공식:
            `sx = width // 2 + round(x)`
            `sy = height // 2 - round(y)`

        캔버스 범위를 벗어난 좌표는 안전하게 무시하며, RGB 각 채널은
        `[0, 255]` 범위로 클램핑(clamping)합니다.
        """
        sx = self._half_w + int(round(x))
        sy = self._half_h - int(round(y))
        if 0 <= sx < self.width and 0 <= sy < self.height:
            r, g, b = color[0], color[1], color[2]
            ri = 0 if r < 0 else (255 if r > 255 else int(round(float(r))))
            gi = 0 if g < 0 else (255 if g > 255 else int(round(float(g))))
            bi = 0 if b < 0 else (255 if b > 255 else int(round(float(b))))
            buf = self.buffer
            buf[sy, sx, 0] = ri
            buf[sy, sx, 1] = gi
            buf[sy, sx, 2] = bi

    def clear(self, color: ColorLike | None = None) -> None:
        """캔버스 전체를 지정한 색(생략 시 `bg_color`)으로 초기화합니다."""
        rgb = self.bg_color if color is None else _clamp_rgb(color)
        self.buffer[:, :, 0] = rgb[0]
        self.buffer[:, :, 1] = rgb[1]
        self.buffer[:, :, 2] = rgb[2]

    def save_png(self, path: str | Path) -> Path:
        """현재 캔버스 버퍼를 PNG 이미지 파일로 저장합니다."""
        out_path = Path(path)
        if out_path.parent and str(out_path.parent) not in ("", "."):
            out_path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(self.buffer, mode="RGB").save(out_path)
        return out_path


def parse_cli_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """예제 스크립트 공통 명령줄 인자를 파싱합니다.

    지원 옵션:
        --save PATH     Viser 서버를 띄우지 않고 PNG로 저장한 뒤 종료합니다.
        --host HOST     Viser 서버 바인딩 호스트 (기본값: 0.0.0.0).
        --port PORT     Viser 서버 포트 (기본값: 8080).
        --width WIDTH   캔버스 가로 해상도 덮어쓰기.
        --height HEIGHT 캔버스 세로 해상도 덮어쓰기.
    """
    parser = argparse.ArgumentParser(
        description="『밑바닥부터 만드는 컴퓨터 그래픽스』 Viser 인터랙티브 예제"
    )
    parser.add_argument(
        "--save",
        type=str,
        default=None,
        metavar="PATH",
        help="Viser 서버를 시작하지 않고 렌더링 결과를 지정한 PNG 파일로 저장한 뒤 종료합니다.",
    )
    parser.add_argument(
        "--host",
        type=str,
        default="0.0.0.0",
        help="Viser 서버 바인딩 호스트 (기본값: 0.0.0.0)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="Viser 서버 포트 번호 (기본값: 8080)",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=None,
        help="캔버스 가로 픽셀 수 덮어쓰기",
    )
    parser.add_argument(
        "--height",
        type=int,
        default=None,
        help="캔버스 세로 픽셀 수 덮어쓰기",
    )
    return parser.parse_args(argv)


def _extract_default_params(controls: dict[str, dict[str, Any]] | None) -> dict[str, Any]:
    """컨트롤 명세 딕셔너리에서 기본 매개변수 딕셔너리를 추출합니다."""
    params: dict[str, Any] = {}
    if not controls:
        return params

    for key, spec in controls.items():
        if "default" in spec:
            params[key] = spec["default"]
        elif "initial_value" in spec:
            params[key] = spec["initial_value"]
        elif "initial" in spec:
            params[key] = spec["initial"]
        elif spec.get("type") == "dropdown" and spec.get("options"):
            params[key] = spec["options"][0]
        elif spec.get("type") == "checkbox":
            params[key] = False
        elif spec.get("type") in ("slider", "number"):
            params[key] = spec.get("min", 0)
        else:
            params[key] = None
    return params


def _add_gui_control(server: Any, key: str, spec: dict[str, Any], default_val: Any) -> Any:
    """컨트롤 명세에 따라 적절한 Viser GUI 위젯을 생성해 반환합니다."""
    ctrl_type = spec.get("type", "slider").lower()
    label = str(spec.get("label", key))

    if ctrl_type == "slider":
        return server.gui.add_slider(
            label=label,
            min=spec.get("min", 0),
            max=spec.get("max", 100),
            step=spec.get("step", 1),
            initial_value=default_val,
        )
    if ctrl_type == "checkbox":
        return server.gui.add_checkbox(
            label=label,
            initial_value=bool(default_val),
        )
    if ctrl_type == "dropdown":
        options = list(spec["options"])
        return server.gui.add_dropdown(
            label=label,
            options=options,
            initial_value=default_val if default_val in options else options[0],
        )
    if ctrl_type == "number":
        return server.gui.add_number(
            label=label,
            initial_value=default_val,
            min=spec.get("min"),
            max=spec.get("max"),
            step=spec.get("step"),
        )
    if ctrl_type == "vector3":
        return server.gui.add_vector3(
            label=label,
            initial_value=tuple(default_val),
            min=spec.get("min"),
            max=spec.get("max"),
            step=spec.get("step"),
        )
    if ctrl_type == "rgb":
        return server.gui.add_rgb(
            label=label,
            initial_value=_clamp_rgb(default_val),
        )
    raise ValueError(f"지원하지 않는 컨트롤 타입입니다: {ctrl_type!r} (키: {key!r})")


def run_viewer(
    title: str,
    render_fn: Callable[[Canvas, dict[str, Any]], None],
    width: int = 400,
    height: int = 400,
    controls: dict[str, dict[str, Any]] | None = None,
    on_3d_scene: Callable[[Any, dict[str, Any]], None] | None = None,
    save_path: str | None = None,
    *,
    bg_color: ColorLike = (255, 255, 255),
    host: str = "0.0.0.0",
    port: int = 8080,
    parse_cli: bool = True,
) -> Canvas:
    """렌더링 함수를 실행해 PNG로 저장하거나 Viser 인터랙티브 웹 뷰어를 엽니다.

    Args:
        title: 예제 제목 (Viser GUI 상단 및 서버 라벨에 표시).
        render_fn: `render_fn(canvas, params)` 형태의 렌더링 콜백.
        width: 캔버스 가로 픽셀 수 (기본값: 400).
        height: 캔버스 세로 픽셀 수 (기본값: 400).
        controls: 실시간 조절 가능한 GUI 컨트롤 명세 딕셔너리.
            예시::

                {
                    "fov": {"type": "slider", "label": "시야각", "min": 30, "max": 120, "step": 1, "default": 60},
                    "shadows": {"type": "checkbox", "label": "그림자 켜기", "default": True},
                    "shading": {"type": "dropdown", "label": "셰이딩", "options": ["flat", "gouraud", "phong"], "default": "phong"},
                }

        on_3d_scene: 선택적 3D 디버그 장면 콜백 `on_3d_scene(server, params)`.
            카메라 절두체(frustum), 광선, 3D 도형 등을 Viser 3D 뷰포트에 그릴 때 사용합니다.
        save_path: 지정하면 Viser 서버를 띄우지 않고 PNG를 저장한 뒤 바로 반환합니다.
            명령줄 `--save <경로>` 인자로도 동일하게 동작합니다.
        bg_color: 캔버스 기본 배경색 `(R, G, B)`.
        host: Viser 서버 호스트 (기본값: `"0.0.0.0"`).
        port: Viser 서버 포트 (기본값: `8080`).
        parse_cli: `save_path`가 주어지지 않았을 때 명령줄 인자(`--save`, `--port` 등)를
            자동으로 파싱할지 여부 (기본값: `True`).

    Returns:
        마지막으로 렌더링된 `Canvas` 인스턴스.
    """
    eff_save_path = save_path
    eff_width = width
    eff_height = height
    eff_host = host
    eff_port = port

    if eff_save_path is None and parse_cli:
        args = parse_cli_args()
        eff_save_path = args.save
        if args.width is not None:
            eff_width = args.width
        if args.height is not None:
            eff_height = args.height
        eff_host = args.host
        eff_port = args.port

    params = _extract_default_params(controls)
    canvas = Canvas(width=eff_width, height=eff_height, bg_color=bg_color)

    # 헤드리스 PNG 저장 모드: Viser 서버를 시작하지 않고 한 번 렌더링 후 종료
    if eff_save_path is not None:
        render_fn(canvas, dict(params))
        saved = canvas.save_png(eff_save_path)
        print(f"[{title}] 이미지를 저장했습니다: {saved} ({eff_width}x{eff_height})")
        return canvas

    # 인터랙티브 Viser 웹 뷰어 모드 (지연 임포트로 --save 모드 속도 최적화)
    import viser

    server = viser.ViserServer(host=eff_host, port=eff_port, label=title)
    server.scene.set_up_direction("+y")

    render_lock = threading.Lock()

    # 초기 프레임 렌더링
    render_fn(canvas, dict(params))

    # GUI 사이드바에 제목과 2D 캔버스 이미지 표시
    server.gui.add_markdown(f"### {title}")
    gui_image = server.gui.add_image(
        canvas.buffer.copy(),
        label=f"캔버스 ({eff_width}×{eff_height})",
        format="png",
    )

    # 3D 장면 콜백이 없으면 3D 뷰포트 중앙에도 캔버스 평면을 띄워 바로 확대/확인 가능하게 함
    scene_image = None
    if on_3d_scene is not None:
        on_3d_scene(server, dict(params))
    else:
        aspect = eff_width / max(eff_height, 1)
        scene_image = server.scene.add_image(
            "/cgfs/canvas",
            canvas.buffer.copy(),
            render_width=2.0 * aspect,
            render_height=2.0,
            format="png",
            position=(0.0, 0.0, 0.0),
        )

    # 컨트롤 위젯 생성 및 업데이트 콜백 연결
    if controls:
        with server.gui.add_folder("매개변수 (Parameters)"):
            for key, spec in controls.items():
                handle = _add_gui_control(server, key, spec, params[key])

                def _make_callback(param_key: str, ctrl_handle: Any) -> Callable[[Any], None]:
                    def _on_update(_event: Any) -> None:
                        with render_lock:
                            params[param_key] = ctrl_handle.value
                            snapshot = dict(params)
                            canvas.clear()
                            render_fn(canvas, snapshot)
                            frame = canvas.buffer.copy()
                            gui_image.image = frame
                            if scene_image is not None:
                                scene_image.image = frame
                            if on_3d_scene is not None:
                                on_3d_scene(server, snapshot)

                    return _on_update

                handle.on_update(_make_callback(key, handle))

    actual_port = server.get_port()
    display_host = "localhost" if eff_host in ("0.0.0.0", "::", "") else eff_host
    print(f"[{title}] Viser 뷰어가 실행 중입니다: http://{display_host}:{actual_port}")
    print("종료하려면 Ctrl+C를 누르세요.")

    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nViser 서버를 종료합니다...")
    finally:
        server.stop()

    return canvas
