"""
Fonctions de données de l'application :
  - accès à la base SQLite (app_donnees.db)
  - nettoyage des données (annonces Dakar-Auto, livres)
  - extraction des indicateurs des bulletins climatologiques (année, mois, températures)

Tables de la base :
  dakar_auto_vehicules   données Web Scraper (CSV) - NON nettoyées
  dakar_auto_motos       données Web Scraper (CSV) - NON nettoyées
  livres                 données Web Scraper (CSV) - NON nettoyées (Books to Scrape)
  scrape_vehicles / scrape_motos
                         résultats du scraping BeautifulSoup (option 1 de l'app)
  bulletins_climato      un bulletin ANACIM par ligne (année, mois, texte complet)
  bulletins_pages        une page de bulletin par ligne
  bulletins_indicateurs  année, mois et températures citées dans chaque bulletin
"""
import re
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "app_donnees.db"

# Correspondance clé de catégorie -> table des données Web Scraper (non nettoyées)
TABLES_WEBSCRAPER = {
    "vehicles": "dakar_auto_vehicules",
    "motos": "dakar_auto_motos",
}

MOIS = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet",
        "aout", "septembre", "octobre", "novembre", "decembre"]
MOIS_AFFICHAGE = {
    "janvier": "Janvier", "fevrier": "Février", "mars": "Mars", "avril": "Avril",
    "mai": "Mai", "juin": "Juin", "juillet": "Juillet", "aout": "Août",
    "septembre": "Septembre", "octobre": "Octobre", "novembre": "Novembre",
    "decembre": "Décembre",
}

# Noms de colonnes du fichier Web Scraper -> noms standard
RENOMMAGE = {
    "V1_Marque": "marque", "V2_Modele": "modele", "V3_Annee": "annee",
    "V4_Prix": "prix", "V5_Kilometrage": "kilometrage",
    "V6_Type_boite_de_vitesses": "boite_vitesse", "V7_Region_de_vente": "region",
}


# --------------------------------------------------------------------------
# Base de données
# --------------------------------------------------------------------------
def connexion(db_path=DB_PATH):
    return sqlite3.connect(db_path)


def table_existe(nom, db_path=DB_PATH):
    if not Path(db_path).exists():
        return False
    with connexion(db_path) as conn:
        r = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (nom,)
        ).fetchone()
    return r is not None


def lire_table(nom, db_path=DB_PATH):
    """Lit une table ; retourne un DataFrame vide si elle n'existe pas."""
    if not table_existe(nom, db_path):
        return pd.DataFrame()
    with connexion(db_path) as conn:
        return pd.read_sql_query(f'SELECT * FROM "{nom}"', conn)


def ecrire_table(df, nom, db_path=DB_PATH):
    with connexion(db_path) as conn:
        df.to_sql(nom, conn, if_exists="replace", index=False)


def charger_brut(cle, db_path=DB_PATH):
    """
    Données NON nettoyées d'une catégorie.
    Priorité aux données scrapées avec BeautifulSoup (table scrape_<cle>),
    sinon données du fichier CSV Web Scraper.
    Retourne (DataFrame, description de la source).
    """
    df = lire_table(f"scrape_{cle}", db_path)
    if not df.empty:
        return df, "scraping BeautifulSoup (option 1 de l'application)"
    df = lire_table(TABLES_WEBSCRAPER.get(cle, ""), db_path)
    if not df.empty:
        return df, "fichier CSV exporté avec Web Scraper"
    return pd.DataFrame(), None


# --------------------------------------------------------------------------
# Nettoyage
# --------------------------------------------------------------------------
def _nettoyer_texte(serie, casse="title"):
    s = serie.astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
    s = s.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})
    if casse == "title":
        def titre(v):
            if pd.isna(v):
                return v
            mots = []
            for m in str(v).split(" "):
                mots.append(m if (m.isupper() and len(m) <= 4) or any(c.isdigit() for c in m)
                            else m.capitalize())
            return " ".join(mots)
        s = s.map(titre)
    elif casse == "capitalize":
        s = s.str.capitalize()
    return s


