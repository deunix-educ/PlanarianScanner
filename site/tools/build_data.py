#!/usr/bin/env python
"""Génère les données et médias du site vitrine à partir d'une vidéo de plaque 2x3.

Utilise les modules du projet (PlanarianTracker, EthoVisionMetrics) sans les modifier.
usage (racine du dépôt) : .venv/bin/python site/tools/build_data.py [video.mp4]
"""
import csv
import json
import shutil
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "test_tube_scanner"
PUB = ROOT / "site" / "public"
sys.path.insert(0, str(APP))
from modules.planarian_metrics import ExperimentParams, ReductStoreClient  # noqa: E402
from modules.planarian_tracker import PlanarianTracker  # noqa: E402

VIDEO = Path(sys.argv[1]) if len(sys.argv) > 1 else APP / "media/videos/multi-puits-1280x856-crf.mp4"

# 1 image/s : MOG2 (history=50) absorbe un pixel dans le fond après ~5 images. A 5 images/s un ver
# lent disparaît avant d'avoir avancé de sa longueur et seule son extrémité est détectée.
FPS = 1
PX_PER_MM = 406.5 / 39.12         # entraxe mesuré / entraxe standard d'une plaque 6 puits
R = 185                           # demi-côté du recadrage (px)
WELL_R_MM = (R - 8) / PX_PER_MM
CLIP = (10, 250)                  # images montrées dans l'extrait (après l'apprentissage du fond)
CLIP_FPS = 10
WELLS = {"A1": (237, 226), "A2": (642, 226), "A3": (1047, 226),
         "B1": (237, 631), "B2": (640, 631), "B3": (1047, 631)}
COUNT = {"A1": 5, "A2": 4, "A3": 4, "B1": 5, "B2": 5, "B3": 5}   # maximum suivi, compté à l'oeil


class WellTrack:
    """Suivi d'un puits : même enchaînement tracker -> métriques que l'application."""

    def __init__(self, well):
        self.well, n = well, COUNT[well]
        tun = dict(min_area_px=60, merge_kernel_size=7, min_contour_dist_px=20)
        params = ExperimentParams(dict(experiment="demo-2x3", well=well, px_per_mm=PX_PER_MM, fps=FPS,
                                       well_radius_mm=WELL_R_MM, planarian_count=n, **tun))
        self.tracker = PlanarianTracker(max_planarians=n, **tun)
        self.metrics = [params.build_metrics() for _ in range(n)]
        self.mask = np.zeros((2*R, 2*R), np.uint8)
        cv2.circle(self.mask, (R, R), R - 3, 255, -1)
        self.records, self.clip, self.i = [[] for _ in range(n)], [], 0

    def feed(self, plate):
        cx, cy = WELLS[self.well]
        crop = cv2.bitwise_and(*[plate[cy-R:cy+R, cx-R:cx+R]] * 2, mask=self.mask)
        _, res = self.tracker.process(crop, self.i / FPS)
        det = [r for r in res if r["detected"]]
        for r in res:
            pid = r["planarian_id"]
            others = [((q["cx"]-R)/PX_PER_MM, (q["cy"]-R)/PX_PER_MM) for q in det if q["planarian_id"] != pid]
            self.records[pid].append(self.metrics[pid].update(
                r, well_radius_mm=WELL_R_MM, arena_center_px=(R, R), others_pos_mm=others))
        if CLIP[0] <= self.i < CLIP[1]:
            self.clip.append([[r["planarian_id"], r["cx"]+cx-R, r["cy"]+cy-R] for r in det])
        self.i += 1

    def result(self):
        ok = [r for rec in self.records for r in rec if r["detected"]]
        stats = dict(
            detections=len(ok), minutes=round(self.i / FPS / 60, 1),
            speed=round(statistics.median(r["velocity_mm_s"] for r in ok), 2),
            wall=round(100 * sum(r["near_wall"] for r in ok) / len(ok), 1),
            states={s: round(100 * sum(r["mobility_state"] == s for r in ok) / len(ok), 1)
                    for s in ("Immobile", "Mobile", "Highly mobile")})
        return (self.well, dict(center=list(WELLS[self.well]), clip=self.clip, stats=stats),
                self.records, [m.summary() for m in self.metrics])


def track_all():
    """Décode la vidéo une seule fois et distribue chaque image aux six puits."""
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(VIDEO), "-vf", f"fps={FPS}",
                             "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    # L'extrait est encodé à partir des images mêmes données au tracker : tracés et vidéo restent calés.
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1280x856",
                            "-r", str(CLIP_FPS), "-i", "-", "-c:v", "libx264", "-crf", "27", "-preset", "slow",
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(PUB / "media/plaque.mp4")],
                           stdin=subprocess.PIPE)
    tracks, size = [WellTrack(w) for w in WELLS], 1280 * 856 * 3
    with ThreadPoolExecutor(len(tracks)) as ex:
        while len(buf := proc.stdout.read(size)) == size:
            plate = np.frombuffer(buf, np.uint8).reshape(856, 1280, 3)
            if CLIP[0] <= tracks[0].i < CLIP[1]:
                enc.stdin.write(buf)
            list(ex.map(lambda t: t.feed(plate), tracks))
    enc.stdin.close()
    if enc.wait():
        raise RuntimeError("encodage de l'extrait vidéo en échec")
    return [t.result() for t in tracks]


def write_csv(path, rows):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows(rows)


def main():
    out = track_all()
    data = dict(width=1280, height=856, radius=R, clipFps=CLIP_FPS, pxPerMm=round(PX_PER_MM, 3),
                wells={w: d for w, d, _, _ in out})
    (PUB / "data/plate.json").write_text(json.dumps(data, separators=(",", ":")))
    recs = next(r for w, _, r, _ in out if w == "B2")
    write_csv(PUB / "data/demo-2x3_B2_planaire-0-frame.csv", ReductStoreClient._convert_timestamps(recs[0]))
    write_csv(PUB / "data/demo-2x3_summary.csv",
              [dict(well=w, planarian=k, **s) for w, _, _, ss in out for k, s in enumerate(ss)])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(PUB / "media/plaque.mp4"), "-frames:v", "1",
                    "-q:v", "4", str(PUB / "media/plaque.jpg")], check=True)
    st = APP / "scanner/static/scanner"
    shutil.copy(st / "js/cnc_view.js", PUB / "js/cnc_view.js")
    shutil.copy(st / "css/cnc_view.css", PUB / "css/cnc_view.css")
    shutil.copy(ROOT / "assets/calibration-auto.png", PUB / "media/calibration.png")
    shutil.copy(ROOT / "assets/logo.png", PUB / "media/logo.png")
    for w, d, _, _ in out:
        print(w, d["stats"])


if __name__ == "__main__":
    main()
