# 『밑바닥부터 만드는 컴퓨터 그래픽스』 한국어 번역 가이드

이 문서는 Gabriel Gambetta의 *Computer Graphics from Scratch*를 출판 수준의 자연스러운 한국어 AsciiDoc(`.adoc`) 도서로 번역하기 위한 공동 지침입니다. 모든 번역가와 검수자는 문체, 용어, AsciiDoc 문법의 일관성을 유지하기 위해 이 가이드를 따릅니다.

---

## 1. 문체와 어조 (Tone & Register)

- **기본 문체**: 친절하고 명쾌하며 신뢰감을 주는 기술서 **하십시오체(`~합니다`, `~습니다`, `~살펴보겠습니다`)**를 사용합니다.
- **원저자의 호흡 유지**: 원서는 "누구나 고등학교 수학과 기초 프로그래밍만으로 3D 그래픽스 원리를 이해할 수 있다"는 친근하고 유머러스한 입문서입니다. 딱딱한 논문투나 번역투를 피하고, 독자에게 직접 설명하듯 부드럽고 명확하게 풀어씁니다.
- **번역투 지양 원칙**:
  - **불필요한 수동태 제거**: `"is computed by ..."` → `"...로 계산됩니다"` 대신 `"...로 계산합니다"`처럼 능동적으로 씁니다.
  - **대명사 남용 금지**: 영어의 `"we"`, `"you"`, `"it"`을 매번 `"우리는"`, `"당신은"`, `"그것은"`으로 직역하지 않습니다. 문맥상 자연스럽게 생략하거나 `"독자 여러분"`, `"이 값"` 등으로 바꿉니다.
  - **긴 관계절 분리**: 영어의 긴 한 문장을 억지로 한 문장에 우겨 넣지 말고, 한국어 호흡에 맞게 두 문장으로 나누어 가독성을 높입니다.
  - **수학·그래픽스 직관 강조**: 수식이나 기하학적 개념을 설명할 때 기호만 나열하지 않고, 한국어 독자가 직관적으로 그림을 떠올릴 수 있도록 자연스러운 어순으로 정리합니다.
  - **유머와 비유 살리기**: 스위스 풍경과 방충망 비유, 크레용 색 혼합, 모니터에 재채기하는 농담 등 원저자의 재치 있는 표현은 한국어 독자에게도 자연스럽게 읽히도록 의역합니다.
- **외래어·영문 병기 원칙**:
  - 핵심 기술 용어가 **책(또는 해당 장)에서 처음 등장할 때**는 `한글 용어(English term)` 형태로 영문을 괄호 안에 병기합니다. 예: `레이트레이싱(raytracing)`, `뷰포트(viewport)`, `법선 벡터(normal vector)`.
  - 이후에는 통일된 한글 용어만 사용합니다.
  - 한국 개발자들 사이에서 영문 음차가 압도적으로 통용되는 용어는 무리하게 순화하지 않고 정착된 음차를 사용합니다(예: `픽셀`, `캔버스`, `뷰포트`, `셰이더`, `텍스처`, `클리핑`, `컬링`).

---

## 2. 용어집 (Terminology Glossary)

### 2.1 공통 기초 · 캔버스 · 색상

| English | 권장 한국어 표기 | 비고 |
| --- | --- | --- |
| canvas | 캔버스 | 첫 등장 시 `캔버스(canvas)` |
| pixel | 픽셀 | |
| coordinate system | 좌표계 | |
| origin | 원점 | |
| color model | 색 모델 | |
| color space | 색 공간 | |
| color channel | 색 채널 | |
| color depth | 색 깊이 | |
| primary colors | 원색 | |
| subtractive color model | 감산 혼합 모델 / 감법 혼색 모델 | 문맥에 따라 `감법 색 모델(subtractive color model)` |
| additive color model | 가산 혼합 모델 / 가법 혼색 모델 | `가법 색 모델(additive color model)` |
| wavelength | 파장 | |
| clamping | 클램핑 | 첫 등장 시 `클램핑(clamping)` |
| scene | 장면 | 첫 등장 시 `장면(scene)` |
| renderer / rendering | 렌더러 / 렌더링 | |
| world units | 월드 단위 | |

### 2.2 1부: 레이트레이싱 · 조명 · 그림자 · 반사

