<p align="center"><img src="../../docs/assets/noema.svg" width="76" height="76" alt=""></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>68 Komponenten &nbsp; / &nbsp; 136 festgelegte Prüffälle &nbsp; / &nbsp; Bibliotheksformat 2</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.de.md">Kern</a> &nbsp; / &nbsp; <strong>Komponenten</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.de.md">Terminalansicht</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="../../docs/i18n/README.zh-CN.md">简体中文</a> · <a href="../../docs/i18n/README.zh-TW.md">繁體中文</a> · <a href="../../docs/i18n/README.ja.md">日本語</a> · <a href="../../docs/i18n/README.ko.md">한국어</a><br>
  <a href="../../docs/i18n/README.es.md">Español</a> · <a href="../../docs/i18n/README.fr.md">Français</a> · <strong>Deutsch</strong> · <a href="../../docs/i18n/README.pt-BR.md">Português</a> · <a href="../../docs/i18n/README.ru.md">Русский</a>
</p>

---

**Wiederverwendbare technische Methoden, ausführbare Implementierungen und unabhängige Prüfungen.**

Dies ist die offizielle lokale Bibliothek für Noema. Jede Revision beschreibt ihre Eingaben, Ausgaben, Annahmen und das Prüfverfahren. Um die Sammlung zu durchsuchen, klonen Sie das Repository und geben Sie dem Server dessen Stammverzeichnis an.

## Schnellstart

