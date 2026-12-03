# SIGMA — plan maître, répartition du travail et état de progression

**Version** : 1.0 · **3 décembre 2026** · **Lead** : agent (moi) · **Validation** : vous, seul décideur.

Ce document est le point d'entrée unique. Il remplace tous les plans épars archivés dans `archive/`.
Il répond à trois questions : **où en est-on**, **qu'est-ce qui est décidé**, **par quoi on commence**.

---

## 1 · Où en est-on exactement

### Ce qui tourne aujourd'hui

| Bloc | État | Preuve |
|---|---|---|
| Application PWA (10 vues) | **opérationnelle** | `node vues.js` : 10 vues, 0 erreur JS |
| Calculs et tests | **274 tests verts**, 2 ignorés | `pytest -q` |
| Collecte BRVM | **codée, en panne depuis 42 j** | `data.json` figé au 22/10/2026 |
| Archive de prix | **262 séances** (12 mois) | `boc_archive.json` |
| Documents indexés | **1 504** (47 sociétés / 48) | `data.json` |
| Analyse par société | 3 horizons + revenu + rentabilité | `verdicts.json` |

### Ce qui n'existe pas encore, et que le CDC exige

| Exigence CDC | État réel | Bloquant ? |
|---|---|---|
| Moteurs D1–D5 séparés et versionnés | 1 moteur unique, ton agrégé | **oui** (architecture) |
| Historisation (`valid time` / `knowledge time`) | fichier écrasé à chaque collecte | **oui** (science) |
| Dossier de décision immuable | absent | oui |
| Découpage des données par société | 1 fichier de 4 Mo | non, mais lourd |
| Portefeuille réel / simulé séparés | partiel (`portefeuille` local) | non |
| Laboratoire d'hypothèses | absent | non (V2) |
| Carte d'exposition par société | absent | non (Lot 8) |

### Les trois chiffres qui commandent tout

1. **20 sociétés valorisables sur 3 exercices** (cible : 30–35).
2. **6 sociétés avec BPA**, **4 avec nombre d'actions** — alors que 1 504 documents sont indexés.
3. **42 jours sans collecte** — la donnée vieillit, l'analyse avec elle.

Aucun de ces trois chiffres ne se corrige en écrivant du code d'interface. Les deux premiers sont
**documentaires**, le troisième est **d'exploitation**.

---

## 2 · Les décisions déjà prises (ne se rediscutent plus)

| # | Décision | Pourquoi elle tient |
|---|---|---|
| 1 | **Pas de conseil, jamais** | CDC §5.5 ; votre exigence constante |
| 2 | **Aucune donnée fictive** | règle absolue, tenue depuis le début |
| 3 | **Une absence n'est jamais zéro** | CDC Annexe B ; implémenté partout |
| 4 | **Pas de seuil absolu d'exclusion** | un plafond de PER à 25 excluait 9 sociétés dont la médiane du secteur est 54,5 |
| 5 | **Unité canonique avant toute conclusion** | 24 changements d'unité entre exercices expliquaient les « sauts » |
| 6 | **Croisement propre à la société**, jamais une moyenne de marché | votre reproche initial |
| 7 | **Toute figure porte document, page, méthode** | meilleur que ce que le CDC demande |
| 8 | **Alléger, jamais ajouter** | votre exigence répétée ; mesuré en mots visibles |
| 9 | **Ce qui est réparable se répare, ce qui est irréductible se nomme** | votre correction la plus juste |

### Décisions en attente de votre arbitrage

| # | Question | Ma recommandation | Coût si on se trompe |
|---|---|---|---|
| A | Migrer le front en React ? | **Non** — aucun critère du CDC n'en dépend | 3–4 semaines perdues |
| B | Commencer par les données ou par les moteurs ? | **Données d'abord**, comme le CDC | moteurs non validables |
| C | Objectif de couverture : 30–35 sociétés ? | **Oui**, atteignable via lecture comptable | cible trop basse = produit peu utile |

---

## 3 · Répartition du travail — qui fait quoi

### Vous (non délégable)

- **Arbitrer** les trois questions ci-dessus (une phrase suffit).
- **Valider** les méthodes financières quand elles engagent une convention comptable.
- **Fournir l'accès** quand il manque (voir §5).
- **Signaler** ce qui vous paraît faux : votre œil a déjà attrapé deux erreurs que mes tests laissaient passer.

### Moi (lead dev et analyste)

- Écrire le code, les tests, les preuves, les audits.
- Mesurer avant d'affirmer, documenter les écarts, ne jamais masquer un trou.
- Proposer un ordre, tenir le rythme, revenir sur mes propres choix quand ils sont mauvais.
- **Ne jamais** publier une affirmation non vérifiée, ni une recommandation d'achat.

