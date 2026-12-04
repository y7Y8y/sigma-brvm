#!/usr/bin/env python3
"""SIGMA v1 — les cours : lire le BOC, contrôler chaque ligne, archiver.

Réécrit après l'audit du 3 décembre, qui a montré deux fautes dans l'ancien code :

1. **Une ligne au mauvais pas de dix** (SNTS, 23/10/2026 : 43 850 au lieu de
   4 385) passait sans contrôle et fabriquait une chute de −89 %.
2. **Une division de nominal** (SNTS ÷10 le 26/10/2026) était lue comme une
   ruine de −85,57 % au lieu d'un gain de +44,26 %.

Le présent module applique trois règles simples, et refuse de deviner :

- chaque cours est confronté au cours de référence du même bulletin : un écart
  hors de ±1,6 trahit deux échelles dans une ligne, et la ligne est écartée ;
- une rupture de référence entre deux séances (facteur hors de ±0,65-1,54) est
  une opération sur le titre : elle est enregistrée, et les cours antérieurs
  sont ajustés vers l'arrière pour que la série reste comparable à elle-même ;
- aucune valeur n'est inventée : une ligne écartée est une absence explicite,
  avec son motif, jamais un cours interpolé.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Iterable

try:
    import pdfplumber
except ImportError:  # pragma: no cover - dépendance de collecte
    pdfplumber = None


#: La BRVM plafonne les variations à ±7,5 % par séance. Ce seuil est donc très
#: au-dessus du marché : il n'attrape que les confusions d'unité.
ECHELLE_MAX_RAPPORT = 1.6

#: Au-delà de ±7,5 % la veille, ce n'est pas un mouvement de marché. Un rapport
#: de référence hors de [0,65 ; 1,54] signale une opération sur le titre.
RUPTURE_TITRE_MIN = 0.65
RUPTURE_TITRE_MAX = 1.0 / RUPTURE_TITRE_MIN

CHAMPS_COURS = (
    "ticker", "name", "sector_code", "previous_close", "open", "close",
    "variation_pct", "volume", "traded_value_fcfa", "reference_price",
    "variation_previous_year_pct", "last_net_dividend_fcfa",
    "last_dividend_date_label", "net_dividend_yield_pct", "per",
)


@dataclass
class LigneCours:
    """Une valeur cotée, une séance. Tous les champs sont optionnels sauf ticker."""

    ticker: str
    close: float | None = None
    previous_close: float | None = None
    reference_price: float | None = None
    open: float | None = None
    volume: float | None = None
    traded_value_fcfa: float | None = None
    variation_pct: float | None = None
    per: float | None = None
    name: str | None = None
    sector_code: str | None = None

    def ecart_echelle(self) -> str | None:
        """Deux échelles dans la même ligne ? Retourne le motif, ou None."""
        for libelle, valeur in (("référence", self.reference_price),
                                ("clôture précédente", self.previous_close)):
            if not (self.close and valeur and self.close > 0 and valeur > 0):
                continue
            rapport = self.close / valeur
            if rapport > ECHELLE_MAX_RAPPORT or rapport < 1 / ECHELLE_MAX_RAPPORT:
                return (
                    f"cours {self.close:,.0f} contre {libelle} {valeur:,.0f} "
                    f"(rapport ×{rapport:.2f}) : deux échelles dans la même ligne"
                )
        return None


@dataclass
class Seance:
    """Un bulletin : une date, des lignes, des lignes écartées et pourquoi."""

    date_seance: date
    url: str | None = None
    empreinte: str | None = None
    composite: float | None = None
    lignes: dict[str, LigneCours] = field(default_factory=dict)
    ecartees: dict[str, str] = field(default_factory=dict)

    def en_json(self) -> dict[str, Any]:
        return {
            "date": self.date_seance.isoformat(),
            "url": self.url,
            "empreinte": self.empreinte,
            "composite": self.composite,
            "lignes": [vars(l) for l in self.lignes.values()],
            "ecartees": self.ecartees,
        }


# ---------------------------------------------------------------------------
# Contrôles
# ---------------------------------------------------------------------------
def controler_lignes(lignes: Iterable[LigneCours]) -> tuple[dict[str, LigneCours], dict[str, str]]:
    """Sépare les lignes saines des lignes incohérentes. Ne corrige jamais."""
    saines: dict[str, LigneCours] = {}
    ecartees: dict[str, str] = {}
    for ligne in lignes:
        motif = ligne.ecart_echelle()
        if motif:
            ecartees[ligne.ticker] = motif
        else:
            saines[ligne.ticker] = ligne
    return saines, ecartees


def operations_sur_titre(seances: Iterable[Seance]) -> dict[str, list[dict[str, Any]]]:
    """Divisions et regroupements de nominal, détectés par le cours de référence.

    Le BOC publie un cours de référence qui est la base du plafond/plancher. S'il
    rompt avec la clôture de la veille, ce n'est pas le marché : c'est le titre
    qui a changé d'échelle.
    """
    par_ticker: dict[str, list[tuple[str, float, float]]] = {}
    for seance in sorted(seances, key=lambda s: s.date_seance):
        for ticker, ligne in seance.lignes.items():
            if ligne.close and ligne.previous_close:
                par_ticker.setdefault(ticker, []).append(
                    (seance.date_seance.isoformat(), ligne.close, ligne.previous_close)
                )
    operations: dict[str, list[dict[str, Any]]] = {}
    for ticker, serie in par_ticker.items():
        for (_date_a, close_a, _ref_a), (date_b, _close_b, ref_b) in zip(serie, serie[1:]):
            if close_a <= 0 or ref_b <= 0:
                continue
            rapport = ref_b / close_a
            if RUPTURE_TITRE_MIN <= rapport <= RUPTURE_TITRE_MAX:
                continue
            operations.setdefault(ticker, []).append(
                {
                    "date": date_b,
                    "close_veille": close_a,
                    "cours_reference": ref_b,
                    "facteur": round(rapport, 6),
                    "motif": "division du nominal" if rapport < 1 else "regroupement du nominal",
                    "preuve": (
                        f"cours de référence publié au BOC du {date_b} : {ref_b:,.0f} "
                        f"pour une clôture de la veille à {close_a:,.0f}"
                    ),
                }
            )
    return operations


def serie_continue(seances: Iterable[Seance], ticker: str) -> tuple[list[tuple[str, float]], list[dict[str, Any]]]:
    """Cours ajustés des opérations sur le titre, du plus ancien au plus récent.

    Ajustement vers l'arrière : les cours antérieurs à l'opération sont
    multipliés par le facteur. La série devient comparable à elle-même, ce qui
    est la condition d'un calcul de performance honnête.
    """
    seances_triees = sorted(seances, key=lambda s: s.date_seance)
    operations = operations_sur_titre(seances_triees).get(ticker, [])
    serie = [
        [s.date_seance.isoformat(), s.lignes[ticker].close]
        for s in seances_triees
        if ticker in s.lignes and s.lignes[ticker].close
    ]
    for operation in operations:
        for point in serie:
            if point[0] < operation["date"]:
                point[1] = point[1] * operation["facteur"]
    return [(d, c) for d, c in serie], operations


# ---------------------------------------------------------------------------
# Lecture d'un PDF de BOC
# ---------------------------------------------------------------------------
def _nombre(brut: Any) -> float | None:
    if brut is None:
        return None
    texte = str(brut).strip().replace("\u202f", "").replace(" ", "").replace(",", ".")
    if texte in {"", "-", "--", "n.d.", "N/A"}:
        return None
    try:
        return float(texte)
    except ValueError:
        return None


def lire_boc_pdf(contenu: bytes, date_seance: date, url: str | None = None,
                 codes_secteur: dict[str, str] | None = None) -> Seance:
    """Extrait les lignes d'actions d'un bulletin et les contrôle.

    Lève si le document n'est pas exploitable : mieux vaut une séance manquante
    explicitement qu'une séance à moitié lue présentée comme complète.
    """
    if pdfplumber is None:
        raise RuntimeError("pdfplumber absent : impossible de lire un BOC")
    codes = codes_secteur or {}
    lignes: list[LigneCours] = []
    composite = None
    with pdfplumber.open(io.BytesIO(contenu)) as pdf:
        premiere = (pdf.pages[0].extract_text() or "") if pdf.pages else ""
        m = re.search(r"BRVM COMPOSITE\s+([\d\s]+,\d+)", premiere)
        if m:
            composite = _nombre(m.group(1))
        # Les tableaux actions occupent les pages 3 et 4 du format courant.
        for page in pdf.pages[2:4]:
            for table in page.extract_tables() or []:
                for row in table:
                    if not row or len(row) < 16:
                        continue
                    code = str(row[0] or "").strip().upper()
                    ticker = str(row[1] or "").strip().upper()
                    if codes and code not in codes:
                        continue
                    if not re.fullmatch(r"[A-Z]{3,5}", ticker):
                        continue
                    lignes.append(
                        LigneCours(
                            ticker=ticker,
                            name=str(row[2] or "").strip() or None,
                            sector_code=code,
                            previous_close=_nombre(row[4]),
                            open=_nombre(row[5]),
                            close=_nombre(row[6]),
                            variation_pct=_nombre(row[7]),
                            volume=_nombre(row[8]),
                            traded_value_fcfa=_nombre(row[9]),
                            reference_price=_nombre(row[10]),
                            per=_nombre(row[15]),
                        )
                    )
    saines, ecartees = controler_lignes(lignes)
    if len(saines) < 30:
        raise ValueError(
            f"BOC {date_seance} : {len(saines)} lignes lisibles seulement "
            f"({len(ecartees)} écartées) — format modifié ou document incomplet."
        )
    return Seance(
        date_seance=date_seance,
        url=url,
        empreinte=hashlib.sha256(contenu).hexdigest(),
        composite=composite,
        lignes=saines,
        ecartees=ecartees,
    )


def ecrire_seance(seance: Seance, dossier) -> None:
    """Une séance = un fichier. Le passé n'est jamais réécrit : on lève."""
    from pathlib import Path

    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"{seance.date_seance.isoformat()}.json"
    if chemin.exists():
        raise FileExistsError(f"{chemin} existe déjà : une séance publiée ne se réécrit pas")
    chemin.write_text(json.dumps(seance.en_json(), ensure_ascii=False, indent=2), encoding="utf-8")


def lire_seances(dossier) -> list[Seance]:
    """Relit toutes les séances archivées, dans l'ordre chronologique."""
    from pathlib import Path

    dossier = Path(dossier)
    seances: list[Seance] = []
    if not dossier.exists():
        return seances
    for fichier in sorted(dossier.glob("*.json")):
        try:
            brut = json.loads(fichier.read_text(encoding="utf-8"))
        except Exception:
            continue
        lignes = {
            l["ticker"]: LigneCours(**{k: v for k, v in l.items() if k in LigneCours.__dataclass_fields__})
            for l in brut.get("lignes", [])
        }
        seances.append(
            Seance(
                date_seance=date.fromisoformat(brut["date"]),
                url=brut.get("url"),
                empreinte=brut.get("empreinte"),
                composite=brut.get("composite"),
                lignes=lignes,
                ecartees=brut.get("ecartees") or {},
            )
        )
    return seances
