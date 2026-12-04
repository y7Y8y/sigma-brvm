# Lot P2 — L'archive des sources, et ce qu'elle révèle

*04/12/2026 · SIGMA v1 · état : livré et vérifié*

Ce lot répond mot pour mot à votre demande : **« tout réécrire avec des sources en archives stockés où on peut aller se ressourcer »**. Il livre trois choses : une archive qui contient réellement les chiffres et leurs liens, une page pour la consulter, et un diagnostic honnête de ce qui manque encore pour atteindre la cible des 30–35 sociétés valorisables.

---

## 1. Ce qui est archivé, chiffre par chiffre

| Élément | Volume | Ce que ça permet |
|---|---:|---|
| Chiffres financiers | **1 099** | chacun avec valeur, unité d'origine, exercice, société |
| Documents officiels | **1 641** | URL brvm.org, type, exercice, société |
| Lignes citées (extraits) | **1 099** | le texte exact du PDF, page incluse |
| Séances de cotation | **285** | 13 223 lignes, contrôlées à l'ingestion |
| Observations au registre | **1 126** | 1 099 avec valeur + 27 absences explicites |

**Aucun chiffre n'est publié sans son chemin de retour.** Vérification faite sur les 1 099 valeurs : **0 sans URL de document**, **0 sans page**, **0 sans ligne citée**. C'était l'objet de la demande ; c'est fait, et c'est mesuré, pas supposé.

La page `sigma/web/sources.html` rend cela consultable : recherche libre (y compris dans le texte de la ligne citée), filtre par société et par exercice, lien direct vers le PDF officiel. Un contrôle automatique (`sigma/tools/controle_sources.js`) vérifie qu'elle s'ouvre, qu'elle filtre et que ses 400 liens affichés sont tous des URL http(s) valides.

## 2. Le classement des preuves, tel qu'il est réellement

Tous les chiffres ne se valent pas, et l'archive le dit au lieu de le cacher :

| Qualité | Nombre | Signification |
|---|---:|---|
| **validée** | 319 | deux documents distincts concordent |
| **contrôlée** | 200 | la figure se recoupe dans le même document |
| **extraite** | 580 | une seule lecture, pas encore confirmée |

Un chiffre « extraite » n'est pas faux : il est **non confirmé**. L'affichage doit le distinguer, sinon nous donnons la même autorité à une lecture unique et à un recoupement.

## 3. Ce que l'archive révèle : la cible n'est pas un problème de collecte

C'est le résultat le plus important de ce lot, et il change le plan de travail.

**État actuel** : 16 sociétés valorisables sur 3 exercices (résultat net + capitaux propres), contre une cible de 30–35. Écart : 14.

**Diagnostic des 125 manques** (`sigma/data/couverture.json`) :

| Nature du manque | Nombre | Qui peut le réparer |
|---|---:|---|
| **extraction** — le document est archivé, le chiffre n'en a pas été tiré | **95** | nous, par le code |
| **comparatif** — le chiffre de N est dans l'état financier de N+1 | **9** | nous, par le code |
| **document** — aucun document de cet exercice dans l'archive | **21** | une collecte sur brvm.org |

**Conclusion nette : si nous réparons seulement notre propre extraction, 41 sociétés sur 45 passent la barre des 3 exercices complets.** Quatre seulement sont bloquées par un document absent : SEMC, SICC, SIVC, UNLC.

Autrement dit : **l'écart à la cible n'est pas un problème d'accès aux données, c'est un problème d'extraction chez nous.** Il aurait été malhonnête de lancer une campagne de collecte — ou de déclarer la cible inatteignable — sans avoir fait cette mesure. C'est fait.

## 4. Deux défauts de mon propre travail, trouvés et corrigés

- Mon diagnostic exigeait un **chiffre d'affaires** aux banques, qui n'en publient pas : il créait des manques imaginaires (95 manques au lieu de 74 pour les seuls concepts utiles). Corrigé : une banque est jugée sur son **produit net bancaire**.
- Une société dont nous n'avions **que des absences disparaissait du diagnostic**. Le trou devenait invisible, ce qui est exactement l'inverse du but. Corrigé, et verrouillé par un test.

## 5. Ce que ce lot ne fait pas, et qui vient ensuite

- **Aucune valorisation** : le lot P2 archive et mesure. Les moteurs de décision (D1→D5) viennent après la reprise d'extraction, sinon ils tourneraient sur 16 sociétés au lieu de 41.
- **Aucun chiffre inventé** : les 27 observations à unité illisible sont publiées comme **absences explicites** avec leur motif (« unité illisible : conversion refusée »), pas converties au hasard, pas supprimées.

## 6. Prochaine étape, dans l'ordre

1. **P3 — Reprise d'extraction** sur les 95 manques réparables : le document et la page sont connus, il faut lire la bonne ligne du bon tableau. Objectif mesurable : passer de 16 à ≥ 30 sociétés valorisables, sans une seule collecte nouvelle.
2. **P4 — Collecte ciblée** des 21 documents absents, dont les 4 sociétés bloquées.
3. **P5 — Dictionnaire de concepts**, puis les moteurs D1→D5.

## 7. Vérifier soi-même

```bash
cd /home/user/sigma-brvm
python3 sigma/tools/migrer_archive.py            # reconstruit l'archive depuis l'ancien SIGMA
python3 sigma/tools/diagnostic_couverture.py     # recalcule les 125 manques
python3 sigma/tools/publier_archive.py           # régénère la page consultable
python3 -m unittest discover -s sigma/tests -t . # 50 tests
node sigma/tools/controle_sources.js             # contrôle de la page
```