Richten Sie zuerst den Kern ein. Führen Sie die folgenden Befehle in dem Verzeichnis aus, das `noema/` enthält. Wenn der Server diese Bibliothek bereits verwendet, können Sie die Registrierung überspringen. [Kern](https://github.com/blentry/noema/blob/main/docs/i18n/README.de.md)

```bash
git clone https://github.com/blentry/noema-components.git
codex mcp add noema -- "$PWD/noema/.venv/bin/noema-mcp" --library "$PWD/noema-components"
```

Starten Sie in einem technischen Projekt eine neue Codex-Sitzung und stellen Sie die folgende Frage.

> Vergleiche mit Noema die Energieentnahme aus der Batterie für denselben Fahrzyklus mit und ohne eine Zusatzlast von 500 W. Welche Fahrzeugparameter fehlen noch?

`explore` unterscheidet zwischen fehlenden Fakten und Eingaben, die andere Komponenten liefern können. `discover` zeigt die Schemas und `usage.examples` an. Rufen Sie mit `blob` ein Beispiel über dessen vollständigen IRI ab. Noema hält Beispieldaten und Projektfakten getrennt. [Fahrzyklus](../../authoring/transport/car-cycle-energy/)

> [!NOTE]
> Die Suche liest `library.json` und `components/`. Für die Ausführung ist die von der gewählten Implementierung angegebene Laufzeitumgebung erforderlich. Um alle Ergebnisse offline zu reproduzieren, benötigen Sie zusätzlich ein vorbereitetes Offline-Kit. [Offline-Einrichtung](../../docs/qualification/offline.md)

## Senkt ein Speicher die Stromrechnung?

In dieser Simulation verschiebt eine Verzögerung um einen Zeitschritt den Ladevorgang in ein teureres Zeitintervall. Beide Varianten verwenden dieselbe Zuleitung, dieselbe Last und dieselben Abrechnungspreise. Verglichen wird die Leistung am Zähler unter Berücksichtigung der Betriebsgrenzen und Verluste.

| Fall | Mit Speicher | Ohne Speicher | Einsparung |
| --- | ---: | ---: | ---: |
| [`half-hour-delay-capability-energy-guard`](../../authoring/earth/storage-inverter-grid/cases.json) | 124.50 | 60.50 | **−64.00** |

In diesem Fall kostet der Betrieb mit Speicher rund 64 mehr. Die Berechnung umfasst nur die Energiekosten. Investitionskosten, Batteriealterung und leistungsabhängige Entgelte bleiben unberücksichtigt.

[Mit Speicher](../../authoring/earth/storage-inverter-grid/) · [Ohne Speicher](../../authoring/earth/storage-disabled-baseline/) · [Vergleich mit und ohne Speicher](../../authoring/earth/storage-economic-comparison/) · [Budgetprüfung](../../authoring/earth/storage-cost-ceiling/)

## Methoden aus verschiedenen Fachgebieten

| Beispiel | Was erneut zu prüfen ist |
| --- | --- |
| [Straße und Schiene](../../authoring/transport/longitudinal-balance/) | Bei konstanter Masse lässt sich dieselbe Kräftebilanz nach der Kraft oder nach der Beschleunigung auflösen. Wird das Fahrzeug während der Fahrt kontinuierlich entladen, muss das Modell angepasst werden. |
| [Messgeräte](../../authoring/integration/scientific-instrument/) | Prüfen Sie die Identität des Sensors, das Beobachtungszeitfenster und den Kalibrierbereich, bevor Sie ein angepasstes Modell wiederverwenden. |
| [Wärmepumpen](../../authoring/building/boptest-building-energy-closed-loop/) | Vergleichen Sie Leistung und Komfort bei gleichen Wetterbedingungen und auf derselben Zeitbasis. |
| [Wasserverteilung](../../authoring/earth/water-exchange-certificate/) | Ein einziges Gegenbeispiel widerlegt die Aussage, dass die Lösung für alle Preise eines Intervalls optimal ist. Der tatsächliche Preis kann dabei unbekannt bleiben. |
| [Bewegungsregelung](../../authoring/motion/motion-verify/USAGE.md) | Testen Sie denselben unveränderten Regler an allen vorgegebenen Regelstrecken und prüfen Sie die Reaktion auf der Lastseite unabhängig davon. |
| [Terminplanung für Fertigungslose](../../authoring/earth/factory-batch-model/) | Verwenden Sie den linearen Solver und das Nachweisverfahren aus der Wasserverteilung erneut. Runden Sie eine untere Schranke nur dann auf die nächste ganze Zahl auf, wenn die Kosten ganzzahlig sein müssen. |

## Nachweise prüfen

Listen Sie im Stammverzeichnis des Repositorys die Qualifikationsgruppen und Fall-IDs auf, ohne einen Solver zu starten.

```bash
python3 -I tools/verify_publication.py . --schedule
```

[library.json](../../library.json) · [freeze.json](../../docs/qualification/freeze.json) · [Fallverzeichnis](../../docs/qualification/basis.md) · [Offline-Einrichtung](../../docs/qualification/offline.md)

`spec.json` beschreibt die Methode, `cases.json` legt Beispiele fest, `check.py` prüft einen Lauf und `oracle.py` vergleicht dessen Ergebnis mit einer Referenz. In den folgenden Studien können Sie tatsächliche Aufrufe, wiederverwendete Arbeiten und Nachweise nachvollziehen.

[Vergleich mit und ohne Speicher](../../tools/campaign/natural_studies.py) · [Wasserverteilung](../../tools/campaign/water_study.py) · [Terminplanung für Fertigungslose](../../tools/campaign/factory_study.py) · [Wärmepumpen](../../tools/compare_policies.py) · [Bewegungsregelung](../../tools/motion_study.py) · [Produkte](../../tools/accept_products.py)

Trennen Sie Methoden, wenn sie unabhängig voneinander einsetzbar, austauschbar oder prüfbar sein müssen. `publish` registriert eine Revision im Projekt. `admit` hält nach dem Vergleich mit vorhandenem Wissen die gesonderte Entscheidung über die Aufnahme fest. [Leitfaden für Komponentenautoren](../../tools/campaign/README.md)

[Architektur](https://github.com/blentry/noema/blob/main/docs/architecture/README.md) · [MCP-Referenz](https://github.com/blentry/noema/blob/main/docs/architecture/local-interfaces.md) · [Leitfaden für Komponentenautoren](https://github.com/blentry/noema/blob/main/docs/architecture/knowledge-and-reuse.md) · [Nachweise](https://github.com/blentry/noema/blob/main/docs/architecture/evidence-and-assessment.md)
