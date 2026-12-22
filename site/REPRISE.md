# Reprise sur le VPS

Note pour continuer la mise en ligne depuis le VPS (soi-même ou avec Claude Code, lancé dans `~/planarian`).
État au 22 décembre 2026. À supprimer une fois le site en ligne.

## Démarrer

```bash
git clone --depth 1 --filter=blob:none --sparse -b video-plate-calibration \
    https://github.com/deunix-educ/PlanarianScanner.git ~/planarian
cd ~/planarian && git sparse-checkout set site
```

Puis suivre « Mise en ligne » dans `site/README.md`, étape 1 comprise, dans l’ordre.

## Fait

- Site statique complet dans `site/public/`, servi par un conteneur nginx sur `127.0.0.1:8088`.
- Configurations du nginx de l’hôte dans `site/deploy/`, testées sur un poste local avec nginx 1.26.3 et un
  certificat provisoire (validation ACME, redirection, page, lecture partielle des vidéos).
- DNS de `planarian.linuxtarn.org` : pointe vers le VPS.

## Constaté depuis l’extérieur, avant installation

- Le port 80 redirige déjà ce nom vers HTTPS : une règle générale ou un bloc existant s’en charge.
- Le port 443 présente le certificat d’un autre site, puis renvoie une erreur 502.
- La cause exacte se lit sur le VPS : `sudo nginx -T | grep -nE 'configuration file|listen|server_name'`.
  Si d’autres blocs écoutent sur une adresse précise (`listen 1.2.3.4:443`), ils passent avant `listen 443` :
  reprendre la même forme dans les deux fichiers de `deploy/`.
- Si la configuration active est dans `sites-enabled/`, y placer les fichiers plutôt que dans `conf.d/`.

## Reste à faire

1. [x] Vérifications préalables (port 8088, nom déjà configuré).
2. [x] Conteneur démarré, réponse 200 en local.
3. [x] Bloc HTTP actif, certificat obtenu.
4. [x] Bloc HTTPS actif, `certbot renew --dry-run` réussi.
5. [x] Contrôle dans un navigateur, ordinateur et téléphone : vidéos, tracés, les quatre onglets de l’application.
6. [ ] Mentions légales (`public/mentions-legales.html`) : à préciser avant toute annonce, sans inventer :
       rue et numéro du siège de LinuxEdu, nom du président (avec son accord).
       Conservation des journaux indiquée : environ 15 jours (`/etc/logrotate.d/nginx`, 14 rotations quotidiennes).
7. [x] Textes français (`public/`) et anglais (`public/en/`) relus.
8. [ ] Plus tard : démo de l’application (GRBL simulé, vidéo plaque), en accès restreint.

## À respecter

- Ne pas toucher aux autres sites du VPS ; toujours `sudo nginx -t` avant `reload`, jamais de `restart`.
- Garder `listen 127.0.0.1:8088` dans `nginx.conf` : le conteneur est sur le réseau de l’hôte, car le pare-feu
  (`/etc/firewall/`) bloque les connexions de l’hôte vers les réseaux Docker.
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
