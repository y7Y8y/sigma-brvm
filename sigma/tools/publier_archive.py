#!/usr/bin/env python3
"""Publie l'archive des sources en une page consultable, hors ligne.

    python3 sigma/tools/publier_archive.py
    → sigma/web/sources.html

La page ne contient que ce qui est vérifiable : société, exercice, concept,
valeur, lien officiel du document, page, et la ligne exacte telle qu'imprimée
dans le PDF. Aucun chiffre calculé, aucune note, aucune appréciation.
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
DONNEES = RACINE / "sigma" / "data"
SORTIE = RACINE / "sigma" / "web" / "sources.html"


def charger() -> tuple[list[dict], list[dict]]:
    registre = json.loads((DONNEES / "registre.json").read_text(encoding="utf-8"))
    index = json.loads((DONNEES / "documents" / "index.json").read_text(encoding="utf-8"))
    documents = index["documents"] if isinstance(index, dict) else index
    observations = [o for o in registre["observations"] if o["valeur"] is not None]
    return observations, documents


def construire_lignes(observations: list[dict]) -> list[dict]:
    lignes = []
    for o in observations:
        preuve = o.get("preuve") or {}
        source = o.get("source") or {}
        lignes.append({
            "societe": o["societe"],
            "exercice": (o.get("periode") or {}).get("exercice"),
            "concept": o["concept"],
            "valeur": o["valeur"],
            "unite": o["unite"],
            "etat": o["etat"],
            "url": source.get("url"),
            "document": preuve.get("document"),
            "page": preuve.get("page"),
            "ligne": preuve.get("ligne"),
            "methode": preuve.get("methode"),
            "confiance": preuve.get("confiance_ocr"),
        })
    lignes.sort(key=lambda l: (l["societe"] or "", -(l["exercice"] or 0), l["concept"] or ""))
    return lignes


GABARIT = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SIGMA · Archive des sources</title>
<style>
:root{--encre:#1F2937;--fond:#F5F5F7;--accent:#10B981;--accent-txt:#047857;--trait:#E3E4E8;--doux:#6B7280}
*{box-sizing:border-box}
body{margin:0;background:var(--fond);color:var(--encre);
 font:15px/1.55 Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
 font-variant-numeric:tabular-nums}
header{padding:22px 20px 14px;border-bottom:1px solid var(--trait);background:#fff}
h1{margin:0 0 4px;font-size:19px;letter-spacing:-.01em;font-weight:650}
.sous{color:var(--doux);font-size:13px;margin:0}
main{padding:16px 20px 60px;max-width:1180px;margin:0 auto}
.barre{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 14px}
input,select{font:inherit;color:inherit;background:#fff;border:1px solid var(--trait);
 border-radius:7px;padding:7px 10px;min-width:0}
input{flex:1 1 260px}
.chiffre{color:var(--doux);font-size:12.5px;margin:0 0 10px}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--trait);border-radius:10px;overflow:hidden}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--trait);vertical-align:top;font-size:13.5px}
th{background:#FAFAFB;color:var(--doux);font-weight:600;font-size:11.5px;text-transform:uppercase;letter-spacing:.04em;position:sticky;top:0}
tr:last-child td{border-bottom:0}
td.num{text-align:right;white-space:nowrap}
td.cite{color:#374151;font-size:12.5px}
a{color:var(--accent-txt);text-decoration:none;border-bottom:1px solid rgba(4,120,87,.25)}
a:hover{border-bottom-color:var(--accent-txt)}
.etat{font-size:11.5px;color:var(--doux);white-space:nowrap}
.vide{padding:34px;text-align:center;color:var(--doux)}
footer{color:var(--doux);font-size:12px;padding:16px 20px 40px;max-width:1180px;margin:0 auto}
</style>
</head>
<body>
<header>
  <h1>Archive des sources</h1>
  <p class="sous">Chaque chiffre de SIGMA, avec le document officiel, la page et la ligne exacte.</p>
</header>
<main>
  <div class="barre">
    <input id="q" type="search" placeholder="Société, concept, mot de la ligne citée…" autocomplete="off">
    <select id="soc"><option value="">Toutes les sociétés</option></select>
    <select id="ex"><option value="">Tous les exercices</option></select>
  </div>
  <p class="chiffre" id="compte"></p>
  <table>
    <thead><tr>
      <th>Société</th><th>Exercice</th><th>Concept</th><th class="num">Valeur</th>
      <th>Document officiel</th><th>Ligne citée</th><th>Qualité</th>
    </tr></thead>
    <tbody id="corps"></tbody>
  </table>
</main>
<footer>
  Sources publiques des émetteurs, collectées sur brvm.org. La valeur affichée est celle du document,
  dans son unité d'origine. La colonne « Qualité » indique le degré de contrôle : <em>validée</em>
  (deux documents concordants), <em>contrôlée</em> (recoupée dans le document), <em>extraite</em>
  (une seule lecture).
</footer>
<script id="donnees" type="application/json">__DONNEES__</script>
<script>
const LIGNES = JSON.parse(document.getElementById('donnees').textContent);
const q = document.getElementById('q'), soc = document.getElementById('soc'), ex = document.getElementById('ex');
const corps = document.getElementById('corps'), compte = document.getElementById('compte');
const fmt = new Intl.NumberFormat('fr-FR');
const unites = {"FCFA":"FCFA","milliers de FCFA":"k FCFA","millions de FCFA":"M FCFA","milliards de FCFA":"Md FCFA"};

function peupler(select, valeurs, etiquette) {
  [...new Set(valeurs)].filter(v => v !== null && v !== undefined).sort().forEach(v => {
    const o = document.createElement('option'); o.value = v; o.textContent = etiquette(v); select.append(o);
  });
}
peupler(soc, LIGNES.map(l => l.societe), v => v);
peupler(ex, LIGNES.map(l => l.exercice), v => String(v));

function rendre() {
  const texte = q.value.trim().toLowerCase();
  const filtrees = LIGNES.filter(l => {
    if (soc.value && l.societe !== soc.value) return false;
    if (ex.value && String(l.exercice) !== ex.value) return false;
    if (!texte) return true;
    return [l.societe, l.concept, l.document, l.ligne].join(' ').toLowerCase().includes(texte);
  });
  compte.textContent = filtrees.length === LIGNES.length
    ? fmt.format(LIGNES.length) + ' chiffres archivés'
    : fmt.format(filtrees.length) + ' sur ' + fmt.format(LIGNES.length) + ' chiffres archivés';
  const frag = document.createDocumentFragment();
  filtrees.slice(0, 400).forEach(l => {
    const tr = document.createElement('tr');
    const doc = l.url
      ? `<a href="${l.url}" target="_blank" rel="noopener">${echapper(l.document || 'document')}</a>`
      : echapper(l.document || '—');
    const page = l.page ? ` · p. ${l.page}` : '';
    tr.innerHTML =
      `<td>${echapper(l.societe)}</td>` +
      `<td>${l.exercice ?? '—'}</td>` +
      `<td>${echapper(l.concept)}</td>` +
      `<td class="num">${fmt.format(l.valeur)} ${unites[l.unite] || ''}</td>` +
      `<td>${doc}${page}</td>` +
      `<td class="cite">${echapper(l.ligne || '—')}</td>` +
      `<td class="etat">${echapper(l.etat)}${l.methode === 'ocr' ? ' · OCR ' + (l.confiance ?? '?') : ''}</td>`;
    frag.append(tr);
  });
  corps.replaceChildren(frag);
  if (!filtrees.length) {
    const tr = document.createElement('tr');
    tr.innerHTML = '<td colspan="7" class="vide">Aucun chiffre ne correspond. La recherche porte aussi sur la ligne citée.</td>';
    corps.append(tr);
  }
}
function echapper(t) {
  return String(t).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
[q, soc, ex].forEach(el => el.addEventListener('input', rendre));
rendre();
</script>
</body>
</html>
"""


def main() -> int:
    if not (DONNEES / "registre.json").exists():
        print("registre absent : lancer sigma/tools/migrer_archive.py d'abord", file=sys.stderr)
        return 1
    observations, documents = charger()
    lignes = construire_lignes(observations)
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    charge = json.dumps(lignes, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    SORTIE.write_text(GABARIT.replace("__DONNEES__", charge), encoding="utf-8")
    print(json.dumps({
        "page": str(SORTIE.relative_to(RACINE)),
        "chiffres_cites": len(lignes),
        "documents": len(documents),
        "societes": len({l["societe"] for l in lignes}),
        "poids_ko": round(SORTIE.stat().st_size / 1024),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
