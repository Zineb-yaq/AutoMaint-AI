// Logique de l'interface AutoMaint AI : formulaires, appels de l'API, affichage des résultats, photos et historique.
"use strict"; // Mode strict : JavaScript signale davantage d'erreurs

const CODE_PATTERN = /^[PCBU][0-3][0-9A-F]{3}$/; // Même format de code OBD-II que côté Python (ex. P0300)
const HISTORY_KEY = "automaint-history"; // Nom sous lequel l'historique est stocké dans le navigateur
const CITE_PATTERN = /(\[[\d,\s]+\])/; // Citation dans une réponse : [2] ou [1, 3]

const ASK_VEHICLES = [ // Véhicules proposés pour l'assistant documentaire (familles du corpus)
  { value: "", label: "Tous", sub: "Clio IV et Mégane III", gens: ["Clio IV", "Mégane III"] }, // Pas de restriction
  { value: "clio_iv", label: "Clio IV", sub: "2012 – 2019", gens: ["Clio IV"], model: "Clio" }, // Famille 1
  { value: "megane_iii", label: "Mégane III", sub: "2008 – 2016", gens: ["Mégane III"], model: "Mégane" }, // Famille 2
]; // Fin des véhicules

const SUGGESTIONS = [ // Questions d'exemple (cliquables) couvertes par le corpus
  { q: "Quels moteurs diesel équipent la Mégane III ?", family: "megane_iii" }, // Fiche véhicule
  { q: "Quelles motorisations essence propose la Clio IV ?", family: "clio_iv" }, // Fiche véhicule
  { q: "À quoi sert la vanne EGR et pourquoi s'encrasse-t-elle ?", family: "" }, // Organe moteur
  { q: "Tous les combien faut-il faire la vidange de l'huile moteur ?", family: "" }, // Entretien
  { q: "Pourquoi faut-il remplacer le liquide de frein régulièrement ?", family: "" }, // Sécurité
]; // Fin des suggestions

const CAR_SILHOUETTE = '<svg viewBox="0 0 200 80" aria-hidden="true"><path d="M10 58h14a14 14 0 0 1 28 0h96a14 14 0 0 1 28 0h14v-14l-18-6-26-18H62L36 38l-26 6z M38 58a10 10 0 1 0 20 0a10 10 0 1 0-20 0 M148 58a10 10 0 1 0 20 0a10 10 0 1 0-20 0"/></svg>'; // Silhouette affichée sans photo (SVG fixe, aucune donnée utilisateur)

const LIGHT_ICONS = { // Pictogrammes des voyants (SVG fixes dessinés pour le projet) : couleur, libellé court, tracé
  "Moteur (orange)": ["amber", "Moteur", '<path d="M3 10v6M3 13h2M5 9h3V7h6v2h2l2 2h2v-2h1v8h-1v-2h-2l-2 3H8l-3-3V9z"/>'], // Bloc moteur
  "Batterie / charge": ["red", "Batterie", '<rect x="3" y="7" width="18" height="12" rx="1.5"/><path d="M6.5 7V5h3v2M14.5 7V5h3v2M6.5 13h3M8 11.5v3M14.5 13h3"/>'], // Batterie
  "Pression d'huile (rouge)": ["red", "Pression d’huile", '<path d="M2.5 10l3.5 1.5v3L2.5 13zM6 11h9.5l5.5-3.5-4.5 7.5H6zM9.5 11V9h3v2"/><path d="M21 17c0 .9-.6 1.5-1.3 1.5s-1.2-.6-1.2-1.5c0-.8 1.2-2.2 1.2-2.2S21 16.2 21 17z"/>'], // Burette d'huile et goutte
  "Température moteur (rouge)": ["red", "Température", '<path d="M12 3v9"/><circle cx="12" cy="14.5" r="2.5"/><path d="M12 5.5h3M12 8.5h3M3 20.5c1.5-1 3-1 4.5 0s3 1 4.5 0 3-1 4.5 0 3 1 4.5 0"/>'], // Thermomètre et vagues
  "Freinage (rouge)": ["red", "Freinage", '<circle cx="12" cy="12" r="6"/><path d="M12 9v3.5M12 15.2h.01M4.6 6.5a9 9 0 0 0 0 11M19.4 6.5a9 9 0 0 1 0 11"/>'], // (!) entre parenthèses
  "ABS": ["amber", "ABS", '<circle cx="12" cy="12" r="6.5"/><path d="M4.4 6.5a9 9 0 0 0 0 11M19.6 6.5a9 9 0 0 1 0 11"/><text x="12" y="14" text-anchor="middle">ABS</text>'], // (ABS)
  "Airbag": ["red", "Airbag", '<circle cx="8" cy="4.5" r="1.8"/><path d="M7 8l1.2 6.5h5l2.3 5.5M8.2 14.5 6 20"/><circle cx="16.5" cy="9.5" r="3.5"/>'], // Passager et coussin
  "Préchauffage (diesel)": ["amber", "Préchauffage", '<path d="M4 8c0-2.5 2.5-2.5 2.5 0v8c0 2.5 2.5 2.5 2.5 0V8c0-2.5 2.5-2.5 2.5 0v8c0 2.5 2.5 2.5 2.5 0V8c0-2.5 2.5-2.5 2.5 0v8c0 2.5 2.5 2.5 2.5 0"/>'], // Spirale de bougie
  "Filtre à particules": ["amber", "Filtre à particules", '<rect x="5" y="6" width="14" height="12" rx="2"/><path d="M2 12h3M19 12h3M9 10h.01M12 10h.01M15 10h.01M9 14h.01M12 14h.01M15 14h.01"/>'], // Boîtier avec particules
  "Pression des pneus": ["amber", "Pression pneus", '<path d="M7 19.5a8 8 0 0 1-2-10.5l1-4h12l1 4a8 8 0 0 1-2 10.5M12 9v4.5M12 16.5h.01M4 21.5h16"/>'], // Pneu et "!"
  "Direction assistée": ["red", "Direction", '<circle cx="11" cy="12" r="7.5"/><circle cx="11" cy="12" r="2"/><path d="M3.5 12H9M13 12h5.5M11 14v5.5M21.5 7.5v5M21.5 15.5h.01"/>'], // Volant et "!"
  "Service / entretien": ["amber", "Entretien", '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.1L4 16.7 7.3 20l5.3-5.3a4 4 0 0 0 5.1-5.4l-2.5 2.5-2.4-.6-.6-2.4z"/>'], // Clé
}; // Fin des pictogrammes