| English | 권장 한국어 표기 | 비고 |
| --- | --- | --- |
| raytracing / raytracer | 레이트레이싱 / 레이트레이서 | 첫 등장 시 `광선 추적` 의미 병기 가능, 본문은 `레이트레이싱` 통일 |
| ray | 광선 | `레이` 대신 `광선` 권장 |
| camera (position / orientation) | 카메라 (위치 / 방향) | |
| viewport | 뷰포트 | 첫 등장 시 `뷰포트(viewport)` |
| projection plane | 투영 평면 | 첫 등장 시 `투영 평면(projection plane)` |
| field of view (FOV) | 시야각(FOV) | |
| parametric equation | 매개변수 방정식 | |
| sphere | 구 | |
| primitive (geometric primitive) | 기본 도형(프리미티브) | 이후 `기본 도형` 또는 `프리미티브` |
| intersection | 교차 / 교점 | 맥락에 따라 `교차 판정`, `교점` |
| quadratic equation | 이차방정식 | |
| discriminant | 판별식 | |
| light source | 광원 | |
| point light | 점광원 | 첫 등장 시 `점광원(point light)` |
| directional light | 방향성 광원 | 첫 등장 시 `방향성 광원(directional light)` |
| ambient light | 주변광 | 첫 등장 시 `주변광(ambient light)` |
| intensity | 세기 / 광도 | 본문에서는 `세기(intensity)` 권장 |
| surface normal / normal vector | 표면 법선 / 법선 벡터 | 첫 등장 시 `법선(normal)` |
| diffuse reflection | 난반사 / 확산 반사 | 첫 등장 시 `확산 반사(diffuse reflection)` 또는 `난반사`로 통일 (권장: `확산 반사(diffuse reflection)`) |
| specular reflection | 정반사 / 경면 반사 | 권장: `경면 반사(specular reflection)` |
| specular exponent / shininess | 경면 지수 / 광택도 | 첫 등장 시 `경면 지수(specular exponent)` |
| matte / shiny | 무광 / 유광 | |
| shadow | 그림자 | |
| shadow acne / self-intersection | 자기 교차(self-intersection) | 부동소수점 오차 설명 시 `엡실론(epsilon)`과 함께 명확히 설명 |
| reflection / reflective | 반사 / 반사성 | |
| recursion depth | 재귀 깊이 | |
| transparency / refraction | 투명도 / 굴절 | |
| index of refraction | 굴절률 | |
| Snell's law | 스넬의 법칙 | |
| constructive solid geometry (CSG) | CSG(Constructive Solid Geometry) | 첫 등장 시 설명 병기 |
| bounding volume / bounding sphere | 경계 볼륨 / 경계 구 | |
| supersampling / antialiasing | 슈퍼샘플링 / 안티앨리어싱 | |
| subsampling | 서브샘플링 | |
| parallelization | 병렬화 | |

### 2.3 2부: 래스터화 · 기하 · 변환 · 클리핑 · 은면 제거

| English | 권장 한국어 표기 | 비고 |
| --- | --- | --- |
| rasterization / rasterizer | 래스터화 / 래스터라이저 | |
| wireframe | 와이어프레임 | |
| slope | 기울기 | |
| linear interpolation | 선형 보간 | 첫 등장 시 `선형 보간(linear interpolation)` |
| interpolate | 보간하다 | |
| vertex / vertices | 정점 / 정점들 | 첫 등장 시 `정점(vertex)` |
| edge | 변 | 삼각형의 변(edge) |
| triangle | 삼각형 | |
| scanline / horizontal segment | 수평 선분 / 스캔라인 | 원문 표현(`horizontal segment`)에 맞춰 `수평 선분` |
| perspective projection | 원근 투영 | 첫 등장 시 `원근 투영(perspective projection)` |
| orthographic projection | 직교 투영 | |
| foreshortening | 원근 축소 | |
| model / instance | 모델 / 인스턴스 | 첫 등장 시 `모델(model)`, `인스턴스(instance)` |
| transform / transformation | 변환 | |
| translation | 평행 이동 | |
| rotation | 회전 | |
| scaling | 크기 조절 / 스케일링 | |
| homogeneous coordinates | 동차 좌표 | 첫 등장 시 `동차 좌표(homogeneous coordinates)` |
| model space / world space / camera space | 모델 공간 / 월드 공간 / 카메라 공간 | |
| clipping | 클리핑 | 첫 등장 시 `클리핑(clipping)` |
| clipping volume / frustum | 클리핑 볼륨 / 절두체(frustum) | |
| clipping plane | 클리핑 평면 | |
| near plane | 근평면(near plane) | |
| hidden surface removal | 은면 제거 | 첫 등장 시 `은면 제거(hidden surface removal)` |
| painter's algorithm | 화가 알고리즘 | |
| depth buffer / z-buffer | 깊이 버퍼(depth buffer) / Z-버퍼 | |
| depth buffering | 깊이 버퍼링 | |
| backface culling | 후면 컬링(backface culling) | 첫 등장 시 영문 병기 |
| winding order (clockwise / counterclockwise) | 정점 감기 순서 (시계 방향 / 반시계 방향) | |
| overdraw | 오버드로 | |

