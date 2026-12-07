// Logique de l'interface AutoMaint AI : formulaire, appel de l'API, affichage des résultats et historique.
"use strict"; // Mode strict : JavaScript signale davantage d'erreurs

const CODE_PATTERN = /^[PCBU][0-3][0-9A-F]{3}$/; // Même format de code OBD-II que côté Python (ex. P0300)
const HISTORY_KEY = "automaint-history"; // Nom sous lequel l'historique est stocké dans le navigateur

const $ = (id) => document.getElementById(id); // Raccourci pour récupérer un élément HTML par son identifiant

let catalog = {}; // Catalogue des modèles Renault reçu de l'API
let config = { current_year: new Date().getFullYear(), other_model: "Autre Renault" }; // Constantes (remplacées par celles de l'API)
let history = JSON.parse(sessionStorage.getItem(HISTORY_KEY) || "[]"); // Historique de la session (vide au départ)
let selected = history.length ? 0 : null; // Indice du diagnostic affiché (le plus récent, s'il y en a un)

// Crée un élément HTML avec une classe et un texte (textContent protège contre l'injection de HTML)
function el(tag, className, text) { // tag : type d'élément, className : classe CSS, text : contenu texte
  const node = document.createElement(tag); // Crée l'élément
  if (className) node.className = className; // Ajoute la classe si elle est fournie
  if (text !== undefined) node.textContent = text; // Ajoute le texte s'il est fourni
  return node; // Renvoie l'élément créé
} // Fin de el

// Remplit une liste déroulante <select> avec des options
function fillSelect(select, options, selectedValue) { // options : liste de { value, label }
  select.replaceChildren(...options.map(({ value, label }) => { // Remplace les options existantes par les nouvelles
    const option = el("option", null, label); // Crée une option avec son libellé
    option.value = value; // Valeur envoyée quand l'option est choisie
    return option; // Renvoie l'option
  })); // Fin du remplissage
  if (selectedValue !== undefined) select.value = selectedValue; // Sélectionne la valeur par défaut demandée
} // Fin de fillSelect

// Libellé d'une génération, ex. "Clio IV (2012–2019)" (identique à generation_label côté Python)
const generationLabel = (g) => `${g.name} (${g.start}–${g.end ?? "aujourd’hui"})`; // "??" : valeur de remplacement si end est null

// Met à jour la liste des générations quand le modèle change
function updateGenerations() { // Appelée au démarrage et à chaque changement de modèle
  const gens = catalog[$("model").value] || []; // Générations du modèle choisi (vide pour "Autre Renault")
  const select = $("generation"); // Liste déroulante des générations
  if (gens.length) { // Si le modèle a des générations...
    fillSelect(select, gens.map((g, i) => ({ value: i, label: generationLabel(g) })), gens.length - 1); // ... on les liste, la plus récente par défaut
    select.disabled = false; // ... et la liste est utilisable
  } else { // Sinon...
    fillSelect(select, [{ value: "", label: "Non précisée" }]); // ... une seule option "Non précisée"
    select.disabled = true; // ... grisée
  } // Fin du test
  updateYears(); // Les années possibles dépendent de la génération
} // Fin de updateGenerations

// Génération actuellement choisie, ou null
function currentGeneration() { // Renvoie l'objet { name, start, end } ou null
  const gens = catalog[$("model").value] || []; // Générations du modèle choisi
  return gens.length ? gens[Number($("generation").value)] : null; // Celle dont l'indice est sélectionné
} // Fin de currentGeneration

// Met à jour la liste des années selon la génération
function updateYears() { // Appelée quand le modèle ou la génération change
  const gen = currentGeneration(); // Génération choisie
  const start = gen ? gen.start : 1980; // Année de début (1980 si pas de génération)
  const end = gen && gen.end ? gen.end : config.current_year; // Année de fin (année courante si encore produite)
  const years = []; // Liste des années
  for (let y = end; y >= start; y--) years.push({ value: y, label: String(y) }); // De la plus récente à la plus ancienne
  fillSelect($("year"), years); // Remplit la liste déroulante
} // Fin de updateYears

