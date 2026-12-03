# Lot P1 — la collecte cesse de détruire ce qu'elle ne sait pas refaire

**3 décembre 2026** · commit concerné : sur `arena/4779ff84-sigma-brvm`

## Le fait, découvert pendant l'audit et vérifié dans l'historique Git

La collecte du 27 novembre a publié un `data.json` **sans aucune série comptable** :

| Version | Généré | Sociétés avec série | BPA | Figures recoupées |
|---|---|---:|---:|---:|
| `8182025` (22/10) | 2026-10-22 | **45 / 48** | 6 | 352 |
| `fab0e8c` (27/11, robot) | 2026-11-27 | **0 / 48** | 0 | 0 |

Sept tests sont tombés d'un coup. Le fichier a été restauré depuis `8182025`, et les verdicts
régénérés (21 sociétés valorisables).

**Ce n'est pas une régression de code : c'est une régression de contrat.** Rien n'empêchait une collecte
partielle d'écraser une publication complète. Le CDC l'interdit formellement (§6.2 : « un échec partiel ne
doit jamais écraser la dernière version valide »). Le garde-fou existait pour la fraîcheur, pas pour la
richesse.

## Ce que ce lot change

### 1 · Historisation (exigence non négociable du CDC §3.8)

Chaque publication est désormais **conservée sous sa date** dans `web/data/snapshots/data_AAAA-MM-JJ.json`,
avec un `index.json` qui porte les métadonnées (sociétés, séances, documents, avertissements).

- l'archive est la **copie exacte** du fichier publié — pas une reconstruction ;
- **une seule version par jour** : la dernière de la journée fait foi ;
- **un jour passé n'est jamais réécrit**. Un test le vérifie explicitement.

C'est la condition de tout le reste : sans versions datées, on ne peut ni reconstruire ce que SIGMA savait
le 12 mars, ni tester une méthode sans biais rétrospectif (Laboratoire du CDC v1.2 §16.6).

### 2 · Un contrôle d'échelle sur chaque ligne du BOC

Le BOC publie, pour chaque valeur, un cours de référence qui sert de base au plafond/plancher. Le cours du
jour en est donc proche — la BRVM plafonne à ±7,5 % par séance.

Un rapport voisin de 10, 100 ou 1 000 trahit une colonne lue dans une autre unité. Cas réel trouvé :
**BOC du 23/10/2026, ligne SNTS = 43 850 pour une référence de 4 385**. Une ligne sur 13 224, qui
fabriquait une chute de −89 % inexistante.

Traitement : la ligne est **écartée et signalée**, jamais corrigée. Corriger supposerait de deviner laquelle
des deux valeurs est juste — le CDC l'interdit (§6.5 : « bloquer, ne pas deviner »).

### 3 · Neutralisation des divisions de nominal

Le même contrôle a révélé la vraie nature du phénomène : **ce ne sont pas des chutes, ce sont des divisions
de titre**. La preuve est dans le BOC lui-même — le cours de référence du 26/10 vaut 4 385, soit exactement
la clôture du 23/10 divisée par 10.

Sans traitement, la trajectoire affichait :

| | Avant | Après |
|---|---:|---:|
| SNTS, achat au 02/01/2026 | **−85,57 %** | **+44,26 %** |

Les deux chiffres sont faux si l'on ignore la division ; un seul est honnête. Les cours antérieurs à
l'opération sont ajustés, et **l'opération est publiée avec l'étude**, jamais appliquée en silence.

Deux opérations détectées dans l'archive : SNTS (26/10/2026, ÷10) et FTSC (26/09/2025, ×0,541).

## Ma propre erreur, qu'il faut consigner

En cherchant à « corriger » la ligne SNTS, j'ai d'abord ramené le cours à l'échelle de la référence
(43 850 → 4 385). **C'était faux** : cela détruisait la clôture réelle du 23/10 et laissait un saut
résiduel. La valeur publiée a été restaurée, et la correction remplacée par un ajustement de série.

C'est exactement le piège que le CDC décrit : corriger une donnée sans preuve revient à fabriquer un fait.
Le test de référence SNTS a été le garde-fou — il a échoué tant que la correction était fausse.

## Vérifications

| Contrôle | Résultat |
|---|---|
| `pytest` | **287 réussis**, 2 ignorés (matrice v2.1.4 absente) |
| Tests ajoutés | 9 (4 historisation, 5 contrôle d'échelle, 5 opérations sur titre dont 1 de référence) |
| Rendu des vues (jsdom) | **10 vues, 0 erreur JavaScript** |
| Données restaurées | `data.json` du 22/10 : 45 séries, 6 BPA, 352 figures recoupées |
| Intégrité de l'archive | 1 opération SNTS, 1 opération FTSC, publiées dans le JSON |

## Ce qui reste ouvert en P1

1. **Refuser une publication appauvrie** : le contrôle n'existe pas encore. Il faut un garde-fou
   automatique : si une collecte produit moins de séries comptables que la version précédente, elle
   publie ses données de marché mais **ne remplace pas** le bloc fondamentaux.
2. **Découpage des données par société** (`manifest.json`, `companies/{TICKER}.json`) : 4 Mo sur une
   connexion mobile, c'est le premier facteur de lenteur perçue.
3. **Relancer une collecte bornée** depuis le code corrigé (le correctif de budget est maintenant publié),
   pour vérifier en conditions réelles le journal par étape et le rapport de run.