const $ = (id) => document.getElementById(id); // Raccourci pour récupérer un élément HTML par son identifiant

let catalog = {}; // Catalogue des modèles Renault reçu de l'API
let config = { current_year: new Date().getFullYear(), other_model: "Autre Renault" }; // Constantes (remplacées par celles de l'API)
let photos = {}; // Photos des générations : nom -> { file, author, license, source }
let history = JSON.parse(sessionStorage.getItem(HISTORY_KEY) || "[]") // Historique de la session...
  .map((e) => ({ kind: "diag", ...e })); // ... (les anciennes entrées sans type sont des diagnostics)
let selected = null; // Indice de l'entrée d'historique affichée
let askTimer = null; // Chronomètre de l'attente d'une réponse

// ---------- Outils généraux ----------
function el(tag, className, text) { // Crée un élément avec une classe et un texte (textContent protège contre l'injection de HTML)
  const node = document.createElement(tag); // Crée l'élément
  if (className) node.className = className; // Ajoute la classe si elle est fournie
  if (text !== undefined) node.textContent = text; // Ajoute le texte s'il est fourni
  return node; // Renvoie l'élément créé
} // Fin de el

function fillSelect(select, options, selectedValue) { // Remplit une liste déroulante ; options : liste de { value, label }
  select.replaceChildren(...options.map(({ value, label }) => { // Remplace les options existantes
    const option = el("option", null, label); // Option avec son libellé
    option.value = value; // Valeur envoyée
    return option; // Renvoie l'option
  })); // Fin du remplissage
  if (selectedValue !== undefined) select.value = selectedValue; // Valeur par défaut
} // Fin de fillSelect

function nowLabel() { // Date et heure actuelles au format "jj/mm/aaaa à hh:mm"
  const now = new Date(); // Date actuelle
  const pad = (n) => String(n).padStart(2, "0"); // Ajoute un zéro devant si besoin (7 -> "07")
  return `${pad(now.getDate())}/${pad(now.getMonth() + 1)}/${now.getFullYear()} à ${pad(now.getHours())}:${pad(now.getMinutes())}`; // Les mois commencent à 0 en JavaScript
} // Fin de nowLabel

async function apiError(response) { // Transforme une réponse d'erreur de l'API en message lisible
  try { // La réponse peut ne pas être du JSON
    const body = await response.json(); // Lit le corps JSON
    if (Array.isArray(body.detail)) return body.detail.map((d) => d.msg.replace(/^Value error, /, "")).join(" "); // Erreurs de validation (422)
    if (body.detail) return String(body.detail); // Autre message d'erreur
  } catch (_) { /* corps illisible : message générique ci-dessous */ } // Ignore l'erreur de lecture
  return `Erreur du serveur (${response.status}).`; // Message générique avec le code HTTP
} // Fin de apiError

function setBusy(button, busy, label) { // Bouton en attente (indicateur tournant) ou normal
  button.disabled = busy; // Désactivé pendant le traitement (évite les doubles clics)
  button.replaceChildren(...(busy ? [el("span", "spinner"), document.createTextNode(label)] : [document.createTextNode(label)])); // Indicateur + texte
} // Fin de setBusy

// ---------- Photos des véhicules ----------
const photoUrl = (gen) => (photos[gen] ? `assets/cars/${encodeURIComponent(photos[gen].file)}` : null); // Adresse de la photo d'une génération, ou null

function photoBlock(gens, badge) { // Bloc photo : une génération, plusieurs (côte à côte) ou silhouette
  const urls = gens.map(photoUrl).filter(Boolean); // Photos disponibles
  const box = el("div", `car-photo${urls.length ? "" : " empty"}`); // Conteneur
  if (urls.length) { // Une ou plusieurs photos, côte à côte :
    box.style.backgroundImage = urls.map((u) => `url("${u}")`).join(", "); // les images...
    box.style.backgroundSize = urls.map(() => (urls.length > 1 ? `${100 / urls.length}% 100%` : "cover")).join(", "); // ... chacune sur sa part de largeur
    box.style.backgroundPosition = urls.map((_, i) => (urls.length > 1 ? `${(i * 100) / (urls.length - 1)}% 50%` : "center")).join(", "); // ... de gauche à droite
  } else box.innerHTML = CAR_SILHOUETTE; // Pas de photo : silhouette (contenu fixe, sans donnée utilisateur)
  if (badge) box.append(badge); // Étiquette éventuelle sur la photo
  return box; // Renvoie le bloc
} // Fin de photoBlock

function creditLine(gens) { // Crédit des photos affichées (auteur, licence, lien vers Commons)
  const line = el("p", "car-credit"); // Ligne de crédit
  const shown = gens.filter((g) => photos[g]); // Générations avec photo
  if (!shown.length) { line.textContent = gens.length ? "Photo non disponible pour cette génération." : "Choisissez un modèle pour afficher sa photo."; return line; } // Pas de photo (ou pas de modèle choisi)
  line.append("Photo : "); // Début
  shown.forEach((g, i) => { // Pour chaque photo
    if (i) line.append(" · "); // Séparateur
    const link = el("a", null, `${photos[g].author || "auteur inconnu"}`); // Auteur
    link.href = photos[g].source; // Page Wikimedia Commons de la photo
    link.target = "_blank"; link.rel = "noopener"; // Nouvel onglet, sans lien de contrôle
    line.append(link, `, ${photos[g].license}`); // Auteur + licence
  }); // Fin des photos
  return line; // Renvoie la ligne
} // Fin de creditLine