// Crée les boutons à cocher des voyants
function renderLights(lights) { // lights : liste des noms de voyants
  $("lights").replaceChildren(...lights.map((name) => { // Un bouton par voyant
    const pill = el("button", "pill", name); // Bouton avec le nom du voyant
    pill.type = "button"; // "button" pour ne pas envoyer le formulaire au clic
    pill.setAttribute("aria-pressed", "false"); // État non sélectionné (aussi lu par les lecteurs d'écran)
    pill.addEventListener("click", () => // Au clic...
      pill.setAttribute("aria-pressed", pill.getAttribute("aria-pressed") === "true" ? "false" : "true")); // ... on inverse l'état
    return pill; // Renvoie le bouton
  })); // Fin de la création
} // Fin de renderLights

// Liste des voyants sélectionnés
const selectedLights = () => [...document.querySelectorAll('.pill[aria-pressed="true"]')].map((p) => p.textContent); // Noms des boutons cochés

// Découpe une saisie libre en codes (identique à parse_codes côté Python)
const parseCodes = (raw) => [...new Set(raw.toUpperCase().split(/[\s,;]+/).filter(Boolean))]; // Majuscules, découpage, sans vides ni doublons

// Affiche ou cache le message du formulaire
function showFormMessage(text) { // text : message à afficher (vide pour cacher)
  $("form-message").textContent = text || ""; // Met le texte
  $("form-message").hidden = !text; // Cache la zone s'il n'y a pas de texte
} // Fin de showFormMessage

// Transforme une réponse d'erreur de l'API en message lisible
async function apiError(response) { // response : réponse HTTP en erreur
  try { // La réponse peut ne pas être du JSON
    const body = await response.json(); // Lit le corps JSON
    if (Array.isArray(body.detail)) return body.detail.map((d) => d.msg.replace(/^Value error, /, "")).join(" "); // Erreurs de validation (422)
    if (body.detail) return String(body.detail); // Autre message d'erreur
  } catch (_) { /* corps illisible : on utilise le message générique ci-dessous */ } // Ignore l'erreur de lecture
  return `Erreur du serveur (${response.status}).`; // Message générique avec le code HTTP
} // Fin de apiError

// Envoi du formulaire : validation puis appel de /diagnose
async function onSubmit(event) { // event : événement d'envoi du formulaire
  event.preventDefault(); // Empêche le rechargement de la page
  const symptoms = $("symptoms").value.trim(); // Symptômes sans espaces superflus
  const codes = parseCodes($("codes").value); // Codes saisis
  const invalid = codes.filter((c) => !CODE_PATTERN.test(c)); // Codes au format incorrect
  if (symptoms.length < 10) return showFormMessage("Décrivez les symptômes avec au moins 10 caractères."); // Symptômes trop courts
  if (invalid.length) return showFormMessage(`Code(s) OBD-II invalide(s) : ${invalid.join(", ")}. ` + // Codes invalides...
    "Format attendu : une lettre P, C, B ou U suivie de 4 caractères (ex. P0300)."); // ... avec rappel du format
  showFormMessage(""); // Tout est valide : on efface l'éventuel message précédent

  const gen = currentGeneration(); // Génération choisie
  const request = { // Corps JSON envoyé à l'API :
    model: $("model").value, generation: gen ? gen.name : null, year: Number($("year").value), // modèle, génération, année
    mileage_km: Number($("mileage").value) || 0, symptoms, codes, warning_lights: selectedLights(), // kilométrage, symptômes, codes, voyants
  }; // Fin du corps

  const button = $("submit"); // Bouton d'envoi
  button.disabled = true; // Désactivé pendant l'analyse (évite les doubles clics)
  button.textContent = "Analyse en cours…"; // Indique que l'analyse est en cours
  try { // Capture les erreurs réseau
    const response = await fetch("/diagnose", { // Appel POST de l'API
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(request), // Corps en JSON
    }); // Fin de l'appel
    if (!response.ok) return showFormMessage(await apiError(response)); // Erreur HTTP : on affiche le message de l'API
    const data = await response.json(); // Résultat du diagnostic
    const now = new Date(); // Date et heure actuelles
    const pad = (n) => String(n).padStart(2, "0"); // Ajoute un zéro devant si besoin (7 -> "07")
    const timestamp = `${pad(now.getDate())}/${pad(now.getMonth() + 1)}/${now.getFullYear()} à ${pad(now.getHours())}:${pad(now.getMinutes())}`; // Format "jj/mm/aaaa à hh:mm" (les mois commencent à 0 en JavaScript)
    history.unshift({ timestamp, request, data }); // Ajoute le diagnostic en tête de l'historique
    selected = 0; // Le sélectionne pour l'afficher
    saveAndRender(); // Enregistre et rafraîchit l'affichage
    $("result").scrollIntoView({ behavior: "smooth" }); // Fait défiler la page jusqu'au résultat
  } catch (_) { // Serveur injoignable
    showFormMessage("API inaccessible. Vérifiez que le serveur FastAPI est démarré."); // Message d'erreur
  } finally { // Dans tous les cas...
    button.disabled = false; // ... on réactive le bouton
    button.textContent = "Analyser les symptômes"; // ... et on remet son texte
  } // Fin du try
} // Fin de onSubmit

