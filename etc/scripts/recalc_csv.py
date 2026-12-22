#!/usr/bin/env python3
"""Recalcule les CSV de métriques exportés avant la correction du centre du puits (commit 62166d1).

Avant cette correction, le centre du puits était supposé en (250, 250) px et la position des autres
planaires n'était pas transmise : x_mm, y_mm, distance à la paroi, distance à la nourriture et
interactions étaient faux. Ils sont recalculés ici à partir de cx_px / cy_px, avec le même code que
l'application. Distances parcourues, vitesses et mobilité sont recopiées telles quelles.

Les fichiers d'origine ne sont jamais modifiés. Aucune dépendance hors du dépôt (ni Django, ni Redis).

usage : python3 etc/scripts/recalc_csv.py DOSSIER --crop-radius 500 [--sortie DOSSIER] [--dry-run]

--crop-radius : MultiWell.crop_radius au moment de l'enregistrement (l'image fait 2R x 2R px).
Tous les fichiers « frame » d'un même puits doivent être présents, sinon le voisin est incomplet.
"""
import argparse
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "test_tube_scanner"))
from modules.planarian_metrics import EthoVisionMetrics, update_well_metrics  # noqa: E402

OLD_CENTER = 250.0
# <exp>_<puits>_planaire-<n>-<type>.csv (export en tâche) ou <exp>_<puits>-<n>_<type>.csv (page web)
NAMES = (re.compile(r"(?P<exp>.+)_(?P<well>[A-Z]\d+)_planaire-(?P<pid>\d+)-(?P<kind>frame|summary)\.csv"),
         re.compile(r"(?P<exp>.+)_(?P<well>[A-Z]\d+)-(?P<pid>\d+)_(?P<kind>frame|summary)\.csv"))
WALL = ("x_mm", "y_mm", "dist_to_wall_mm", "near_wall")
FOOD = ("dist_to_food_mm", "heading_to_food_deg", "approaching_food", "in_food_zone")
SOCIAL = ("nearest_neighbour_mm", "in_avoid_zone", "in_aggreg_zone")


class Skip(Exception):
    """Puits non recalculable : le message explique pourquoi."""


