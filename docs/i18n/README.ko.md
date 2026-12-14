<p align="center"><img src="../../docs/assets/noema.svg" width="76" height="76" alt=""></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>68 개의 컴포넌트 &nbsp; / &nbsp; 136 개의 고정 사례 &nbsp; / &nbsp; 라이브러리 형식 2</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.ko.md">코어</a> &nbsp; / &nbsp; <strong>컴포넌트</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.ko.md">터미널 뷰어</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="../../docs/i18n/README.zh-CN.md">简体中文</a> · <a href="../../docs/i18n/README.zh-TW.md">繁體中文</a> · <a href="../../docs/i18n/README.ja.md">日本語</a> · <strong>한국어</strong><br>
  <a href="../../docs/i18n/README.es.md">Español</a> · <a href="../../docs/i18n/README.fr.md">Français</a> · <a href="../../docs/i18n/README.de.md">Deutsch</a> · <a href="../../docs/i18n/README.pt-BR.md">Português</a> · <a href="../../docs/i18n/README.ru.md">Русский</a>
</p>

---

**재사용할 수 있는 공학적 방법과 실행 가능한 구현, 독립적인 검증 수단을 제공합니다.**

Noema의 공식 로컬 라이브러리입니다. 각 리비전에는 입력, 출력, 가정, 검증 방법이 명시되어 있습니다. 저장소를 복제한 뒤 서버에 저장소 루트 경로를 지정하면 수록된 방법을 검색할 수 있습니다.

## 빠른 시작