function renderCarCard(container, { gens, name, sub, live, facts }) { // Remplit une carte véhicule (photo + fiche)
  const badge = live === undefined ? null : el("span", `car-badge${live ? " live" : ""}`, live ? "● En production" : "Fin de production"); // Étiquette
  const body = el("div", "car-body"); // Texte sous la photo
  body.append(el("p", "car-name", name), el("p", "car-sub", sub)); // Nom et sous-titre
  if (facts && facts.length) { // Petites fiches
    const grid = el("div", "car-facts"); // Grille
    facts.forEach(([label, value]) => { const f = el("div", "fact"); f.append(el("span", null, label), el("b", null, value)); grid.append(f); }); // Une fiche par info
    body.append(grid); // Ajoute la grille
  } // Fin des fiches
  body.append(creditLine(gens)); // Crédit photo
  container.replaceChildren(photoBlock(gens, badge), body); // Remplace le contenu
} // Fin de renderCarCard

// ---------- Pré-diagnostic : véhicule ----------
const generationLabel = (g) => `${g.name} (${g.start}–${g.end ?? "aujourd’hui"})`; // Ex. "Clio IV (2012–2019)" (identique côté Python)

function currentGeneration() { // Génération choisie { name, start, end }, ou null
  const gens = catalog[$("model").value] || []; // Générations du modèle choisi
  return gens.length ? gens[Number($("generation").value)] : null; // Celle dont l'indice est sélectionné
} // Fin de currentGeneration

function updateGenerations() { // Met à jour la liste des générations quand le modèle change
  const gens = catalog[$("model").value] || []; // Générations du modèle choisi (vide pour "Autre Renault")
  const select = $("generation"); // Liste déroulante des générations
  if (gens.length) { // Si le modèle a des générations...
    fillSelect(select, gens.map((g, i) => ({ value: i, label: generationLabel(g) })), gens.length - 1); // ... la plus récente par défaut
    select.disabled = false; // ... liste utilisable
  } else { // Sinon...
    fillSelect(select, [{ value: "", label: "Non précisée" }]); // ... une seule option
    select.disabled = true; // ... grisée
  } // Fin du test
  updateYears(); // Les années dépendent de la génération
} // Fin de updateGenerations

function updateYears() { // Met à jour la liste des années selon la génération
  const gen = currentGeneration(); // Génération choisie
  const start = gen ? gen.start : 1980; // Année de début (1980 si pas de génération)
  const end = gen && gen.end ? gen.end : config.current_year; // Année de fin (année courante si encore produite)
  const years = []; // Liste des années
  if (!gen) years.push({ value: "", label: "Non précisée" }); // Sans génération, l'année peut rester inconnue
  for (let y = end; y >= start; y--) years.push({ value: y, label: String(y) }); // De la plus récente à la plus ancienne
  fillSelect($("year"), years); // Remplit la liste (première option sélectionnée)
  updateDiagCar(); // La fiche du véhicule change
} // Fin de updateYears

function fuelLabel() { // Motorisation affichée : choisie dans le formulaire, sinon déduite par le dernier diagnostic affiché
  const option = $("fuel").selectedOptions[0]; // Choix du formulaire
  if (option && option.value) return option.text; // Choisie
  const entry = selected === null ? null : history[selected]; // Diagnostic affiché
  const gen = currentGeneration(); // Véhicule du formulaire
  const same = entry && entry.kind === "diag" && (entry.request.model || "") === $("model").value && entry.request.generation === (gen ? gen.name : null); // Même véhicule ?
  const fuel = same && entry.data.fuel; // Motorisation utilisée par l'API pour ce véhicule
  return fuel && fuel.value ? `${fuel.label[0].toUpperCase()}${fuel.label.slice(1)} (déduite)` : "Non précisée"; // Déduite ou inconnue
} // Fin de fuelLabel

function updateDiagCar() { // Fiche du véhicule choisi dans le pré-diagnostic
  const gen = currentGeneration(); // Génération choisie
  const km = Number($("mileage").value) || 0; // Kilométrage saisi
  const year = Number($("year").value); // Année choisie
  const model = $("model").value; // Modèle choisi ("" = non précisé)
  if (!gen) return renderCarCard($("diag-car"), { // Modèle non précisé ou hors catalogue :
    gens: [], name: !model ? "Véhicule non précisé" : model === config.other_model ? "Autre Renault" : `Renault ${model}`, // nom
    sub: !model ? "Diagnostic général, tous modèles" : "Génération non précisée", // sous-titre
    facts: [["Année", year ? String(year) : "—"], ["Kilométrage", `${km.toLocaleString("fr-FR")} km`], // année et kilométrage
            ["Motorisation", fuelLabel()]], // moteur
  }); // Fin de la fiche minimale
  const age = year ? config.current_year - year : null; // Âge du véhicule
  renderCarCard($("diag-car"), { // Fiche complète :
    gens: [gen.name], name: `Renault ${gen.name}`, sub: `Produite de ${gen.start} à ${gen.end ?? "aujourd’hui"}`, live: !gen.end, // photo, nom, période
    facts: [["Année", year ? String(year) : "—"], ["Âge", age === null ? "—" : `${age} an${age > 1 ? "s" : ""}`], // année et âge
            ["Kilométrage", `${km.toLocaleString("fr-FR")} km`], ["Motorisation", fuelLabel()]], // kilométrage et moteur
  }); // Fin de la fiche
} // Fin de updateDiagCar