### 2.4 셰이딩 · 텍스처 · 확장 · 선형대수

| English | 권장 한국어 표기 | 비고 |
| --- | --- | --- |
| shading | 셰이딩 | 첫 등장 시 `셰이딩(shading)` |
| flat shading | 플랫 셰이딩 | |
| Gouraud shading | 고러드 셰이딩 | (또는 구로 셰이딩; 책 전체에서 `고러드 셰이딩(Gouraud shading)`으로 통일) |
| Phong shading | 퐁 셰이딩 | |
| illumination model | 조명 모델 | |
| texture / texture mapping | 텍스처 / 텍스처 매핑 | |
| texel | 텍셀 | 첫 등장 시 `텍셀(texel)` |
| UV coordinates | UV 좌표 | |
| perspective-correct interpolation | 원근 보정 보간 | |
| nearest-neighbor filtering | 최근접 이웃 필터링 | |
| bilinear filtering | 이중 선형 필터링 | |
| mipmapping / mipmap | 밉매핑 / 밉맵 | |
| normal mapping / bump mapping | 노멀 매핑 / 범프 매핑 | |
| environment mapping | 환경 매핑 | |
| shadow mapping | 섀도 매핑 | |
| GPU / shader | GPU / 셰이더 | |
| vector / scalar | 벡터 / 스칼라 | |
| scalar multiplication | 스칼라 배 | |
| magnitude / length | 크기 / 길이 | |
| unit vector / normalize | 단위 벡터 / 정규화하다 | |
| dot product | 내적 | 첫 등장 시 `내적(dot product)` |
| cross product | 외적 | 첫 등장 시 `외적(cross product)` |
| matrix / identity matrix / transpose / inverse | 행렬 / 단위 행렬 / 전치 행렬 / 역행렬 | |

---

## 3. 파일 구성 및 챕터 앵커 규칙

모든 챕터 파일은 프로젝트 루트 디렉터리에 위치하며, 마스터 파일 `index.adoc`에서 `include::`로 포함됩니다.
교차 참조(`<<...>>`)가 장 사이에서 끊어지지 않도록 아래 **표준 앵커 ID**를 반드시 각 챕터 제목 바로 위에 선언합니다.

