"""
Construit la base SQLite `app_donnees.db` utilisée par l'application Streamlit.

    python build_db.py

Ce script :
  1. décompresse les archives de bulletins climatologiques (Bulletins_AAAA-*.zip)
     dans le dossier `bulletins_extraits/` ;
  2. lit chaque PDF (de 2010 à 2021 selon les fichiers présents), récupère la
     variable ANNÉE (d'après le dossier) et la variable MOIS (d'après le nom du
     fichier) et enregistre le texte dans la base ;
  3. importe les CSV exportés avec Web Scraper (données NON nettoyées) ;
  4. enregistre aussi une version nettoyée des données (tables propre_*).
"""
import re
import sqlite3
import unicodedata
import zipfile
from pathlib import Path

import pandas as pd
from pypdf import PdfReader

from data_utils import (MOIS, construire_indicateurs, nettoyer_annonces,
                        nettoyer_livres)

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "app_donnees.db"
EXTRACT_DIR = BASE_DIR / "bulletins_extraits"
EXTRACT_DIR.mkdir(exist_ok=True)

ANNEE_MIN, ANNEE_MAX = 2010, 2021  # période demandée dans la consigne


def sans_accent(texte):
    return "".join(c for c in unicodedata.normalize("NFD", texte)
                   if unicodedata.category(c) != "Mn")


def trouver_fichier(dossier: Path, nom: str):
    """Retourne le fichier du dossier dont le nom correspond (sans tenir compte de la casse)."""
    for item in dossier.iterdir():
        if item.is_file() and item.name.lower() == nom.lower():
            return item
    return None


# ---------------------------------------------------------------- 1) archives
for archive in sorted(BASE_DIR.glob("Bulletins_*.zip")):
    with zipfile.ZipFile(archive, "r") as zf:
        zf.extractall(EXTRACT_DIR)
    print(f"Archive extraite : {archive.name}")

# ---------------------------------------------------------------- 2) bulletins PDF
fichiers_pdf = sorted(EXTRACT_DIR.rglob("*.pdf"), key=lambda p: str(p).lower())

lignes_bulletins, lignes_pages = [], []
for chemin in fichiers_pdf:
    relatif = str(chemin.relative_to(EXTRACT_DIR))
    m_annee = re.search(r"(20\d{2})", relatif)
    annee = int(m_annee.group(1)) if m_annee else None
    if annee is None or not (ANNEE_MIN <= annee <= ANNEE_MAX):
        continue

    nom = sans_accent(chemin.stem.lower())
    mois = next((m for m in MOIS if m in nom), None)
    lecteur = PdfReader(chemin)
    id_bulletin = f"{annee}_{mois or chemin.stem}"

    textes = []
    for numero, page in enumerate(lecteur.pages, start=1):
        texte = (page.extract_text() or "").strip()
        textes.append(texte)
        lignes_pages.append({
            "id_bulletin": id_bulletin, "annee": annee, "mois": mois,
            "fichier_source": chemin.name, "numero_page": numero, "texte_page": texte,
        })
    lignes_bulletins.append({
        "id_bulletin": id_bulletin, "annee": annee, "mois": mois,
        "fichier_source": chemin.name, "organisme": "ANACIM",
        "nb_pages": len(lecteur.pages),
        "texte_complet": "\n\n---\n\n".join(textes),
    })

df_bulletins = pd.DataFrame(lignes_bulletins)
df_pages = pd.DataFrame(lignes_pages)

# ---------------------------------------------------------------- 3) base de données
if DB_PATH.exists():
    DB_PATH.unlink()

conn = sqlite3.connect(DB_PATH)

# CSV Web Scraper (non nettoyés)
csv_vers_table = {
    "livres": "books-toscrape-com.csv",
    "dakar_auto_motos": "dakar_auto_motos.csv",
    "dakar_auto_vehicules": "gaaraas_dakar_auto_pages_1_to_13.csv",
}
donnees_brutes = {}
for table, nom_csv in csv_vers_table.items():
    chemin_csv = trouver_fichier(BASE_DIR, nom_csv)
    if chemin_csv is None:
        print(f"(absent) {nom_csv}")
        continue
    df = pd.read_csv(chemin_csv)
    df.to_sql(table, conn, if_exists="replace", index=False)
    donnees_brutes[table] = df
    print(f"Table {table} : {len(df)} lignes")

# Bulletins : année et mois
if not df_bulletins.empty:
    df_bulletins.to_sql("bulletins_climato", conn, if_exists="replace", index=False)
    df_pages.to_sql("bulletins_pages", conn, if_exists="replace", index=False)
    construire_indicateurs(df_bulletins).to_sql(
        "bulletins_indicateurs", conn, if_exists="replace", index=False)
    print(f"Bulletins : {len(df_bulletins)} PDF, années "
          f"{sorted(df_bulletins['annee'].unique().tolist())}")

# Versions nettoyées
if "dakar_auto_vehicules" in donnees_brutes:
    propre, _ = nettoyer_annonces(donnees_brutes["dakar_auto_vehicules"])
    propre.to_sql("propre_vehicules", conn, if_exists="replace", index=False)
if "livres" in donnees_brutes:
    propre, _ = nettoyer_livres(donnees_brutes["livres"])
    propre.to_sql("propre_livres", conn, if_exists="replace", index=False)

conn.close()
print(f"Base SQLite créée : {DB_PATH}")