function renderLights(lights) { // Crée les tuiles à cocher des voyants (pictogramme + nom)
  $("lights").replaceChildren(...lights.map((name) => { // Une tuile par voyant
    const [color, label, svg] = LIGHT_ICONS[name] || ["amber", name, ""]; // Pictogramme connu, sinon nom seul
    const pill = el("button", `pill${color === "red" ? " red" : ""}`); // Tuile (rouge pour les voyants critiques)
    pill.type = "button"; // Ne soumet pas le formulaire
    pill.dataset.name = name; // Nom exact envoyé à l'API
    pill.title = name; // Nom complet au survol (ex. "Pression d'huile (rouge)")
    pill.setAttribute("aria-pressed", "false"); // État non sélectionné (lu par les lecteurs d'écran)
    pill.setAttribute("aria-label", name); // Nom complet pour les lecteurs d'écran
    if (svg) pill.insertAdjacentHTML("afterbegin", `<svg viewBox="0 0 24 24" aria-hidden="true">${svg}</svg>`); // Pictogramme (contenu fixe du code, aucune donnée utilisateur)
    pill.append(el("span", null, label)); // Nom court
    pill.addEventListener("click", () => pill.setAttribute("aria-pressed", String(pill.getAttribute("aria-pressed") !== "true"))); // Allume / éteint
    return pill; // Renvoie la tuile
  })); // Fin de la création
} // Fin de renderLights

const selectedLights = () => [...document.querySelectorAll('.pill[aria-pressed="true"]')].map((p) => p.dataset.name); // Voyants allumés (noms exacts)
const parseCodes = (raw) => [...new Set(raw.toUpperCase().split(/[\s,;]+/).filter(Boolean))]; // Codes saisis (identique à parse_codes côté Python)

function showFormMessage(text) { // Affiche ou cache le message du formulaire de diagnostic
  $("form-message").textContent = text || ""; // Texte
  $("form-message").hidden = !text; // Caché s'il est vide
} // Fin de showFormMessage

async function onSubmit(event) { // Envoi du formulaire de diagnostic : validation puis appel de /diagnose
  event.preventDefault(); // Empêche le rechargement de la page
  const symptoms = $("symptoms").value.trim(); // Symptômes sans espaces superflus
  const codes = parseCodes($("codes").value); // Codes saisis
  const invalid = codes.filter((c) => !CODE_PATTERN.test(c)); // Codes au format incorrect
  if (symptoms.length < 10) { $("symptoms").focus(); return showFormMessage("Décrivez les symptômes avec au moins 10 caractères."); } // Trop court
  if (invalid.length) { $("codes").focus(); return showFormMessage(`Code(s) OBD-II invalide(s) : ${invalid.join(", ")}. ` + // Codes invalides...
    "Format attendu : une lettre P, C, B ou U suivie de 4 caractères (ex. P0300)."); } // ... avec rappel du format
  showFormMessage(""); // Efface l'éventuel message précédent

  const gen = currentGeneration(); // Génération choisie
  const request = { // Corps JSON envoyé à l'API :
    model: $("model").value || null, generation: gen ? gen.name : null, // modèle (null = diagnostic général), génération
    year: $("year").value ? Number($("year").value) : null, // année (null si non précisée)
    mileage_km: Number($("mileage").value) || 0, fuel: $("fuel").value || null, // kilométrage, motorisation (null = à déduire)
    symptoms, codes, warning_lights: selectedLights(), // symptômes, codes, voyants
  }; // Fin du corps

  const button = $("submit"); // Bouton d'envoi
  setBusy(button, true, "Analyse en cours…"); // Attente
  try { // Capture les erreurs réseau
    const response = await fetch("/diagnose", { // Appel POST de l'API
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(request), // Corps en JSON
    }); // Fin de l'appel
    if (!response.ok) return showFormMessage(await apiError(response)); // Erreur HTTP : message de l'API
    history.unshift({ kind: "diag", timestamp: nowLabel(), request, data: await response.json() }); // Ajoute le diagnostic en tête de l'historique
    selected = 0; // Le sélectionne
    saveAndRender(); // Enregistre et affiche
    $("result").scrollIntoView({ behavior: "smooth", block: "start" }); // Défile jusqu'au résultat
  } catch (_) { // Serveur injoignable
    showFormMessage("API inaccessible. Vérifiez que le serveur FastAPI est démarré."); // Message d'erreur
  } finally { // Dans tous les cas...
    setBusy(button, false, "Analyser les symptômes"); // ... bouton réactivé
  } // Fin du try
} // Fin de onSubmit

const vehicleName = (v) => (v.generation || v.model ? `${v.generation || v.model}${v.year ? " · " + v.year : ""}` : "Diagnostic général"); // Ex. "Clio IV · 2015"

function card(title, items, listClass) { // Carte de résultat avec un titre et une liste
  const box = el("div", "card"); // Carte
  box.append(el("h4", null, title)); // Titre
  const list = el("ul", listClass); // Liste
  items.forEach((item) => list.append(typeof item === "string" ? el("li", null, item) : item)); // Un élément par ligne
  box.append(list); // Ajoute la liste
  return box; // Renvoie la carte
} // Fin de card

