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

`discover` 결과에서 `id`와 `revision`을 선택하고 두 값을 `arguments.component`로 지정해 `operate`를 `operation="qualify"`로 호출하세요. 각 사례의 `run` ID를 `inspect`에 전달해 이벤트, 검사 결과와 실행 환경을 확인하세요. 한 페이지는 최대 100개입니다. `match`는 정규화한 검색어, 기여한 설명 필드, 순위와 정확한 개념·관계 필터를 설명합니다.

## 로컬에서 사용

코어를 먼저 설치한 후 `noema/`가 있는 디렉터리에서 실행합니다.

```bash
git clone https://github.com/blentry/noema-components.git
mkdir -p example-project
noema/.venv/bin/noema open_project --project-root "$PWD/example-project" <<<'{"libraries":["noema-components"]}'
noema/.venv/bin/noema discover --project-root "$PWD/example-project" <<<'{"query":"longitudinal"}'
```

다섯 진입점은 `open_project`, `discover`, `advance`, `inspect`, `operate`입니다. `advance`의 `action`은 `start`, `resume`, `revise`이며 `mode`는 `preview` 또는 `run`입니다.

`discover`는 `offset`과 `limit`으로 결정적 순서의 간결한 `components`, `leads` 배열을 반환하고 페이지 정보는 `pages`에 담습니다. 선택 항목인 `metadata.aliases`에 다국어 검색어를 넣을 수 있습니다. 명시적으로 선택한 항목은 `inspect(component=ref, libraries=[...])`로 전체 정의, 형식화된 IR, 자료를 확인합니다. 컴포넌트, 실행, 작업 검사는 서로 배타적입니다.

`advance`는 기본적으로 간결한 표시와 전체 기록 포인터를 반환합니다. 작은 스칼라는 원래 값을 함께 표시할 수 있으며 값을 알리지 않고 잘라내지 않습니다. `detail=true`는 전체 정규 결과를 반환하고 표시 옵션은 멱등성 다이제스트에 포함하지 않습니다. 미리보기는 실행 시점과 같은 바인딩·제어 의미를 사용하며 과학 계산이나 답변, 캐시, 재료 상태 변경을 수행하지 않습니다. 누락된 입력과 선택, 계산이 보류된 결과, 오류를 구분합니다. 선택된 분기에서 필요한 입력만 사용하며 명시적으로 잘못된 값은 오류입니다. `None`은 스키마 검증을 받는 제공된 값입니다.

형식화된 메서드 매핑은 `{"inputs":{slot:offered},"outputs":{slot:offered}}`이며 같은 이름을 보완한 뒤 완전한 전단사여야 합니다. 단위나 프로토콜 변환은 추론하지 않습니다. `extract`는 기본 `invocation="root"` 또는 기록된 중첩 호출에서 실제 완료된 프레임을 선택하고 동적 선택과 출처를 재귀적으로 고정합니다. 입력을 개방하면 기본값과 그 출처를 함께 제거합니다. `open_methods`는 중첩 호출을 포함한 정확한 로컬 경로를 사용하며 숫자 위치는 받지 않습니다.

평가는 수명주기 검증과 같은 소스를 쓰는 일반 코드의 비용 감사를 다룹니다. 유료 모델 연구는 포함하지 않으며 사람이나 AI의 효율 향상을 입증하지 않습니다.

프로세스 상태와 주장 판정은 따로 기록합니다. 판정은 `pass`, `fail`, `conditional`, `unknown`, `conflict`입니다. 선택 응답은 방법 선택을 기록하며 사실, 가정, 증거에는 각각 출처와 조건이 남습니다.

`operate`는 `define`, `qualify`, `publish`, `extract`, `deliver`, `export_bundle`, `import_bundle`, `material`, `configure_runtime`, `inspect_lead`, `select_lead`, `impact`, `withdraw`, `restore`, `withdrawals`, `delivery_records`, `recheck`를 제공합니다. 산출물에는 의존성 라이선스와 출처 표기를 보존합니다.

`operate`의 `inspect_lead`는 선택한 출처를 읽고, `select_lead`는 `reference`, `method`, `evidence` 중 용도를 명시해 가져옵니다. `impact`는 정확히 일치하는 위치를 찾되 판정하지 않습니다. `withdraw`와 `restore`는 철회 이력을 workspace에 추가하며 기존 판단은 변경하지 않습니다.

## 관련 문서

[프로젝트 간 재사용 예제](../../examples/accumulation/README.md): 회전자, 가열 장치, 연결된 두 수조에서 기존 파일, 방법 패키지, 직접 Python 호출을 비교합니다. 예제는 공개 카탈로그와 별개입니다.

[English](../../README.md) · [Qualification](../qualification/basis.md) · [Offline runtime](../qualification/offline.md) · [Core](https://github.com/blentry/noema)