| 원본 HTML (`source/`) | 대상 AsciiDoc (루트) | 챕터 앵커 ID | 챕터 헤더 형식 |
| --- | --- | --- | --- |
| `dedication.html` | `00a-dedication.adoc` | `[[dedication]]` | `[dedication]` + `== 헌사` |
| `acknowledgements.html` | `00b-acknowledgements.adoc` | `[[acknowledgements]]` | `[acknowledgments]` + `== 감사의 글` |
| `00-introduction.html` | `00-introduction.adoc` | `[[ch-00-introduction]]` | `[preface]` + `== 들어가며` |
| `01-common-concepts.html` | `01-common-concepts.adoc` | `[[ch-01-common-concepts]]` | `== 기초 개념` |
| `02-basic-raytracing.html` | `02-basic-raytracing.adoc` | `[[ch-02-basic-raytracing]]` | `== 기본 레이트레이싱` |
| `03-light.html` | `03-light.adoc` | `[[ch-03-light]]` | `== 빛` |
| `04-shadows-and-reflections.html` | `04-shadows-and-reflections.adoc` | `[[ch-04-shadows-and-reflections]]` | `== 그림자와 반사` |
| `05-extending-the-raytracer.html` | `05-extending-the-raytracer.adoc` | `[[ch-05-extending-the-raytracer]]` | `== 레이트레이서 확장하기` |
| `06-lines.html` | `06-lines.adoc` | `[[ch-06-lines]]` | `== 직선` |
| `07-filled-triangles.html` | `07-filled-triangles.adoc` | `[[ch-07-filled-triangles]]` | `== 채워진 삼각형` |
| `08-shaded-triangles.html` | `08-shaded-triangles.adoc` | `[[ch-08-shaded-triangles]]` | `== 셰이딩된 삼각형` |
| `09-perspective-projection.html` | `09-perspective-projection.adoc` | `[[ch-09-perspective-projection]]` | `== 원근 투영` |
| `10-describing-and-rendering-a-scene.html` | `10-describing-and-rendering-a-scene.adoc` | `[[ch-10-describing-and-rendering-a-scene]]` | `== 장면 기술과 렌더링` |
| `11-clipping.html` | `11-clipping.adoc` | `[[ch-11-clipping]]` | `== 클리핑` |
| `12-hidden-surface-removal.html` | `12-hidden-surface-removal.adoc` | `[[ch-12-hidden-surface-removal]]` | `== 은면 제거` |
| `13-shading.html` | `13-shading.adoc` | `[[ch-13-shading]]` | `== 셰이딩` |
| `14-textures.html` | `14-textures.adoc` | `[[ch-14-textures]]` | `== 텍스처` |
| `15-extending-the-rasterizer.html` | `15-extending-the-rasterizer.adoc` | `[[ch-15-extending-the-rasterizer]]` | `== 래스터라이저 확장하기` |
| `A0-linear-algebra.html` | `A0-linear-algebra.adoc` | `[[app-linear-algebra]]` | `[appendix]` + `== 선형대수` |
| `afterword.html` | `A1-afterword.adoc` | `[[afterword]]` | `== 마치며` |

> **제외할 HTML 보일러플레이트**: 원본 HTML의 `<div class="nav">`, `<div class="cgfs-buy">`, `<div class="centered">`(이전/다음 페이지 링크), `<div class="cgfs_navbar">`, `<div class="signup">`, `<div class="copyright">`는 번역 대상이 아닙니다. 본문 콘텐츠만 옮깁니다.

---

## 4. AsciiDoc 작성 규칙

### 4.1 섹션 계층 (Heading Levels)

`index.adoc`에서 `:doctype: book`과 파트(`= 1부: ...`)를 사용하므로 각 챕터 파일 내부의 제목 수준은 다음과 같이 맞춥니다.

- 원본 `<h1>` (장 제목) → `== 장 제목`
- 원본 `<h2>` (절 제목) → `=== 절 제목`
- 원본 `<h3>` (소절 제목) → `==== 소절 제목`
- 원본 `<h4>` (세부 제목) → `===== 세부 제목`

### 4.2 수식 (`latexmath` / `[stem]`)

`index.adoc`에 `:stem: latexmath`가 설정되어 있습니다.

- **인라인 수식**: 원본 `<span class="math inline">\(...\)</span>` → `latexmath:[...]`
  - 예: `카메라 위치는 latexmath:[O = (0, 0, 0)]입니다.`
  - **주의 (매우 중요!)**: 인라인 수식 안에 닫는 대괄호 `]`가 포함되면(예: 구간 `[0, 1]`, `[{-C_w \over 2}, {C_w \over 2})`), AsciiDoc 매크로가 조기에 닫혀 문법이 깨집니다. 반드시 `\]`로 이스케이프하세요!
    - 잘못된 예: `latexmath:[t \in [0, 1]]`
    - 올바른 예: `latexmath:[t \in [0, 1\]]`
- **블록(디스플레이) 수식**: 원본 `<span class="math display">\[...\]</span>` → `[stem]` 블록 사용:
  ```asciidoc
  [stem]
  ++++
  P = O + t\vec{D}
  ++++
  ```
- LaTeX 표기(`\vec{D}`, `\langle P - C, P - C \rangle`, `\frac{V_w}{C_w}` 또는 `{V_w \over C_w}` 등)는 원문의 수학 기호를 그대로 유지합니다.

### 4.3 의사코드 블록 (`[source]`)