function renderResult() { // Affiche le diagnostic sélectionné (s'il s'agit d'un diagnostic)
  const section = $("result"); // Zone des résultats
  const entry = selected === null ? null : history[selected]; // Entrée sélectionnée
  section.hidden = !entry || entry.kind !== "diag"; // Cachée si ce n'est pas un diagnostic
  if (section.hidden) return section.replaceChildren(); // Rien à afficher
  const { timestamp, request, data } = entry; // Diagnostic sélectionné
  const high = data.urgency === "élevée"; // Urgence élevée ?

  const head = el("div", "result-head"); // Titre + date
  const title = data.vehicle.model ? `Résultat : Renault ${vehicleName(data.vehicle)}` : "Résultat : diagnostic général"; // Avec ou sans véhicule
  head.append(el("p", "result-title", title), el("span", "result-date", timestamp)); // Contenu

  const urgency = el("div", "card"); // Carte du niveau d'urgence
  urgency.append(el("h4", null, "Niveau d’urgence")); // Titre
  urgency.append(el("span", `urgency ${high ? "high" : "normal"}`, data.urgency[0].toUpperCase() + data.urgency.slice(1))); // Badge coloré

  const blocks = [head, urgency]; // Éléments à afficher, dans l'ordre
  if (data.codes.length) { // S'il y a des codes OBD...
    blocks.push(card("Codes défauts OBD-II", data.codes.map((c) => { // ... une ligne par code
      const li = el("li"); // Ligne
      li.append(el("span", `code${c.urgent ? " urgent" : ""}`, c.code), c.description); // Code (rouge si urgent) + description
      return li; // Renvoie la ligne
    }), "codes")); // Liste sans puces
  } // Fin des codes
  blocks.push(card("Pistes à examiner", data.hypotheses)); // Pistes
  blocks.push(card("Contrôles recommandés", data.checks)); // Contrôles
  if (data.known_issues.length) { // Pannes connues
    const known = card("Pannes connues sur ce modèle", data.known_issues.map((k) => { // Une ligne par panne
      const li = el("li"); // Ligne
      if (k.matches_symptoms) li.append(el("b", null, "Correspond à vos symptômes : ")); // Mise en avant
      li.append(k.issue); // Description
      return li; // Renvoie la ligne
    })); // Fin de la liste
    const fuel = data.fuel && data.fuel.value ? ` Filtrées pour la motorisation ${data.fuel.label} (${data.fuel.source}).` : // Motorisation utilisée...
      " Motorisation non précisée : toutes les pannes de la génération sont listées."; // ... ou inconnue
    known.append(el("p", "note", `Problèmes fréquemment signalés, à vérifier : pas des données constructeur.${fuel}`)); // Avertissement
    blocks.push(known); // Ajoute la carte
  } // Fin des pannes connues
  if (!data.vehicle.generation) blocks.push(el("p", "note", "Astuce : choisissez le modèle et la génération pour voir aussi les pannes fréquentes de ce véhicule.")); // Sans génération : pas de pannes connues
  blocks.push(el("p", `alert ${high ? "error" : "warning"}`, data.warning)); // Avertissement : rouge si urgent, orange sinon

  const pdf = el("button", "btn-secondary", "Télécharger le rapport PDF"); // Bouton du rapport PDF
  pdf.type = "button"; // Simple bouton
  pdf.addEventListener("click", () => downloadPdf(request, timestamp, data.vehicle.model || "general", pdf)); // Au clic : téléchargement
  blocks.push(pdf, el("p", "caption", data.method)); // Bouton et méthode
  section.replaceChildren(...blocks); // Affiche
  if (Object.keys(catalog).length) updateDiagCar(); // Fiche du véhicule (motorisation déduite), une fois le catalogue chargé
} // Fin de renderResult

async function downloadPdf(request, timestamp, model, button) { // Demande le PDF à l'API puis le télécharge
  setBusy(button, true, "Génération du PDF…"); // Attente
  try { // Capture les erreurs réseau
    const response = await fetch("/report", { // Appel POST de l'API
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...request, timestamp }), // Données + date
    }); // Fin de l'appel
    if (!response.ok) return alert(await apiError(response)); // Erreur
    const url = URL.createObjectURL(await response.blob()); // Adresse temporaire vers le PDF
    const link = el("a"); // Lien invisible
    link.href = url; // Pointe vers le PDF
    link.download = `diagnostic_${model}_${timestamp.slice(0, 10).replaceAll("/", "-")}.pdf`; // Nom du fichier
    link.click(); // Lance le téléchargement
    URL.revokeObjectURL(url); // Libère l'adresse
  } catch (_) { // Serveur injoignable
    alert("API inaccessible : impossible de générer le PDF."); // Message
  } finally { // Dans tous les cas
    setBusy(button, false, "Télécharger le rapport PDF"); // Bouton réactivé
  } // Fin du try
} // Fin de downloadPdf

// ---------- Historique ----------
function renderHistory() { // Affiche l'historique dans la barre latérale
  $("history-empty").hidden = history.length > 0; // Message seulement si vide
  $("history-clear").hidden = history.length === 0; // Bouton seulement s'il y a un historique
  $("history-list").replaceChildren(...history.map((entry, i) => { // Une entrée par question ou diagnostic
    const item = el("button", `history-item${i === selected ? " active" : ""}`); // Bouton (mis en évidence s'il est affiché)
    item.type = "button"; // Simple bouton
    const isAsk = entry.kind === "ask"; // Question documentaire ?
    const high = !isAsk && entry.data.urgency === "élevée"; // Diagnostic urgent ?
    item.append(el("span", `hi-icon${high ? " high" : ""}`, isAsk ? "?" : high ? "!" : "✓")); // Pastille de type
    item.append(el("span", "hi-title", isAsk ? entry.question : vehicleName(entry.data.vehicle))); // Question ou véhicule
    item.append(el("small", null, `${isAsk ? "Question" : "Diagnostic"} · ${entry.timestamp}`)); // Type et date
    item.title = isAsk ? entry.question : ""; // Question complète au survol
    item.addEventListener("click", () => { // Au clic :
      selected = i; // sélectionne l'entrée
      if (isAsk) { // Question : on remet aussi la question et le véhicule dans le formulaire
        $("ask-question").value = entry.question; // question
        const radio = document.querySelector(`input[name="ask-family"][value="${entry.family || ""}"]`); // carte du véhicule
        if (radio) { radio.checked = true; updateAskCar(); } // sélectionnée
      } // Fin de la question
      saveAndRender(); // l'affiche
      showTab(isAsk ? "tab-ask" : "tab-diagnostic"); // dans son outil
    }); // Fin du clic
    return item; // Renvoie le bouton
  })); // Fin de la liste
} // Fin de renderHistory

