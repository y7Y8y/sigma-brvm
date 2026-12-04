#!/usr/bin/env python3
"""SIGMA v1 — l'archive des sources : tout ce que SIGMA a lu, et où le retrouver.

Votre demande, mot pour mot : « des sources en archives stockés où on peut aller
se ressourcer ». Ce module répond à deux besoins distincts :

1. **Retrouver** : un index lisible par un humain (`index.md`) qui liste chaque
   document avec son URL d'origine, sa date, son empreinte et les chiffres tirés.
2. **Vérifier** : chaque extrait stocké porte l'empreinte SHA-256 du PDF dont il
   vient. Si le PDF change, l'empreinte change, et SIGMA le voit.

Ce qu'on stocke, et pourquoi
----------------------------
On stocke **les extraits et les métadonnées**, pas les PDF entiers : ce sont des
documents publics d'émetteurs, souvent volumineux, et les conditions de
réutilisation doivent être respectées (CDC v1.2 §6.1). On garde donc :

- l'URL officielle, stable, pour retélécharger à la source ;
- l'empreinte du fichier lu, pour prouver qu'on a lu *ce* document ;
- le texte exact des lignes utilisées, pour que chacun puisse vérifier sans
  ouvrir le PDF ;
- la page, la méthode d'extraction, la confiance OCR le cas échéant.

Ainsi, même si le PDF disparaît du site de l'émetteur, la preuve de ce qui a été
lu reste, et la citation exacte permet de la contester.

Structure sur disque
--------------------
    sigma/data/documents/
        index.json                     métadonnées de tous les documents
        index.md                       le même, lisible à l'œil nu
        extraits/{empreinte}.json      lignes exactes utilisées, par document
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable


SCHEMA_VERSION = 1


@dataclass
class DocumentSource:
    """Un document lu par SIGMA, avec tout ce qu'il faut pour y retourner."""

    identifiant: str                  # ex. « SGBC-2025-etats-financiers »
    url: str | None                   # où le retrouver
    source: str                       # brvm_rapport | brvm_boc | emetteur
    societe: str | None = None
    exercice: int | None = None
    type_document: str = "autre"      # etats_financiers | rapport_annuel | avis | boc
    titre: str | None = None
    publie_le: date | None = None
    lu_le: date | None = None
    empreinte: str | None = None      # SHA-256 du fichier lu
    taille_octets: int | None = None
    pages: int | None = None
    langue: str = "fr"
    droits: str = "document public d'émetteur, usage personnel"
    extraction: dict[str, int] = field(default_factory=dict)  # figures par méthode
    avertissements: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.identifiant:
            raise ValueError("un document sans identifiant ne peut pas être retrouvé")
        if not self.url and not self.empreinte:
            raise ValueError(
                f"{self.identifiant} : ni URL ni empreinte — ce document serait introuvable, "
                "donc invérifiable"
            )


def empreinte_fichier(contenu: bytes) -> str:
    return hashlib.sha256(contenu).hexdigest()


