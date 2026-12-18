<p align="center"><img src="../assets/noema.svg" width="76" height="76" alt="Noema logo"></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>Explizite Engineering-Prozesse &nbsp; / &nbsp; 81</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.de.md">Kern</a> &nbsp; / &nbsp; <strong>Komponenten</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.de.md">Terminalansicht</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a><br>
  <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <strong>Deutsch</strong> · <a href="README.pt-BR.md">Português</a> · <a href="README.ru.md">Русский</a>
</p>

---

**Wiederverwendbare Engineering-Prozesse mit Code, Materialien und Prüfmethoden.**

Diese optionale Bibliothek enthält 81 Einträge mit 154 deklarierten Fällen. Dazu gehören 69 Fachkomponenten mit 138 Fällen, acht Studien ohne eigene Fälle und vier gewöhnliche Methoden mit 16 Fällen. Jede `noema.component/1`-Definition deklariert Eingaben, Ausgaben, Schritte, Fälle und Aussagen. Autor oder externe KI wählen Wurzel und aufgerufene Methoden aus.

Abgedeckt sind Verkehr, Speicher und Wasser, Gebäude, Bewegungsregelung, Messtechnik, Fertigung, numerische Felder und digitale Werkzeuge. Solver sind gewöhnliche Komponenten. Zusammengesetzte Studien deklarieren Aufrufe und Prüfungen explizit.

Wählen Sie `id` und `revision` in der Ausgabe von `discover` aus. Übergeben Sie das Paar als `arguments.component` an `operate` mit `operation="qualify"`. Prüfen Sie mit `inspect` für jede zurückgegebene `run`-ID die Ereignisse, Prüfergebnisse und die verwendete Umgebung.

## Lokal verwenden

Installieren Sie zunächst den Kern und führen Sie dies im Verzeichnis mit `noema/` aus.

```bash
git clone https://github.com/blentry/noema-components.git
mkdir -p example-project
noema/.venv/bin/noema open_project --project-root "$PWD/example-project" <<<'{"libraries":["noema-components"]}'
noema/.venv/bin/noema discover --project-root "$PWD/example-project" <<<'{"query":"longitudinal"}'
```

Die fünf Zugänge sind `open_project`, `discover`, `advance`, `inspect` und `operate`. Bei `advance` ist `action` gleich `start`, `resume` oder `revise` und `mode` gleich `preview` oder `run`.

`discover` liefert mit `offset` und `limit` kompakte Listen `components` und `leads` in deterministischer Reihenfolge. Seiteninformationen stehen unter `pages`. Das optionale `metadata.aliases` enthält mehrsprachige Suchbegriffe. Nach ausdrücklicher Auswahl liefert `inspect(component=ref, libraries=[...])` die vollständige Definition, typisierte IR und Materialien. Komponenten-, Lauf- und Operationsabfragen schließen sich gegenseitig aus. Eine Seite enthält höchstens 100 Einträge. `match` erläutert normalisierte Abfrage, beitragende Beschreibungsfelder, Rang sowie exakte Konzept- oder Relationsfilter.

`advance` liefert standardmäßig eine kompakte Ansicht mit Zeigern auf den vollständigen Datensatz. Kleine Skalare können ihren exakten Wert enthalten, Werte werden nicht still gekürzt. `detail=true` liefert das vollständige kanonische Ergebnis, ohne den Idempotenz-Digest zu ändern. Die Vorschau nutzt dieselbe Bindungs- und Kontrollsemantik wie die Ausführung, ohne wissenschaftlichen Code auszuführen oder Antworten, Caches oder Materialzustände zu ändern. Fehlende Eingaben oder Entscheidungen, aufgeschobene Rechenergebnisse und Fehler bleiben getrennt. Nur der gewählte Zweig verbraucht benötigte Eingaben. Explizite ungültige Werte sind Fehler, und `None` ist ein bereitgestellter Wert, der dem Schema entsprechen muss.

Typisierte Methoden verwenden `{"inputs":{slot:offered},"outputs":{slot:offered}}`. Nach Ergänzung gleichnamiger Ports müssen beide Zuordnungen vollständige Bijektionen bilden. Einheiten- oder Protokollumrechnungen werden nicht abgeleitet. `extract` wählt über `invocation="root"` als Standard oder einen aufgezeichneten verschachtelten Pfad einen tatsächlich abgeschlossenen Frame und fixiert dynamische Entscheidungen und Quellen rekursiv. Das Öffnen einer Eingabe entfernt Standardwert und Quelle zusammen. `open_methods` verwendet genaue lokale Pfade einschließlich verschachtelter Aufrufe und lehnt numerische Positionen ab.

Die Bewertung umfasst Lebenszyklusprüfungen und einen Kostenaudit gegenüber gewöhnlichem Code mit denselben Quellen. Sie enthält keine kostenpflichtige Modellstudie und belegt keine Effizienzsteigerung für Menschen oder KI.

Prozessstatus und Aussageurteil werden getrennt erfasst. Urteile sind `pass`, `fail`, `conditional`, `unknown` und `conflict`. Eine Auswahlantwort hält eine Entscheidung fest. Fakten, Annahmen und Belege behalten ihre Quellen und Bedingungen.

`operate` bietet `define`, `qualify`, `publish`, `extract`, `deliver`, `export_bundle`, `import_bundle`, `material`, `configure_runtime`, `inspect_lead`, `select_lead`, `impact`, `withdraw`, `restore`, `withdrawals`, `delivery_records` und `recheck`. Lieferungen bewahren Lizenzen und Herkunftsangaben der Abhängigkeiten.

`operate` bietet `inspect_lead` zum Lesen einer ausgewählten Quelle, `select_lead` für ihre ausdrückliche Verwendung als `reference`, `method` oder `evidence` und `recheck` zur Neubewertung aufgezeichneter Belege ohne wissenschaftliche Ausführung. `impact` findet exakte Fundstellen, ohne sie zu bewerten. `withdraw` und `restore` hängen den Rücknahmeverlauf an den Workspace an; ursprüngliche Befunde bleiben unverändert.

## Dokumentation

[Projektübergreifendes Beispiel](../../examples/accumulation/README.md): Dateien, Methodenpakete und direkte Python-Aufrufe für Rotor, Heizung und zwei Tanks. Die Beispiele sind vom Katalog getrennt.

[English](../../README.md) · [Qualification](../qualification/basis.md) · [Offline runtime](../qualification/offline.md) · [Core](https://github.com/blentry/noema)