function saveAndRender() { // Enregistre l'historique et rafraîchit l'affichage
  sessionStorage.setItem(HISTORY_KEY, JSON.stringify(history.slice(0, 30))); // Sauvegarde (30 entrées max, effacée à la fermeture de l'onglet)
  renderHistory(); // Barre latérale
  renderResult(); // Résultat de diagnostic
  const entry = selected === null ? null : history[selected]; // Entrée sélectionnée
  if (entry && entry.kind === "ask") renderAnswer(entry.data); // Réponse documentaire
} // Fin de saveAndRender

// ---------- Navigation ----------
function showTab(id) { // Affiche l'outil demandé et cache l'autre
  document.querySelectorAll(".tab").forEach((tab) => { // Pour chaque bouton d'outil
    const active = tab.dataset.tab === id; // Est-ce l'outil demandé ?
    tab.classList.toggle("active", active); // Style actif
    if (active) tab.setAttribute("aria-current", "page"); else tab.removeAttribute("aria-current"); // État pour les lecteurs d'écran
    $(tab.dataset.tab).hidden = !active; // Affiche ou cache le contenu
    if (active) { $("page-title").textContent = tab.dataset.title; $("page-crumb").textContent = tab.dataset.title; } // Titre de la page
  }); // Fin de la boucle
} // Fin de showTab

// ---------- Assistant documentaire (RAG) ----------
const MODE_LABELS = { // Explication affichée selon le mode de réponse
  llm: () => "Réponse rédigée à partir des sources ci-dessous", // Réponse générée
  extractive: () => "Passages les plus pertinents de la documentation", // Sans réponse rédigée
  no_result: () => "Aucun document pertinent", // Rien trouvé
  not_found: () => "Information absente des documents", // Documents trouvés mais sans la réponse
}; // Fin des explications

const askFamily = () => document.querySelector('input[name="ask-family"]:checked')?.value || ""; // Famille choisie ("" = toutes)

function renderAskVehicles() { // Crée les cartes illustrées de choix du véhicule
  $("ask-vehicles").replaceChildren(...ASK_VEHICLES.map((v, i) => { // Une carte par véhicule
    const option = el("label", "vehicle-option"); // Libellé cliquable
    const input = el("input"); // Bouton radio
    input.type = "radio"; input.name = "ask-family"; input.value = v.value; input.checked = i === 0; // "Tous" par défaut
    input.addEventListener("change", updateAskCar); // Changement : nouvelle photo
    const box = el("span", "vo-box"); // Contenu visible
    const img = el("span", "vo-img"); // Vignette
    const urls = v.gens.map(photoUrl).filter(Boolean); // Photos disponibles
    if (urls.length > 1) { img.classList.add("all"); urls.forEach((u) => { const half = el("span"); half.style.backgroundImage = `url("${u}")`; img.append(half); }); } // "Tous" : deux demi-vignettes
    else if (urls.length) img.style.backgroundImage = `url("${urls[0]}")`; // Une vignette
    const text = el("span", "vo-text", v.label); // Nom
    text.append(el("small", null, v.sub)); // Années
    box.append(img, text); // Assemble
    option.append(input, box); // Radio + contenu
    return option; // Renvoie la carte
  })); // Fin des cartes
  updateAskCar(); // Photo initiale
} // Fin de renderAskVehicles

function updateAskCar() { // Carte véhicule de l'assistant documentaire
  const v = ASK_VEHICLES.find((x) => x.value === askFamily()) || ASK_VEHICLES[0]; // Véhicule choisi
  const gen = v.model ? (catalog[v.model] || []).find((g) => g.name === v.gens[0]) : null; // Génération correspondante dans le catalogue
  renderCarCard($("ask-car"), { // Fiche :
    gens: v.gens, // photo(s)
    name: v.value ? `Renault ${v.label}` : "Clio IV et Mégane III", // nom
    sub: v.value ? `Produite de ${gen ? gen.start : "?"} à ${gen && gen.end ? gen.end : "?"}` : "Recherche dans toute la documentation", // période
    facts: [["Recherche", v.value ? v.label : "Tous véhicules"], ["Réponses", "Sources citées"]], // véhicule recherché et garantie des sources
  }); // Fin de la fiche
} // Fin de updateAskCar

function renderSuggestions() { // Boutons de questions suggérées
  $("suggestions").replaceChildren(...SUGGESTIONS.map(({ q, family }) => { // Un bouton par question
    const button = el("button", "suggestion", q); // Texte de la question
    button.type = "button"; // Simple bouton
    const vehicle = ASK_VEHICLES.find((v) => v.value === family); // Véhicule de la suggestion
    button.append(el("small", null, family ? vehicle.label : "Tous véhicules")); // Indiqué sous la question
    button.addEventListener("click", () => { // Au clic :
      $("ask-question").value = q; // remplit la question
      const radio = document.querySelector(`input[name="ask-family"][value="${family}"]`); // carte du véhicule
      if (radio) { radio.checked = true; updateAskCar(); } // la sélectionne
      $("ask-question").focus(); // place le curseur dans la question
    }); // Fin du clic
    return button; // Renvoie le bouton
  })); // Fin des suggestions
} // Fin de renderSuggestions