// Nom affiché d'un véhicule, ex. "Clio IV · 2015"
const vehicleName = (v) => `${v.generation || v.model}${v.year ? " · " + v.year : ""}`; // Génération (ou modèle) + année si connue

// Crée une carte de résultat avec un titre et une liste
function card(title, items, listClass) { // items : liste d'éléments <li> ou de textes
  const box = el("div", "card"); // Carte
  box.append(el("h4", null, title)); // Titre de la carte
  const list = el("ul", listClass); // Liste
  items.forEach((item) => list.append(typeof item === "string" ? el("li", null, item) : item)); // Ajoute chaque élément
  box.append(list); // Ajoute la liste à la carte
  return box; // Renvoie la carte
} // Fin de card

// Affiche le diagnostic sélectionné
function renderResult() { // Appelée après chaque changement d'historique ou de sélection
  const section = $("result"); // Zone des résultats
  section.hidden = selected === null; // Cachée s'il n'y a rien à afficher
  if (selected === null) return section.replaceChildren(); // Vide la zone et s'arrête
  const { timestamp, request, data } = history[selected]; // Diagnostic sélectionné
  const high = data.urgency === "élevée"; // Urgence élevée ?

  const title = el("p", "result-title", `Résultat : Renault ${vehicleName(data.vehicle)}`); // Titre avec le véhicule
  title.append(el("span", null, timestamp)); // Date à droite du titre

  const urgency = el("div", "card"); // Carte du niveau d'urgence
  urgency.append(el("h4", null, "Niveau d’urgence")); // Titre de la carte
  urgency.append(el("span", `urgency ${high ? "high" : "normal"}`, data.urgency[0].toUpperCase() + data.urgency.slice(1))); // Badge coloré (1re lettre en majuscule)

  const blocks = [title, urgency]; // Éléments à afficher, dans l'ordre
  if (data.codes.length) { // S'il y a des codes OBD...
    blocks.push(card("Codes défauts OBD-II", data.codes.map((c) => { // ... une carte avec une ligne par code
      const li = el("li"); // Ligne
      li.append(el("span", `code${c.urgent ? " urgent" : ""}`, c.code), c.description); // Étiquette du code (rouge si urgent) + description
      return li; // Renvoie la ligne
    }), "codes")); // Classe "codes" : liste sans puces
  } // Fin des codes
  blocks.push(card("Pistes à examiner", data.hypotheses)); // Carte des pistes
  blocks.push(card("Contrôles recommandés", data.checks)); // Carte des contrôles
  if (data.known_issues.length) { // S'il y a des pannes connues...
    const known = card("Pannes connues sur ce modèle", data.known_issues.map((k) => { // ... une carte avec une ligne par panne
      const li = el("li"); // Ligne
      if (k.matches_symptoms) li.append(el("b", null, "⚠ Correspond à vos symptômes : ")); // Mention en gras si elle correspond
      li.append(k.issue); // Description de la panne
      return li; // Renvoie la ligne
    })); // Fin de la liste
    known.append(el("p", "note", "Problèmes fréquemment signalés, à vérifier : pas des données constructeur.")); // Note d'avertissement
    blocks.push(known); // Ajoute la carte
  } // Fin des pannes connues
  blocks.push(el("p", `alert ${high ? "error" : "warning"}`, data.warning)); // Avertissement : rouge si urgent, jaune sinon

  const pdf = el("button", "btn-secondary", "📄 Télécharger le rapport PDF"); // Bouton du rapport PDF
  pdf.addEventListener("click", () => downloadPdf(request, timestamp, data.vehicle.model)); // Au clic : téléchargement
  blocks.push(pdf, el("p", "caption", data.method)); // Ajoute le bouton et la description de la méthode
  section.replaceChildren(...blocks); // Remplace le contenu de la zone des résultats
} // Fin de renderResult

