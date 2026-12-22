# Site vitrine

Page statique (`public/`), sans dépendance externe ni cookie.

- Aperçu local : `python3 -m http.server 8090 -d site/public` puis http://localhost:8090
- Régénérer mesures, tracés et extrait vidéo : `.venv/bin/python site/tools/build_data.py [video.mp4]`
- Régénérer les extraits de l’application : `site/tools/build_clips.sh DOSSIER_DES_CAPTURES`
- Mise en ligne : copier `site/` sur le VPS, `docker compose up -d`, puis faire pointer le reverse proxy
  HTTPS vers `127.0.0.1:8088`.
