#!/usr/bin/env python3
"""SIGMA v1 — le socle : une observation financière est une affirmation datée,
localisée et qualifiée. Tout le reste du système se construit sur elle.

Ce module ne collecte rien, ne calcule rien, ne décide rien. Il définit ce qui a
le droit d'exister dans SIGMA et refuse le reste.

Trois idées portent tout le fichier :

1. **Une valeur n'existe jamais seule.** Elle porte sa source, son document, sa
   page, sa ligne, son unité d'origine, son périmètre comptable, et le moment où
   SIGMA l'a connue. Une valeur sans provenance n'est pas une donnée : c'est une
   rumeur.

2. **Une absence a un statut, jamais une valeur.** Le CDC l'exige (Annexe B) :
   une donnée manquante n'est jamais zéro. On distingue donc dix états — et
   « non calculable » n'est pas « zéro ».

3. **Le passé ne se réécrit pas.** Une correction crée une nouvelle version liée
   à l'ancienne. On peut toujours savoir ce que le système savait à une date.

Exemple d'usage :

    from sigma.ingestion.modeles import Observation, Unite, Periode, EtatDonnee

    obs = Observation(
        concept="resultat_net",
        valeur=101_228_000_000,
        unite=Unite.FCFA,
        periode=Periode(exercice=2025, type="annuel"),
        societe="SGBC",
        source=Source(kind="brvm_boc", url="https://www.brvm.org/..."),
        etat=EtatDonnee.VALIDEE,
    )
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Iterable


# ---------------------------------------------------------------------------
# 1 · États d'une donnée — le vocabulaire du CDC, sans raccourci
# ---------------------------------------------------------------------------
class EtatDonnee(str, Enum):
    """Dix états, et aucun ne se confond avec un autre.

    Les cinq derniers ne portent jamais de valeur numérique : leur `valeur` est
    None, et c'est volontaire. Un zéro affiché à la place d'un « non publié »
    est le mensonge le plus courant en finance.
    """

    EXTRAITE = "extraite"          # lue dans un document, non contrôlée
    STRUCTUREE = "structuree"      # associée à un concept et à une unité
    CONTROLEE = "controlee"        # contrôles arithmétiques passés
    VALIDEE = "validee"            # recoupée par une seconde source ou validée humainement
    RETRAITEE = "retraitee"        # republiée par l'émetteur, nouvelle version
    ESTIMEE = "estimee"            # calculée par SIGMA, jamais publiée comme telle
    MANQUANTE = "manquante"        # absente du document
    NON_PUBLIEE = "non_publiee"    # l'émetteur ne publie pas ce champ
    NON_APPLICABLE = "non_applicable"  # le concept n'a pas de sens pour ce profil
    NON_CALCULABLE = "non_calculable"  # les entrées existent mais interdisent le calcul
    CONTRADICTOIRE = "contradictoire"  # deux sources disent deux choses

    @property
    def porte_une_valeur(self) -> bool:
        return self in {
            EtatDonnee.EXTRAITE, EtatDonnee.STRUCTUREE, EtatDonnee.CONTROLEE,
            EtatDonnee.VALIDEE, EtatDonnee.RETRAITEE, EtatDonnee.ESTIMEE,
        }

    @property
    def publiable(self) -> bool:
        """Ce qui peut alimenter une analyse publiée. Une extraction brute non."""
        return self in {EtatDonnee.CONTROLEE, EtatDonnee.VALIDEE, EtatDonnee.RETRAITEE}

    @property
    def est_une_absence(self) -> bool:
        return not self.porte_une_valeur


# ---------------------------------------------------------------------------
# 2 · Unités et conversions — la cause d'erreur n°1 sur les PDF BRVM
# ---------------------------------------------------------------------------
class Unite(str, Enum):
    FCFA = "FCFA"
    MILLIERS_FCFA = "milliers de FCFA"
    MILLIONS_FCFA = "millions de FCFA"
    MILLIARDS_FCFA = "milliards de FCFA"
    POURCENT = "%"
    RATIO = "ratio"
    ACTIONS = "actions"
    FCFA_PAR_ACTION = "FCFA par action"


#: Combien de FCFA vaut une unité. Aucune conversion n'est devinée : elle est
#: tabulée, datée dans le code, et testée.
FACTEUR_VERS_FCFA: dict[Unite, float] = {
    Unite.FCFA: 1.0,
    Unite.MILLIERS_FCFA: 1_000.0,
    Unite.MILLIONS_FCFA: 1_000_000.0,
    Unite.MILLIARDS_FCFA: 1_000_000_000.0,
}
UNITE_CANONIQUE = Unite.FCFA


def vers_fcfa(valeur: float, unite: Unite, *,
              unite_source_libelle: str | None = None) -> float:
    """Convertit vers l'unité canonique (FCFA). Lève si l'unité n'est pas monétaire.

    C'est volontairement brutal : convertir un pourcentage en FCFA est une erreur
    de programmation, pas un cas limite.
    """
    if unite not in FACTEUR_VERS_FCFA:
        raise ValueError(
            f"conversion impossible : {unite.value} n'est pas une unité monétaire "
            f"(libellé source : {unite_source_libelle or 'non fourni'})"
        )
    return float(valeur) * FACTEUR_VERS_FCFA[unite]


def depuis_fcfa(valeur_fcfa: float, unite: Unite) -> float:
    if unite not in FACTEUR_VERS_FCFA:
        raise ValueError(f"{unite.value} n'est pas une unité monétaire")
    return float(valeur_fcfa) / FACTEUR_VERS_FCFA[unite]


# ---------------------------------------------------------------------------
# 3 · Périodes — exercice fiscal, annuel/semestriel, individuel/consolidé
# ---------------------------------------------------------------------------
PERIMETRES = {"individuel", "consolide", "social", "combine"}


@dataclass(frozen=True)
class Periode:
    """Une période comptable, jamais déduite d'un nom de fichier.

    Le CDC interdit d'inférer l'exercice : il doit être lu dans le document ou
    fourni explicitement. `origine` trace d'où vient la certitude.
    """

    exercice: int
    type: str = "annuel"            # annuel | semestriel | trimestriel
    cloture: date | None = None
    perimetre: str = "individuel"   # individuel | consolide | social | combine
    origine: str = "declaree"       # declaree | lue_dans_le_document

    def __post_init__(self) -> None:
        if self.type not in {"annuel", "semestriel", "trimestriel"}:
            raise ValueError(f"type de période inconnu : {self.type}")
        if self.perimetre not in PERIMETRES:
            raise ValueError(f"périmètre inconnu : {self.perimetre}")
        if not (1990 <= self.exercice <= 2100):
            raise ValueError(f"exercice hors bornes plausibles : {self.exercice}")

    @property
    def cle(self) -> str:
        suffixe = {"annuel": "", "semestriel": "S1", "trimestriel": "T"}[self.type]
        return f"{self.exercice}{suffixe}"

    def __str__(self) -> str:
        return f"{self.cle}/{self.perimetre}"


# ---------------------------------------------------------------------------
# 4 · Sources et preuves
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Source:
    """Une source, avec son autorité. L'ordre du CDC v1.2 §6.1 est respecté."""

    kind: str                      # brvm_boc | brvm_rapport | emetteur | bceao | presse
    url: str | None = None
    autorite: int = 1              # 1 = officiel BRVM, 2 = émetteur, 3 = institution, 4 = presse
    libelle: str | None = None

    def __post_init__(self) -> None:
        if not self.kind:
            raise ValueError("une source sans nature n'existe pas")
        if not (1 <= self.autorite <= 4):
            raise ValueError(f"autorité hors échelle 1-4 : {self.autorite}")


