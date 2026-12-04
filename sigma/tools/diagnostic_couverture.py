#!/usr/bin/env python3
"""Diagnostic de couverture : où manque-t-il quoi, et peut-on le retrouver ?

    python3 sigma/tools/diagnostic_couverture.py

Sortie : `sigma/data/couverture.json` et un tableau lisible sur la sortie
standard. Le principe est de **ne jamais appeler "trou de donnée" ce qui n'est
qu'un trou d'extraction** : si le PDF de l'exercice est dans l'archive mais que
la figure n'en a pas été tirée, le problème est réparable par notre code ; si le
PDF est absent, le problème est chez l'émetteur. Les deux n'ont pas le même
coût, et ne se racontent pas de la même façon.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
EXERCICES = (2023, 2024, 2025)
#: Ce qu'il faut au minimum pour valoriser : résultat net et capitaux propres.
BESOIN = {
    "resultat_net": "résultat net",
    "capitaux_propres": "capitaux propres",
}
#: Ce qui s'ajoute pour une évaluation par les flux ou les multiples d'activité.
COMPLEMENT = {
    "chiffre_affaires": "chiffre d'affaires",
    "produit_net_bancaire": "produit net bancaire",
}
#: Documents qui, par nature, contiennent le résultat net et les capitaux propres.
TYPES_UTILES = {"etats_financiers", "etats_financiers_approuves", "rapport_annuel",
                "rapport_activites_annuel", "resultats_consolides",
                "etats_financiers_par_secteur"}


def charger(chemin: Path) -> tuple[dict, dict]:
    registre = json.loads((RACINE / "sigma/data/registre.json").read_text(encoding="utf-8"))
    index = json.loads((RACINE / "sigma/data/documents/index.json").read_text(encoding="utf-8"))
    documents = index["documents"] if isinstance(index, dict) else index
    return registre, documents


def diagnostiquer(registre: dict, documents: list[dict]) -> dict:
    publiees = [o for o in registre["observations"] if o["valeur"] is not None]
    # Une société dont on n'a que des absences doit rester visible : sinon le
    # diagnostic effacerait précisément les cas qu'il est censé nommer.
    toutes_societes = {o["societe"] for o in registre["observations"] if o.get("societe")}
    index: dict[tuple[str, str, int], dict] = {}
    for o in publiees:
        index[(o["societe"], o["concept"], o["periode"]["exercice"])] = o

    docs_par_societe: dict[str, list[dict]] = defaultdict(list)
    for d in documents:
        if d.get("societe") and d.get("type_document") in TYPES_UTILES:
            docs_par_societe[d["societe"]].append(d)

    societes = sorted(toutes_societes)
    fiches = []
    for societe in societes:
        # Une banque ne publie pas de chiffre d'affaires mais un produit net
        # bancaire : exiger l'un de l'autre créerait des manques imaginaires.
        est_banque = any((societe, "produit_net_bancaire", e) in index for e in EXERCICES)
        attendus = dict(BESOIN)
        attendus["produit_net_bancaire" if est_banque else "chiffre_affaires"] = (
            "produit net bancaire" if est_banque else "chiffre d'affaires"
        )
        manques = []
        for exercice in EXERCICES:
            for concept, libelle in attendus.items():
                if (societe, concept, exercice) in index:
                    continue
                manques.append(_qualifier_manque(
                    societe, concept, libelle, exercice, docs_par_societe.get(societe, [])
                ))
        complets = sum(
            1 for e in EXERCICES
            if all((societe, c, e) in index for c in BESOIN)
        )
        activite = "banque" if est_banque else "entreprise"
        nature = Counter(m["nature"] for m in manques)
        fiches.append({
            "societe": societe,
            "activite": activite,
            "exercices_complets": complets,
            "valorisable": complets == len(EXERCICES),
            "manques": manques,
            # manques qui dépendent de nous (extraction / comparatif) ou non (document absent)
            "manques_etrangers": sum(1 for m in manques if m["nature"] == "document" and m["concept"] in BESOIN),
            "repartition": dict(nature),
        })

    return {
        "exercices": list(EXERCICES),
        "societes": fiches,
        "synthese": _synthese(fiches),
    }


def _qualifier_manque(societe: str, concept: str, libelle: str, exercice: int,
                      documents: list[dict]) -> dict:
    """Trois natures de manque, trois réponses différentes."""
    candidats = [d for d in documents if d.get("exercice") == exercice]
    if candidats:
        nature = "extraction"      # le document est là, le chiffre n'a pas été tiré
        sortie = "relancer l'extraction sur le document archivé"
    else:
        # Un état financier d'un exercice postérieur contient le comparatif N-1.
        comparatifs = [d for d in documents if (d.get("exercice") or 0) == exercice + 1]
        if comparatifs and exercice == EXERCICES[0]:
            nature = "comparatif"  # récupérable dans le document de N+1
            sortie = "lire la colonne comparative du document suivant"
        else:
            nature = "document"    # aucun document de cet exercice dans l'archive
            sortie = "recollecter sur brvm.org (document absent de l'archive)"
    return {
        "societe": societe, "concept": concept, "libelle": libelle,
        "exercice": exercice, "nature": nature, "sortie": sortie,
        "documents_de_l_exercice": [
            {"titre": d.get("titre"), "url": d.get("url")} for d in candidats[:3]
        ],
    }


def _synthese(fiches: list[dict]) -> dict:
    valorisables = [f["societe"] for f in fiches if f["valorisable"]]
    natures = Counter()
    for f in fiches:
        for m in f["manques"]:
            natures[m["nature"]] += 1
    return {
        "societes_avec_donnees": len(fiches),
        "valorisables_3_exercices": len(valorisables),
        "liste_valorisables": valorisables,
        "cible": "30 à 35",
        "ecart_a_la_cible": max(0, 30 - len(valorisables)),
        "manques_par_nature": dict(natures),
        "repartition_exercices_complets": dict(Counter(f["exercices_complets"] for f in fiches)),
        # Combien de sociétés deviendraient valorisables si l'on réparait
        # seulement nos propres extractions (document présent, chiffre non tiré)
        # et les comparatifs : aucune collecte nouvelle n'est nécessaire.
        "valorisables_si_extraction_reprise": sum(
            1 for f in fiches if f["manques_etrangers"] == 0
        ),
        "societes_bloquees_par_un_document_absent": [
            f["societe"] for f in fiches if f["manques_etrangers"] > 0
        ],
    }


def main() -> int:
    analyseur = argparse.ArgumentParser(description=__doc__,
                                       formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--sortie", type=Path, default=RACINE / "sigma/data/couverture.json")
    analyseur.add_argument("--detail", action="store_true", help="afficher chaque manque")
    args = analyseur.parse_args()

    registre, documents = charger(args.sortie)
    resultat = diagnostiquer(registre, documents)
    args.sortie.write_text(json.dumps(resultat, ensure_ascii=False, indent=1), encoding="utf-8")

    s = resultat["synthese"]
    print(f"Sociétés avec au moins un chiffre : {s['societes_avec_donnees']}")
    print(f"Valorisables sur {len(EXERCICES)} exercices (résultat net + capitaux propres) : "
          f"{s['valorisables_3_exercices']}  (cible {s['cible']}, écart {s['ecart_a_la_cible']})")
    print("Manques, par nature : " + ", ".join(f"{k} {v}" for k, v in sorted(s["manques_par_nature"].items())))
    print("Exercices complets par société : "
          + ", ".join(f"{k}→{v} société(s)" for k, v in sorted(s["repartition_exercices_complets"].items())))
    if args.detail:
        print()
        for f in resultat["societes"]:
            if not f["valorisable"]:
                print(f"{f['societe']:6s} {f['exercices_complets']}/3  " + " | ".join(
                    f"{m['libelle'][:16]} {m['exercice']} : {m['nature']}" for m in f["manques"][:4]
                ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