function showAskMessage(text) { // Affiche ou cache le message d'erreur du formulaire de question
  $("ask-message").textContent = text || ""; // Texte
  $("ask-message").hidden = !text; // Caché s'il est vide
} // Fin de showAskMessage

function goToCitation(n) { // Fait défiler jusqu'à la source n et la met en évidence
  const target = $(`cite-${n}`); // Bloc de la source
  if (!target) return; // Numéro inexistant
  const fold = target.closest("details"); // Source rangée dans "autres passages" ?
  if (fold) fold.open = true; // On ouvre le volet
  target.scrollIntoView({ behavior: "smooth", block: "center" }); // Défilement
  target.classList.add("flash"); // Mise en évidence...
  setTimeout(() => target.classList.remove("flash"), 1400); // ... temporaire
} // Fin de goToCitation

function answerParagraph(text) { // Paragraphe de réponse avec citations [n] cliquables (sans injecter de HTML)
  const p = el("p", "answer"); // Paragraphe
  text.split(CITE_PATTERN).forEach((part) => { // Découpe autour des citations
    if (!/^\[[\d,\s]+\]$/.test(part)) return p.append(document.createTextNode(part)); // Texte simple
    const n = Number(part.match(/\d+/)[0]); // Premier numéro cité
    const ref = el("button", "ref", part); // Citation cliquable
    ref.type = "button"; // Simple bouton
    ref.title = `Voir la source ${n}`; // Infobulle
    ref.addEventListener("click", () => goToCitation(n)); // Au clic : va à la source
    p.append(ref); // Ajoute la citation
  }); // Fin du découpage
  return p; // Renvoie le paragraphe
} // Fin de answerParagraph

function citationBlock(c) { // Bloc d'une source
  const block = el("div", `citation${c.cited ? " cited" : ""}`); // Bloc (mis en valeur si cité)
  block.id = `cite-${c.n}`; // Cible des citations cliquables
  const head = el("div", "citation-head"); // Ligne de titre
  const link = el("a", null, c.title); // Lien vers le document source
  link.href = c.url; link.target = "_blank"; link.rel = "noopener"; // Nouvel onglet, sans lien de contrôle
  head.append(el("span", "code", String(c.n)), link, el("span", `tag ${c.access}`, c.access)); // Numéro, titre, niveau d'accès
  const excerpt = el("p", "citation-excerpt", c.excerpt + (c.excerpt.length >= 600 ? "…" : "")); // Extrait (3 lignes)
  const more = el("button", "more", "Lire l’extrait complet"); // Bouton pour déplier
  more.type = "button"; // Simple bouton
  more.addEventListener("click", () => { // Au clic :
    const open = excerpt.classList.toggle("open"); // déplie ou replie
    more.textContent = open ? "Réduire" : "Lire l’extrait complet"; // libellé
  }); // Fin du clic
  block.append(head, el("div", "citation-meta", `Page ${c.page} · ${c.license} · révision ${c.revision_id}`), excerpt, more); // Assemble
  return block; // Renvoie le bloc
} // Fin de citationBlock

function renderAnswer(data) { // Affiche la réponse et ses sources
  const box = el("div", "card"); // Carte de réponse
  box.append(el("h4", null, "Réponse")); // Titre
  box.append(answerParagraph(data.answer)); // Texte avec citations
  const meta = el("div", "answer-meta"); // Infos sous la réponse
  meta.append(el("span", "meta", MODE_LABELS[data.mode] ? MODE_LABELS[data.mode]() : "")); // Nature de la réponse (sans détail technique)
  if (data.role === "atelier") meta.append(el("span", "meta", "Accès atelier")); // Mentionné seulement pour les techniciens
  const cited = data.citations.filter((c) => c.cited); // Sources citées
  if (cited.length) meta.append(el("span", "meta", `${cited.length} source${cited.length > 1 ? "s" : ""} citée${cited.length > 1 ? "s" : ""}`)); // Nombre de sources
  box.append(meta); // Ajoute les infos
  const blocks = [box]; // Éléments à afficher
  data.warnings.forEach((w) => blocks.push(el("p", "alert warning", w))); // Avertissements éventuels
  if (data.mode === "no_result" || data.mode === "not_found") { // Rien dans la documentation : la phrase décrit peut-être une panne
    const box = el("div", "card redirect"); // Carte de redirection
    box.append(el("p", null, "Vous décrivez une panne ? Le pré-diagnostic analyse les symptômes, les voyants et les codes défauts.")); // Explication
    const go = el("button", "btn-secondary", "Analyser ces symptômes dans le pré-diagnostic"); // Bouton
    go.type = "button"; // Simple bouton
    go.addEventListener("click", () => { // Au clic :
      $("symptoms").value = $("ask-question").value.trim(); // copie la phrase dans les symptômes
      showTab("tab-diagnostic"); // ouvre le pré-diagnostic
      $("model").focus(); // invite à préciser le modèle (facultatif)
      window.scrollTo({ top: 0, behavior: "smooth" }); // remonte en haut du formulaire
    }); // Fin du clic
    box.append(go); // Ajoute le bouton
    blocks.push(box); // Ajoute la carte
  } // Fin de la redirection
  if (data.citations.length) { // S'il y a des sources...
    const sources = el("div", "card"); // ... carte des sources
    const others = data.citations.filter((c) => !c.cited); // Passages consultés mais non cités
    sources.append(el("h4", null, cited.length ? "Sources citées" : "Passages consultés")); // Titre
    (cited.length ? cited : others).forEach((c) => sources.append(citationBlock(c))); // Sources principales
    if (cited.length && others.length) { // Passages non cités, repliés
      const fold = el("details", "others"); // Volet
      fold.append(el("summary", null, `Autres passages consultés (${others.length})`)); // Titre du volet
      others.forEach((c) => fold.append(citationBlock(c))); // Passages
      sources.append(fold); // Ajoute le volet
    } // Fin des autres passages
    blocks.push(sources); // Ajoute la carte
  } // Fin des sources
  $("ask-result").replaceChildren(...blocks); // Remplace le contenu
  $("ask-result").hidden = false; // Affiche la zone
} // Fin de renderAnswer

