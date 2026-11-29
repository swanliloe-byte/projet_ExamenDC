import re
import time
from urllib.parse import urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://dakar-auto.com"
BOOKS_BASE_URL = "https://books.toscrape.com/"
MAX_PAGES = 100  # limite imposée par la consigne

CATEGORIES = {
    "vehicles": {
        "label": "Vehicles data",
        "url": BASE_URL + "/senegal/voitures-4?&page={page}",
    },
    "motos": {
        "label": "Motocycles data",
        "url": BASE_URL + "/senegal/motos-and-scooters-3?&page={page}",
    },
    "books": {
        "label": "Books data",
        "url": BOOKS_BASE_URL + "catalogue/page-{page}.html",
    },
}

ENTETES = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.7",
}

COLONNES = [
    "etat", "marque", "modele", "annee", "prix", "kilometrage", "boite_vitesse",
    "carburant", "adresse", "proprietaire", "image", "url_annonce", "reference",
    "categorie", "page",
]

COLONNES_LIVRES = [
    "titre", "prix", "disponibilite", "note_produit", "nombre_reviews",
    "description", "type_produit", "taxe", "livre_href", "categorie", "page",
]

MARQUES_COMPOSEES = ["Land Rover", "Alfa Romeo", "Aston Martin", "Rolls Royce",
                     "Great Wall", "Mercedes Benz", "Mini Cooper"]

RE_ANNEE = re.compile(r"\b(19[5-9]\d|20[0-3]\d)\b")
RE_KM = re.compile(r"([\d][\d\s\u202f\u00a0.,]*)\s*km", re.IGNORECASE)
RE_BOITE = re.compile(r"\b(manuelle|automatique|manual|automatic)\b", re.IGNORECASE)
RE_CARBURANT = re.compile(
    r"\b(essence|diesel|hybride|électrique|electrique|gpl|gaz)\b", re.IGNORECASE
)
RE_ETAT = re.compile(r"\b(neuf|neuve|occasion|récent|recent)\b", re.IGNORECASE)

MOTS_NOTES = {"one": "star-rating One", "two": "star-rating Two",
              "three": "star-rating Three", "four": "star-rating Four",
              "five": "star-rating Five"}


def _texte(element):
    """Texte propre d'un élément BeautifulSoup (espaces insécables supprimés)."""
    if element is None:
        return None
    t = element.get_text(" ", strip=True).replace("\u202f", " ").replace("\xa0", " ")
    t = re.sub(r"\s+", " ", t).strip()
    return t or None


def _nombre(texte):
    """'2 800 000 F CFA' -> 2800000 ; texte sans chiffres -> None."""
    if not texte:
        return None
    chiffres = re.sub(r"[^\d]", "", texte)
    return int(chiffres) if chiffres else None


def separer_marque_modele(titre):
    """'Toyota RAV4 2018' ou '2011 Citroen C3' -> ('Toyota', 'RAV4', 2018)."""
    if not titre:
        return None, None, None
    annee = None
    m = RE_ANNEE.search(titre)
    if m:
        annee = int(m.group(1))
        titre = (titre[:m.start()] + " " + titre[m.end():]).strip()
    titre = re.sub(r"\s+", " ", titre)
    for marque in MARQUES_COMPOSEES:
        if titre.lower().startswith(marque.lower()):
            modele = titre[len(marque):].strip() or None
            return marque, modele, annee
    morceaux = titre.split(" ", 1)
    marque = morceaux[0] or None
    modele = morceaux[1].strip() if len(morceaux) > 1 else None
    return marque, modele, annee


def _cartes(soup):
    """Retourne les blocs « annonce » de la page (le plus externe de chaque annonce)."""
    selecteurs = [
        "div.listings-cards__list-item",
        "article[class*=listing]",
        "div[class*=listing-card]",
        "li[class*=listing]",
    ]
    for sel in selecteurs:
        cartes = [c for c in soup.select(sel) if c.find("a", href=True)]
        if cartes:
            ids = {id(c) for c in cartes}
            return [c for c in cartes
                    if not any(id(p) in ids for p in c.parents)]
    return []