// Demande le PDF à l'API puis le télécharge
async function downloadPdf(request, timestamp, model) { // request : données du diagnostic, timestamp : date affichée
  try { // Capture les erreurs réseau
    const response = await fetch("/report", { // Appel POST de l'API
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...request, timestamp }), // Données + date
    }); // Fin de l'appel
    if (!response.ok) return alert(await apiError(response)); // Erreur : message à l'utilisateur
    const url = URL.createObjectURL(await response.blob()); // Crée une adresse temporaire vers le PDF reçu
    const link = el("a"); // Lien invisible
    link.href = url; // Pointe vers le PDF
    link.download = `diagnostic_${model}_${timestamp.slice(0, 10).replaceAll("/", "-")}.pdf`; // Nom du fichier : diagnostic_<modèle>_<jj-mm-aaaa>.pdf
    link.click(); // Simule un clic pour lancer le téléchargement
    URL.revokeObjectURL(url); // Libère l'adresse temporaire
  } catch (_) { // Serveur injoignable
    alert("API inaccessible : impossible de générer le PDF."); // Message d'erreur
  } // Fin du try
} // Fin de downloadPdf

// Affiche l'historique dans la barre latérale
function renderHistory() { // Appelée après chaque changement d'historique ou de sélection
  $("history-empty").hidden = history.length > 0; // Message "aucun diagnostic" seulement si l'historique est vide
  $("history-clear").hidden = history.length === 0; // Bouton d'effacement seulement s'il y a un historique
  $("history-list").replaceChildren(...history.map((entry, i) => { // Un bouton par diagnostic
    const item = el("button", `history-item${i === selected ? " active" : ""}`, // Mis en évidence s'il est affiché
      `${entry.data.urgency === "élevée" ? "🔴" : "🟡"} ${vehicleName(entry.data.vehicle)}`); // Pastille d'urgence + véhicule
    item.append(el("small", null, entry.timestamp)); // Date en dessous
    item.addEventListener("click", () => { selected = i; saveAndRender(); showTab("tab-diagnostic"); }); // Au clic : affiche ce diagnostic dans son onglet
    return item; // Renvoie le bouton
  })); // Fin de la liste
} // Fin de renderHistory

// Enregistre l'historique dans le navigateur et rafraîchit l'affichage
function saveAndRender() { // Appelée après chaque modification
  sessionStorage.setItem(HISTORY_KEY, JSON.stringify(history)); // Sauvegarde (effacée à la fermeture de l'onglet)
  renderHistory(); // Rafraîchit la barre latérale
  renderResult(); // Rafraîchit la zone des résultats
} // Fin de saveAndRender

