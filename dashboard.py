import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402
import pandas as pd  # noqa: E402

from data_utils import MOIS_AFFICHAGE  # noqa: E402

VERT = "#8aa58a"
BLEU = "#a9c8ec"
PALETTE = ["#4c78a8", "#f58518", "#54a24b", "#e45756", "#72b7b2", "#b279a2"]


def _serie_1d(df: pd.DataFrame, colonne: str) -> pd.Series | None:
    if colonne not in df.columns:
        return None
    val = df[colonne]
    if isinstance(val, pd.DataFrame):
        if val.shape[1] == 0:
            return None
        val = val.iloc[:, 0]
    return val


def _fig(titre, largeur=5.2, hauteur=3.4):
    fig, ax = plt.subplots(figsize=(largeur, hauteur))
    ax.set_title(titre, fontsize=10, fontweight="bold")
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    ax.tick_params(labelsize=8)
    return fig, ax


def _barres(serie, titre, couleur, xlabel="", ylabel="Nombre d'annonces"):
    fig, ax = _fig(titre)
    barres = ax.bar(serie.index.astype(str), serie.values, color=couleur)
    ax.bar_label(barres, fontsize=8, padding=2)
    ax.set_xlabel(xlabel, fontsize=8)
    ax.set_ylabel(ylabel, fontsize=8)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    plt.setp(ax.get_xticklabels(), rotation=25, ha="right")
    fig.tight_layout()
    return fig


# ----------------------------------------------------------- annonces (véhicules, motos)
def top_marques(df, n=5, nom="véhicules"):
    s_col = _serie_1d(df, "marque")
    if s_col is None or s_col.dropna().empty:
        return None
    s = s_col.value_counts().head(n)
    return _barres(s, f"Top {n} des marques de {nom} les plus vendues", VERT, "Marque")


def top_modeles(df, n=5, nom="véhicules"):
    s_col = _serie_1d(df, "modele")
    if s_col is None or s_col.dropna().empty:
        return None
    s = s_col.value_counts().head(n)
    return _barres(s, f"Top {n} des modèles de {nom} les plus vendus", BLEU, "Modèle")


def prix_par_annee(df, nom="véhicules"):
    annee = _serie_1d(df, "annee")
    prix = _serie_1d(df, "prix")
    if annee is None or prix is None or annee.dropna().empty:
        return None
    d = pd.DataFrame({"annee": annee, "prix": prix}).dropna(subset=["annee", "prix"])
    if d.empty:
        return None
    fig, ax = _fig(f"Variation du prix moyen selon l'année ({nom})")
    boite = _serie_1d(df, "boite_vitesse")
    if boite is not None and boite.dropna().nunique() > 1:
        d["boite_vitesse"] = boite.loc[d.index]
        for i, (cat, g) in enumerate(d.groupby("boite_vitesse")):
            m = g.groupby("annee")["prix"].mean().sort_index()
            ax.plot(m.index, m.values / 1e6, marker="o", ms=3, label=str(cat),
                    color=PALETTE[i % len(PALETTE)])
        ax.legend(fontsize=8, title="Boîte", title_fontsize=8)
    else:
        m = d.groupby("annee")["prix"].mean().sort_index()
        ax.plot(m.index, m.values / 1e6, marker="o", ms=3, color=PALETTE[0])
    ax.set_xlabel("Année du véhicule", fontsize=8)
    ax.set_ylabel("Prix moyen (millions F CFA)", fontsize=8)
    fig.tight_layout()
    return fig


def repartition_boite(df):
    s_col = _serie_1d(df, "boite_vitesse")
    if s_col is None or s_col.dropna().empty:
        return None
    s = s_col.value_counts()
    fig, ax = _fig("Répartition par type de boîte de vitesses")
    ax.pie(s.values, labels=s.index, autopct="%1.0f%%", colors=[VERT, BLEU, "#d9d9d9"][:len(s)],
           textprops={"fontsize": 8}, startangle=90)
    fig.tight_layout()
    return fig


def km_vs_prix(df):
    km = _serie_1d(df, "kilometrage")
    prix = _serie_1d(df, "prix")
    if km is None or prix is None:
        return None
    d = pd.DataFrame({"kilometrage": km, "prix": prix}).dropna(subset=["kilometrage", "prix"])
    if d.empty:
        return None
    fig, ax = _fig("Prix selon le kilométrage")
    ax.scatter(d["kilometrage"] / 1000, d["prix"] / 1e6, s=14, alpha=0.6, color=PALETTE[0])
    ax.set_xlabel("Kilométrage (milliers de km)", fontsize=8)
    ax.set_ylabel("Prix (millions F CFA)", fontsize=8)
    fig.tight_layout()
    return fig