def extraire_annonce(carte, categorie, page):
    """Transforme un bloc HTML d'annonce en dictionnaire."""
    lien = None
    for sel in ("h2 a[href]", "h3 a[href]", "[class*=title] a[href]", "a[href]"):
        lien = carte.select_one(sel)
        if lien:
            break
    url = urljoin(BASE_URL, lien["href"]) if lien else None
    titre = _texte(lien) if lien else None
    marque, modele, annee = separer_marque_modele(titre)

    prix = None
    for el in carte.select("[class*=price]"):
        prix = _nombre(_texte(el))
        if prix:
            break

    elements = carte.select("li[class*=attribute]") or carte.select("li")
    attributs = [t for t in (_texte(li) for li in elements) if t]
    texte_carte = _texte(carte) or ""
    kilometrage = boite = carburant = None
    for a in attributs + [texte_carte]:
        if kilometrage is None:
            m = RE_KM.search(a)
            if m:
                kilometrage = _nombre(m.group(1))
        if boite is None:
            m = RE_BOITE.search(a)
            if m:
                boite = m.group(1).capitalize()
        if carburant is None:
            m = RE_CARBURANT.search(a)
            if m:
                carburant = m.group(1).capitalize()

    etat = None
    m = RE_ETAT.search(texte_carte)
    if m:
        etat = m.group(1).capitalize()

    adresse = None
    for el in carte.select("[class*=address], [class*=zone], [class*=location]"):
        adresse = _texte(el)
        if adresse:
            break

    proprietaire = None
    for sel in ("[class*=seller]", "[class*=owner]", "[class*=author]", "[class*=dealer]",
                "[class*=agency]", "[class*=user]", "a[href*=\x27/users/\x27]",
                "a[href*=\x27annuaire\x27]"):
        el = carte.select_one(sel)
        proprietaire = _texte(el)
        if proprietaire:
            break
    if not proprietaire:
        m = re.search(r"(?:Par|Vendeur|Propriétaire)\s*:?\s*([^|•\n]+?)(?:\s{2,}|$)", texte_carte)
        if m:
            proprietaire = m.group(1).strip()

    image = None
    img = carte.find("img")
    if img is not None:
        for attr in ("data-src", "data-original", "data-lazy-src", "src"):
            valeur = img.get(attr)
            if valeur and not valeur.startswith("data:"):
                image = urljoin(BASE_URL, valeur)
                break

    reference = None
    if url:
        dernier_segment = url.split("?")[0].rstrip("/").split("/")[-1]
        nombres = re.findall(r"\d+", dernier_segment)
        reference = nombres[-1] if nombres else None

    return {
        "etat": etat, "marque": marque, "modele": modele, "annee": annee, "prix": prix,
        "kilometrage": kilometrage, "boite_vitesse": boite, "carburant": carburant,
        "adresse": adresse, "proprietaire": proprietaire, "image": image,
        "url_annonce": url, "reference": reference, "categorie": categorie, "page": page,
    }


def _extraire_detail_livre(url_livre, session):
    """Récupère description, catégorie et taxe sur la page d\x27un livre."""
    description = None
    categorie_livre = "Books"
    taxe = None
    try:
        rep = session.get(url_livre, headers=ENTETES, timeout=15)
        if rep.status_code != 200:
            return description, categorie_livre, taxe
        s = BeautifulSoup(rep.text, "html.parser")
        desc_el = s.select_one("#product_description ~ p")
        if desc_el:
            description = _texte(desc_el)
        fil = s.select("ul.breadcrumb li a")
        if len(fil) >= 3:
            cat_txt = _texte(fil[2])
            if cat_txt:
                categorie_livre = cat_txt
        for tr in s.select("table.table tr"):
            th = _texte(tr.find("th"))
            td = _texte(tr.find("td"))
            if th and "tax" in th.lower() and td:
                taxe = td
    except requests.RequestException:
        pass
    return description, categorie_livre, taxe