def _en_nombre(serie):
    """Convertit en nombre ; 'Négociable', '' ... deviennent NaN."""
    if pd.api.types.is_numeric_dtype(serie):
        return pd.to_numeric(serie, errors="coerce")
    nettoye = serie.astype("string").str.replace(r"[^\d.,-]", "", regex=True)
    nettoye = nettoye.str.replace(",", ".", regex=False)
    return pd.to_numeric(nettoye, errors="coerce")


def nettoyer_annonces(df, prix_min=100_000, prix_max=500_000_000, annee_min=1980, annee_max=2027):
    """
    Nettoie des annonces (véhicules, motos) et retourne (df_propre, rapport).

    Étapes : harmonisation des noms de colonnes -> suppression des doublons ->
    nettoyage du texte -> conversion du prix, de l'année, du kilométrage en nombres ->
    suppression des lignes au prix ou à l'année invalide -> remplacement des
    kilométrages manquants ou nuls par la médiane (par marque, sinon globale).
    """
    rapport = {}
    df = df.rename(columns=RENOMMAGE).copy()
    rapport["Lignes initiales"] = len(df)

    # données sans colonnes d'annonce (ex. simple liste de liens) : nettoyage de base
    if "prix" not in df.columns:
        vides = [c for c in df.columns if df[c].isna().all()]
        df = df.drop(columns=vides).drop_duplicates()
        rapport["Colonnes entièrement vides supprimées"] = len(vides)
        rapport["Doublons supprimés"] = rapport["Lignes initiales"] - len(df)
        rapport["Lignes finales"] = len(df)
        return df.reset_index(drop=True), rapport

    # 1) doublons exacts
    avant = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    rapport["Doublons supprimés"] = avant - len(df)

    # 2) texte
    for col in ("marque", "modele"):
        if col in df.columns:
            df[col] = _nettoyer_texte(df[col], "title")
    for col in ("boite_vitesse", "carburant", "etat"):
        if col in df.columns:
            df[col] = _nettoyer_texte(df[col], "capitalize")
    for col in ("region", "adresse", "proprietaire"):
        if col in df.columns:
            df[col] = _nettoyer_texte(df[col], "title")

    # 3) prix
    df["prix"] = _en_nombre(df["prix"])
    avant = len(df)
    df = df[df["prix"].between(prix_min, prix_max)]
    rapport["Prix invalides supprimés (ex. « Négociable », prix absent ou aberrant)"] = avant - len(df)

    # 4) année (obligatoire seulement si elle est renseignée dans la majorité des lignes)
    if "annee" in df.columns:
        df["annee"] = _en_nombre(df["annee"])
        if df["annee"].notna().mean() >= 0.5:
            avant = len(df)
            df = df[df["annee"].between(annee_min, annee_max)]
            rapport["Années manquantes ou invalides supprimées"] = avant - len(df)
        else:
            df.loc[~df["annee"].between(annee_min, annee_max), "annee"] = np.nan

    # 5) kilométrage : 0 ou valeur aberrante -> médiane
    if "kilometrage" in df.columns:
        df["kilometrage"] = _en_nombre(df["kilometrage"])
        df.loc[(df["kilometrage"] <= 0) | (df["kilometrage"] > 1_000_000), "kilometrage"] = np.nan
        manquants = int(df["kilometrage"].isna().sum())
        if manquants and df["kilometrage"].notna().any():
            if "marque" in df.columns:
                med_marque = df.groupby("marque")["kilometrage"].transform("median")
                df["kilometrage"] = df["kilometrage"].fillna(med_marque)
            df["kilometrage"] = df["kilometrage"].fillna(df["kilometrage"].median())
        rapport["Kilométrages manquants ou nuls remplacés par la médiane"] = manquants

    # 6) types finaux
    for col in ("prix", "annee", "kilometrage"):
        if col in df.columns and df[col].notna().all():
            df[col] = df[col].round().astype("int64")

    rapport["Lignes finales"] = len(df)
    return df.reset_index(drop=True), rapport