- 원서의 의사코드는 특정 언어에 종속되지 않은 언어 중립적 의사코드입니다. `[source]` 블록을 사용합니다.
- 원본에 `<figcaption class="code_caption">`이 있는 경우 앵커(`[[lst-...]]`), 장별 번호 캡션(`[caption="코드 N-k. "]`), 블록 제목(`.제목`)을 붙입니다. 제목 문자열 앞에 `Listing 2-1:`이나 `코드 2-1:`을 **직접 쓰지 말고** `[caption="코드 N-k. "]` 속성을 사용합니다.
  ```asciidoc
  [[lst-raytrace-pseudo]]
  [caption="코드 2-1. "]
  .레이트레이싱 알고리즘의 개략적인 흐름
  [source]
  ----
  원하는 위치에 카메라와 뷰포트를 배치한다 // <1>
  캔버스의 각 픽셀에 대해:
      이 픽셀에 대응하는 뷰포트의 작은 사각형을 찾는다 // <2>
      그 사각형을 통해 보이는 색상을 결정한다 // <3>
      해당 색상으로 픽셀을 칠한다 // <4>
  ----
  <1> 첫 번째 단계 설명...
  <2> 두 번째 단계 설명...
  <3> 세 번째 단계 설명...
  <4> 네 번째 단계 설명...
  ```
- **식별자 및 코드 번역 규칙**:
  - 함수명·변수명·필드명(`PutPixel`, `CanvasToViewport`, `TraceRay`, `ClosestIntersection`, `ComputeLighting`, `sphere.center`, `t_min`, `t_max` 등)은 **영문 그대로 유지**합니다.
  - 제어문(`for`, `if`, `else`, `return`, `while`)은 실제 의사코드 블록에서는 원문 그대로 두고, 주석(`// ...`)이나 고수준 한글 의사코드 단계(예: 코드 2-1)는 자연스러운 한국어로 번역합니다.
  - 원본 코드의 `❶`, `❷`, `❸`, `❹` 같은 원문자 기호는 AsciiDoc 네이티브 콜아웃(`// <1>`, `// <2>` 및 코드 블록 아래 `<1>`, `<2>` 설명 목록)으로 변환하여 가독성과 스타일 일관성을 유지합니다.

### 4.4 이미지와 그림 (`image::`)

- 모든 이미지는 `images/` 디렉터리에 다운로드되어 있으며, `index.adoc`에 `:imagesdir: images`가 설정되어 있습니다.
- 따라서 `image::` 지시자에는 디렉터리 경로 없이 **파일명만** 적습니다.
- 원본 `<img id="fig:...">`의 ID는 콜론을 하이픈으로 바꾼 `[[fig-...]]` 앵커로 선언합니다.
- `.캡션`에는 `Figure 2-1:`이나 `그림 2-1:` 같은 번호 접두사를 **직접 쓰지 말고**, 원서의 장별 번호에 맞춰 `[caption="그림 N-k. "]` 속성을 선언합니다(헌사 등 번호가 없는 사진에는 `[caption=""]` 사용).
  ```asciidoc
  [[fig-camera-orientation]]
  [caption="그림 2-3. "]
  .카메라의 위치와 방향
  image::03-camera-orientation.png[카메라의 위치와 방향]
  ```
- 그림 캡션 안에 수식이 포함된 경우에도 `latexmath:[...]`를 그대로 사용할 수 있습니다.

### 4.5 인터랙티브 데모 링크 (`a.cgfs_demo`) 및 Python + `viser` 실습 예제

본문의 의사코드는 언어 중립적인 형태를 유지하되, 각 장의 알고리즘을 직접 실행해 볼 수 있도록 저장소의 `examples/` 디렉터리에 Python + `viser` 기반의 실습 예제를 함께 제공합니다. 모든 예제는 `examples/cgfs_canvas.py`의 `canvas.put_pixel(x, y, color)`만을 사용해 렌더링 알고리즘을 밑바닥부터 구현하며, `viser`는 디스플레이 캔버스·매개변수 GUI·3D 디버그 뷰어 역할만 담당합니다.

원본 각 장에 포함된 `<a class="cgfs_demo" href="https://gabrielgambetta.com/cgfs/...">Source code and live demo &gt;&gt;</a>` 링크는 대응하는 Python + `viser` 예제 실행 명령과 함께 아래 형식의 `[TIP]` 어드모니션으로 통일합니다.

```asciidoc
[TIP]
====
이 장에서 구현한 알고리즘은 ``uv run python examples/02_basic_raytracing.py`` 명령으로 Python + ``viser`` 인터랙티브 예제를 실행해 직접 확인해 볼 수 있습니다. 원저자의 브라우저 자바스크립트 https://gabrielgambetta.com/cgfs/basic-rays-demo[소스 코드 및 라이브 데모]도 함께 참고할 수 있습니다.
====
```

