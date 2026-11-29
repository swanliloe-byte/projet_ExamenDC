import base64
from pathlib import Path

import pandas as pd
import streamlit as st

import dashboard as dash
import data_utils as du
import scraper

BASE_DIR = Path(__file__).resolve().parent

# ----------------------------------------------------------------------------
# À MODIFIER : liens des deux formulaires d'évaluation
# ----------------------------------------------------------------------------
LIEN_GOOGLE_FORM = "https://forms.gle/pPsYfbESqxPmKEuj6"
LIEN_KOBO_FORM = "https://ee.kobotoolbox.org/x/l5mDT8g5"

OPTIONS = [
    "Scrape data using BeautifulSoup",
    "Download scraped data",
    "Dashboard of the data",
    "Evaluate the App",
]

st.set_page_config(page_title="My Best Data App", layout="wide")


# ----------------------------------------------------------------------------
# Apparence (fond turquoise encodé en base64, menu latéral bleu, boutons gris)
# ----------------------------------------------------------------------------
def charger_fond(chemin: Path) -> str:
    if not chemin.exists():
        return ""
    return base64.b64encode(chemin.read_bytes()).decode()


def appliquer_style():
    fond = charger_fond(BASE_DIR / "fond.jpg")
    image = f"url('data:image/jpeg;base64,{fond}')" if fond else "none"
    st.markdown(
        f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Source+Serif+4:wght@400;600;700&display=swap');
    html, body, [class*="css"], .stMarkdown, p, li, label, button, input, div {{
        font-family: 'Source Serif 4', Georgia, 'Times New Roman', serif;
    }}
    [data-testid="stAppViewContainer"] {{
        background-image: {image};
        background-size: cover; background-position: center;
        background-color: #00808c;
    }}
    [data-testid="stHeader"] {{ background: #9a9aa0; }}
    [data-testid="stSidebar"] {{ background: #7bb3e6; }}
    [data-testid="stSidebar"] * {{ color: #ffffff; }}
    [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {{
        color: #ffffff; font-weight: 700;
    }}
    .block-container {{ max-width: 980px; padding-top: 2.2rem; }}
    .block-container p, .block-container li, .block-container label,
    .block-container h2, .block-container h3, .block-container span,
    [data-testid="stMetricLabel"], [data-testid="stMetricValue"],
    [data-testid="stCaptionContainer"] {{ color: #ffffff; }}
    .block-container a {{ color: #1e90ff; }}
    h1.titre {{
        color: #000000 !important; text-align: center; font-weight: 700;
        font-family: 'Source Serif 4', Georgia, 'Times New Roman', serif !important;
        font-size: 2.6rem; margin: 0 0 1rem 0; letter-spacing: 0.5px;
    }}
    h2.sous-titre, .block-container h2, .block-container h3 {{
        font-family: 'Source Serif 4', Georgia, 'Times New Roman', serif !important;
        color: #ffffff !important;
    }}
    h1.titre, h1.titre * {{ color: #000000 !important; }}
    h2.sous-titre {{ text-align: center; font-weight: 600; }}

    /* listes déroulantes (Streamlit récent : react-aria) */
    [data-testid="stSelectbox"] div[role="group"] {{
        background-color: #9a9da2 !important; border: 1px solid #9a9da2 !important;
        border-radius: 6px;
    }}
    [data-testid="stSelectbox"] input {{
        color: #ffffff !important; -webkit-text-fill-color: #ffffff !important;
        background: transparent !important;
    }}
    [data-testid="stSelectbox"] svg {{ fill: #ffffff !important; color: #ffffff !important; }}
    [role="listbox"], [data-testid="stSelectboxVirtualDropdown"] {{
        background-color: #8f9297 !important; color: #ffffff !important;
    }}
    [role="option"] {{ background-color: #8f9297 !important; color: #ffffff !important; }}
    [role="option"]:hover, [role="option"][aria-selected="true"] {{
        background-color: #7bb3e6 !important;
    }}

    /* boutons */
    .stButton, .stDownloadButton, .stLinkButton,
    [data-testid="stElementContainer"]:has(> .stButton),
    [data-testid="stElementContainer"]:has(> .stDownloadButton),
    [data-testid="stElementContainer"]:has(> .stLinkButton) {{ width: 100% !important; }}
    .stButton > button, .stDownloadButton > button,
    .stLinkButton > a, a[data-testid^="stBaseLinkButton"] {{
        background-color: #9a9a9e !important; color: #ffffff !important; border: none !important;
        border-radius: 6px; width: 100% !important; padding: 0.55rem 1rem;
        font-family: 'Source Serif 4', Georgia, serif !important;
    }}
    .stButton > button:hover, .stDownloadButton > button:hover,
    .stLinkButton > a:hover, a[data-testid^="stBaseLinkButton"]:hover {{
        background-color: #9a9a9e !important; color: #ff4b4b !important; border: none !important;
    }}
    .stButton > button *, .stDownloadButton > button *,
    .stLinkButton > a *, a[data-testid^="stBaseLinkButton"] * {{ color: inherit !important; }}

    [data-testid="stAlert"] * {{ color: #1f1f1f !important; }}

    /* tableaux et graphiques : fond clair pour rester lisibles */
    [data-testid="stDataFrame"] {{ background: rgba(255,255,255,0.92); border-radius: 6px; }}
    [data-testid="stImage"] img, [data-testid="stPyplot"] img {{
        background: #ffffff; border-radius: 4px;
    }}
    [data-testid="stExpander"] {{ background: rgba(0,0,0,0.18); border-radius: 6px; }}
    </style>
    """,
        unsafe_allow_html=True,
    )


# ----------------------------------------------------------------------------
# Chargement des données (mis en cache, renouvelé quand la base change)
# ----------------------------------------------------------------------------
def version_base() -> float:
    return du.DB_PATH.stat().st_mtime if du.DB_PATH.exists() else 0.0


@st.cache_data(show_spinner=False)
def brut(cle: str, version: float):
    return du.charger_brut(cle)


@st.cache_data(show_spinner=False)
def propre_annonces(cle: str, version: float):
    df, source = du.charger_brut(cle)
    if df.empty:
        return df, {}, source
    propre, rapport = du.nettoyer_annonces(df)
    return propre, rapport, source


@st.cache_data(show_spinner=False)
def propre_livres(version: float):
    df = du.lire_table("livres")
    if df.empty:
        df = du.lire_table("scrape_books")
    if df.empty:
        return df, {}
    return du.nettoyer_livres(df)


@st.cache_data(show_spinner=False)
def table(nom: str, version: float):
    return du.lire_table(nom)


def csv_octets(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8-sig")


# ----------------------------------------------------------------------------
# Éléments d'interface communs
# ----------------------------------------------------------------------------
def bouton_centre(libelle: str, cle: str) -> bool:
    _, milieu, _ = st.columns([1.1, 1.8, 1.1])
    with milieu:
        return st.button(libelle, key=cle)


def _df_sans_doublons_colonnes(df: pd.DataFrame) -> pd.DataFrame:
    if df.columns.duplicated().any():
        return df.loc[:, ~df.columns.duplicated()].copy()
    return df


def afficher_dimension_et_donnees(df: pd.DataFrame, nom_csv: str, cle: str):
    """« Display data dimension » + tableau + bouton « Download data as CSV »."""
    st.subheader("Display data dimension")
    st.write(f"Data dimension: {df.shape[0]} rows and {df.shape[1]} columns.")
    st.dataframe(_df_sans_doublons_colonnes(df), use_container_width=True)
    _, milieu, _ = st.columns([1.1, 1.8, 1.1])
    with milieu:
        st.download_button(
            "Download data as CSV",
            csv_octets(df),
            file_name=nom_csv,
            mime="text/csv",
            key=f"dl_{cle}",
        )


def entete():
    st.markdown("<h1 class='titre'>MY BEST DATA APP</h1>", unsafe_allow_html=True)
    st.markdown(
        "This app performs webscraping of data from dakar-auto over multiples pages. "
        "And we can also download scraped data from the app directly without scraping them."
    )
    st.markdown(
        "- **Python libraries:** base64, pandas, streamlit, requests, bs4, matplotlib, sqlite3, pypdf\n"
        "- **Data source:** [Dakar-Auto](https://dakar-auto.com/) -- "
        "[Books to Scrape](https://books.toscrape.com/) -- "
        "[ANACIM](https://www.anacim.sn/) (bulletins climatologiques)."
    )
    st.write("")


# ----------------------------------------------------------------------------
# Option 1 : scraping avec BeautifulSoup
# ----------------------------------------------------------------------------
def lancer_scraping(cle: str, nb_pages: int):
    barre = st.progress(0, text="Scraping en cours...")

    def progression(page, total, nb_annonces):
        barre.progress(page / total, text=f"Page {page}/{total} - {nb_annonces} annonces")

    df, journal = scraper.scraper_categorie(cle, nb_pages, progression=progression)
    barre.empty()
    st.session_state[f"scrape_df_{cle}"] = df
    st.session_state[f"scrape_journal_{cle}"] = journal
    st.session_state[f"scrape_pages_{cle}"] = nb_pages
    if not df.empty:
        try:  # on garde le résultat en base pour les options 2 et 3
            du.ecrire_table(df, f"scrape_{cle}")
            st.cache_data.clear()
        except Exception as erreur:  # noqa: BLE001
            st.warning(f"Résultat non enregistré en base : {erreur}")


def page_scraping(nb_pages: int):
    st.caption(
        f"Pages to scrape: {nb_pages} (maximum {scraper.MAX_PAGES}). "
        "Choose a category:"
    )
    for cle, cfg in scraper.CATEGORIES.items():
        if bouton_centre(cfg["label"], f"btn_scrape_{cle}"):
            st.session_state["scrape_cle"] = cle
            lancer_scraping(cle, nb_pages)
        if st.session_state.get("scrape_cle") == cle:
            df = st.session_state.get(f"scrape_df_{cle}")
            journal = st.session_state.get(f"scrape_journal_{cle}", {})
            if df is None:
                continue
            if df.empty:
                st.error("Aucune annonce récupérée. " + (journal.get("arret") or ""))
                with st.expander("Détails techniques"):
                    st.write(journal)
            else:
                pages_demandees = st.session_state.get(f"scrape_pages_{cle}")
                st.caption(
                    f"{journal.get('pages_ok', 0)} page(s) collectée(s) "
                    f"sur {pages_demandees} demandée(s)."
                )
                afficher_dimension_et_donnees(
                    df, f"dakar_auto_{cle}_scrape.csv", f"scrape_{cle}"
                )
                if journal.get("erreurs"):
                    with st.expander("Pages en erreur"):
                        st.write(journal["erreurs"])


# ----------------------------------------------------------------------------
# Option 2 : données scrapées NON nettoyées
# ----------------------------------------------------------------------------
def page_donnees_brutes():
    v = version_base()
    st.caption("Raw data (not cleaned), loaded from the database without scraping.")

    for cle, cfg in scraper.CATEGORIES.items():
        if bouton_centre(cfg["label"], f"btn_brut_{cle}"):
            st.session_state["brut_cle"] = cle
        if st.session_state.get("brut_cle") == cle:
            if cle == "books":
                df = table("livres", v)
                if not df.empty:
                    st.caption("Source : table « livres » (CSV Web Scraper).")
                    afficher_dimension_et_donnees(df, "livres_non_nettoye.csv", "brut_livres")
                else:
                    df = table("scrape_books", v)
                    if not df.empty:
                        st.caption("Source : base SQLite (table « scrape_books »).")
                        afficher_dimension_et_donnees(df, "livres_non_nettoye.csv", "brut_livres")
                    else:
                        st.info(
                            "Aucune donnée « books » en base : lance « python build_db.py » "
                            "ou scrape la catégorie Books dans l'option 1."
                        )
            else:
                df, source = brut(cle, v)
                if df.empty:
                    st.info(
                        "Aucune donnée en base pour cette catégorie. Lance d'abord l'option "
                        "« Scrape data using BeautifulSoup » : le résultat est enregistré en base."
                    )
                else:
                    st.caption(f"Source : {source}.")
                    afficher_dimension_et_donnees(df, f"{cle}_non_nettoye.csv", f"brut_{cle}")

    with st.expander("Other raw datasets (ANACIM bulletins)"):
        df = table("bulletins_climato", v)
        if not df.empty and "texte_complet" in df.columns:
            df = df.drop(columns=["texte_complet"])
        if df.empty:
            st.info("Table absente : exécute d'abord « python build_db.py ».")
        else:
            afficher_dimension_et_donnees(df, "bulletins_non_nettoye.csv", "autre_brut_df")


# ----------------------------------------------------------------------------
# Option 3 : dashboard (données NETTOYÉES)
# ----------------------------------------------------------------------------
def afficher_figures(figures):
    """Affiche les figures en grille de 2 colonnes."""
    figures = [f for f in figures if f is not None]
    for i in range(0, len(figures), 2):
        colonnes = st.columns(2)
        for col, fig in zip(colonnes, figures[i : i + 2]):
            with col:
                st.pyplot(fig, use_container_width=True)
            dash.fermer(fig)


def rapport_nettoyage(rapport: dict):
    if not rapport:
        return
    with st.expander("Cleaning report (what was cleaned)"):
        st.table(pd.DataFrame({"Étape": list(rapport.keys()), "Nombre": list(rapport.values())}))


def dashboard_annonces(cle: str, nom: str):
    v = version_base()
    df, rapport, source = propre_annonces(cle, v)
    if df.empty:
        st.info(
            "Aucune donnée pour cette catégorie. Lance d'abord l'option "
            "« Scrape data using BeautifulSoup » : le résultat est enregistré en base "
            "et nettoyé automatiquement ici."
        )
        return
    st.caption(f"Cleaned data - source : {source}.")

    colonnes = st.columns(4)
    colonnes[0].metric("Ads", f"{len(df):,}".replace(",", " "))
    if "prix" in df.columns and df["prix"].notna().any():
        colonnes[1].metric("Average price (F CFA)", f"{df['prix'].mean():,.0f}".replace(",", " "))
    if "kilometrage" in df.columns and df["kilometrage"].notna().any():
        colonnes[2].metric(
            "Average mileage (km)", f"{df['kilometrage'].mean():,.0f}".replace(",", " ")
        )
    if "annee" in df.columns and df["annee"].notna().any():
        colonnes[3].metric("Average year", f"{df['annee'].mean():.0f}")

    figures = [
        dash.top_marques(df, 5, nom),
        dash.top_modeles(df, 5, nom),
        dash.prix_par_annee(df, nom),
        dash.repartition_boite(df),
        dash.km_vs_prix(df),
        dash.prix_par_marque(df),
    ]
    if all(f is None for f in figures):
        for col in ("rubrique", "source_plateforme", "page", "page_source"):
            if col in df.columns and df[col].dropna().nunique() > 0:
                figures = [
                    dash._barres(
                        df[col].value_counts().head(10),
                        f"Répartition par {col}",
                        dash.BLEU,
                        col,
                    )
                ]
                break
    afficher_figures(figures)
    rapport_nettoyage(rapport)
    afficher_dimension_et_donnees(df, f"{cle}_nettoye.csv", f"propre_{cle}")


def dashboard_climat():
    v = version_base()
    ind = table("bulletins_indicateurs", v)
    if ind.empty:
        st.info("Table absente : exécute d'abord « python build_db.py ».")
        return
    st.caption(
        "Source : bulletins climatologiques mensuels ANACIM (PDF). "
        "Les températures sont celles citées dans le texte des bulletins."
    )
    annees = sorted(ind["annee"].dropna().unique().tolist())
    colonnes = st.columns(3)
    colonnes[0].metric("Bulletins", len(ind))
    if annees:
        colonnes[1].metric("Years", f"{annees[0]} - {annees[-1]}")
    else:
        colonnes[1].metric("Years", "-")
    if "temp_moyenne_citee" in ind.columns and ind["temp_moyenne_citee"].notna().any():
        colonnes[2].metric(
            "Average cited temp. (°C)", f"{ind['temp_moyenne_citee'].mean():.1f}"
        )
    else:
        colonnes[2].metric("Average cited temp. (°C)", "-")

    afficher_figures(
        [
            dash.bulletins_par_annee(ind),
            dash.temperature_moyenne_barres(ind),
            dash.temperatures_par_mois(ind, "temp_max_citee", "Température maximale citée, par mois"),
            dash.temperatures_par_mois(
                ind, "temp_min_citee", "Température minimale citée, par mois", 2
            ),
        ]
    )

    ind_affiche = ind.copy()
    if "mois" in ind_affiche.columns:
        ind_affiche["mois"] = ind_affiche["mois"].map(du.MOIS_AFFICHAGE).fillna(ind_affiche["mois"])
    afficher_dimension_et_donnees(ind_affiche, "bulletins_nettoyes.csv", "propre_climat")

    with st.expander("Search a keyword in the bulletins"):
        mot = st.text_input("Keyword (ex. harmattan, pluie, mousson)", key="mot_cle")
        if mot:
            pages = table("bulletins_pages", v)
            if not pages.empty and "texte_page" in pages.columns:
                res = pages[
                    pages["texte_page"].astype(str).str.contains(mot, case=False, na=False, regex=False)
                ]
                st.write(f"{len(res)} page(s) correspondante(s) :")
                cols_dispo = [
                    c
                    for c in ["annee", "mois", "fichier_source", "numero_page", "texte_page"]
                    if c in res.columns
                ]
                st.dataframe(res[cols_dispo], use_container_width=True)


def dashboard_livres():
    df, rapport = propre_livres(version_base())
    if df.empty:
        st.info("Table absente : exécute d'abord « python build_db.py ».")
        return
    colonnes = st.columns(3)
    colonnes[0].metric("Books", len(df))
    colonnes[1].metric(
        "Average price (£)", f"{df['prix'].mean():.2f}" if "prix" in df.columns else "-"
    )
    colonnes[2].metric(
        "Average rating", f"{df['note'].mean():.2f}" if "note" in df.columns else "-"
    )
    afficher_figures(
        [dash.livres_par_note(df), dash.top_categories_livres(df), dash.prix_livres(df)]
    )
    rapport_nettoyage(rapport)
    afficher_dimension_et_donnees(df, "livres_nettoye.csv", "propre_livres")


def page_dashboard():
    st.caption("Dashboard built from cleaned data. Choose a dataset:")
    choix = {
        "vehicles": "Vehicles",
        "motos": "Motocycles",
        "climat": "Climate bulletins",
        "livres": "Books",
    }
    colonnes = st.columns(len(choix))
    for col, (cle, libelle) in zip(colonnes, choix.items()):
        with col:
            if st.button(libelle, key=f"btn_dash_{cle}"):
                st.session_state["dash_cle"] = cle
    cle = st.session_state.get("dash_cle", "vehicles")
    if cle not in choix:
        cle = "vehicles"
    st.subheader(f"{choix[cle]} dashboard")
    if cle == "climat":
        dashboard_climat()
    elif cle == "livres":
        dashboard_livres()
    else:
        dashboard_annonces(cle, {"vehicles": "véhicules", "motos": "motos"}[cle])


# ----------------------------------------------------------------------------
# Option 4 : évaluation de l'application
# ----------------------------------------------------------------------------
def page_evaluation():
    st.markdown("<h2 class='sous-titre'>Give your Feedback</h2>", unsafe_allow_html=True)
    col_kobo, col_google = st.columns(2)
    with col_kobo:
        if not LIEN_KOBO_FORM or "A_REMPLACER" in LIEN_KOBO_FORM:
            st.button("Kobo Evaluation Form", disabled=True, key="kobo_off")
            st.warning("Colle le lien du formulaire Kobo dans LIEN_KOBO_FORM (app.py).")
        else:
            st.link_button("Kobo Evaluation Form", LIEN_KOBO_FORM)
    with col_google:
        st.link_button("Google Forms Evaluation", LIEN_GOOGLE_FORM)


# ----------------------------------------------------------------------------
# Programme principal
# ----------------------------------------------------------------------------
appliquer_style()

if not du.DB_PATH.exists():
    st.error(
        "La base de données 'app_donnees.db' est introuvable. "
        "Exécute d'abord 'python build_db.py' dans le terminal."
    )
    st.stop()

st.sidebar.header("User Input Features")
nb_pages = st.sidebar.selectbox("Pages indexes", list(range(1, scraper.MAX_PAGES + 1)), index=1)
option = st.sidebar.selectbox("Options", OPTIONS)

entete()

if option == OPTIONS[0]:
    page_scraping(nb_pages)
elif option == OPTIONS[1]:
    page_donnees_brutes()
elif option == OPTIONS[2]:
    page_dashboard()
else:
    page_evaluation()