<p align="center"><img src="../assets/noema.svg" width="76" height="76" alt="Noema logo"></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>Processus d’ingénierie explicites &nbsp; / &nbsp; 81</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.fr.md">Noyau</a> &nbsp; / &nbsp; <strong>Composants</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.fr.md">Visionneuse en mode terminal</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a><br>
  <a href="README.es.md">Español</a> · <strong>Français</strong> · <a href="README.de.md">Deutsch</a> · <a href="README.pt-BR.md">Português</a> · <a href="README.ru.md">Русский</a>
</p>

---

**Des processus d’ingénierie réutilisables avec code, matériaux et méthodes de vérification.**

Cette bibliothèque facultative contient 81 entrées et 154 cas déclarés. Elle comprend 69 composants métier avec 138 cas, huit études sans cas propres et quatre méthodes ordinaires avec 16 cas. Chaque définition `noema.component/1` déclare entrées, sorties, étapes, cas et affirmations. L’auteur ou une IA externe choisit la racine et les méthodes appelées.

Elle couvre transport, stockage et eau, bâtiments, commande de mouvement, mesure, fabrication, champs numériques et outils numériques. Les solveurs sont des composants ordinaires. Les études composées déclarent explicitement appels et vérifications.

Sélectionnez `id` et `revision` dans les résultats de `discover`. Transmettez ces deux champs dans `arguments.component` à `operate` avec `operation="qualify"`. Utilisez `inspect` avec l’identifiant `run` de chaque cas pour examiner les événements, les contrôles et l’environnement d’exécution.

## Utilisation locale

Installez d’abord le noyau, puis lancez ces commandes depuis le dossier contenant `noema/`.

```bash
git clone https://github.com/blentry/noema-components.git
mkdir -p example-project
noema/.venv/bin/noema open_project --project-root "$PWD/example-project" <<<'{"libraries":["noema-components"]}'
noema/.venv/bin/noema discover --project-root "$PWD/example-project" <<<'{"query":"longitudinal"}'
```

Les cinq entrées sont `open_project`, `discover`, `advance`, `inspect` et `operate`. Pour `advance`, `action` vaut `start`, `resume` ou `revise`, et `mode` vaut `preview` ou `run`. L’aperçu n’exécute aucun calcul scientifique.

L’état du processus et le jugement de chaque affirmation sont distincts. Les verdicts sont `pass`, `fail`, `conditional`, `unknown` et `conflict`. Une réponse de sélection consigne un choix. Faits, hypothèses et preuves conservent leurs sources et conditions.

`operate` propose `define`, `qualify`, `publish`, `extract`, `deliver`, `export_bundle`, `import_bundle`, `material`, `configure_runtime`, `inspect_lead`, `select_lead` et `recheck`. Les livraisons conservent les licences et attributions des dépendances.

`operate` propose `inspect_lead` pour lire une source choisie, `select_lead` pour la sélectionner explicitement comme `reference`, `method` ou `evidence`, et `recheck` pour réévaluer les preuves enregistrées sans exécution scientifique. Sources et conditions sont conservées. Les affirmations du projet destinataire exigent leur propre évaluation applicable.

## Documentation

[English](../../README.md) · [Qualification](../qualification/basis.md) · [Offline runtime](../qualification/offline.md) · [Core](https://github.com/blentry/noema)