먼저 코어를 설정하세요. `noema/`가 있는 상위 디렉터리에서 다음 명령을 실행하세요. 서버가 이미 이 라이브러리를 사용 중이라면 등록은 건너뛰어도 됩니다. [코어](https://github.com/blentry/noema/blob/main/docs/i18n/README.ko.md)

```bash
git clone https://github.com/blentry/noema-components.git
codex mcp add noema -- "$PWD/noema/.venv/bin/noema-mcp" --library "$PWD/noema-components"
```

공학 프로젝트의 작업 디렉터리에서 새 Codex 세션을 열고 다음과 같이 질문하세요.

> Noema로 동일한 주행 사이클에서 500 W 보조 장치 부하가 있을 때와 없을 때의 배터리 에너지 소비량을 비교해 주세요. 아직 필요한 차량 매개변수는 무엇인가요?

`explore`는 누락된 사실과 다른 컴포넌트가 제공할 수 있는 입력을 구분합니다. `discover`로 스키마와 `usage.examples`를 확인할 수 있습니다. 예시를 가져오려면 `blob`의 전체 IRI를 지정하세요. Noema는 예시 데이터와 프로젝트의 사실 정보를 분리해 관리합니다. [주행 사이클](../../authoring/transport/car-cycle-energy/)

> [!NOTE]
> 검색할 때는 `library.json`과 `components/`를 읽습니다. 실행하려면 선택한 구현에 명시된 실행 환경이 필요합니다. 전체 과정을 오프라인에서 재현하려면 키트도 미리 준비해야 합니다. [오프라인 환경 설정](../../docs/qualification/offline.md)

## 전력을 저장하면 요금이 줄어들까?

이 시뮬레이션에서는 한 스텝만큼 지연되면서 충전 시점이 단가가 더 높은 시간대로 밀립니다. 두 대안의 배전선로, 부하, 정산 단가는 같습니다. 운전 한계와 손실을 반영한 계량 지점의 전력을 기준으로 비교합니다.

| 사례 | 저장 장치 사용 | 저장 장치 미사용 | 절감액 |
| --- | ---: | ---: | ---: |
| [`half-hour-delay-capability-energy-guard`](../../authoring/earth/storage-inverter-grid/cases.json) | 124.50 | 60.50 | **−64.00** |

이 사례에서는 저장 장치를 사용할 때 요금이 약 64 더 높습니다. 계산에는 전력량 요금만 포함하며, 초기 투자비, 성능 열화에 따른 비용, 최대 수요 전력에 따른 요금은 제외합니다.

[저장 장치 사용](../../authoring/earth/storage-inverter-grid/) · [저장 장치 미사용](../../authoring/earth/storage-disabled-baseline/) · [전력 저장 여부에 따른 요금 비교](../../authoring/earth/storage-economic-comparison/) · [예산 확인](../../authoring/earth/storage-cost-ceiling/)

## 분야를 넘나드는 방법 재사용

| 예시 | 다시 확인할 사항 |
| --- | --- |
| [자동차와 철도](../../authoring/transport/longitudinal-balance/) | 질량이 일정하면 같은 힘의 평형식으로 가속도에서 힘을 구하거나 힘에서 가속도를 구할 수 있습니다. 이동 중에 짐을 계속 내리면 모델이 달라집니다. |
| [계측기](../../authoring/integration/scientific-instrument/) | 관측 데이터에 맞춰 추정한 모델을 재사용하기 전에 센서 식별 정보, 관측 기간, 교정 범위를 확인합니다. |
| [히트 펌프](../../authoring/building/boptest-building-energy-closed-loop/) | 기상 조건과 시간 기준을 동일하게 맞추고 소비 전력과 쾌적도를 비교합니다. |
| [용수 배분](../../authoring/earth/water-exchange-certificate/) | 실제 가격을 모르는 상태에서도 반례 하나로 가격 구간 전체에서 최적이라는 주장을 반박할 수 있습니다. |
| [모션 제어](../../authoring/motion/motion-verify/USAGE.md) | 같은 제어기를 변경 없이 지정된 모든 제어 대상에 적용해 시뮬레이션을 다시 실행하고 부하 측 응답을 독립적으로 검증합니다. |
| [배치 일정 계획](../../authoring/earth/factory-batch-model/) | 용수 배분에 사용한 선형 솔버와 증명 방법을 재사용합니다. 비용이 정숫값만 가질 때에만 하한을 정수로 올림합니다. |

## 근거 확인

저장소 루트에서 다음 명령을 실행하면 솔버를 시작하지 않고도 적격성 평가 그룹과 사례 ID를 확인할 수 있습니다.

```bash
python3 -I tools/verify_publication.py . --schedule
```

[library.json](../../library.json) · [freeze.json](../../docs/qualification/freeze.json) · [사례 목록](../../docs/qualification/basis.md) · [오프라인 환경 설정](../../docs/qualification/offline.md)

`spec.json`은 방법을 선언하고 `cases.json`은 예시를 고정합니다. `check.py`는 실행 결과를 검사하고 `oracle.py`는 그 결과를 참조값과 비교합니다. 아래의 분석 사례에서 실제 호출 내역, 재사용한 작업, 판단 근거를 확인하세요.

[전력 저장 여부에 따른 요금 비교](../../tools/campaign/natural_studies.py) · [용수 배분](../../tools/campaign/water_study.py) · [배치 일정 계획](../../tools/campaign/factory_study.py) · [히트 펌프](../../tools/compare_policies.py) · [모션 제어](../../tools/motion_study.py) · [완성품](../../tools/accept_products.py)

각각 사용하거나 교체하거나 검증해야 하는 방법은 따로 정의합니다. `publish`는 리비전을 프로젝트에 등록합니다. `admit`은 기존 지식과 비교한 뒤 라이브러리 수록 여부에 대한 결정을 별도로 기록합니다. [작성 가이드](../../tools/campaign/README.md)

[아키텍처](https://github.com/blentry/noema/blob/main/docs/architecture/README.md) · [MCP 참조 문서](https://github.com/blentry/noema/blob/main/docs/architecture/local-interfaces.md) · [작성 가이드](https://github.com/blentry/noema/blob/main/docs/architecture/knowledge-and-reuse.md) · [근거](https://github.com/blentry/noema/blob/main/docs/architecture/evidence-and-assessment.md)
