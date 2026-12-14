<p align="center"><img src="../../docs/assets/noema.svg" width="76" height="76" alt=""></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>68 компонентов &nbsp; / &nbsp; 136 фиксированных контрольных примеров &nbsp; / &nbsp; формат библиотеки 2</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.ru.md">Ядро</a> &nbsp; / &nbsp; <strong>Компоненты</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.ru.md">Просмотр в терминале</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="../../docs/i18n/README.zh-CN.md">简体中文</a> · <a href="../../docs/i18n/README.zh-TW.md">繁體中文</a> · <a href="../../docs/i18n/README.ja.md">日本語</a> · <a href="../../docs/i18n/README.ko.md">한국어</a><br>
  <a href="../../docs/i18n/README.es.md">Español</a> · <a href="../../docs/i18n/README.fr.md">Français</a> · <a href="../../docs/i18n/README.de.md">Deutsch</a> · <a href="../../docs/i18n/README.pt-BR.md">Português</a> · <strong>Русский</strong>
</p>

---

**Инженерные методы для повторного использования, исполняемые реализации и независимые проверки.**

Это официальная локальная библиотека Noema. Для каждой версии описаны входные и выходные данные, допущения и способ проверки. Чтобы искать методы в библиотеке, клонируйте репозиторий и укажите серверу путь к его корневому каталогу.

## Быстрый старт

Сначала настройте ядро. Выполните команды из каталога, в котором находится `noema/`. Если сервер уже использует эту библиотеку, пропустите регистрацию. [Ядро](https://github.com/blentry/noema/blob/main/docs/i18n/README.ru.md)

```bash
git clone https://github.com/blentry/noema-components.git
codex mcp add noema -- "$PWD/noema/.venv/bin/noema-mcp" --library "$PWD/noema-components"
```

Начните новый сеанс Codex в инженерном проекте и задайте следующий вопрос.

> Сравни с помощью Noema расход энергии аккумулятора в одном и том же ездовом цикле с дополнительной нагрузкой 500 W и без неё. Каких параметров автомобиля ещё не хватает?

`explore` различает недостающие факты и входные данные, которые могут предоставить другие компоненты. `discover` показывает схемы данных и `usage.examples`. Чтобы получить пример, укажите полный IRI объекта `blob`. Noema хранит данные примеров отдельно от фактов проекта. [Ездовой цикл](../../authoring/transport/car-cycle-energy/)

> [!NOTE]
> Для поиска используются файл `library.json` и содержимое каталога `components/`. Для запуска нужна среда, указанная в выбранной реализации. Для полного воспроизведения без доступа к сети также потребуется заранее подготовленный комплект. [Настройка для автономной работы](../../docs/qualification/offline.md)

## Помогает ли накопитель снизить плату за электроэнергию?

В этой модели задержка на один шаг сдвигает зарядку на интервал с более высокой ценой. В обоих вариантах одинаковы питающая линия, нагрузка и расчётные цены. Для сравнения используют показания счётчика мощности, в которых уже учтены эксплуатационные ограничения и потери.

| Сценарий | С накопителем | Без накопителя | Экономия |
| --- | ---: | ---: | ---: |
| [`half-hour-delay-capability-energy-guard`](../../authoring/earth/storage-inverter-grid/cases.json) | 124.50 | 60.50 | **−64.00** |

В этом примере при использовании накопителя плата за электроэнергию примерно на 64 выше. Расчёт охватывает только стоимость потреблённой и проданной энергии. Капитальные затраты, износ аккумулятора и плата за мощность в него не входят.

[С накопителем](../../authoring/earth/storage-inverter-grid/) · [Без накопителя](../../authoring/earth/storage-disabled-baseline/) · [Сравнение затрат с накопителем и без него](../../authoring/earth/storage-economic-comparison/) · [Проверка соблюдения бюджета](../../authoring/earth/storage-cost-ceiling/)

## Методы для разных предметных областей

| Пример | Что нужно проверить заново |
| --- | --- |
| [Автомобильный и железнодорожный транспорт](../../authoring/transport/longitudinal-balance/) | При постоянной массе одно и то же уравнение баланса сил позволяет решать прямую и обратную задачи. Непрерывная разгрузка требует изменения модели. |
| [Измерительные приборы](../../authoring/integration/scientific-instrument/) | Прежде чем повторно использовать модель, построенную по данным калибровки, проверьте идентификатор датчика, окно наблюдений и диапазон калибровки. |
| [Тепловые насосы](../../authoring/building/boptest-building-energy-closed-loop/) | Сравните мощность и показатели комфорта при одинаковых погодных условиях и параметрах синхронизации часов. |
| [Распределение воды](../../authoring/earth/water-exchange-certificate/) | Одного контрпримера достаточно, чтобы опровергнуть оптимальность решения на всём интервале цен. Фактическая цена при этом может оставаться неизвестной. |
| [Управление движением](../../authoring/motion/motion-verify/USAGE.md) | Проведите моделирование с одним и тем же регулятором для каждого заданного объекта управления и независимо проверьте отклик со стороны нагрузки. |
| [Планирование выпуска партий](../../authoring/earth/factory-batch-model/) | Используйте решатель задач линейного программирования и метод доказательства из задачи распределения воды. Округляйте нижнюю границу вверх только при целочисленных затратах. |

## Проверка подтверждающих данных

Из корневого каталога репозитория выведите список групп квалификационных испытаний и ID контрольных примеров без запуска решателя.

```bash
python3 -I tools/verify_publication.py . --schedule
```

[library.json](../../library.json) · [freeze.json](../../docs/qualification/freeze.json) · [Указатель примеров](../../docs/qualification/basis.md) · [Настройка для автономной работы](../../docs/qualification/offline.md)

В `spec.json` описан метод, а в `cases.json` зафиксированы примеры. `check.py` проверяет результаты выполнения, а `oracle.py` сравнивает их с эталоном. В приведённых ниже исследованиях можно проследить фактические вызовы, повторное использование результатов и подтверждающие данные.

[Сравнение затрат с накопителем и без него](../../tools/campaign/natural_studies.py) · [Распределение воды](../../tools/campaign/water_study.py) · [Планирование выпуска партий](../../tools/campaign/factory_study.py) · [Тепловые насосы](../../tools/compare_policies.py) · [Управление движением](../../tools/motion_study.py) · [Готовые продукты](../../tools/accept_products.py)

Выделяйте методы в отдельные компоненты, если их нужно независимо применять, заменять или проверять. `publish` регистрирует версию в проекте. После сравнения с уже имеющимися знаниями `admit` фиксирует отдельное решение о включении версии в библиотеку. [Руководство для авторов](../../tools/campaign/README.md)

[Архитектура](https://github.com/blentry/noema/blob/main/docs/architecture/README.md) · [Справочник по MCP](https://github.com/blentry/noema/blob/main/docs/architecture/local-interfaces.md) · [Руководство для авторов](https://github.com/blentry/noema/blob/main/docs/architecture/knowledge-and-reuse.md) · [Подтверждающие данные](https://github.com/blentry/noema/blob/main/docs/architecture/evidence-and-assessment.md)
