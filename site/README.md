# Site vitrine

Page statique (`public/`), sans dépendance externe ni cookie.

- Aperçu local : `python3 -m http.server 8090 -d site/public` puis http://localhost:8090
- Régénérer mesures, tracés et extrait vidéo : `.venv/bin/python site/tools/build_data.py [video.mp4]`
- Mise en ligne : copier `site/` sur le VPS, `docker compose up -d`, puis faire pointer le reverse proxy
  HTTPS vers `127.0.0.1:8088`.
