#!/usr/bin/env python3
"""Tests de l'archive des sources — « où aller se ressourcer ».

Ce que ces tests protègent : il doit toujours être possible de retrouver le
document d'où vient un chiffre, même des mois plus tard, même si le site de
l'émetteur a changé.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from sigma.ingestion.archive_sources import (  # noqa: E402
    ArchiveSources, DocumentSource, empreinte_fichier,
)


def doc(**kw):
    base = dict(
        identifiant="SGBC-2025-EF",
        url="https://www.brvm.org/fr/rapports-societes-cotees",
        source="brvm_rapport",
        societe="SGBC",
        exercice=2025,
        type_document="etats_financiers",
        titre="États financiers SYSCOHADA et IFRS — exercice 2025",
        publie_le=date(2026, 4, 15),
        lu_le=date(2026, 12, 3),
        empreinte="a" * 64,
        extraction={"texte_natif": 14, "ocr": 2},
    )
    base.update(kw)
    return DocumentSource(**base)


class ExigenceDeTraçabilitéTests(unittest.TestCase):
    def test_un_document_sans_url_ni_empreinte_est_refuse(self):
        # Sans l'un des deux, il est introuvable : donc invérifiable.
        with self.assertRaises(ValueError):
            doc(url=None, empreinte=None)

    def test_un_document_avec_empreinte_seule_est_accepte(self):
        d = doc(url=None)
        self.assertEqual(d.empreinte, "a" * 64)

    def test_un_document_avec_url_seule_est_accepte(self):
        d = doc(empreinte=None)
        self.assertIsNotNone(d.url)

    def test_l_empreinte_est_stable(self):
        contenu = b"%PDF-1.7 contenu factice"
        self.assertEqual(empreinte_fichier(contenu), empreinte_fichier(contenu))
        self.assertEqual(len(empreinte_fichier(contenu)), 64)
        self.assertNotEqual(empreinte_fichier(contenu), empreinte_fichier(contenu + b" "))


class PersistanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.racine = Path(self.tmp.name) / "documents"

    def tearDown(self):
        self.tmp.cleanup()

    def test_l_index_est_relu_a_l_identique(self):
        archive = ArchiveSources(self.racine)
        archive.enregistrer(doc(), [{"page": 2, "ligne": "Résultat Net 101 228", "concept": "resultat_net"}])
        compte = archive.ecrire()
        self.assertEqual(compte["documents"], 1)
        self.assertEqual(compte["extraits"], 1)

        relue = ArchiveSources(self.racine)
        self.assertIn("SGBC-2025-EF", relue.documents)
        d = relue.documents["SGBC-2025-EF"]
        self.assertEqual(d.exercice, 2025)
        self.assertEqual(d.publie_le, date(2026, 4, 15))

    def test_les_lignes_citees_sont_conservees_et_dedupliquees(self):
        archive = ArchiveSources(self.racine)
        ligne = {"page": 2, "ligne": "Résultat Net 101 228", "concept": "resultat_net"}
        archive.enregistrer(doc(), [ligne])
        archive.enregistrer(doc(), [ligne, {"page": 4, "ligne": "Résultat Net 101 352", "concept": "resultat_net"}])
        archive.ecrire()
        fichier = self.racine / "extraits" / f"{'a' * 64}.json"
        contenu = json.loads(fichier.read_text(encoding="utf-8"))
        self.assertEqual(len(contenu["lignes"]), 2, "relire un document ne gonfle pas l'archive")

    def test_un_index_lisible_par_un_humain_est_ecrit(self):
        archive = ArchiveSources(self.racine)
        archive.enregistrer(doc())
        archive.ecrire()
        md = (self.racine / "index.md").read_text(encoding="utf-8")
        self.assertIn("SGBC", md)
        self.assertIn("2025", md)
        self.assertIn("https://www.brvm.org", md, "le lien officiel doit être cliquable")
        self.assertIn("ne contient pas", md, "ce qui n'est pas archivé doit être dit")

    def test_une_societe_sans_document_est_visible_par_son_absence(self):
        archive = ArchiveSources(self.racine)
        archive.enregistrer(doc())
        archive.ecrire()
        md = (self.racine / "index.md").read_text(encoding="utf-8")
        self.assertNotIn("NSBC", md)


class IntegriteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.racine = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_des_chiffres_sans_extrait_sont_signales(self):
        archive = ArchiveSources(self.racine)
        archive.enregistrer(doc(extraction={"texte_natif": 14}))
        archive.ecrire()
        problemes = archive.verifier_integrite()
        self.assertTrue(problemes)
        self.assertIn("SGBC-2025-EF", problemes[0])

    def test_des_chiffres_avec_extrait_ne_sont_pas_signales(self):
        archive = ArchiveSources(self.racine)
        archive.enregistrer(doc(extraction={"texte_natif": 14}), [{"page": 2, "ligne": "x"}])
        archive.ecrire()
        self.assertEqual(archive.verifier_integrite(), [])

    def test_un_index_corrompu_ne_fait_pas_tout_perdre(self):
        self.racine.mkdir(parents=True, exist_ok=True)
        (self.racine / "index.json").write_text("{ceci n'est pas du json", encoding="utf-8")
        archive = ArchiveSources(self.racine)     # ne doit pas lever
        self.assertEqual(len(archive.documents), 0)


if __name__ == "__main__":
    unittest.main()