// ---------- Onglets ----------
function showTab(id) { // Affiche l'onglet demandé et cache les autres
  document.querySelectorAll(".tab").forEach((tab) => { // Pour chaque bouton d'onglet
    const active = tab.dataset.tab === id; // Est-ce l'onglet demandé ?
    tab.classList.toggle("active", active); // Style actif ou non
    tab.setAttribute("aria-selected", String(active)); // État pour les lecteurs d'écran
    $(tab.dataset.tab).hidden = !active; // Affiche ou cache le contenu correspondant
  }); // Fin de la boucle
} // Fin de showTab

// ---------- Assistant documentaire (RAG) ----------
const MODE_LABELS = { // Explication affichée selon le mode de réponse
  llm: (model) => `Réponse générée par ${model} à partir des passages ci-dessous.`, // Génération par le LLM
  extractive: () => "Mode extractif : aucun modèle de langage disponible, passages bruts.", // Sans LLM
  no_result: () => "Aucun passage suffisamment pertinent.", // Rien trouvé
}; // Fin des explications

function showAskMessage(text) { // Affiche ou cache le message d'erreur du formulaire de question
  $("ask-message").textContent = text || ""; // Texte du message
  $("ask-message").hidden = !text; // Caché s'il est vide
} // Fin de showAskMessage

function answerParagraph(text) { // Crée le paragraphe de réponse en mettant les citations [n] en valeur (sans injecter de HTML)
  const p = el("p", "answer"); // Paragraphe
  text.split(/(\[[\d,\s]+\])/).forEach((part) => // Découpe le texte autour des citations
    p.append(/^\[[\d,\s]+\]$/.test(part) ? el("span", "ref", part) : document.createTextNode(part))); // Citation en jaune, reste en texte simple
  return p; // Renvoie le paragraphe
} // Fin de answerParagraph

function citationBlock(c) { // Crée le bloc d'une source citée
  const block = el("div", `citation${c.cited ? " cited" : ""}`); // Bloc (mis en valeur si cité)
  const head = el("div", "citation-head"); // Ligne de titre
  const link = el("a", null, c.title); // Lien vers le document source
  link.href = c.url; // Adresse du document (Wikipédia)
  link.target = "_blank"; // Ouvre dans un nouvel onglet
  link.rel = "noopener"; // Sécurité : la page ouverte ne peut pas contrôler celle-ci
  head.append(el("span", "code", `[${c.n}]`), link, el("span", `tag ${c.access}`, c.access)); // Numéro, titre, niveau d'accès
  block.append(head); // Ajoute la ligne de titre
  block.append(el("div", "citation-meta", `Page ${c.page} du PDF · ${c.license} · révision ${c.revision_id} · similarité ${c.score.toFixed(2)}`)); // Référence vérifiable
  block.append(el("p", "citation-excerpt", c.excerpt + (c.excerpt.length >= 600 ? "…" : ""))); // Extrait du passage
  return block; // Renvoie le bloc
} // Fin de citationBlock

function renderAnswer(data) { // Affiche la réponse et ses sources
  const section = $("ask-result"); // Zone de réponse
  const box = el("div", "card"); // Carte de réponse
  box.append(el("h4", null, "Réponse")); // Titre
  box.append(answerParagraph(data.answer)); // Texte avec citations
  box.append(el("span", "mode", `${MODE_LABELS[data.mode](data.model)} Accès : ${data.role}.`)); // Mode et rôle
  const blocks = [box]; // Éléments à afficher
  data.warnings.forEach((w) => blocks.push(el("p", "alert warning", w))); // Avertissements éventuels
  if (data.citations.length) { // S'il y a des sources...
    const sources = el("div", "card"); // ... carte des sources
    sources.append(el("h4", null, "Sources")); // Titre
    data.citations.forEach((c) => sources.append(citationBlock(c))); // Une entrée par passage
    blocks.push(sources); // Ajoute la carte
  } // Fin des sources
  section.replaceChildren(...blocks); // Remplace le contenu
  section.hidden = false; // Affiche la zone
} // Fin de renderAnswer

