#!/usr/bin/env python3
"""Migration SIGMA v0 → v1 : verser l'existant dans l'archive des sources.

Rien n'est inventé. Ce script **relit** ce que l'ancien SIGMA avait collecté
(`boc_archive.json`, `data.json`) et le réécrit dans le format v1 :

    sigma/data/seances/AAAA-MM-JJ.json      une séance de cotation, contrôlée
    sigma/data/documents/index.json          un document par source, avec URL et empreinte
    sigma/data/documents/index.md            le même, lisible à l'œil nu
    sigma/data/documents/extraits/*.json     les lignes exactes citées
    sigma/data/registre.json                 les observations financières, versionnées

Ce que la migration conserve, et qui est le vrai capital du projet :
- l'URL officielle de chaque document ;
- l'empreinte du PDF lu quand elle existe ;
- la page et la ligne exactes de chaque chiffre ;
- la méthode d'extraction et la confiance OCR ;
- le statut de recoupement (une seule lecture, ou deux documents concordants).

Ce qu'elle refuse de faire : compléter un trou, corriger un chiffre, convertir une
unité sans le dire. Une figure dont l'unité n'est pas lisible devient une absence
explicite, pas un zéro.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE))

from sigma.ingestion.archive_sources import ArchiveSources, DocumentSource  # noqa: E402
from sigma.ingestion.cours import LigneCours, Seance, controler_lignes, ecrire_seance  # noqa: E402
from sigma.ingestion.modeles import (  # noqa: E402
    EtatDonnee, Observation, Periode, Preuve, Registre, Source, Unite,
)

#: Les libellés d'unité rencontrés dans les PDF BRVM, convertis explicitement.
UNITES_CONNUES = {
    "en fcfa": Unite.FCFA,
    "fcfa": Unite.FCFA,
    "en milliers de fcfa": Unite.MILLIERS_FCFA,
    "milliers de fcfa": Unite.MILLIERS_FCFA,
    "en millions de fcfa": Unite.MILLIONS_FCFA,
    "millions de fcfa": Unite.MILLIONS_FCFA,
    "en milliards de fcfa": Unite.MILLIARDS_FCFA,
    "milliards de fcfa": Unite.MILLIARDS_FCFA,
}

#: Correspondance entre les concepts de l'ancien SIGMA et ceux de v1.
CONCEPTS = {
    "resultat_net": "resultat_net",
    "resultat_net_part_groupe": "resultat_net_part_groupe",
    "chiffre_affaires": "chiffre_affaires",
    "produit_net_bancaire": "produit_net_bancaire",
    "capitaux_propres": "capitaux_propres",
    "total_bilan": "total_bilan",
    "flux_tresorerie_operationnel": "flux_tresorerie_operationnel",
    "investissements_immobilisations": "investissements_immobilisations",
    "dettes_financieres": "dettes_financieres",
    "dettes_financieres_courantes": "dettes_financieres_courantes",
    "dettes_financieres_non_courantes": "dettes_financieres_non_courantes",
    "tresorerie_equivalents": "tresorerie_equivalents",
    "dividendes_verses": "dividendes_verses",
    "benefice_par_action": "bpa_publie",
    "nombre_actions_fin_exercice": "nombre_actions_fin_exercice",
    "nombre_actions_moyen_pondere": "nombre_actions_moyen_pondere",
}


def unite_depuis_libelle(libelle: str | None, valeur_kind: str | None) -> Unite | None:
    """Traduit un libellé d'unité, ou retourne None si elle n'est pas lisible.

    Un None ici n'est pas un détail : c'est ce qui empêche de convertir à
    l'aveugle. L'observation deviendra une absence explicite.
    """
    if libelle:
        cle = " ".join(str(libelle).strip().lower().split())
        if cle in UNITES_CONNUES:
            return UNITES_CONNUES[cle]
    if valeur_kind == "fcfa":
        return Unite.FCFA          # l'ancien SIGMA stockait déjà en FCFA
    return None


def migrer_seances(source: Path, destination: Path) -> dict[str, int]:
    """boc_archive.json → une séance par fichier, contrôlée comme à la collecte."""
    brut = json.loads(source.read_text(encoding="utf-8"))
    champs = brut.get("row_fields") or []
    positions = {nom: i for i, nom in enumerate(champs)}
    ecrites, ecartees_total, deja = 0, 0, 0
    for session in brut.get("sessions") or []:
        jour = session.get("date")
        if not jour:
            continue
        lignes = []
        for ticker, valeurs in (session.get("rows") or {}).items():
            def champ(nom):
                i = positions.get(nom)
                return valeurs[i] if i is not None and i < len(valeurs) else None
            if champ("close") is None:
                continue
            lignes.append(
                LigneCours(
                    ticker=ticker,
                    close=champ("close"),
                    previous_close=champ("previous_close"),
                    reference_price=champ("reference_price"),
                    open=champ("open"),
                    volume=champ("volume"),
                    traded_value_fcfa=champ("traded_value_fcfa"),
                    variation_pct=champ("variation_pct"),
                    per=champ("per"),
                )
            )
        saines, ecartees = controler_lignes(lignes)
        seance = Seance(
            date_seance=date.fromisoformat(jour),
            url=session.get("url"),
            empreinte=session.get("sha256"),
            composite=session.get("composite_level"),
            lignes=saines,
            ecartees=ecartees,
        )
        try:
            ecrire_seance(seance, destination)
            ecrites += 1
            ecartees_total += len(ecartees)
        except FileExistsError:
            deja += 1
    return {"seances_ecrites": ecrites, "deja_presentes": deja, "lignes_ecartees": ecartees_total}


def migrer_documents_et_observations(source: Path, archive: ArchiveSources,
                                      registre: Registre) -> dict[str, int]:
    """data.json → documents indexés + observations avec preuve et unité."""
    brut = json.loads(source.read_text(encoding="utf-8"))
    documents = 0
    observations = 0
    unites_illisibles = 0
    for societe in brut.get("companies") or []:
        ticker = societe.get("ticker")
        #: libellé de document → URL officielle, pour que chaque observation sache
        #: où retourner. Sans cela, un chiffre serait vérifiable « dans un
        #: document » sans qu'on puisse retrouver lequel.
        url_par_libelle: dict[str, str] = {}
        for document in societe.get("documents") or []:
            url = document.get("url")
            nom = document.get("label") or document.get("titre") or "document sans titre"
            identifiant = _identifiant_document(ticker, document.get("exercice"), nom)
            archive.enregistrer(
                DocumentSource(
                    identifiant=identifiant,
                    url=url,
                    source="brvm_rapport",
                    societe=ticker,
                    exercice=document.get("exercice") if isinstance(document.get("exercice"), int) else None,
                    type_document=document.get("doc_type") or "autre",
                    titre=nom,
                    publie_le=_date_iso(document.get("published_at") or document.get("date_publication")),
                    lu_le=date.today(),
                    empreinte=document.get("sha256") or document.get("empreinte"),
                )
            )
            documents += 1
            if url and nom:
                url_par_libelle[nom] = url

        for exercice in societe.get("fundamentals", {}).get("series") or []:
            annee = exercice.get("exercice")
            if not isinstance(annee, int):
                continue
            for concept_source, figure in (exercice.get("figures") or {}).items():
                concept = CONCEPTS.get(concept_source)
                if not concept or not isinstance(figure, dict):
                    continue
                valeur = figure.get("value")
                if valeur is None:
                    continue
                unite = unite_depuis_libelle(figure.get("unit_label"), figure.get("value_kind"))
                if unite is None:
                    unites_illisibles += 1
                    registre.ajouter(
                        Observation(
                            concept=concept, valeur=None, unite=Unite.FCFA,
                            periode=Periode(annee), societe=ticker,
                            source=Source(kind="brvm_rapport", autorite=1),
                            etat=EtatDonnee.MANQUANTE,
                            commentaire=f"unité illisible ({figure.get('unit_label')!r}) : conversion refusée",
                        )
                    )
                    continue
                etat = _etat_depuis_confiance(figure.get("confidence"))
                preuve = _preuve(figure)
                url_document = url_par_libelle.get(preuve.document if preuve else "")
                registre.ajouter(
                    Observation(
                        concept=concept, valeur=valeur, unite=unite,
                        periode=Periode(annee), societe=ticker,
                        source=Source(kind="brvm_rapport", url=url_document, autorite=1),
                        etat=etat, preuve=preuve,
                    )
                )
                observations += 1
                # La ligne exacte est conservée : elle permet de contester un
                # chiffre sans ouvrir le PDF.
                if preuve and preuve.ligne and preuve.document in url_par_libelle:
                    archive.enregistrer(
                        DocumentSource(
                            identifiant=_identifiant_document(ticker, annee, preuve.document),
                            url=url_par_libelle[preuve.document],
                            source="brvm_rapport", societe=ticker, exercice=annee,
                            type_document="etats_financiers", titre=preuve.document,
                            lu_le=date.today(),
                        ),
                        [{"page": preuve.page, "ligne": preuve.ligne, "concept": concept,
                          "societe": ticker, "exercice": annee,
                          "methode": preuve.methode, "confiance_ocr": preuve.confiance_ocr}],
                    )
    return {"documents": documents, "observations": observations,
            "unites_illisibles": unites_illisibles}


def _identifiant_document(ticker: str | None, exercice, titre: str) -> str:
    """Identifiant stable et lisible — `hash()` change à chaque exécution."""
    import hashlib

    empreinte = hashlib.sha1(f"{titre}".encode("utf-8")).hexdigest()[:8]
    return f"{ticker or 'ND'}-{exercice if isinstance(exercice, int) else 'nd'}-{empreinte}"


def _date_iso(brut) -> date | None:
    if not brut:
        return None
    try:
        return date.fromisoformat(str(brut)[:10])
    except ValueError:
        return None


def _etat_depuis_confiance(confiance: str | None) -> EtatDonnee:
    """Une lecture unique n'est pas une donnée contrôlée. On ne triche pas."""
    if confiance == "confirme_deux_documents":
        return EtatDonnee.VALIDEE
    if confiance == "recoupe_dans_le_document":
        return EtatDonnee.CONTROLEE
    return EtatDonnee.EXTRAITE