def read(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        return list(reader), reader.fieldnames or []


def seen(row):
    return row.get("detected") == "True"


def fit(px, mm):
    """Droite px = centre + échelle * mm (moindres carrés)."""
    n, mp, mm_ = len(px), sum(px) / len(px), sum(mm) / len(mm)
    var = sum((m - mm_) ** 2 for m in mm)
    if n < 2 or var < 1e-6:
        return None
    scale = sum((p - mp) * (m - mm_) for p, m in zip(px, mm)) / var
    return mp - scale * mm_, scale


def calibration(rows, args):
    """Retrouve échelle, rayon du puits et ancien centre dans les données."""
    fx = fit([float(r["cx_px"]) for r in rows], [float(r["x_mm"]) for r in rows])
    fy = fit([float(r["cy_px"]) for r in rows], [float(r["y_mm"]) for r in rows])
    if not fx or not fy:
        raise Skip("les vers n'ont pas assez bougé pour retrouver l'échelle")
    if abs(fx[1] - fy[1]) > 0.01 * fx[1]:
        raise Skip(f"échelles X et Y incohérentes ({fx[1]:.3f} / {fy[1]:.3f} px/mm)")
    radii = sorted(float(r["dist_to_wall_mm"]) + (float(r["x_mm"])**2 + float(r["y_mm"])**2) ** 0.5 for r in rows)
    if radii[-1] - radii[0] > 0.01:
        raise Skip("rayon du puits variable dans le fichier : plusieurs configurations mélangées ?")
    for r in rows:      # le seuil de paroi demandé explique-t-il l'ancienne colonne near_wall ?
        d = float(r["dist_to_wall_mm"])
        if abs(d - args.wall_dist) > 1e-3 and (d < args.wall_dist) != (r["near_wall"] == "1"):
            raise Skip(f"near_wall ne correspond pas à un seuil de {args.wall_dist} mm : préciser --wall-dist")
    return (fx[0], fy[0]), (fx[1] + fy[1]) / 2, radii[len(radii) // 2]


def frame_step(rows):
    """Durée d'une frame (s), et True si le fichier commence au début du puits."""
    pts = [(i, float(r["duration_moving_s"]) + float(r["duration_stopped_s"]))
           for i, r in enumerate(rows, 1) if seen(r)]
    if len(pts) < 2:
        return None, False
    (i0, s0), (i1, s1) = pts[0], pts[-1]
    dt = (s1 - s0) / (i1 - i0)
    return dt, abs(s1 - i1 * dt) <= max(0.01, 0.5 * dt)


def check_food(rows, radius, args):
    fx, fy = ((v - 0.5) * 2 * radius for v in (args.chemo_x, args.chemo_y))
    for r in rows:
        d = ((float(r["x_mm"]) - fx) ** 2 + (float(r["y_mm"]) - fy) ** 2) ** 0.5
        if abs(d - float(r["dist_to_food_mm"])) > 0.01:
            raise Skip("chimiotactisme actif, mais la nourriture n'est pas à la position donnée : "
                       "préciser --chemo-x et --chemo-y")
        zone = float(r["dist_to_food_mm"])
        if abs(zone - args.chemo_radius) > 1e-3 and (zone <= args.chemo_radius) != (r["in_food_zone"] == "1"):
            raise Skip(f"in_food_zone ne correspond pas à un rayon de {args.chemo_radius} mm : préciser --chemo-radius")


def recalc_well(files, args):
    """files : {pid: chemin frame}. Retourne ({pid: (lignes, colonnes)}, {pid: résumé}, notes)."""
    data = {pid: read(p) for pid, p in sorted(files.items())}
    det = [r for rows, _ in data.values() for r in rows if seen(r)]
    if not det:
        raise Skip("aucune détection")
    missing = [c for c in ("cx_px", "cy_px", *WALL, *SOCIAL, *FOOD) if c not in det[0]]
    if missing:
        raise Skip(f"colonnes absentes : {', '.join(missing)}")
    old, scale, radius = calibration(det, args)
    size = 2 * args.crop_radius
    if max(max(float(r["cx_px"]), float(r["cy_px"])) for r in det) > size:
        raise Skip(f"des positions sortent d'une image de {size}x{size} px : --crop-radius est faux")
    new = (args.crop_radius, args.crop_radius)
    if all(abs(o - n) < 1 for o, n in zip(old, new)) and (
            len(data) == 1 or any(float(r["nearest_neighbour_mm"]) for r in det)):
        raise Skip("déjà correct, rien à faire")
    if any(abs(o - OLD_CENTER) > 1 for o in old):
        raise Skip(f"ancien centre inattendu ({old[0]:.1f}, {old[1]:.1f}) au lieu de (250, 250)")

    notes = [f"{scale:.2f} px/mm, rayon {radius:.2f} mm, {len(data)} ver(s)"]
    if sorted(data) != list(range(len(data))):
        notes.append(f"ATTENTION : numéros {sorted(data)}, il manque un fichier ; voisin incomplet")
    elif len(data) == 1:
        notes.append("un seul fichier : interactions à zéro (normal seulement s'il n'y avait qu'un ver)")

    food = any(float(r["dist_to_food_mm"]) for r in det)
    if food:
        check_food(det, radius, args)
    beh = dict(thigmotaxis_wall_dist_mm=args.wall_dist, avoid_radius_mm=args.avoid_radius,
               aggreg_radius_mm=args.aggreg_radius, chemo_strength=float(food), chemo_x=args.chemo_x,
               chemo_y=args.chemo_y, chemo_radius_mm=args.chemo_radius)
    metrics, whole = {}, {}
    for pid, (rows, _) in data.items():
        dt, whole[pid] = frame_step(rows)
        metrics[pid] = EthoVisionMetrics(scale, 1 / dt if dt else 1.0, behaviour=beh)

    frames = defaultdict(list)          # frames communes aux planaires : même horodatage
    for pid, (rows, _) in data.items():
        for r in rows:
            frames[r["timestamp"]].append((pid, r))
    columns = WALL + SOCIAL + (FOOD if food else ())
    for ts in sorted(frames):
        # la vitesse ne sert qu'à dire si le ver bouge : l'état d'origine (colonne moving) est repris
        raw = [dict(planarian_id=pid, detected=True, timestamp=0.0, center_px=new, cx=float(r["cx_px"]),
                    cy=float(r["cy_px"]), speed_px_s=1e6 if r["moving"] == "1" else 0.0)
               if seen(r) else dict(planarian_id=pid, detected=False, timestamp=0.0) for pid, r in frames[ts]]
        for (_, r), (_, rec) in zip(frames[ts], update_well_metrics(metrics, raw, radius)):
            if seen(r):
                r.update({c: rec[c] for c in columns})

    out = sum(float(r["dist_to_wall_mm"]) < -1 for r in det)
    if out > 0.02 * len(det):
        notes.append(f"ATTENTION : {100 * out / len(det):.0f} % des positions à plus de 1 mm hors du puits ; "
                     "vérifier --crop-radius")
    keep = ("thigmotaxis_", "social_") + (("chemo_",) if food else ())
    summaries = {pid: ({k: v for k, v in m.summary().items() if k.startswith(keep)}, m.frame_count)
                 for pid, m in metrics.items() if whole[pid]}
    return data, summaries, notes


def write(path, rows, fields, args):
    if args.dry_run:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fields)
        w.writeheader()
        w.writerows(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("dossier", type=Path)
    p.add_argument("--crop-radius", type=int, required=True, help="rayon de recadrage en px (image 2R x 2R)")
    p.add_argument("--sortie", type=Path, help="défaut : DOSSIER/recalcule")
    p.add_argument("--dry-run", action="store_true", help="analyse sans rien écrire")
    p.add_argument("--force", action="store_true", help="remplace des fichiers déjà recalculés")
    g = p.add_argument_group("paramètres de l'expérience, si différents des valeurs par défaut (mm, ou 0-1)")
    for name, val in (("wall-dist", 1.0), ("avoid-radius", 3.0), ("aggreg-radius", 6.0),
                      ("chemo-x", 0.5), ("chemo-y", 0.5), ("chemo-radius", 2.0)):
        g.add_argument(f"--{name}", type=float, default=val, help=f"défaut {val}")
    args = p.parse_args()
    out = args.sortie or args.dossier / "recalcule"
    if not args.dossier.is_dir():
        p.error(f"dossier introuvable : {args.dossier}")
    if out.resolve() == args.dossier.resolve():
        p.error("le dossier de sortie doit être différent du dossier d'origine")

    wells = defaultdict(lambda: {"frame": defaultdict(list), "summary": defaultdict(list)})
    for path in sorted(args.dossier.glob("*.csv")):
        m = next(filter(None, (rx.fullmatch(path.name) for rx in NAMES)), None)
        if m:
            wells[m["exp"], m["well"]][m["kind"]][int(m["pid"])].append(path)
    if not wells:
        p.error("aucun CSV de métriques reconnu dans ce dossier")

    done = skipped = 0
    for (exp, well), kinds in sorted(wells.items()):
        try:
            if any(len(v) > 1 for k in kinds.values() for v in k.values()):
                raise Skip("même ver présent sous deux noms de fichier : n'en garder qu'un")
            if not kinds["frame"]:
                raise Skip("résumé seul : le fichier « frame » est indispensable")
            files = {pid: v[0] for pid, v in kinds["frame"].items()}
            data, summaries, notes = recalc_well(files, args)
            pending = [(out / files[pid].name, rows, fields) for pid, (rows, fields) in data.items()]
            for pid, (path,) in sorted(kinds["summary"].items()):
                rows, fields = read(path)
                if pid not in summaries or len(rows) != 1 or int(rows[0]["total_frames"]) != summaries[pid][1]:
                    notes.append(f"résumé du ver {pid} NON recalculé : il ne couvre pas les mêmes frames")
                    continue
                rows[0].update(summaries[pid][0])
                pending.append((out / path.name, rows, fields))
            for path, *_ in pending:
                if path.exists() and not args.force:
                    raise Skip(f"{path} existe déjà (--force pour le remplacer)")
            for path, rows, fields in pending:
                write(path, rows, fields, args)
            done += 1
            print(f"OK      {exp} {well} : " + "\n        ".join(notes))
        except Skip as e:
            skipped += 1
            print(f"IGNORÉ  {exp} {well} : {e}")
        except (KeyError, ValueError, TypeError) as e:
            skipped += 1
            print(f"IGNORÉ  {exp} {well} : fichier illisible ou incomplet ({type(e).__name__}: {e})")
    print(f"\n{done} puits recalculé(s), {skipped} ignoré(s)." +
          (" Rien n'a été écrit (--dry-run)." if args.dry_run else f" Résultats : {out}" if done else ""))
    return 1 if skipped else 0


if __name__ == "__main__":
    sys.exit(main())
