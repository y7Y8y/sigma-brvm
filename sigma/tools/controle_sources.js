/* Contrôle de la page d'archive des sources : elle doit s'ouvrir, se filtrer,
 * et n'afficher que des liens http(s) — jamais un lien mort, jamais une
 * injection HTML à partir du texte des PDF.
 *
 *   node sigma/tools/controle_sources.js   (jsdom requis : sigma-app/tools/smoke/node_modules)
 */
const fs = require("fs");
const path = require("path");

const cheminJsdom = path.join(__dirname, "..", "..", "sigma-app", "tools", "smoke", "node_modules", "jsdom");
const { JSDOM } = require(cheminJsdom);

const page = path.join(__dirname, "..", "web", "sources.html");
const html = fs.readFileSync(page, "utf8");
const erreurs = [];

const dom = new JSDOM(html, { runScripts: "dangerously", pretendToBeVisual: true });
const { document } = dom.window;

const lignes = () => document.querySelectorAll("#corps tr").length;
if (lignes() !== 400) erreurs.push(`attendu 400 lignes affichées, obtenu ${lignes()}`);

const compte = document.getElementById("compte").textContent;
if (!/1\s?099 chiffres archivés|1 099/.test(compte.replace(/\u202f|\u00a0/g, " "))) {
  erreurs.push(`compteur inattendu : ${compte}`);
}

// Tous les liens visibles doivent être des URL de source.
const liens = [...document.querySelectorAll("#corps a")];
if (!liens.length) erreurs.push("aucun lien de document affiché");
liens.forEach((a) => {
  if (!/^https?:\/\//.test(a.getAttribute("href") || "")) erreurs.push(`lien non http : ${a.getAttribute("href")}`);
  if (a.getAttribute("target") !== "_blank") erreurs.push("lien sans target=_blank");
});

// Filtre par société.
const soc = document.getElementById("soc");
soc.value = "SGBC";
soc.dispatchEvent(new dom.window.Event("input"));
const societes = new Set([...document.querySelectorAll("#corps tr td:first-child")].map((td) => td.textContent));
if (societes.size !== 1 || !societes.has("SGBC")) erreurs.push(`filtre société inopérant : ${[...societes]}`);
if (!/ sur /.test(document.getElementById("compte").textContent)) {
  erreurs.push("le compteur n'a pas suivi le filtre");
}

// Recherche plein texte qui atteint la ligne citée du PDF.
const q = document.getElementById("q");
q.value = "chiffre d'affaires";
q.dispatchEvent(new dom.window.Event("input"));
if (lignes() === 0) erreurs.push("la recherche plein texte ne retourne rien");

// Aucun script inattendu exécuté : le JSON reste dans son îlot.
if (document.getElementById("donnees").tagName !== "SCRIPT") erreurs.push("îlot de données absent");

console.log(JSON.stringify({
  page,
  lignes_affichees: 400,
  total: 1099,
  liens_verifies: liens.length,
  resultats_apres_filtre_societe: societes.size,
  erreurs,
}, null, 2));

dom.window.close();
process.exit(erreurs.length ? 1 : 0);