def prix_par_marque(df, n=8):
    marque = _serie_1d(df, "marque")
    prix = _serie_1d(df, "prix")
    if marque is None or prix is None:
        return None
    d = pd.DataFrame({"marque": marque, "prix": prix}).dropna(subset=["marque", "prix"])
    if d.empty:
        return None
    top = d["marque"].value_counts().head(n).index
    m = d[d["marque"].isin(top)].groupby("marque")["prix"].mean().sort_values()
    if m.empty:
        return None
    fig, ax = _fig(f"Prix moyen par marque (top {n} des marques)")
    ax.barh(m.index.astype(str), m.values / 1e6, color=BLEU)
    ax.set_xlabel("Prix moyen (millions F CFA)", fontsize=8)
    fig.tight_layout()
    return fig


def annonces_par_page(df):
    page = _serie_1d(df, "page")
    if page is None or page.dropna().empty:
        return None
    s = page.value_counts().sort_index()
    return _barres(s, "Nombre d'annonces collectées par page", VERT, "Page")


# ----------------------------------------------------------- bulletins climatologiques
def bulletins_par_annee(ind):
    if ind.empty:
        return None
    annee = _serie_1d(ind, "annee")
    if annee is None or annee.dropna().empty:
        return None
    s = annee.value_counts().sort_index()
    return _barres(s, "Nombre de bulletins par année", VERT, "Année", "Bulletins")


def temperatures_par_mois(ind, colonne, titre, couleur_offset=0):
    if ind.empty or colonne not in ind.columns:
        return None
    annee = _serie_1d(ind, "annee")
    mois_num = _serie_1d(ind, "mois_num")
    val_col = _serie_1d(ind, colonne)
    if annee is None or mois_num is None or val_col is None:
        return None
    d = pd.DataFrame({"annee": annee, "mois_num": mois_num, colonne: val_col})
    fig, ax = _fig(titre)
    for i, (yr, g) in enumerate(d.groupby("annee")):
        g = g.sort_values("mois_num")
        ax.plot(g["mois_num"], g[colonne], marker="o", ms=4, label=str(yr),
                color=PALETTE[(i + couleur_offset) % len(PALETTE)])
    ax.set_xticks(range(1, 13))
    ax.set_xticklabels([MOIS_AFFICHAGE[m][:3] for m in MOIS_AFFICHAGE], fontsize=7)
    ax.set_ylabel("°C", fontsize=8)
    ax.legend(fontsize=8, title="Année", title_fontsize=8)
    fig.tight_layout()
    return fig


def temperature_moyenne_barres(ind):
    if ind.empty:
        return None
    mois_num = _serie_1d(ind, "mois_num")
    annee = _serie_1d(ind, "annee")
    temp = _serie_1d(ind, "temp_moyenne_citee")
    if mois_num is None or annee is None or temp is None:
        return None
    d = pd.DataFrame({"mois_num": mois_num, "annee": annee, "temp_moyenne_citee": temp})
    p = d.pivot_table(index="mois_num", columns="annee", values="temp_moyenne_citee")
    fig, ax = _fig("Température moyenne citée, par mois et par année")
    largeur = 0.8 / max(len(p.columns), 1)
    for i, yr in enumerate(p.columns):
        ax.bar(p.index + i * largeur - 0.4 + largeur / 2, p[yr], width=largeur,
               label=str(yr), color=PALETTE[i % len(PALETTE)])
    ax.set_xticks(range(1, 13))
    ax.set_xticklabels([MOIS_AFFICHAGE[m][:3] for m in MOIS_AFFICHAGE], fontsize=7)
    ax.set_ylabel("°C", fontsize=8)
    ax.legend(fontsize=8, title="Année", title_fontsize=8)
    fig.tight_layout()
    return fig


# ----------------------------------------------------------- livres
def livres_par_note(df):
    note = _serie_1d(df, "note")
    if note is None or note.dropna().empty:
        return None
    s = note.value_counts().sort_index()
    return _barres(s, "Nombre de livres par note (1 à 5 étoiles)", VERT, "Note", "Livres")


def top_categories_livres(df, n=8):
    cat = _serie_1d(df, "categorie")
    if cat is None:
        return None
    s_clean = cat.dropna().astype(str).str.strip()
    s_clean = s_clean[s_clean != ""]
    if s_clean.empty:
        return None
    s = s_clean.value_counts().head(n)
    return _barres(s, f"Top {n} des catégories de livres", BLEU, "Catégorie", "Livres")


def prix_livres(df):
    prix = _serie_1d(df, "prix")
    if prix is None or prix.dropna().empty:
        return None
    fig, ax = _fig("Répartition des prix des livres (£)")
    ax.hist(prix.dropna(), bins=20, color=PALETTE[0], edgecolor="white")
    ax.set_xlabel("Prix (£)", fontsize=8)
    ax.set_ylabel("Livres", fontsize=8)
    fig.tight_layout()
    return fig


def fermer(fig):
    if isinstance(fig, plt.Figure):
        plt.close(fig)