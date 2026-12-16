# 밑바닥부터 만드는 컴퓨터 그래픽스 (Computer Graphics from Scratch)

Gabriel Gambetta의 *Computer Graphics from Scratch* 한국어 AsciiDoc 번역판과 Python + `viser` 기반 인터랙티브 실습 예제 저장소입니다.

## 빌드 방법

```bash
# HTML 빌드 및 문법 검증
asciidoctor --failure-level=WARN -o /tmp/cgfs.html index.adoc

# PDF 빌드
./build-pdf.sh
```

## 예제 실행

```bash
uv run python examples/02_basic_raytracing.py
```
