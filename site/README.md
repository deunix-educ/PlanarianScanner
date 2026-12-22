# Site vitrine

Page statique (`public/`), sans dépendance externe ni cookie.

- Français dans `public/`, anglais dans `public/en/` : reporter chaque changement de texte dans les deux pages.
  Les textes affichés par le JavaScript (deux langues) sont dans `public/js/site.js`.
- Aperçu local : `python3 -m http.server 8090 -d site/public` puis http://localhost:8090
- Régénérer mesures, tracés et extrait vidéo : `.venv/bin/python site/tools/build_data.py [video.mp4]`
- Régénérer les extraits de l’application : `site/tools/build_clips.sh DOSSIER_DES_CAPTURES`

## Mise en ligne (planarian.linuxtarn.org)

Avancement et points d’attention : `REPRISE.md`.

Sur le VPS (nginx et certbot installés sur l’hôte, Docker pour le site).

1. Vérifier que le port 8088 est libre et que le nom n’est pas déjà configuré (les deux commandes ne
   doivent rien afficher) :

   ```bash
   sudo ss -ltnp | grep ':8088 '
   sudo nginx -T 2>/dev/null | grep -n 'planarian'
   ```

2. Récupérer seulement le dossier `site/` et démarrer le conteneur :

   ```bash
   git clone --depth 1 --filter=blob:none --sparse -b video-plate-calibration \
       https://github.com/deunix-educ/PlanarianScanner.git ~/planarian
   cd ~/planarian && git sparse-checkout set site
   cd site && docker compose up -d
   curl -I http://127.0.0.1:8088        # attendu : 200
   ```

3. Activer le port 80 et demander le certificat :

   ```bash
   sudo mkdir -p /var/www/letsencrypt
   sudo cp deploy/planarian-http.conf /etc/nginx/sites-available/
   sudo ln -s ../sites-available/planarian-http.conf /etc/nginx/sites-enabled/
   sudo nginx -t && sudo systemctl reload nginx
   sudo certbot certonly --webroot -w /var/www/letsencrypt -d planarian.linuxtarn.org \
       --deploy-hook "systemctl reload nginx"
   ```

4. Activer le HTTPS :

   ```bash
   sudo cp deploy/planarian-https.conf /etc/nginx/sites-available/
   sudo ln -s ../sites-available/planarian-https.conf /etc/nginx/sites-enabled/
   sudo nginx -t && sudo systemctl reload nginx
   curl -I https://planarian.linuxtarn.org
   sudo certbot renew --dry-run --cert-name planarian.linuxtarn.org
   ```

Mise à jour : `cd ~/planarian && git pull && cd site && docker compose up -d --force-recreate`.
