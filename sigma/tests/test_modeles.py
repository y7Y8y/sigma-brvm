#!/usr/bin/env python3
"""Tests du socle : ce qui n'a pas le droit d'exister ne doit pas exister.

Chaque test correspond à une erreur réelle constatée dans l'ancien SIGMA ou
interdite par le CDC. Ils sont écrits avant le reste du système : c'est le
contrat que les moteurs devront respecter.
"""

from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from sigma.ingestion.modeles import (  # noqa: E402
    EtatDonnee, Observation, Periode, Preuve, Registre, Source, Unite,
    depuis_fcfa, vers_fcfa,
)


def obs(**kw):
    base = dict(
        concept="resultat_net",
        valeur=101_228.0,
        unite=Unite.MILLIONS_FCFA,
        periode=Periode(2025),
        societe="SGBC",
        source=Source(kind="brvm_rapport", autorite=1),
        etat=EtatDonnee.CONTROLEE,
        preuve=Preuve(document="EF 2025", page=2),
    )
    base.update(kw)
    return Observation(**base)


class AbsenceJamaisZeroTests(unittest.TestCase):
    """La règle la plus importante du CDC (Annexe B)."""

    def test_une_absence_ne_peut_pas_porter_de_valeur(self):
        for etat in (EtatDonnee.MANQUANTE, EtatDonnee.NON_PUBLIEE, EtatDonnee.NON_CALCULABLE,
                     EtatDonnee.CONTRADICTOIRE, EtatDonnee.NON_APPLICABLE):
            with self.assertRaises(ValueError, msg=f"{etat.value} avec 0"):
                obs(etat=etat, valeur=0)
            with self.assertRaises(ValueError, msg=f"{etat.value} avec 12"):
                obs(etat=etat, valeur=12.0)
            # valeur=None est le cas NORMAL d'une absence : c'est ce qu'on veut.
            o = obs(etat=etat, valeur=None, preuve=None)
            self.assertIsNone(o.valeur)

    def test_une_absence_sans_valeur_est_acceptee(self):
        o = obs(etat=EtatDonnee.NON_PUBLIEE, valeur=None, preuve=None)
        self.assertIsNone(o.valeur)
        self.assertTrue(o.etat.est_une_absence)
        self.assertFalse(o.etat.publiable)

    def test_zero_est_une_valeur_publiable_pas_une_absence(self):
        o = obs(valeur=0.0)
        self.assertEqual(o.valeur, 0.0)
        self.assertTrue(o.etat.porte_une_valeur)
        self.assertFalse(o.etat.est_une_absence)


class PreuveObligatoireTests(unittest.TestCase):
    def test_controlee_ou_validee_exige_une_preuve(self):
        for etat in (EtatDonnee.CONTROLEE, EtatDonnee.VALIDEE):
            with self.assertRaises(ValueError, msg=etat.value):
                obs(etat=etat, preuve=None)

    def test_une_extraction_brute_n_est_pas_publiable(self):
        o = obs(etat=EtatDonnee.EXTRAITE)
        self.assertFalse(o.etat.publiable, "une lecture non contrôlée ne peut pas fonder une analyse")

    def test_une_preuve_océ_doit_porter_sa_confiance(self):
        with self.assertRaises(ValueError):
            Preuve(document="scan.pdf", methode="ocr")
        p = Preuve(document="scan.pdf", methode="ocr", confiance_ocr=78.5)
        self.assertEqual(p.confiance_ocr, 78.5)


