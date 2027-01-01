// Panel de descarga compartido por la ventana de la extension y por YouTube
async function api(path, body = {}) {
  const r = await chrome.runtime.sendMessage({ path, body });
  if (r.e) throw Object.assign(new Error(r.off ? T("No puedo conectar con el servidor.", "Cannot connect to the server.") : tr(r.e)), { off: r.off });
  return r.d;
}
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
const mb = b => b ? ` - ${(b / 1048576).toFixed(1)} MB` : "";
const secs = t => {
  const n = t.trim() ? t.trim().split(":").reduce((a, p) => a * 60 + Number(p.replace(",", ".")), 0) : 0;
  if (!Number.isFinite(n) || n < 0) throw new Error(T("Tiempo no válido: ", "Invalid time: ") + t);
  return n;
};
const clock = s => {
  s = Math.floor(s);
  const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, two = n => String(n).padStart(2, "0");
  return h ? `${h}:${two(m)}:${two(s % 60)}` : `${m}:${two(s % 60)}`;
};
function timeBox(value) {
  const i = el("input", { value: clock(value), inputMode: "numeric", onfocus: () => i.select() });
  i.oninput = () => {  // los dos puntos se ponen solos: 130 -> 1:30
    const d = i.value.replace(/\D/g, "").replace(/^0+/, "").padStart(3, "0");
    i.value = (d.length > 4 ? d.slice(0, -4) + ":" + d.slice(-4, -2) : String(Number(d.slice(0, -2)))) + ":" + d.slice(-2);
  };
  return i;
}
function checks(title, items) {
  const boxes = items.map(([text, value]) => ({ value, input: el("input", { type: "checkbox" }), text }));
  const node = el("details", {}, el("summary", { textContent: `${title} (${items.length})` }),
    ...boxes.map(b => el("label", { className: "chk" }, b.input, " " + b.text)));
  node.hidden = !items.length;
  return { node, chosen: () => boxes.filter(b => b.input.checked).map(b => b.value) };
}
// Fila de botones en la que solo uno queda marcado
function choice(className, items, onpick) {
  const node = el("div", { className });
  const select = i => {
    [...node.children].forEach((b, n) => b.setAttribute("aria-pressed", n === i));
    onpick(items[i].value);
  };
  node.append(...items.map((it, i) => el("button", { type: "button", onclick: () => select(i) },
    it.text, ...(it.note ? [el("small", {}, it.note)] : []))));
  if (items.length) select(0);
  return node;
}
async function panel(root, url) {
  root.replaceChildren(el("div", { className: "ytdl-loading" }, T("Analizando el vídeo…", "Analyzing the video…")));
  try {
    const d = await api("/info", { url });
    const name = l => { try { return new Intl.DisplayNames(LANG, { type: "language" }).of(l.replace("-orig", "")); } catch { return l; } };
    const size = b => mb(b).replace(" - ", "");
    const options = {
      video: d.qualities.map(q => ({ text: `${q.res}p`, note: [`${Math.round(q.fps || 0)} FPS`, size(q.size)].filter(Boolean).join(", "), value: { kind: "video", res: q.res } })),
      audio: [{ text: T("Alta calidad", "High quality"), note: size(d.audio), value: { kind: "audio" } }],
      subs: d.subs.map(l => ({ text: name(l), note: l, value: { kind: "subs", lang: l } })),
    };
    const FORMATS = { video: ["mp4", "mkv", "webm"], audio: ["mp3", "m4a", "opus", "wav"], subs: ["srt", "vtt", "ass"] };
    const voices = checks(T("Pistas de voz", "Audio tracks"), d.voices.length > 1 ? d.voices.map(v => [`${name(v.lang)} ${/dubbed-auto/i.test(v.note) ? T("(IA)", "(AI)") : /original/i.test(v.note) ? "(original)" : ""}`, v]) : []);
    const subs = checks(T("Subtítulos dentro del vídeo", "Subtitles inside the video"), d.tracks.map(t => [name(t.code) + (t.auto ? T(" (automáticos)", " (auto)") : ""), t]));
    const start = timeBox(0), end = timeBox(d.duration || 0);
    const msg = el("div", { className: "ytdl-msg" }), go = el("button", { className: "primary" });
    const list = el("div"), formatRow = el("div");
    let picked, format;
    const kinds = [["video", T("Vídeo", "Video")], ["audio", "Audio"], ["subs", T("Subtítulos", "Subtitles")]].filter(([k]) => options[k].length);
    const tabs = choice("ytdl-row", kinds.map(([value, text]) => ({ value, text })), kind => {
      voices.node.hidden = kind !== "video" || d.voices.length < 2;
      subs.node.hidden = kind !== "video" || !d.tracks.length;
      list.replaceChildren(choice("ytdl-grid", options[kind], v => picked = v));
      formatRow.replaceChildren(choice("ytdl-row", FORMATS[kind].map(f => ({ text: f.toUpperCase(), value: f })), f => format = f));
      go.textContent = T("⬇ Descargar ", "⬇ Download ") + { video: T("vídeo", "video"), audio: "audio", subs: T("subtítulos", "subtitles") }[kind];
    });
    go.onclick = async () => {
      const say = (text, bad) => { msg.textContent = text; msg.className = "ytdl-msg" + (bad ? " bad" : ""); };
      go.disabled = true;
      try {
        const q = { url, title: d.title, ...picked, format, start: secs(start.value), end: secs(end.value) };
        if (q.end && q.end <= q.start) throw new Error(T("El fin debe ser posterior al inicio", "End must be after start"));
        if (d.duration && q.end >= Math.floor(d.duration)) q.end = 0;  // hasta el final: no recortar
        if (q.kind === "video") {
          q.audios = voices.chosen().map(v => q.format === "webm" ? v.opus || v.m4a : v.m4a || v.opus);
          q.subs = subs.chosen().map(t => t.code);
          q.autosubs = subs.chosen().some(t => t.auto);
        }
        await api("/download", q);
        say(T("✔ Añadido a la cola", "✔ Added to the queue"));
      } catch (e) { say(e.message, true); }
      go.disabled = false;
    };
    const trim = el("details", {}, el("summary", { textContent: T("✂ Recortar", "✂ Trim") }),
      el("div", { className: "ytdl-row" }, el("label", {}, T("Desde", "From"), start), el("label", {}, T("Hasta", "To"), end)));
    root.replaceChildren(el("div", { className: "ytdl-panel" }, el("div", { className: "ytdl-title" }, d.title),
      tabs, list, formatRow, voices.node, subs.node, trim, go, msg));
  } catch (e) {
    root.replaceChildren(el("div", { className: "ytdl-panel" }, el("div", { className: "ytdl-msg bad" }, e.message),
      el("button", { textContent: T("↻ Reintentar", "↻ Retry"), onclick: () => panel(root, url) })));
  }
}