@dataclass(frozen=True)
class Preuve:
    """Où exactement, dans quel document, à quelle ligne."""

    document: str
    page: int | None = None
    ligne: str | None = None
    tableau: str | None = None
    methode: str = "texte_natif"   # texte_natif | ocr | saisie_manuelle
    confiance_ocr: float | None = None
    empreinte_pdf: str | None = None

    def __post_init__(self) -> None:
        if not self.document:
            raise ValueError("une preuve sans document n'est pas une preuve")
        if self.methode not in {"texte_natif", "ocr", "saisie_manuelle"}:
            raise ValueError(f"méthode d'extraction inconnue : {self.methode}")
        if self.methode == "ocr" and self.confiance_ocr is None:
            raise ValueError("une extraction OCR doit porter sa confiance")


# ---------------------------------------------------------------------------
# 5 · L'observation — l'unité atomique de SIGMA
# ---------------------------------------------------------------------------
@dataclass
class Observation:
    """Une valeur financière, située et datée. Rien dans SIGMA n'échappe à elle."""

    concept: str
    valeur: float | None
    unite: Unite
    periode: Periode
    societe: str
    source: Source
    etat: EtatDonnee
    preuve: Preuve | None = None
    # Date à laquelle l'information se rapporte (valid time) et date à laquelle
    # SIGMA l'a connue (knowledge time). Les deux sont nécessaires : sans la
    # seconde, toute analyse historique est entachée de look-ahead bias.
    connu_le: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    version: int = 1
    remplace: str | None = None     # identifiant de l'observation remplacée
    commentaire: str | None = None

    def __post_init__(self) -> None:
        if not self.concept:
            raise ValueError("une observation sans concept n'existe pas")
        if self.etat.porte_une_valeur and self.valeur is None:
            raise ValueError(f"{self.etat.value} exige une valeur (concept {self.concept})")
        if self.etat.est_une_absence and self.valeur is not None:
            raise ValueError(
                f"{self.etat.value} ne peut pas porter de valeur : c'est une absence, "
                f"pas un zéro (concept {self.concept})"
            )
        if self.etat in {EtatDonnee.CONTROLEE, EtatDonnee.VALIDEE} and self.preuve is None:
            raise ValueError(f"{self.etat.value} exige une preuve (concept {self.concept})")

    @property
    def valeur_fcfa(self) -> float | None:
        """Valeur ramenée à l'unité canonique, ou None si non monétaire/absente."""
        if self.valeur is None or self.unite not in FACTEUR_VERS_FCFA:
            return None
        return vers_fcfa(self.valeur, self.unite)

    @property
    def identifiant(self) -> str:
        """Identifiant stable : même concept, même société, même période, même version."""
        brut = f"{self.societe}|{self.concept}|{self.periode.cle}|{self.periode.perimetre}|v{self.version}"
        return hashlib.sha256(brut.encode("utf-8")).hexdigest()[:16]

    def en_json(self) -> dict[str, Any]:
        d = asdict(self)
        d["unite"] = self.unite.value
        d["etat"] = self.etat.value
        d["periode"]["cloture"] = self.periode.cloture.isoformat() if self.periode.cloture else None
        d["connu_le"] = self.connu_le.isoformat()
        return d


