# 밑바닥부터 만드는 컴퓨터 그래픽스 (Computer Graphics from Scratch)

Gabriel Gambetta의 *Computer Graphics from Scratch* 한국어 AsciiDoc 번역판과 Python + `viser` 기반 인터랙티브 실습 예제 저장소입니다.

## 빌드 방법

```bash
# HTML 빌드 및 문법 검증
asciidoctor --failure-level=WARN -o /tmp/cgfs.html index.adoc
```

PDF는 상위 [open-publishing-workspace](https://github.com/y30n9ju1v/open-publishing-workspace)의 통합 `asciidoc-typst` 파이프라인에서 생성합니다.

## 예제 실행

```bash
uv run python examples/02_basic_raytracing.py
```