def _preuve(figure: dict) -> Preuve | None:
    evidences = figure.get("evidence") or []
    premiere = evidences[0] if evidences and isinstance(evidences[0], dict) else {}
    document = premiere.get("document_label") or figure.get("label") or "document non nommé"
    methode = "ocr" if "ocr" in str(figure.get("extraction_method") or "").lower() else "texte_natif"
    confiance = figure.get("ocr_confidence")
    return Preuve(
        document=document,
        page=premiere.get("page"),
        ligne=(premiere.get("line") or "")[:300] or None,
        methode=methode,
        confiance_ocr=float(confiance) if (methode == "ocr" and confiance is not None) else None,
    )


def main() -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--archive-boc", type=Path,
                           default=RACINE / "sigma-app" / "web" / "data" / "boc_archive.json")
    analyseur.add_argument("--data", type=Path,
                           default=RACINE / "sigma-app" / "web" / "data" / "data.json")
    analyseur.add_argument("--sortie", type=Path, default=RACINE / "sigma" / "data")
    args = analyseur.parse_args()

    if not args.archive_boc.exists() or not args.data.exists():
        print("[SIGMA v1] sources absentes : l'ancien SIGMA n'a pas de données à migrer", file=sys.stderr)
        return 1

    bilan: dict[str, object] = {}
    bilan["seances"] = migrer_seances(args.archive_boc, args.sortie / "seances")

    archive = ArchiveSources(args.sortie / "documents")
    registre = Registre()
    bilan["contenu"] = migrer_documents_et_observations(args.data, archive, registre)
    bilan["archive"] = archive.ecrire()
    registre.ecrire(args.sortie / "registre.json")

    problemes = archive.verifier_integrite()
    bilan["integrite"] = f"{len(problemes)} document(s) sans extrait conservé"
    bilan["observations_registre"] = {
        "total": len(registre),
        "publiables": len(registre.publiees()),
        "absences": len(registre.absences()),
    }
    print(json.dumps(bilan, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
