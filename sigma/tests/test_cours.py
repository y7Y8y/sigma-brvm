#!/usr/bin/env python3
"""Tests des cours — les deux erreurs réelles de l'ancien SIGMA doivent rester
impossibles, même après réécriture."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from sigma.ingestion.cours import (  # noqa: E402
    LigneCours, Seance, controler_lignes, ecrire_seance, lire_seances,
    operations_sur_titre, serie_continue,
)


def seance(jour: str, ticker: str, close: float, reference: float,
           precedent: float | None = None) -> Seance:
    return Seance(
        date_seance=date.fromisoformat(jour),
        lignes={ticker: LigneCours(ticker=ticker, close=close, reference_price=reference,
                                   previous_close=precedent if precedent is not None else reference)},
    )


class EchelleTests(unittest.TestCase):
    """Cas réel : BOC du 23/10/2026, SNTS = 43 850 pour une référence de 4 385."""

    def test_le_cas_reel_est_ecarte(self):
        ligne = LigneCours("SNTS", close=43850, previous_close=42000, reference_price=4385)
        saines, ecartees = controler_lignes([ligne])
        self.assertNotIn("SNTS", saines)
        self.assertIn("×10.00", ecartees["SNTS"])

    def test_une_variation_normale_est_conservee(self):
        lignes = [
            LigneCours("SNTS", close=4700, reference_price=4425),
            LigneCours("SGBC", close=35925, reference_price=39000),   # −7,5 %, plancher
            LigneCours("BOAC", close=10750, reference_price=10000),   # +7,5 %, plafond
        ]
        saines, ecartees = controler_lignes(lignes)
        self.assertEqual(len(saines), 3)
        self.assertEqual(ecartees, {})

    def test_une_ligne_fautive_n_emporte_pas_les_autres(self):
        lignes = [
            LigneCours("SNTS", close=43850, reference_price=4385),
            LigneCours("SGBC", close=37000, reference_price=39000),
            LigneCours("ONTBF", close=2800, reference_price=3115),
        ]
        saines, ecartees = controler_lignes(lignes)
        self.assertEqual(set(saines), {"SGBC", "ONTBF"})
        self.assertEqual(set(ecartees), {"SNTS"})

    def test_le_cours_ecarte_n_est_jamais_corrige(self):
        # On écarte, on ne devine pas : la ligne fautive ne doit pas réapparaître
        # avec une valeur inventée.
        ligne = LigneCours("SNTS", close=43850, reference_price=4385)
        saines, _ = controler_lignes([ligne])
        self.assertNotIn("SNTS", saines)


class OperationSurTitreTests(unittest.TestCase):
    """Cas réel : SNTS divisée par 10 le 26/10/2026."""

    def setUp(self):
        self.seances = [
            seance("2026-10-23", "SNTS", 43850, 42000),
            seance("2026-10-26", "SNTS", 4700, 4385, precedent=4385),
            seance("2026-10-27", "SNTS", 4425, 4700),
        ]

    def test_la_division_par_dix_est_detectee(self):
        operations = operations_sur_titre(self.seances)
        self.assertIn("SNTS", operations)
        op = operations["SNTS"][0]
        self.assertEqual(op["date"], "2026-10-26")
        self.assertAlmostEqual(op["facteur"], 0.1, places=4)
        self.assertIn("division", op["motif"])
        self.assertIn("preuve", op)

    def test_une_baisse_normale_n_est_pas_une_operation(self):
        seances = [
            seance("2026-01-02", "X", 10000, 10000),
            seance("2026-01-03", "X", 9250, 10000),
            seance("2026-01-05", "X", 9800, 9250),
        ]
        self.assertEqual(operations_sur_titre(seances), {})

    def test_la_serie_devient_continue(self):
        serie, operations = serie_continue(self.seances, "SNTS")
        self.assertEqual([d for d, _ in serie], ["2026-10-23", "2026-10-26", "2026-10-27"])
        closes = [c for _, c in serie]
        # 43 850 × 0,1 = 4 385 → puis 4 700 → puis 4 425 : plus aucun saut de 89 %.
        self.assertAlmostEqual(closes[0], 4385, places=0)
        self.assertGreater(min(closes[1:]) / max(closes), 0.9)
        self.assertEqual(len(operations), 1)

    def test_la_performance_reelle_est_un_gain_pas_une_ruine(self):
        seances = [seance("2026-01-02", "SNTS", 25995, 25915)] + self.seances
        serie, _ = serie_continue(seances, "SNTS")
        performance = serie[-1][1] / serie[0][1] - 1
        self.assertGreater(performance, 0, "l'ancien SIGMA affichait −85,57 %")
        self.assertLess(performance, 1.0, "et pas +250 % non plus")


class ArchivageSeancesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dossier = Path(self.tmp.name) / "seances"

    def tearDown(self):
        self.tmp.cleanup()

    def test_une_seance_est_ecrite_puis_relue(self):
        s = seance("2026-10-23", "SNTS", 4385, 4200)
        ecrire_seance(s, self.dossier)
        relues = lire_seances(self.dossier)
        self.assertEqual(len(relues), 1)
        self.assertEqual(relues[0].date_seance, date(2026, 10, 23))
        self.assertEqual(relues[0].lignes["SNTS"].close, 4385)

    def test_une_seance_publiee_ne_se_reecrit_pas(self):
        s = seance("2026-10-23", "SNTS", 4385, 4200)
        ecrire_seance(s, self.dossier)
        with self.assertRaises(FileExistsError):
            ecrire_seance(s, self.dossier)

    def test_les_lignes_ecartees_sont_conservees_dans_l_archive(self):
        s = Seance(date_seance=date(2026, 10, 23), lignes={}, ecartees={"SNTS": "rapport ×10"})
        ecrire_seance(s, self.dossier)
        brut = json.loads((self.dossier / "2026-10-23.json").read_text(encoding="utf-8"))
        self.assertIn("SNTS", brut["ecartees"])
        self.assertIn("×10", brut["ecartees"]["SNTS"], "la raison doit survivre à la relecture")

    def test_l_empreinte_du_pdf_est_conservee(self):
        s = seance("2026-10-23", "SNTS", 4385, 4200)
        s.empreinte = "b" * 64
        ecrire_seance(s, self.dossier)
        self.assertEqual(lire_seances(self.dossier)[0].empreinte, "b" * 64)


if __name__ == "__main__":
    unittest.main()