### Ce que je ne peux pas faire seul

- Valider la conformité juridique CI/UMOA.
- Valider les correspondances SYSCOHADA / bancaire UMOA / CIMA / IFRS.
- Télécharger les documents depuis ce bac à sable (réseau limité à GitHub/npm/PyPI) : **la collecte
  tourne sur les runners GitHub**, pas ici.

---

## 4 · Ordre d'exécution arrêté

Les lots sont petits, chacun livré testé et démontrable. Un lot ne commence pas avant que le précédent
soit vert.

| Lot | Contenu | Terminé quand… | Dépend de |
|---|---|---|---|
| **P0** | Audit lecture seule + archivage complet | rapport avec preuves E1–E4 ✅ **fait** | — |
| **P1** | Collecte fiable : borne dans la boucle, historisation datée, découpage des données | 10 séances collectées sans intervention, chaque version conservée | github |
| **P2** | Dictionnaire financier versionné + D1 (8 dimensions, statuts par champ) | un jeu de référence passe D1 avec statuts explicites | P1 |
| **P3** | D2 qualité (5 sous-dimensions, sectorisées) + cas de référence | D2 recalculable, non agrégé en note opaque | P2 |
| **P4** | D3 valorisation (multiples + fourchette + sensibilité) et D4 risques | fourchette défendable, hypothèses visibles, abstention possible | P3 |
| **P5** | D5 adéquation + portefeuille réel/simulé + TWR/MWR | réconciliation sur portefeuille test | P2 |
| **P6** | Decision Engine + dossier immuable | scénarios de conflit D2/D3/D4/D5 réussis | P3–P5 |
| **P7** | Interface alignée sur D1–D5 (3 espaces : Décisions, Portefeuille, Marché) | parcours testés, accessibilité AA | P6 |
| **P8** | Exploitation : sauvegardes, supervision, réversibilité | restauration testée, rollback possible | tout |

### Pourquoi cet ordre et pas un autre

- **P1 avant tout** : sans collecte fiable et sans historisation, aucun moteur ne peut être validé — on ne
  peut pas tester une méthode sur un fichier qui s'écrase.
- **D1 avant D2–D5** : le CDC est catégorique, chaque moteur consomme des données qualifiées. Construire D2
  sur des données non qualifiées reproduirait l'erreur actuelle.
- **L'interface en P7, pas avant** : chaque écran ajouté trop tôt doit être refait quand les moteurs
  changent. C'est exactement ce qui a produit les 5 700 mots de régression visuelle.
- **L'archive longue en parallèle de P1**, pas en préalable : elle est mesurée faisable (25 mois) et
  n'attend aucune décision de méthode.

---

## 5 · Ce dont j'ai besoin de vous, au fil de l'eau

| Besoin | Quand | Pourquoi c'est bloquant |
|---|---|---|
| **Réinitialiser l'accès GitHub** du bac à sable | **maintenant** | `git push` échoue ; le correctif décisif de collecte est bloqué en local |
| Frais réels de votre SGI (courtage + minimum) | avant P5 | sans eux, la Décision du mois reste indicative |
| Appareil principal (Android/iOS/desktop) | avant P7 | tests PWA ciblés |
| Votre définition de la « réserve de sécurité » | avant P5 | le CDC interdit tout seuil universel inventé |

---

## 6 · Ce que je garde de vos corrections, mot pour mot, comme garde-fous

- « Si on est limité à un truc on peut passer à côté de pleines de bonnes occasions » → **aucun seuil
  d'exclusion sans justification mesurée**.
- « À quoi ça sert d'afficher les limites au lieu de corriger ? » → **réparer d'abord, nommer ensuite**.
- « On s'éparpille, on dirait que tu n'as pas de plan » → **ce document existe pour ça** ; toute demande
  reçue est rangée dans un lot avant d'être codée.
- « Réduire les onglets trop chargés » → **alléger, jamais ajouter**, et le mesurer.

---

## 7 · Ce que je refuse, même si vous me le demandiez

Je le dis une fois pour que ce ne soit pas un malentendu plus tard :

1. **Promettre un rendement**, un « beau dividende », ou une date de hausse.
2. **Prévoir un cours** — aucune école sérieuse ne le fait, et le CDC l'interdit.
3. **Inventer un seuil** (payout, endettement, réserve) pour produire une conclusion propre.
4. **Déclarer un test réussi sans l'avoir exécuté** — CDC §9.6, et mon intérêt bien compris.
5. **Masquer un trou** dans une donnée par une estimation présentée comme un fait.

Ce n'est pas de la prudence de façade : chacune de ces cinq lignes a déjà été la cause d'une erreur
corrigée dans ce projet.
