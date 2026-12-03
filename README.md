# SIGMA BRVM — Analyser · Comprendre · Anticiper

Système d'aide à la décision pour les sociétés cotées à la Bourse Régionale des Valeurs Mobilières.
Application personnelle, statique, sans backend.

## Par où commencer la lecture

| Document | Rôle |
|---|---|
| **`docs/PLAN_MAITRE.md`** | **point d'entrée** : état réel, décisions, répartition du travail, ordre des lots |
| `docs/audit_p0_2026-12-03.md` | audit en lecture seule du dépôt, avec preuves E1–E4 |
| `docs/ARCHIVE.md` | tout l'historique du projet, classé et conservé |
| `archive/01-cadrage/` | CDC maître (03/12/2026) et CDC produit v1.2 (références de travail) |

## Structure

```
.github/workflows/     collecte planifiée (runners GitHub, seuls à avoir accès à brvm.org)
archive/               tout l'antérieur, déplacé et conservé
docs/                  pilotage courant
sigma-app/
  ingestion/           collecte BRVM, extraction PDF/OCR, calculs, verdicts
  web/                 PWA (index.html, app.js, styles.css, sw.js) + données publiées
  tests/               tests Python des formules et de l'ingestion
  tools/               sonde des sources, tests d'interface jsdom
```

## Règles non négociables

1. Aucune donnée fictive. Une absence n'est jamais zéro.
2. Tout chiffre porte sa source, sa date et sa méthode d'obtention.
3. Aucun libellé d'achat ou de vente : SIGMA éclaire, ne recommande pas.
4. Une méthode se versionne ; un changement ne réécrit pas le passé.
5. Un test non exécuté n'est pas un test réussi.

## Vérifier l'état

```bash
cd sigma-app && python -m pytest -q                 # tests des calculs et de l'ingestion
cd sigma-app/tools/smoke && node vues.js            # rendu des 10 vues, erreurs JS
```
