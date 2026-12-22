#!/bin/bash
# Extraits de l'application pour le site : recadrés sur la page (ni bureau, ni onglets), accélérés, sans son.
# usage : site/tools/build_clips.sh DOSSIER_DES_CAPTURES
set -e
SRC=${1:?dossier des captures}
OUT="$(cd "$(dirname "$0")/.." && pwd)/public/media"
clip() {  # nom source début durée vitesse recadrage [largeur:hauteur]
    local size=${7:-1120:700}
    ffmpeg -v error -y -ss "$3" -t "$4" -i "$SRC/$2" -an -map_metadata -1 \
        -vf "crop=$6,setpts=PTS/$5,fps=15,scale=$size:force_original_aspect_ratio=decrease,pad=$size:(ow-iw)/2:(oh-ih)/2" \
        -c:v libx264 -crf 28 -preset slow -pix_fmt yuv420p -movflags +faststart "$OUT/app-$1.mp4" < /dev/null
    ffmpeg -v error -y -ss 1 -i "$OUT/app-$1.mp4" -frames:v 1 -q:v 4 "$OUT/app-$1.jpg" < /dev/null
}
clip calibrer calibration-auto.mp4 44 28 2 918:620:7:54 &
clip balayer  scan-session-4.mkv   90 96 8 1268:708:0:12 &
clip images   image-session-4.mkv  12 12 1 1010:556:84:90 &
clip rejouer  video-session-4.mkv  22 12 1 1268:708:0:12 &
clip montage  calibration.mp4      14 70 4 1270:546:0:32 1270:546 &   # vrai bras à gauche, application à droite
wait