def nettoyer_livres(df):
    """Nettoie les données Books to Scrape (Web Scraper) et retourne (df_propre, rapport)."""
    rapport = {"Lignes initiales": len(df)}
    df = df.copy()
    inutiles = [c for c in ("web_scraper_order", "web_scraper_start_url", "pagination",
                            "livre") if c in df.columns]
    df = df.drop(columns=inutiles)
    if "livre-href" in df.columns:
        df = df.rename(columns={"livre-href": "url"})

    avant = len(df)
    df = df.drop_duplicates(subset=["titre"]).reset_index(drop=True)
    rapport["Doublons supprimés (même titre)"] = avant - len(df)

    for col in ("prix", "taxe"):
        if col in df.columns:
            df[col] = _en_nombre(df[col]).round(2)
    if "disponibilité" in df.columns:
        df["stock"] = pd.to_numeric(
            df["disponibilité"].astype("string").str.extract(r"(\d+)")[0], errors="coerce")
        df = df.drop(columns=["disponibilité"])
    if "note_produit" in df.columns:
        notes = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
        df["note"] = (df["note_produit"].astype("string").str.lower()
                      .str.extract(r"(one|two|three|four|five)")[0].map(notes))
        df = df.drop(columns=["note_produit"])
    if "nombre_reviews" in df.columns:
        df["nombre_reviews"] = pd.to_numeric(df["nombre_reviews"], errors="coerce").fillna(0).astype(int)
    if "type_produit" in df.columns:
        df = df.rename(columns={"type_produit": "categorie"})
    if "description" in df.columns:
        manquantes = int(df["description"].isna().sum())
        df["description"] = df["description"].fillna("Aucune description")
        rapport["Descriptions manquantes remplacées"] = manquantes
    avant = len(df)
    df = df.dropna(subset=["prix"])
    rapport["Prix manquants supprimés"] = avant - len(df)
    rapport["Lignes finales"] = len(df)
    return df.reset_index(drop=True), rapport


# --------------------------------------------------------------------------
# Bulletins climatologiques (PDF ANACIM)
# --------------------------------------------------------------------------
def extraire_indicateurs(texte):
    """
    Températures (en °C) citées dans le texte d'un bulletin.
    On ne garde que les valeurs plausibles pour le Sénégal (entre 5 et 50 °C).
    """
    valeurs = [float(v.replace(",", ".")) for v in
               re.findall(r"(-?\d{1,2}(?:[.,]\d)?)\s?°\s?C", texte or "")]
    valeurs = [v for v in valeurs if 5 <= v <= 50]
    if not valeurs:
        return {"nb_temperatures_citees": 0, "temp_min_citee": np.nan,
                "temp_max_citee": np.nan, "temp_moyenne_citee": np.nan}
    return {
        "nb_temperatures_citees": len(valeurs),
        "temp_min_citee": min(valeurs),
        "temp_max_citee": max(valeurs),
        "temp_moyenne_citee": round(float(np.mean(valeurs)), 2),
    }


def construire_indicateurs(df_bulletins):
    """Une ligne par bulletin : variable année, variable mois et indicateurs."""
    lignes = []
    for _, b in df_bulletins.iterrows():
        mois = b["mois"]
        ligne = {
            "annee": b["annee"], "mois": mois,
            "mois_num": MOIS.index(mois) + 1 if mois in MOIS else None,
            "fichier_source": b["fichier_source"], "nb_pages": b["nb_pages"],
        }
        ligne.update(extraire_indicateurs(b["texte_complet"]))
        lignes.append(ligne)
    out = pd.DataFrame(lignes)
    if not out.empty:
        out = out.sort_values(["annee", "mois_num"]).reset_index(drop=True)
    return out
