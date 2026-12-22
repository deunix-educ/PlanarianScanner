{
const ROOT = new URL("../", document.currentScript.src);   // racine du site : la page anglaise est dans en/
const EN = document.documentElement.lang === "en";
const T = EN ? { well: "Well", play: "Play", pause: "Pause", light: "lighting", arm: "CNC arm" }
    : { well: "Puits", play: "Lecture", pause: "Pause", light: "éclairage", arm: "Bras CNC" };
const $ = (id) => document.getElementById(id);
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const num = (n, d = 0) => n.toLocaleString(EN ? "en-GB" : "fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d });

// ---------------------------------------------------------------- plaque filmée + tracés
async function plate() {
    const data = await (await fetch(new URL("data/plate.json", ROOT))).json();
    const video = $("plate-video"), svg = $("overlay"), names = Object.keys(data.wells);
    const TAIL = 25, JUMP = 60;          // longueur du tracé (images) ; saut = changement de ver, on coupe
    const traces = svgEl("g", {}, svg), hits = {};
    for (const n of names) {
        const [cx, cy] = data.wells[n].center;
        const c = hits[n] = svgEl("circle", { cx, cy, r: data.radius, class: "well-hit", tabindex: 0, role: "button", "aria-label": `${T.well} ${n}` }, svg);
        svgEl("text", { x: cx, y: cy + 9, class: "well-tag" }, svg).textContent = n;
        c.addEventListener("click", () => select(n));
        c.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(n); } });
    }
    const bars = (id, key, d) => {
        const max = Math.max(...names.map(n => data.wells[n].stats[key]));
        $(id).innerHTML = names.map(n => {
            const v = data.wells[n].stats[key];
            return `<div class="bar" data-w="${n}"><span>${n}</span><i style="width:${100 * v / max}%"></i><b>${num(v, d)}</b></div>`;
        }).join("");
    };
    bars("c-speed", "speed", 2); bars("c-wall", "wall", 0);

    function select(n) {
        const s = data.wells[n].stats;
        $("w-name").textContent = n; $("w-speed").textContent = num(s.speed, 2);
        $("w-wall").textContent = num(s.wall); $("w-det").textContent = num(s.detections); $("w-min").textContent = num(s.minutes);
        for (const k of names) { hits[k].classList.toggle("on", k === n); hits[k].setAttribute("aria-pressed", k === n); }
        document.querySelectorAll(".bar").forEach(b => b.classList.toggle("on", b.dataset.w === n));
    }
    let shown = -1;
    function draw(t) {
        const f = Math.floor(t * data.clipFps + 0.01);
        if (f === shown) return;
        shown = f;
        let lines = "", dots = "";
        for (const n of names) {
            const clip = data.wells[n].clip, seg = {};
            for (let k = Math.max(0, f - TAIL); k <= Math.min(f, clip.length - 1); k++)
                for (const [id, x, y] of clip[k]) {
                    const s = seg[id] ??= [], p = s[s.length - 1];
                    if (p && Math.hypot(p[0] - x, p[1] - y) > JUMP) s.length = 0;
                    s.push([x, y]);
                }
            for (const s of Object.values(seg)) if (s.length > 1) lines += `<polyline class="trace" points="${s.join(" ")}"/>`;
            for (const [, x, y] of clip[f] || []) dots += `<circle class="dot" cx="${x}" cy="${y}" r="9"/>`;
        }
        traces.innerHTML = lines + dots;
    }
    // mediaTime = image réellement affichée (currentTime peut être en avance sur l'écran)
    const loop = video.requestVideoFrameCallback
        ? (now, m) => { if (m) draw(m.mediaTime); video.requestVideoFrameCallback(loop); }
        : () => { draw(video.currentTime); requestAnimationFrame(loop); };
    const sync = () => { $("play").textContent = video.paused ? T.play : T.pause; };
    video.addEventListener("play", sync); video.addEventListener("pause", sync);
    $("play").addEventListener("click", () => video.paused ? video.play() : video.pause());
    select("B2");
    if (calm) video.currentTime = 6; else video.play().catch(sync);
    sync(); loop();
}
plate().catch(() => { document.querySelector(".panel").hidden = true; });

// ---------------------------------------------------------------- extraits de l'application
const CLIPS = EN ? {
    calibrer: "Automatic calibration: the application outlines the well, then moves the arm to centre it. Played 2 times faster.",
    balayer: "Scanning a plate: the camera moves from one well to the next and records each one. Played 8 times faster.",
    images: "Image manager: every view of a well, in an adjustable grid. Real speed.",
    rejouer: "Replay: a well’s recording plays back like a video. Real speed.",
} : {
    calibrer: "Calibration automatique : l’application entoure le puits, puis déplace le bras pour le centrer. Accéléré 2 fois.",
    balayer: "Balayage d’une plaque : la caméra passe d’un puits au suivant et enregistre chacun. Accéléré 8 fois.",
    images: "Gestionnaire d’images : toutes les vues d’un puits, avec une grille réglable. Vitesse réelle.",
    rejouer: "Rediffusion : l’enregistrement d’un puits se relit comme une vidéo. Vitesse réelle.",
};
const app = $("app-video"), tabs = document.querySelectorAll("[data-clip]");
tabs.forEach(b => b.addEventListener("click", () => {
    const n = b.dataset.clip;
    tabs.forEach(t => t.setAttribute("aria-pressed", t === b));
    $("app-text").textContent = CLIPS[n];
    app.poster = new URL(`media/app-${n}.jpg`, ROOT); app.src = new URL(`media/app-${n}.mp4`, ROOT);
    if (!calm) app.play().catch(() => {});
}));

// ---------------------------------------------------------------- bras CNC (composant de l'application)
const plates = [["HD", 25, 25], ["HG", 160, 25], ["BD", 25, 120], ["BG", 160, 120]].map(([position, x0, y0]) => ({
    position, diameter: 16,
    wells: ["D", "C", "B", "A"].flatMap((row, r) => Array.from({ length: 6 }, (_, c) => ({
        name: row + (c + 1), x: x0 + c * 19.3, y: y0 + r * 19.3, order: r * 6 + (r % 2 ? 5 - c : c) }))),
}));
const cnc = new CncView($("cnc"), { bed: { x: 350, y: 250 }, plates }, { zoom: false });
// cnc_view.js est une copie de l'application : ses libellés sont traduits ici
$("cnc").querySelector(".light-label").textContent = T.light;
$("cnc").querySelector(".cnc-svg").setAttribute("aria-label", T.arm);
let cur = 0, step = 0, seen = false;
const go = (ms) => {
    const w = plates[cur].wells.find(q => q.order === step);
    ms ? cnc.moveTo(w.x, w.y, ms) : cnc.setPosition(w.x, w.y);
};
const next = () => { cur = (cur + 1) % plates.length; step = 0; cnc.setActivePlate(plates[cur].position); };
cnc.setActivePlate("HD"); go(0);
$("cnc-next").addEventListener("click", () => { next(); go(calm ? 0 : 700); });
const watch = new IntersectionObserver(([e]) => { seen = e.isIntersecting; });
watch.observe($("cnc"));
if (!calm) setInterval(() => { if (!seen || document.hidden) return; if (++step > 23) next(); go(550); }, 1100);
}