### 4.6 표(Table)와 정의 목록(Definition List)

- **표**: AsciiDoc 표준 표 문법을 사용하며, 원본에 `<caption>`이 있으면 앵커(`[[tbl-...]]`), 장별 번호 캡션(`[caption="표 N-k. "]`), `.표 제목`을 붙입니다(`Table 2-1:` 접두사는 생략).
  ```asciidoc
  [[tbl-parameter-space]]
  [caption="표 2-1. "]
  .매개변수 공간의 구간 분류
  [cols="1,2"]
  |===
  | latexmath:[t < 0] | 카메라 뒤쪽
  | latexmath:[0 \le t \le 1] | 카메라와 뷰포트 사이
  | latexmath:[t > 1] | 뷰포트 앞쪽(실제 장면)
  |===
  ```
- **정의 목록 (`<dl><dt>...<dd>`)**: AsciiDoc `용어::` 문법을 사용합니다.
  ```asciidoc
  셰이더는 소프트웨어입니다.::
  1990년대 초의 초기 GPU는 렌더링 알고리즘을 하드웨어에 직접 구현했습니다...
  ```

### 4.7 교차 참조 (Cross-References)

- 다른 장·부록 참조: `<<ch-01-common-concepts, 1장(기초 개념)>>`, `<<app-linear-algebra, 부록 A(선형대수)>>` 형식으로 통일합니다.
- 그림/표/코드 참조: `<<fig-swiss-landscape>>`, `<<lst-raytrace-pseudo>>`, `<<tbl-parameter-space>>`.
- `index.adoc`에 `:xrefstyle: short`가 설정되어 있어 `[caption="그림 N-k. "]` / `[caption="코드 N-k. "]` / `[caption="표 N-k. "]`가 붙은 블록을 참조하면 자동으로 `그림 N-k`, `코드 N-k`, `표 N-k` 형태로 렌더링됩니다. 참조 바로 뒤에 붙는 한국어 조사(은/는, 이/가, 을/를, 과/와)는 끝자리 숫자의 받침 유무에 맞춥니다.

### 4.8 한국어 AsciiDoc 주의사항 (필독!)

1. **조사 앞에서는 반드시 비제약(Unconstrained) 강조 기호 사용**:
   - AsciiDoc에서 `*굵게*`, `_기울임_`, `` `코드` `` 같은 단일 기호는 닫는 기호 바로 뒤에 한글 조사(`은/는/이/가/을/를/의/에` 등)가 붙으면 **렌더링이 깨지고 기호가 그대로 노출**됩니다.
   - 반드시 이중 기호(`**굵게**`, `__기울임__`, ```` ``코드`` ````)를 사용하세요!
     - 깨짐: `*레이트레이싱*은`, `_뷰포트_를`, `` `PutPixel` ``을
     - 정상: `**레이트레이싱**은`, `__뷰포트__를`, ```` ``PutPixel`` ````을
2. **인라인 수식의 `]` 이스케이프**: `latexmath:[...]` 내부의 모든 `]`는 `\]`로 적습니다.
3. **블록 앞뒤 빈 줄 유지**: 제목, 문단, `[stem]`, `[source]`, `image::`, `[TIP]`, 표 블록 앞뒤에는 항상 빈 줄을 한 줄 넣어 파싱 오류를 방지합니다.
4. **이스케이프되지 않은 `<<` / `>>` 주의**: 본문에 `<<`나 `>>`가 교차 참조가 아닌 일반 텍스트로 등장하면 AsciiDoc이 깨질 수 있으므로 `pass:[<<]` 또는 따옴표/수식으로 처리합니다.

---

## 5. 빌드 및 검증

번역이 끝난 뒤 저장소 루트 디렉터리에서 다음 명령으로 전체 도서 또는 개별 챕터를 검증할 수 있습니다.

```bash
# 개별 챕터 문법 검증 (경고 없이 종료 코드 0이어야 함)
asciidoctor -a imagesdir=images -a stem=latexmath -o /tmp/check.html 01-common-concepts.adoc

# 전체 도서 HTML 빌드
asciidoctor -o /tmp/cgfs-ko.html index.adoc
```

PDF는 상위 `open-publishing-workspace`의 통합 `asciidoc-typst` 파이프라인에서 생성합니다.