def parser_livres_page(html, page, session=None, fetch_details=True):
    """Extrait les livres d\x27une page catalogue de Books to Scrape."""
    soup = BeautifulSoup(html, "html.parser")
    articles = soup.select("article.product_pod")
    lignes = []
    for art in articles:
        lien = art.select_one("h3 a[href]")
        titre = (lien.get("title") or _texte(lien)) if lien else None
        href_rel = lien["href"] if lien else None
        url_livre = urljoin(BOOKS_BASE_URL + "catalogue/", href_rel) if href_rel else None

        prix_el = art.select_one("p.price_color")
        prix = _texte(prix_el)

        dispo_el = art.select_one("p.instock.availability")
        dispo = _texte(dispo_el)

        rating_el = art.select_one("p.star-rating")
        note_str = None
        if rating_el:
            for cls in rating_el.get("class", []):
                if cls.lower() in MOTS_NOTES:
                    note_str = MOTS_NOTES[cls.lower()]
                    break

        description = None
        type_produit = "Books"
        taxe = None
        if fetch_details and session is not None and url_livre:
            description, type_produit, taxe = _extraire_detail_livre(url_livre, session)

        lignes.append({
            "titre": titre,
            "prix": prix,
            "disponibilite": dispo,
            "note_produit": note_str,
            "nombre_reviews": 0,
            "description": description,
            "type_produit": type_produit,
            "taxe": taxe,
            "livre_href": url_livre,
            "categorie": "books",
            "page": page,
        })
    return lignes


def parser_page(html, categorie, page, session=None):
    """Toutes les annonces ou livres d\x27une page de résultats."""
    if categorie == "books":
        return parser_livres_page(html, page, session=session, fetch_details=False)
    soup = BeautifulSoup(html, "html.parser")
    return [extraire_annonce(c, categorie, page) for c in _cartes(soup)]


def telecharger(url, session, tentatives=3, delai_pause=1.5, timeout=20):
    """Retourne (html, code_http, message_erreur)."""
    erreur = None
    code = None
    for essai in range(tentatives):
        try:
            rep = session.get(url, headers=ENTETES, timeout=timeout)
            code = rep.status_code
            if rep.status_code == 200:
                rep.encoding = rep.apparent_encoding or "utf-8"
                return rep.text, code, None
            erreur = f"HTTP {rep.status_code}"
        except requests.RequestException as e:
            erreur = f"{type(e).__name__}: {e}"
        time.sleep(delai_pause * (essai + 1))
    return None, code, erreur


def scraper_categorie(cle, nb_pages, progression=None, pause=0.4):
    """
    Scrape `nb_pages` pages (de 1 à 100 au maximum) d\x27une catégorie.
    """
    if cle not in CATEGORIES:
        raise ValueError(f"Catégorie inconnue : {cle}")
    nb_pages = max(1, min(int(nb_pages), MAX_PAGES))
    modele_url = CATEGORIES[cle]["url"]

    lignes = []
    journal = {"pages_ok": 0, "erreurs": [], "arret": None, "extrait_html": None}
    with requests.Session() as session:
        for page in range(1, nb_pages + 1):
            url = modele_url.format(page=page)
            html, code, erreur = telecharger(url, session)
            if html is None:
                journal["erreurs"].append(f"page {page} : {erreur}")
                if page == 1:
                    journal["arret"] = "La première page est inaccessible."
                    break
                continue
            annonces = parser_page(html, cle, page, session=session)
            if not annonces:
                journal["arret"] = f"Aucune donnée trouvée à la page {page}."
                if page == 1:
                    journal["extrait_html"] = html[:1500]
                break
            lignes.extend(annonces)
            journal["pages_ok"] += 1
            if progression:
                progression(page, nb_pages, len(lignes))
            time.sleep(pause)

    if cle == "books":
        df = pd.DataFrame(lignes, columns=COLONNES_LIVRES)
        if not df.empty:
            df = df.drop_duplicates(subset=["titre"]).reset_index(drop=True)
    else:
        df = pd.DataFrame(lignes, columns=COLONNES)
        if not df.empty:
            df = df.drop_duplicates(subset=["url_annonce"]).reset_index(drop=True)
    return df, journal