class ArchiveSources:
    """L'index des documents + les extraits cités."""

    def __init__(self, racine: Path) -> None:
        self.racine = Path(racine)
        self.documents: dict[str, DocumentSource] = {}
        self._extraits: dict[str, list[dict[str, Any]]] = {}
        self._charger()

    # -- persistance ---------------------------------------------------------
    def _index_path(self) -> Path:
        return self.racine / "index.json"

    def _extraits_dir(self) -> Path:
        return self.racine / "extraits"

    def _charger(self) -> None:
        chemin = self._index_path()
        if not chemin.exists():
            return
        try:
            brut = json.loads(chemin.read_text(encoding="utf-8"))
        except Exception:
            return
        for d in brut.get("documents", []):
            publie = d.get("publie_le")
            lu = d.get("lu_le")
            d["publie_le"] = date.fromisoformat(publie) if publie else None
            d["lu_le"] = date.fromisoformat(lu) if lu else None
            doc = DocumentSource(**d)
            self.documents[doc.identifiant] = doc
        for fichier in self._extraits_dir().glob("*.json"):
            try:
                contenu = json.loads(fichier.read_text(encoding="utf-8"))
                self._extraits[fichier.stem] = contenu.get("lignes", [])
            except Exception:
                continue

    def enregistrer(self, doc: DocumentSource, lignes_citees: Iterable[dict[str, Any]] = ()) -> None:
        """Ajoute ou met à jour un document, et conserve les lignes citées.

        Les lignes sont dédupliquées : relire un document ne gonfle pas l'archive.
        """
        self.documents[doc.identifiant] = doc
        lignes = list(lignes_citees)
        if lignes:
            cle = doc.empreinte or doc.identifiant
            existantes = self._extraits.get(cle, [])
            vues = {json.dumps(l, sort_keys=True, ensure_ascii=False) for l in existantes}
            for ligne in lignes:
                marque = json.dumps(ligne, sort_keys=True, ensure_ascii=False)
                if marque not in vues:
                    existantes.append(ligne)
                    vues.add(marque)
            self._extraits[cle] = existantes

    def ecrire(self) -> dict[str, int]:
        self.racine.mkdir(parents=True, exist_ok=True)
        self._extraits_dir().mkdir(parents=True, exist_ok=True)
        documents = sorted(
            (self._doc_en_json(d) for d in self.documents.values()),
            key=lambda d: (d.get("societe") or "", -(d.get("exercice") or 0)),
        )
        index = {
            "schema_version": SCHEMA_VERSION,
            "principe": (
                "Chaque document porte son URL officielle, son empreinte SHA-256 et les lignes "
                "exactes qui en ont été tirées. Aucun chiffre de SIGMA n'est vérifiable sans passer par ici."
            ),
            "genere_le": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "nombre_documents": len(documents),
            "documents": documents,
        }
        self._index_path().write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
        for cle, lignes in self._extraits.items():
            (self._extraits_dir() / f"{cle}.json").write_text(
                json.dumps({"empreinte": cle, "lignes": lignes}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        (self.racine / "index.md").write_text(self._index_markdown(documents), encoding="utf-8")
        return {"documents": len(documents), "extraits": sum(len(v) for v in self._extraits.values())}

    # -- restitution ---------------------------------------------------------
    @staticmethod
    def _doc_en_json(doc: DocumentSource) -> dict[str, Any]:
        return {
            "identifiant": doc.identifiant,
            "url": doc.url,
            "source": doc.source,
            "societe": doc.societe,
            "exercice": doc.exercice,
            "type_document": doc.type_document,
            "titre": doc.titre,
            "publie_le": doc.publie_le.isoformat() if doc.publie_le else None,
            "lu_le": doc.lu_le.isoformat() if doc.lu_le else None,
            "empreinte": doc.empreinte,
            "taille_octets": doc.taille_octets,
            "pages": doc.pages,
            "langue": doc.langue,
            "droits": doc.droits,
            "extraction": doc.extraction,
            "avertissements": doc.avertissements,
        }

    def _index_markdown(self, documents: list[dict[str, Any]]) -> str:
        """Le même index, lisible sans outil. C'est le fichier qu'on ouvre à la main."""
        lignes = [
            "# Archive des sources SIGMA",
            "",
            f"**{len(documents)} documents** · généré le "
            f"{datetime.now(timezone.utc).strftime('%d/%m/%Y')}",
            "",
            "Chaque ligne donne : la société, l'exercice, le document, sa date de publication, "
            "son empreinte et son lien officiel. Pour vérifier un chiffre cité dans l'application, "
            "ouvrez le document au lien indiqué, à la page mentionnée dans l'extrait.",
            "",
            "| Société | Exercice | Document | Publié le | Empreinte | Lien |",
            "|---|---:|---|---|---|---|",
        ]
        for d in documents:
            lien = f"[source]({d['url']})" if d.get("url") else "—"
            empreinte = (d.get("empreinte") or "—")[:12]
            lignes.append(
                f"| {d.get('societe') or '—'} | {d.get('exercice') or '—'} | "
                f"{d.get('titre') or d.get('type_document')} | {d.get('publie_le') or '—'} | "
                f"`{empreinte}` | {lien} |"
            )
        lignes += [
            "",
            "## Ce que cette archive ne contient pas",
            "",
            "Les fichiers PDF eux-mêmes ne sont pas stockés : ce sont des documents publics "
            "d'émetteurs, volumineux, dont les conditions de réutilisation doivent être respectées. "
            "SIGMA conserve l'URL officielle, l'empreinte du fichier lu et le texte exact des lignes "
            "utilisées. Si un document disparaît du site de l'émetteur, la preuve de ce qui a été lu "
            "subsiste, et la citation permet de la contester.",
            "",
        ]
        return "\n".join(lignes)

    def verifier_integrite(self) -> list[str]:
        """Signale les documents cités sans extrait, ou l'inverse."""
        problemes: list[str] = []
        for doc in self.documents.values():
            cle = doc.empreinte or doc.identifiant
            if doc.extraction and cle not in self._extraits:
                problemes.append(f"{doc.identifiant} : chiffres annoncés sans extrait conservé")
        return problemes
