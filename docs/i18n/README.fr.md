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

Les cinq entrées sont `open_project`, `discover`, `advance`, `inspect` et `operate`. Pour `advance`, `action` vaut `start`, `resume` ou `revise`, et `mode` vaut `preview` ou `run`.

`discover` utilise `offset` et `limit` pour renvoyer des listes compactes `components` et `leads` dans un ordre déterministe, avec les informations de pagination dans `pages`. Le champ facultatif `metadata.aliases` accepte des termes de recherche multilingues. Après sélection explicite, `inspect(component=ref, libraries=[...])` renvoie la définition complète, l’IR typé et les fichiers associés. Les inspections de composant, d’exécution et d’opération sont mutuellement exclusives. Chaque page contient au plus 100 éléments. `match` décrit la requête normalisée, les descripteurs contributeurs, le rang et les filtres exacts de concept ou de relation.

`advance` renvoie par défaut une vue compacte avec des pointeurs vers le dossier complet. De petits scalaires peuvent garder leur valeur exacte, sans troncature silencieuse. `detail=true` renvoie le résultat canonique complet sans modifier l’empreinte d’idempotence. L’aperçu partage la sémantique des liaisons et du contrôle à l’exécution, sans calcul scientifique ni modification des réponses, caches ou états matériels. Il distingue entrées ou choix manquants, résultats de calcul différés et erreurs. Seule la branche choisie consomme les entrées nécessaires. Une valeur explicite invalide est une erreur, et `None` est une valeur fournie soumise au schéma.

Les méthodes typées utilisent `{"inputs":{slot:offered},"outputs":{slot:offered}}`. Après complétion par identité, les deux correspondances doivent être des bijections totales. Aucune conversion d’unité ou de protocole n’est déduite. `extract` choisit un cadre réellement terminé avec `invocation="root"` par défaut ou un chemin imbriqué enregistré, puis fixe récursivement les choix dynamiques et les sources. Ouvrir une entrée retire ensemble sa valeur par défaut et sa source. `open_methods` utilise des chemins locaux exacts, y compris les appels imbriqués, et refuse les positions numériques.

L’évaluation porte sur le cycle de vie et un audit des coûts face à du code ordinaire utilisant les mêmes sources. Elle ne comprend aucune étude de modèles payants et ne démontre aucun gain d’efficacité humaine ou d’IA.

L’état du processus et le jugement de chaque affirmation sont distincts. Les verdicts sont `pass`, `fail`, `conditional`, `unknown` et `conflict`. Une réponse de sélection consigne un choix. Faits, hypothèses et preuves conservent leurs sources et conditions.

`operate` propose `define`, `qualify`, `publish`, `extract`, `deliver`, `export_bundle`, `import_bundle`, `material`, `configure_runtime`, `inspect_lead`, `select_lead`, `impact`, `withdraw`, `restore`, `withdrawals`, `delivery_records` et `recheck`. Les livraisons conservent les licences et attributions des dépendances.

`operate` propose `inspect_lead` pour lire une source choisie, `select_lead` pour la sélectionner explicitement comme `reference`, `method` ou `evidence`, et `recheck` pour réévaluer les preuves enregistrées sans exécution scientifique. `impact` localise les références exactes sans produire de jugement. `withdraw` et `restore` ajoutent le retrait et son rétablissement à l'historique du workspace ; les constats d'origine restent inchangés.

## Documentation

[Réutilisation entre projets](../../examples/accumulation/README.md) : fichiers, méthodes empaquetées et appels Python directs pour un rotor, un chauffage et deux réservoirs. Les exemples sont distincts du catalogue.

[English](../../README.md) · [Qualification](../qualification/basis.md) · [Offline runtime](../qualification/offline.md) · [Core](https://github.com/blentry/noema)