class UnitesTests(unittest.TestCase):
    """Les 24 changements d'unité de l'ancien SIGMA venaient de là."""

    def test_conversion_explicite_et_exacte(self):
        self.assertEqual(vers_fcfa(1, Unite.MILLIONS_FCFA), 1_000_000)
        self.assertEqual(vers_fcfa(1, Unite.MILLIARDS_FCFA), 1_000_000_000)
        self.assertEqual(vers_fcfa(1, Unite.MILLIERS_FCFA), 1_000)
        self.assertEqual(vers_fcfa(2.5, Unite.MILLIONS_FCFA), 2_500_000)

    def test_aller_retour_sans_perte(self):
        for unite in (Unite.FCFA, Unite.MILLIERS_FCFA, Unite.MILLIONS_FCFA, Unite.MILLIARDS_FCFA):
            self.assertAlmostEqual(depuis_fcfa(vers_fcfa(1234.5, unite), unite), 1234.5, places=6)

    def test_convertir_un_pourcentage_leve(self):
        with self.assertRaises(ValueError):
            vers_fcfa(12.0, Unite.POURCENT)
        with self.assertRaises(ValueError):
            vers_fcfa(1.2, Unite.RATIO)

    def test_la_valeur_canonique_est_toujours_en_fcfa(self):
        self.assertEqual(obs().valeur_fcfa, 101_228_000_000.0)
        o = obs(valeur=12.0, unite=Unite.POURCENT)
        self.assertIsNone(o.valeur_fcfa, "un pourcentage n'a pas de valeur en FCFA")


class PeriodeTests(unittest.TestCase):
    def test_l_exercice_n_est_jamais_devine(self):
        # Pas de valeur par défaut calculée depuis la date du jour : l'exercice
        # doit être fourni, et son origine déclarée.
        with self.assertRaises(TypeError):
            Periode()
        self.assertEqual(Periode(2025).origine, "declaree")

    def test_type_et_perimetre_sont_contraints(self):
        with self.assertRaises(ValueError):
            Periode(2025, type="trimestre")
        with self.assertRaises(ValueError):
            Periode(2025, perimetre="groupe")

    def test_la_cle_distingue_annuel_et_semestriel(self):
        self.assertEqual(Periode(2025).cle, "2025")
        self.assertEqual(Periode(2025, type="semestriel").cle, "2025S1")
        self.assertNotEqual(Periode(2025).cle, Periode(2025, type="semestriel").cle)

    def test_exercice_hors_bornes_refuse(self):
        with self.assertRaises(ValueError):
            Periode(1789)
        with self.assertRaises(ValueError):
            Periode(3200)


class VersionnementTests(unittest.TestCase):
    """Le CDC §3.8 : aucune correction ne réécrit le passé en silence."""

    def test_une_correction_cree_une_version_et_reference_l_ancienne(self):
        r = Registre()
        v1 = r.ajouter(obs(valeur=101_228.0))
        identifiant_v1 = v1.identifiant
        v2 = r.ajouter(obs(valeur=101_352.0))
        self.assertEqual(v2.version, 2)
        self.assertEqual(v2.remplace, identifiant_v1)
        self.assertEqual(len(r), 1, "une seule clé, la dernière version fait foi")

    def test_reajouter_la_meme_observation_est_idempotent(self):
        r = Registre()
        a = r.ajouter(obs(valeur=100.0))
        b = r.ajouter(obs(valeur=100.0))
        self.assertEqual(a.identifiant, b.identifiant)
        self.assertEqual(b.version, 1, "une relecture identique ne crée pas de version")

    def test_les_absences_sont_conservees_et_comptees(self):
        r = Registre()
        r.ajouter(obs(valeur=100.0))
        r.ajouter(obs(concept="dividendes_verses", etat=EtatDonnee.NON_PUBLIEE, valeur=None, preuve=None))
        self.assertEqual(len(r.absences()), 1)
        self.assertEqual(len(r.publiees()), 1, "une absence ne peut pas alimenter une analyse")

    def test_les_observations_sont_triees_par_periode(self):
        r = Registre()
        for annee in (2023, 2025, 2024):
            r.ajouter(obs(valeur=float(annee), periode=Periode(annee)))
        self.assertEqual([o.periode.cle for o in r.pour("SGBC", "resultat_net")],
                         ["2023", "2024", "2025"])


class SourceTests(unittest.TestCase):
    def test_autorite_hors_echelle_refusee(self):
        with self.assertRaises(ValueError):
            Source(kind="brvm", autorite=9)

    def test_une_source_sans_nature_refusee(self):
        with self.assertRaises(ValueError):
            Source(kind="")


if __name__ == "__main__":
    unittest.main()
