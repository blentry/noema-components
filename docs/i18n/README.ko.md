<p align="center"><img src="../assets/noema.svg" width="76" height="76" alt="Noema logo"></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>명시적 엔지니어링 프로세스 &nbsp; / &nbsp; 81</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.ko.md">코어</a> &nbsp; / &nbsp; <strong>컴포넌트</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.ko.md">터미널 뷰어</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <strong>한국어</strong><br>
  <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.pt-BR.md">Português</a> · <a href="README.ru.md">Русский</a>
</p>

---

**코드, 재료, 검증 방법을 포함하는 재사용 가능한 엔지니어링 프로세스입니다.**

이 선택적 라이브러리에는 항목 81개와 선언된 사례 154개가 있습니다. 분야별 컴포넌트 69개와 사례 138개, 별도 사례가 없는 연구 정의 8개, 일반 방법 4개와 사례 16개로 구성됩니다. 각 `noema.component/1` 정의는 입출력, 단계, 사례, 주장을 명시합니다. 작성자나 외부 AI가 루트와 호출할 방법을 선택합니다.

교통, 저장 에너지와 용수 배분, 건축, 운동 제어, 계측, 제조, 수치장, 디지털 도구 체인을 다룹니다. 솔버도 일반 컴포넌트이며 조합 연구는 호출과 검증을 명시적으로 선언합니다.

`discover` 결과에서 `id`와 `revision`을 선택하고 두 값을 `arguments.component`로 지정해 `operate`를 `operation="qualify"`로 호출하세요. 각 사례의 `run` ID를 `inspect`에 전달해 이벤트, 검사 결과와 실행 환경을 확인하세요.

## 로컬에서 사용

코어를 먼저 설치한 후 `noema/`가 있는 디렉터리에서 실행합니다.

```bash
git clone https://github.com/blentry/noema-components.git
mkdir -p example-project
noema/.venv/bin/noema open_project --project-root "$PWD/example-project" <<<'{"libraries":["noema-components"]}'
noema/.venv/bin/noema discover --project-root "$PWD/example-project" <<<'{"query":"longitudinal"}'
```

다섯 진입점은 `open_project`, `discover`, `advance`, `inspect`, `operate`입니다. `advance`의 `action`은 `start`, `resume`, `revise`이며 `mode`는 `preview` 또는 `run`입니다. 미리보기에서는 과학 계산을 실행하지 않습니다.

프로세스 상태와 주장 판정은 따로 기록합니다. 판정은 `pass`, `fail`, `conditional`, `unknown`, `conflict`입니다. 선택 응답은 방법 선택을 기록하며 사실, 가정, 증거에는 각각 출처와 조건이 남습니다.

`operate`는 `define`, `qualify`, `publish`, `extract`, `deliver`, `export_bundle`, `import_bundle`, `material`, `configure_runtime`, `inspect_lead`, `select_lead`, `recheck`를 제공합니다. 산출물에는 의존성 라이선스와 출처 표기를 보존합니다.

`operate`의 `inspect_lead`는 선택한 출처를 읽고, `select_lead`는 `reference`, `method`, `evidence` 중 용도를 명시해 가져옵니다. `recheck`는 과학 계산을 실행하지 않고 기록된 증거를 재평가합니다. 출처와 조건은 유지됩니다. 수신 프로젝트의 주장에는 해당 주장에 적용할 수 있는 별도 평가가 필요합니다.

## 관련 문서

[English](../../README.md) · [Qualification](../qualification/basis.md) · [Offline runtime](../qualification/offline.md) · [Core](https://github.com/blentry/noema)