# ---------------------------------------------------------------------------
# 6 · Le registre — on n'écrase pas, on ajoute une version
# ---------------------------------------------------------------------------
class Registre:
    """Collection d'observations, avec versions. Aucun écrasement silencieux.

    Une correction produit une nouvelle observation qui référence l'ancienne :
    `remplace`. L'ancienne reste dans le registre. C'est ce qui permet de
    reconstruire une décision passée avec les informations de l'époque.
    """

    def __init__(self, observations: Iterable[Observation] | None = None) -> None:
        self._par_cle: dict[tuple[str, str, str, str], Observation] = {}
        for obs in observations or []:
            self.ajouter(obs)

    def _cle(self, obs: Observation) -> tuple[str, str, str, str]:
        return (obs.societe, obs.concept, obs.periode.cle, obs.periode.perimetre)

    def ajouter(self, obs: Observation) -> Observation:
        """Ajoute, ou versionne si une observation existe déjà pour la même clé."""
        cle = self._cle(obs)
        existante = self._par_cle.get(cle)
        if existante is not None:
            if existante.valeur == obs.valeur and existante.etat == obs.etat and obs.remplace is None:
                return existante          # identique : idempotent
            obs.version = existante.version + 1
            obs.remplace = existante.identifiant
        self._par_cle[cle] = obs
        return obs

    def obtenir(self, societe: str, concept: str, periode: str, perimetre: str = "individuel") -> Observation | None:
        return self._par_cle.get((societe, concept, periode, perimetre))

    def pour(self, societe: str, concept: str) -> list[Observation]:
        return sorted(
            (o for (s, c, _p, _pe), o in self._par_cle.items() if s == societe and c == concept),
            key=lambda o: o.periode.cle,
        )

    def publiees(self) -> list[Observation]:
        """Seules les observations admissibles pour une analyse publiée."""
        return [o for o in self._par_cle.values() if o.etat.publiable]

    def absences(self) -> list[Observation]:
        return [o for o in self._par_cle.values() if o.etat.est_une_absence]

    def __len__(self) -> int:
        return len(self._par_cle)

    def en_json(self) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "nombre": len(self),
            "observations": [o.en_json() for o in self._par_cle.values()],
        }

    def ecrire(self, chemin) -> None:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(json.dumps(self.en_json(), ensure_ascii=False, indent=2), encoding="utf-8")