function showAskLoading() { // Carte d'attente avec étapes et chronomètre (la génération locale prend environ une minute)
  const box = el("div", "card loading"); // Carte
  const text = el("div"); // Textes
  const step = el("b", null, "Recherche des passages pertinents…"); // Étape en cours
  text.append(step, el("span", "caption", "La réponse peut prendre environ une minute.")); // Explication
  const clock = el("span", "elapsed", "0 s"); // Chronomètre
  box.append(el("span", "spinner"), text, clock); // Assemble
  $("ask-result").replaceChildren(box); // Affiche
  $("ask-result").hidden = false; // Zone visible
  const start = Date.now(); // Heure de départ
  askTimer = setInterval(() => { // Chaque seconde :
    const s = Math.round((Date.now() - start) / 1000); // secondes écoulées
    clock.textContent = `${s} s`; // chronomètre
    if (s >= 3) step.textContent = "Rédaction de la réponse à partir des sources…"; // étape suivante
  }, 1000); // Fin du chronomètre
} // Fin de showAskLoading

async function onAsk(event) { // Envoi d'une question documentaire
  event.preventDefault(); // Empêche le rechargement de la page
  const question = $("ask-question").value.trim(); // Question sans espaces superflus
  if (question.length < 5) { $("ask-question").focus(); return showAskMessage("Posez une question d'au moins 5 caractères."); } // Trop courte
  showAskMessage(""); // Efface le message précédent
  const family = askFamily(); // Véhicule choisi
  const button = $("ask-submit"); // Bouton d'envoi
  setBusy(button, true, "Recherche en cours…"); // Attente
  showAskLoading(); // Carte d'attente
  try { // Capture les erreurs réseau
    const response = await fetch("/ask", { // Appel de l'API
      method: "POST", // Méthode POST
      headers: { "Content-Type": "application/json" }, // Interface client : accès public uniquement
      body: JSON.stringify({ question, family: family || null }), // Question et famille
    }); // Fin de l'appel
    if (!response.ok) { $("ask-result").hidden = true; return showAskMessage(await apiError(response)); } // Erreur : message de l'API
    history.unshift({ kind: "ask", timestamp: nowLabel(), question, family, data: await response.json() }); // Ajoute à l'historique
    selected = 0; // La sélectionne
    saveAndRender(); // Enregistre et affiche la réponse
  } catch (_) { // Serveur injoignable
    $("ask-result").hidden = true; // Cache la carte d'attente
    showAskMessage("API inaccessible. Vérifiez que le serveur FastAPI est démarré."); // Message d'erreur
  } finally { // Dans tous les cas
    clearInterval(askTimer); // Arrête le chronomètre
    setBusy(button, false, "Interroger la documentation"); // Bouton réactivé
  } // Fin du try
} // Fin de onAsk

// ---------- Démarrage ----------
async function init() { // Appelée une fois au chargement de la page
  document.querySelectorAll(".tab").forEach((tab) => tab.addEventListener("click", () => showTab(tab.dataset.tab))); // Navigation
  $("ask-form").addEventListener("submit", onAsk); // Envoi d'une question
  $("ask-question").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $("ask-form").requestSubmit(); }); // Ctrl+Entrée
  $("symptoms").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $("form").requestSubmit(); }); // Ctrl+Entrée
  try { photos = await fetch("assets/cars/cars.json").then((r) => (r.ok ? r.json() : {})); } catch (_) { photos = {}; } // Photos (facultatives)
  renderAskVehicles(); // Cartes de véhicules
  renderSuggestions(); // Questions suggérées
  try { // Données de l'API
    const [models, lights, cfg] = await Promise.all([ // Trois appels en parallèle :
      fetch("/models").then((r) => r.json()), // catalogue des modèles
      fetch("/warning-lights").then((r) => r.json()), // liste des voyants
      fetch("/config").then((r) => r.json()), // constantes
    ]); // Fin des appels
    catalog = models; // Catalogue
    config = cfg; // Constantes
    const names = Object.keys(catalog).sort((a, b) => a.localeCompare(b, "fr")); // Modèles triés par ordre alphabétique
    fillSelect($("model"), [{ value: "", label: "Non précisé (diagnostic général)" }, // Premier choix : aucun modèle
      ...[...names, config.other_model].map((n) => ({ value: n, label: n }))], ""); // Modèles du catalogue ; diagnostic général par défaut
    renderLights(lights); // Voyants
    updateGenerations(); // Générations, années et fiche du véhicule
    updateAskCar(); // Fiche de l'assistant (périodes du catalogue)
  } catch (_) { // API injoignable
    showFormMessage("API inaccessible. Démarrez le serveur avec : python -m uvicorn backend.main:app --reload"); // Explication
  } // Fin du try
  $("model").addEventListener("change", updateGenerations); // Modèle -> générations
  $("generation").addEventListener("change", updateYears); // Génération -> années
  $("year").addEventListener("change", updateDiagCar); // Année -> fiche
  $("mileage").addEventListener("input", updateDiagCar); // Kilométrage -> fiche
  $("fuel").addEventListener("change", updateDiagCar); // Motorisation -> fiche
  $("form").addEventListener("submit", onSubmit); // Envoi du diagnostic
  $("history-clear").addEventListener("click", () => { history = []; selected = null; $("ask-result").hidden = true; saveAndRender(); }); // Effacement
  saveAndRender(); // Premier affichage (historique éventuel de la session)
} // Fin de init

init(); // Lance le démarrage
