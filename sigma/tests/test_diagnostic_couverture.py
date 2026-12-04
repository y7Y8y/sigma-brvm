"""Le diagnostic doit dire la vérité sur trois situations très différentes :
le document est là mais le chiffre n'a pas été tiré (notre faute, réparable),
le document de N+1 porte le comparatif (réparable aussi), ou aucun document
n'existe pour cet exercice (il faut recollecter). Confondre les trois conduit
soit à renoncer à tort, soit à promettre l'impossible.
"""

from __future__ import annotations

import unittest

from sigma.tools.diagnostic_couverture import BESOIN, EXERCICES, diagnostiquer


def observation(societe: str, concept: str, exercice: int, valeur: float = 1000.0) -> dict:
    return {
        "societe": societe, "concept": concept, "valeur": valeur,
        "unite": "millions de FCFA", "etat": "extraite",
        "periode": {"exercice": exercice},
        "preuve": {"document": "États financiers", "page": 1, "ligne": "Résultat net 1 000"},
        "source": {"url": "https://www.brvm.org/x.pdf", "kind": "brvm_rapport"},
    }


def registre(*observations: dict) -> dict:
    return {"observations": list(observations)}


def document(societe: str, exercice: int, type_document: str = "etats_financiers",
             url: str | None = "https://www.brvm.org/x.pdf") -> dict:
    return {"societe": societe, "exercice": exercice, "type_document": type_document,
            "titre": f"États financiers {exercice}", "url": url}


class DiagnosticTests(unittest.TestCase):
    def test_societe_complete_est_valorisable(self):
        obs = [observation("AAA", concept, e) for concept in BESOIN for e in EXERCICES]
        resultat = diagnostiquer(registre(*obs), [])
        fiche = resultat["societes"][0]
        self.assertTrue(fiche["valorisable"])
        self.assertEqual(fiche["exercices_complets"], 3)
        self.assertEqual(resultat["synthese"]["valorisables_3_exercices"], 1)

    def test_document_present_donne_un_manque_d_extraction(self):
        obs = [observation("AAA", "resultat_net", e) for e in EXERCICES]   # capitaux propres absents
        resultat = diagnostiquer(registre(*obs), [document("AAA", e) for e in EXERCICES])
        manques = resultat["societes"][0]["manques"]
        capitaux = [m for m in manques if m["concept"] == "capitaux_propres" and m["exercice"] == 2025]
        self.assertEqual(len(capitaux), 1)
        self.assertEqual(capitaux[0]["nature"], "extraction")
        self.assertIn("relancer", capitaux[0]["sortie"])
        # Ce manque dépend de nous : la société n'est pas bloquée par un tiers.
        self.assertEqual(resultat["synthese"]["valorisables_si_extraction_reprise"], 1)
        self.assertEqual(resultat["synthese"]["societes_bloquees_par_un_document_absent"], [])

    def test_aucun_document_donne_un_manque_de_document(self):
        obs = [observation("AAA", "resultat_net", e) for e in EXERCICES]
        resultat = diagnostiquer(registre(*obs), [])
        manques = resultat["societes"][0]["manques"]
        capitaux = [m for m in manques if m["concept"] == "capitaux_propres" and m["exercice"] == 2025]
        self.assertEqual(capitaux[0]["nature"], "document")
        self.assertIn("recollecter", capitaux[0]["sortie"])
        self.assertEqual(resultat["synthese"]["societes_bloquees_par_un_document_absent"], ["AAA"])

    def test_comparatif_n_est_utilise_que_pour_le_premier_exercice(self):
        # Un état financier 2024 pour un manque 2023 → comparatif.
        resultat = diagnostiquer(
            registre(observation("AAA", "resultat_net", 2025)),
            [document("AAA", 2024)],
        )
        manques = {m["exercice"]: m["nature"] for m in resultat["societes"][0]["manques"]
                   if m["concept"] == "capitaux_propres"}
        self.assertEqual(manques[2023], "comparatif")
        self.assertEqual(manques[2024], "extraction")
        self.assertEqual(manques[2025], "document")

    def test_une_banque_n_a_pas_de_chiffre_d_affaires_attendu(self):
        obs = [observation("BQK", "produit_net_bancaire", e) for e in EXERCICES]
        obs += [observation("BQK", "resultat_net", e) for e in EXERCICES]
        obs += [observation("BQK", "capitaux_propres", e) for e in EXERCICES]
        fiche = diagnostiquer(registre(*obs), [])["societes"][0]
        self.assertEqual(fiche["activite"], "banque")
        self.assertTrue(fiche["valorisable"])
        self.assertFalse([m for m in fiche["manques"] if m["concept"] == "chiffre_affaires"])

    def test_une_entreprise_attend_le_chiffre_d_affaires(self):
        obs = [observation("AAA", concept, e) for concept in BESOIN for e in EXERCICES]
        fiche = diagnostiquer(registre(*obs), [])["societes"][0]
        self.assertEqual(fiche["activite"], "entreprise")
        self.assertTrue([m for m in fiche["manques"] if m["concept"] == "chiffre_affaires"])

    def test_les_absences_ne_comptent_pas_comme_des_donnees(self):
        absence = observation("AAA", "resultat_net", 2025)
        absence["valeur"] = None
        resultat = diagnostiquer(registre(absence), [])
        # Une absence ne remplit rien : les 6 attendus restent manquants.
        self.assertEqual(len(resultat["societes"][0]["manques"]), len(EXERCICES) * 3)
        self.assertEqual(resultat["synthese"]["valorisables_3_exercices"], 0)


if __name__ == "__main__":
    unittest.main()
