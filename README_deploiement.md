# MY BEST DATA APP - mise en ligne et livrables

## Lancer l'application sur ton ordinateur
```bash
cd "projet data collection"
source venv/bin/activate            # ou : python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python build_db.py                  # reconstruit app_donnees.db (CSV Web Scraper + bulletins PDF)
streamlit run app.py
```

## Les deux liens à renseigner dans app.py
- `LIEN_GOOGLE_FORM` : lien de partage du Google Form (se termine par `/viewform`).
- `LIEN_KOBO_FORM`   : lien du formulaire Kobo déployé (`https://ee.kobotoolbox.org/...`).

## Mettre l'application en ligne (Streamlit Community Cloud, gratuit)
1. Crée un dépôt GitHub et envoie-y : app.py, scraper.py, data_utils.py, dashboard.py,
   build_db.py, requirements.txt, fond.jpg, app_donnees.db (ne pas envoyer le dossier venv/).
2. Va sur https://share.streamlit.io, connecte GitHub, choisis le dépôt et le fichier `app.py`.
3. Clique sur « Deploy » : tu obtiens l'URL publique à donner dans le livrable.

## Rappel des livrables (consigne)
- Un seul Notebook, avec les parties séparées.
- URL de l'application déployée.
- URL de la vidéo (10 à 12 min : 8 min de notebook + 2 min de démo), filmée avec Zoom.
- Date limite : 30 novembre 2026.
