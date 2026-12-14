<p align="center"><img src="../../docs/assets/noema.svg" width="76" height="76" alt=""></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>68 componentes &nbsp; / &nbsp; 136 casos fijos &nbsp; / &nbsp; formato de la biblioteca 2</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.es.md">Núcleo</a> &nbsp; / &nbsp; <strong>Componentes</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.es.md">Visor para la terminal</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="../../docs/i18n/README.zh-CN.md">简体中文</a> · <a href="../../docs/i18n/README.zh-TW.md">繁體中文</a> · <a href="../../docs/i18n/README.ja.md">日本語</a> · <a href="../../docs/i18n/README.ko.md">한국어</a><br>
  <strong>Español</strong> · <a href="../../docs/i18n/README.fr.md">Français</a> · <a href="../../docs/i18n/README.de.md">Deutsch</a> · <a href="../../docs/i18n/README.pt-BR.md">Português</a> · <a href="../../docs/i18n/README.ru.md">Русский</a>
</p>

---

**Métodos de ingeniería reutilizables, implementaciones ejecutables y comprobaciones independientes.**

Esta es la biblioteca local oficial de Noema. Cada revisión describe sus entradas, salidas, supuestos y método de verificación. Para buscar en la colección, clona el repositorio y configura el servidor para que apunte a su directorio raíz.

## Inicio rápido

Configura primero el núcleo. Ejecuta estos comandos desde el directorio que contiene `noema/`. Si el servidor ya usa esta biblioteca, omite el registro. [Núcleo](https://github.com/blentry/noema/blob/main/docs/i18n/README.es.md)

```bash
git clone https://github.com/blentry/noema-components.git
codex mcp add noema -- "$PWD/noema/.venv/bin/noema-mcp" --library "$PWD/noema-components"
```

Abre una nueva sesión de Codex en un proyecto de ingeniería y plantea la siguiente pregunta.

> Usa Noema para comparar la energía que suministra la batería en un mismo ciclo de conducción con y sin una carga auxiliar de 500 W. ¿Qué parámetros del vehículo faltan todavía?

`explore` distingue los datos que faltan de las entradas que pueden proporcionar otros componentes. `discover` muestra los esquemas y `usage.examples`. Recupera un ejemplo con el IRI completo de su `blob`. Noema mantiene los datos de ejemplo separados de los datos reales del proyecto. [Ciclo de conducción](../../authoring/transport/car-cycle-energy/)

> [!NOTE]
> La búsqueda lee `library.json` y `components/`. La ejecución requiere el entorno declarado por la implementación seleccionada. Para reproducir todo el proceso sin conexión también se necesita un kit preparado de antemano. [Configuración sin conexión](../../docs/qualification/offline.md)

## ¿El almacenamiento de energía reduce la factura eléctrica?

En esta simulación, un retardo de un solo paso desplaza la recarga de la batería a un intervalo más caro. Ambas alternativas usan el mismo alimentador, la misma carga y los mismos precios de liquidación. La comparación utiliza la potencia en el contador una vez aplicados los límites de operación y contabilizadas las pérdidas.

| Caso | Con almacenamiento | Sin almacenamiento | Ahorro |
| --- | ---: | ---: | ---: |
| [`half-hour-delay-capability-energy-guard`](../../authoring/earth/storage-inverter-grid/cases.json) | 124.50 | 60.50 | **−64.00** |

En este caso, el almacenamiento encarece la factura en unos 64. El cálculo solo incluye los cargos por energía. Excluye el coste de capital, la degradación y los cargos por demanda.

[Con almacenamiento](../../authoring/earth/storage-inverter-grid/) · [Sin almacenamiento](../../authoring/earth/storage-disabled-baseline/) · [Comparación con y sin almacenamiento](../../authoring/earth/storage-economic-comparison/) · [Verificación del presupuesto](../../authoring/earth/storage-cost-ceiling/)

## Métodos para distintas disciplinas

| Ejemplo | Qué hay que volver a verificar |
| --- | --- |
| [Transporte por carretera y ferrocarril](../../authoring/transport/longitudinal-balance/) | Con masa constante, el mismo balance de fuerzas sirve para calcular en ambos sentidos. La descarga continua de material cambia el modelo. |
| [Instrumentos](../../authoring/integration/scientific-instrument/) | Comprueba la identidad del sensor, la ventana de observación y el intervalo de calibración antes de reutilizar un modelo ajustado. |
| [Bombas de calor](../../authoring/building/boptest-building-energy-closed-loop/) | Compara la potencia y el confort térmico manteniendo iguales las condiciones meteorológicas y el estado del reloj. |
| [Asignación de agua](../../authoring/earth/water-exchange-certificate/) | Un solo contraejemplo basta para refutar que una solución sea óptima en todo un intervalo de precios. El precio real puede seguir siendo desconocido. |
| [Control de movimiento](../../authoring/motion/motion-verify/USAGE.md) | Vuelve a ejecutar el mismo controlador sin modificarlo en cada planta especificada y verifica de forma independiente la respuesta del lado de la carga. |
| [Programación de lotes](../../authoring/earth/factory-batch-model/) | Reutiliza el solucionador lineal y el método de demostración de la asignación de agua. Redondea una cota inferior hacia arriba solo si los costes son enteros. |

## Verificación de la evidencia

Desde la raíz del repositorio, enumera los grupos de calificación y los identificadores de los casos sin iniciar ningún solucionador.

```bash
python3 -I tools/verify_publication.py . --schedule
```

[library.json](../../library.json) · [freeze.json](../../docs/qualification/freeze.json) · [Índice de casos](../../docs/qualification/basis.md) · [Configuración sin conexión](../../docs/qualification/offline.md)

`spec.json` declara el método, `cases.json` fija los ejemplos, `check.py` verifica una ejecución y `oracle.py` compara el resultado con una referencia. Consulta los estudios siguientes para examinar las llamadas realizadas, el trabajo reutilizado y la evidencia.

[Comparación con y sin almacenamiento](../../tools/campaign/natural_studies.py) · [Asignación de agua](../../tools/campaign/water_study.py) · [Programación de lotes](../../tools/campaign/factory_study.py) · [Bombas de calor](../../tools/compare_policies.py) · [Control de movimiento](../../tools/motion_study.py) · [Productos](../../tools/accept_products.py)

Separa los métodos cuando sea necesario usarlos, sustituirlos o verificarlos de forma independiente. `publish` registra una revisión en el proyecto. `admit` registra una decisión de admisión por separado tras comparar la revisión con el conocimiento existente. [Guía de autoría](../../tools/campaign/README.md)

[Arquitectura](https://github.com/blentry/noema/blob/main/docs/architecture/README.md) · [Referencia de MCP](https://github.com/blentry/noema/blob/main/docs/architecture/local-interfaces.md) · [Guía de autoría](https://github.com/blentry/noema/blob/main/docs/architecture/knowledge-and-reuse.md) · [Evidencia](https://github.com/blentry/noema/blob/main/docs/architecture/evidence-and-assessment.md)
