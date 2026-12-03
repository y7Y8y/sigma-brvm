# Archives — tout l'historique du projet, classé

Tout ce qui a précédé la restructuration du 3 décembre 2026 est conservé ici, **déplacé, pas supprimé**.
Aucun fichier de travail antérieur n'a été effacé : le CDC maître et v1.2 exigent tous deux que rien ne
soit réécrit silencieusement.

## 01-cadrage — les documents de conception

| Fichier | Ce que c'est | Statut aujourd'hui |
|---|---|---|
| `SIGMA_BRVM_CDC_MAITRE_INTEGRAL_CONSOLIDE.pdf` | **CDC maître, 29 p., 03/12/2026** — D1–D5, BOC, data engine, tests, maturité | **référence de travail** |
| `SIGMA-BRVM_Cahier-des-Charges_v1.2.pdf` | CDC produit v1.2, 38 p. — vision, écrans, design system, lots 0–9 | **référence de travail** |
| `SIGMA-BRVM_Cahier-des-Charges_v1.md` | première version | historique |
| `planche-marque-SIGMA.png` | planche de marque et maquette normative | **norme visuelle** |
| `SIGMA-BRVM_plan-signaux-valorisation_2026-10-24.md` | plan de signaux et valorisation | historique |
| `SIGMA-BRVM_recap-modules_2026-10-22.md` | récapitulatif des modules | historique |
| `SIGMA-BRVM_tout-ce-qui-reste-a-construire_2026-10-24.md` | reste-à-faire initial (remplacé par `docs/PLAN_MAITRE.md`) | historique |

## 02-transmission-2026-10-26 — le dossier de transmission

| Fichier | Ce que c'est |
|---|---|
| `00_LISEZ-MOI_DABORD_transmission_SIGMA_2026-10-26.md` | point d'entrée du dossier de transmission |
| `DECISIONS_2026-10-26_JOURNAL.md` | décisions prises à la transmission |
| `REPRISE_2026-10-26_ETAT_VERIFIE.md` | état vérifié au 26/10 |
| `MANIFESTE_FICHIERS.csv` | inventaire des fichiers (1 054 lignes) |
| `SIGMA_ce_que_lapp_peut_dire_2026-10-26.md` | périmètre de ce que SIGMA peut affirmer |
| `SIGMA_pour-vous_explique-simplement_2026-10-26.md` | explication non technique |
| `SIGMA_objectif_atteignable_2026-10-26.md` | objectif atteignable |
| `SIGMA-BRVM_transmission-complete_2026-10-26.zip` | archive complète d'origine |

## 03-mise-en-ligne

`SIGMA_mettre_en_ligne_GitHub_Pages.md`, `index-original.html` (page de redirection), `docs/` (modèles de
workflows d'origine, remplacés par le workflow à la racine du dépôt).

## 04-audits-et-mesures — toutes les mesures faites

Chaque sous-dossier contient une mesure datée, avec ses chiffres et ses conclusions :

| Dossier | Ce qu'il contient |
|---|---|
| `audits/densite_2026-10-28/` | comptage des mots visibles par écran (16 242 → 12 488) |
| `audits/charte_2026-10-28/` | application de la charte graphique |
| `audits/sortie_2026-10-28/` | revue de sortie sur les 48 sociétés |
| `audits/revenu_2026-10-28/` | trois preuves du revenu (régularité, financement, couverture) |
| `audits/prevision_2026-10-28/` | module de prévision et ses limites |
| `audits/reparation_2026-10-28/` | « réparer au lieu d'afficher » : ROE 0 → 32 |
| `audits/allègement_2026-10-28/` | bilan de l'allègement visuel |
| `audits/verdict_2026-10-28/` | construction du moteur 3 horizons |
| `audits/temps_reel_2026-10-28/` | diagnostic temps réel |
| `audits/acces_2026-10-28/` | diagnostic de l'accès aux sources |
| (+ dossiers antérieurs) | BPA 480, contre-lectures d'extraction, correctifs SPHC/TTLS, etc. |
| `sonde/` | **mesures réelles des sources BRVM** (26/11) — joignabilité, débit, profondeur |
| `collecte/` | rapports de run de collecte (créé au prochain run) |

## 05 — ce qui reste dans le dépôt actif

- `sigma-app/` — le produit (ingestion, web, tests, outils).
- `docs/` — le pilotage courant : `PLAN_MAITRE.md`, `audit_p0_2026-12-03.md`, `ARCHIVE.md`.
- `.github/workflows/` — la collecte planifiée.

## Règle d'archivage

Un document est archivé quand il est **remplacé** par un document de pilotage plus récent, ou quand il
décrit un état du produit qui n'est plus vrai. Il n'est jamais supprimé : un audit ou un plan daté est une
preuve de ce qui était su à cette date.