async function onAsk(event) { // Envoi d'une question documentaire
  event.preventDefault(); // Empêche le rechargement de la page
  const question = $("ask-question").value.trim(); // Question sans espaces superflus
  if (question.length < 5) return showAskMessage("Posez une question d'au moins 5 caractères."); // Question trop courte
  showAskMessage(""); // Efface le message précédent
  const token = $("ask-token").value.trim(); // Code d'accès atelier éventuel
  sessionStorage.setItem("automaint-token", token); // Mémorisé pour la session (jamais dans le code)
  const button = $("ask-submit"); // Bouton d'envoi
  button.disabled = true; // Désactivé pendant la recherche
  button.textContent = "Recherche dans la documentation…"; // Indique l'attente
  try { // Capture les erreurs réseau
    const response = await fetch("/ask", { // Appel de l'API
      method: "POST", // Méthode POST
      headers: { "Content-Type": "application/json", ...(token ? { "X-Access-Token": token } : {}) }, // Jeton envoyé dans un en-tête s'il existe
      body: JSON.stringify({ question, family: $("ask-family").value || null }), // Question et famille
    }); // Fin de l'appel
    if (!response.ok) return showAskMessage(await apiError(response)); // Erreur : message de l'API
    renderAnswer(await response.json()); // Affiche la réponse
  } catch (_) { // Serveur injoignable
    showAskMessage("API inaccessible. Vérifiez que le serveur FastAPI est démarré."); // Message d'erreur
  } finally { // Dans tous les cas
    button.disabled = false; // Réactive le bouton
    button.textContent = "Interroger la documentation"; // Remet son texte
  } // Fin du try
} // Fin de onAsk

// Démarrage : charge les données de l'API puis prépare le formulaire
async function init() { // Appelée une fois au chargement de la page
  document.querySelectorAll(".tab").forEach((tab) => tab.addEventListener("click", () => showTab(tab.dataset.tab))); // Clic sur un onglet
  $("ask-form").addEventListener("submit", onAsk); // Envoi d'une question documentaire
  $("ask-token").value = sessionStorage.getItem("automaint-token") || ""; // Restaure le code d'accès de la session
  try { // Capture les erreurs réseau
    const [models, lights, cfg] = await Promise.all([ // Lance les trois appels en parallèle :
      fetch("/models").then((r) => r.json()), // catalogue des modèles
      fetch("/warning-lights").then((r) => r.json()), // liste des voyants
      fetch("/config").then((r) => r.json()), // constantes
    ]); // Fin des appels
    catalog = models; // Mémorise le catalogue
    config = cfg; // Mémorise les constantes
    const names = Object.keys(catalog).sort((a, b) => a.localeCompare(b, "fr")); // Noms des modèles triés par ordre alphabétique
    fillSelect($("model"), [...names, config.other_model].map((n) => ({ value: n, label: n })), "Clio"); // Liste des modèles, Clio par défaut
    renderLights(lights); // Crée les boutons des voyants
    updateGenerations(); // Remplit générations et années
  } catch (_) { // API injoignable
    showFormMessage("API inaccessible. Démarrez le serveur avec : python -m uvicorn backend.main:app --reload"); // Explique comment la démarrer
  } // Fin du try
  $("model").addEventListener("change", updateGenerations); // Changement de modèle -> nouvelles générations
  $("generation").addEventListener("change", updateYears); // Changement de génération -> nouvelles années
  $("form").addEventListener("submit", onSubmit); // Envoi du formulaire -> analyse
  $("history-clear").addEventListener("click", () => { history = []; selected = null; saveAndRender(); }); // Effacement de l'historique
  saveAndRender(); // Premier affichage (historique éventuel de la session)
} // Fin de init

init(); // Lance le démarrage
