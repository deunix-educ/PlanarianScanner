# Reprise — site vitrine

État au 22 décembre 2026 : **https://planarian.linuxtarn.org est en ligne**. Procédure et mise à jour : `README.md`.

## En place

- VPS `37.60.244.118`. Le site est servi depuis `~/planarian/site` (clone partiel : seul `site/` est présent).
  Le dépôt complet est dans `/home/miraceti/server/PlanarianScanner`.
- Conteneur `site-site-1` sur le réseau de l’hôte, en écoute sur `127.0.0.1:8088` uniquement.
- Nginx de l’hôte : `planarian-http.conf` et `planarian-https.conf` dans `sites-available/`, liés dans `sites-enabled/`.
- Certificat valide jusqu’au 22 mars 2027, renouvellement automatique (`certbot.timer`), essai à blanc réussi.
- Contrôle dans un navigateur réussi, en français et en anglais.
- Journaux des visites : nginx de l’hôte seulement, environ 15 jours. Celui du conteneur est coupé.

## Reste à faire

1. [x] Mentions légales complétées (siège, président, avec son accord) et en ligne le 22 décembre 2026.
2. [x] Entrées DNS `git.miraceti.net` et `banishing.miraceti.net` supprimées (22 décembre 2026).
3. [x] MQTT : arrêt voulu, service mosquitto désactivé (paquet encore installé) et port 8883 fermé (22 décembre 2026).
4. [ ] Plus tard : démo de l’application (GRBL simulé, vidéo plaque), en accès restreint.

## À respecter

- Sur le VPS, `public/` est servi en direct depuis `~/planarian/site` : toute modification y est visible
  immédiatement, sans commit ni redémarrage. Faire valider les textes avant de les modifier.
- `sudo` et `git push` demandent un mot de passe ou un jeton : à lancer soi-même dans un terminal.
- Ne pas toucher aux autres sites du VPS ; toujours `sudo nginx -t` avant `reload`, jamais de `restart`.
- Garder `listen 127.0.0.1:8088` dans `nginx.conf` et le réseau de l’hôte : le pare-feu (`/etc/firewall/`) bloque
  les connexions de l’hôte vers les réseaux Docker.
- Ne pas mettre les fichiers nginx dans `conf.d/` : chargés en premier, ils deviendraient le site par défaut.
- Ne pas supprimer `/home/banisher/Fail2banMqttActionBanisher` : `firewall.service` lit son `.env` au démarrage.
- Reporter chaque changement de texte en français et en anglais.
- Sur le site, la responsable scientifique est désignée par « Dr C.V. » uniquement.
- Aucune ressource externe ni cookie (la CSP les bloque).
- Les mesures affichées sont une démonstration, non comparées à un comptage manuel : garder cette mention.

## Revenir en arrière

```bash
sudo rm /etc/nginx/sites-enabled/planarian-http*.conf && sudo nginx -t && sudo systemctl reload nginx
cd ~/planarian/site && docker compose down
```

## Non lié au site

Sur le Raspberry Pi : `make update` hors balayage, court balayage de contrôle avec au moins deux vers, puis
recalcul des anciens exports avec `etc/scripts/recalc_csv.py`.
