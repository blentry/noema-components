<p align="center"><img src="../../docs/assets/noema.svg" width="76" height="76" alt=""></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>68 composants &nbsp; / &nbsp; 136 cas de test prédéfinis &nbsp; / &nbsp; format de bibliothèque 2</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.fr.md">Noyau</a> &nbsp; / &nbsp; <strong>Composants</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.fr.md">Visionneuse en mode terminal</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <a href="../../docs/i18n/README.zh-CN.md">简体中文</a> · <a href="../../docs/i18n/README.zh-TW.md">繁體中文</a> · <a href="../../docs/i18n/README.ja.md">日本語</a> · <a href="../../docs/i18n/README.ko.md">한국어</a><br>
  <a href="../../docs/i18n/README.es.md">Español</a> · <strong>Français</strong> · <a href="../../docs/i18n/README.de.md">Deutsch</a> · <a href="../../docs/i18n/README.pt-BR.md">Português</a> · <a href="../../docs/i18n/README.ru.md">Русский</a>
</p>

---

**Des méthodes d’ingénierie réutilisables, des implémentations exécutables et des contrôles indépendants.**

Voici la bibliothèque locale officielle de Noema. Chaque révision décrit ses entrées, ses sorties, ses hypothèses et sa méthode de vérification. Pour effectuer des recherches dans la bibliothèque, clonez le dépôt et indiquez son répertoire racine au serveur.

## Démarrage rapide

Configurez d’abord le noyau. Exécutez ces commandes depuis le répertoire qui contient `noema/`. Si le serveur utilise déjà cette bibliothèque, vous pouvez omettre l’étape d’enregistrement. [Noyau](https://github.com/blentry/noema/blob/main/docs/i18n/README.fr.md)

```bash
git clone https://github.com/blentry/noema-components.git
codex mcp add noema -- "$PWD/noema/.venv/bin/noema-mcp" --library "$PWD/noema-components"
```

Ouvrez une nouvelle session Codex dans un projet d’ingénierie et posez la question suivante.

> Utilise Noema pour comparer l’énergie fournie par la batterie sur un même cycle de conduite, avec et sans une charge auxiliaire de 500 W. Quels paramètres du véhicule manquent encore ?

`explore` distingue les faits manquants des entrées que d’autres composants peuvent fournir. `discover` présente les schémas et le contenu de `usage.examples`. Pour récupérer un exemple, indiquez à `blob` son IRI complet. Noema distingue les données d’exemple des faits propres au projet. [Cycle de conduite](../../authoring/transport/car-cycle-energy/)

> [!NOTE]
> La recherche consulte `library.json` et `components/`. L’exécution nécessite l’environnement déclaré par l’implémentation retenue. Pour reproduire l’ensemble des résultats hors ligne, il faut aussi avoir préparé un kit. [Installation hors ligne](../../docs/qualification/offline.md)

## Le stockage réduit-il la facture ?

Dans cette simulation, un retard d’un pas de temps décale la recharge vers une plage tarifaire plus chère. Les deux scénarios utilisent le même départ électrique, la même charge et les mêmes prix de règlement. La comparaison porte sur la puissance au compteur après prise en compte des limites de fonctionnement et des pertes.

| Cas | Avec stockage | Sans stockage | Économies |
| --- | ---: | ---: | ---: |
| [`half-hour-delay-capability-energy-guard`](../../authoring/earth/storage-inverter-grid/cases.json) | 124.50 | 60.50 | **−64.00** |

Dans ce cas, le stockage augmente la facture d’environ 64. Le calcul porte uniquement sur le coût de l’énergie. Il exclut les coûts d’investissement, la dégradation de la batterie et les frais liés à la puissance appelée.

[Avec stockage](../../authoring/earth/storage-inverter-grid/) · [Sans stockage](../../authoring/earth/storage-disabled-baseline/) · [Comparaison avec et sans stockage](../../authoring/earth/storage-economic-comparison/) · [Vérification du budget](../../authoring/earth/storage-cost-ceiling/)

## Méthodes dans différents domaines

| Exemple | Points à vérifier de nouveau |
| --- | --- |
| [Route et rail](../../authoring/transport/longitudinal-balance/) | À masse constante, le même bilan des forces permet de calculer la force à partir de l’accélération ou l’inverse. Un déchargement continu oblige à modifier le modèle. |
| [Instruments de mesure](../../authoring/integration/scientific-instrument/) | Avant de réutiliser un modèle ajusté, vérifiez l’identité du capteur, la fenêtre d’observation et la plage d’étalonnage. |
| [Pompes à chaleur](../../authoring/building/boptest-building-energy-closed-loop/) | Comparez la puissance et le confort dans les mêmes conditions météorologiques et avec la même base de temps. |
| [Répartition de l’eau](../../authoring/earth/water-exchange-certificate/) | Un seul contre-exemple suffit à réfuter l’affirmation selon laquelle la solution est optimale pour tous les prix d’un intervalle. Le prix réel peut rester inconnu. |
| [Commande de mouvement](../../authoring/motion/motion-verify/USAGE.md) | Testez le même régulateur sans le modifier sur chacun des systèmes spécifiés et vérifiez indépendamment la réponse côté charge. |
| [Ordonnancement des lots](../../authoring/earth/factory-batch-model/) | Réutilisez le solveur linéaire et la méthode de preuve employés pour la répartition de l’eau. N’arrondissez une borne inférieure à l’entier supérieur que si les coûts sont nécessairement entiers. |

## Vérifier les éléments probants

Depuis la racine du dépôt, affichez les groupes de qualification et les ID des cas sans lancer de solveur.

```bash
python3 -I tools/verify_publication.py . --schedule
```

[library.json](../../library.json) · [freeze.json](../../docs/qualification/freeze.json) · [Index des cas](../../docs/qualification/basis.md) · [Installation hors ligne](../../docs/qualification/offline.md)

`spec.json` décrit la méthode, `cases.json` fixe les exemples, `check.py` contrôle une exécution et `oracle.py` en compare le résultat à une référence. Consultez les études ci-dessous pour examiner les appels réellement effectués, les travaux réutilisés et les éléments probants.

[Comparaison avec et sans stockage](../../tools/campaign/natural_studies.py) · [Répartition de l’eau](../../tools/campaign/water_study.py) · [Ordonnancement des lots](../../tools/campaign/factory_study.py) · [Pompes à chaleur](../../tools/compare_policies.py) · [Commande de mouvement](../../tools/motion_study.py) · [Produits](../../tools/accept_products.py)

Séparez les méthodes qui doivent pouvoir être utilisées, remplacées ou vérifiées indépendamment. `publish` enregistre une révision dans le projet. Après comparaison avec les connaissances existantes, `admit` consigne une décision d’admission distincte. [Guide de création de composants](../../tools/campaign/README.md)

[Architecture](https://github.com/blentry/noema/blob/main/docs/architecture/README.md) · [Référence MCP](https://github.com/blentry/noema/blob/main/docs/architecture/local-interfaces.md) · [Guide de création de composants](https://github.com/blentry/noema/blob/main/docs/architecture/knowledge-and-reuse.md) · [Éléments probants](https://github.com/blentry/noema/blob/main/docs/architecture/evidence-and-assessment.md)
