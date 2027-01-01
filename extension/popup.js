const $ = id => document.getElementById(id);
const say = (text, bad = false) => { $("msg").textContent = text; $("msg").className = "ytdl-msg" + (bad ? " bad" : ""); };
const fail = e => say(e.message, true);
const STATES = () => ({ wait: T("En cola", "Queued"), run: T("Descargando", "Downloading"), ok: T("✔ Guardado", "✔ Saved"), error: "✖ Error", cancel: T("Cancelado", "Cancelled") });
let online = null, ignoreUntil = 0, shown = "";

function setOnline(on, title = T("El servidor está apagado", "The server is off"), text = T("Enciéndelo para poder descargar.", "Turn it on to download.")) {
  if (on === online) return;
  online = on;
  $("online").hidden = !on; $("offline").hidden = on;
  $("status").textContent = on ? T("Servidor encendido", "Server on") : T("Servidor apagado", "Server off");
  $("status").className = on ? "on" : "off";
  $("offTitle").textContent = title; $("offText").textContent = text;
  say("");
  if (on) load().catch(fail);
}

function renderQueue(list) {
  const key = JSON.stringify(list);
  if (key === shown) return;  // no redibujar sin cambios: se perderían clics
  shown = key;
  $("clear").hidden = !list.some(j => j.state !== "run" && j.state !== "wait");
  if (!list.length) return $("queue").replaceChildren(el("div", { className: "ytdl-muted" }, T("Todavía no hay descargas.", "No downloads yet.")));
  $("queue").replaceChildren(...[...list].reverse().map(j => {
    const info = j.state === "run" ? j.progress : j.file || j.error || "";
    const row = el("div", { className: "head" }, el("span", { className: "state" }, `${STATES()[j.state]} ${tr(info)}`));
    if (j.state === "wait" || j.state === "run") row.append(el("button", { className: "small", textContent: T("Cancelar", "Cancel"), onclick: () => api("/cancel", { job: j.id }).catch(fail) }));
    const d = el("div", { className: "job " + j.state }, j.name, row);
    const pct = j.state === "run" && /([\d.]+)\s*%/.exec(j.progress);
    if (pct) d.append(el("progress", { max: 100, value: Number(pct[1]) }));
    return d;
  }));
}

async function refresh() {
  try {
    const list = await api("/jobs");
    if (Date.now() > ignoreUntil) { setOnline(true); renderQueue(list); }
  } catch (e) {
    if (e.off) setOnline(false); else fail(e);
  }
  setTimeout(refresh, 1000);
}

async function version() {
  const v = await api("/version");
  const old = v.local && v.latest && v.latest !== v.local;
  $("ver").textContent = (v.local ? `yt-dlp ${v.local}` + (old ? T(", disponible ", ", available ") + v.latest : v.latest ? T(", al día", ", up to date") : "") : T("Falta yt-dlp.exe", "yt-dlp.exe is missing"))
    + (v.ffmpeg ? "" : T(". Faltan ffmpeg.exe o ffprobe.exe", ". ffmpeg.exe or ffprobe.exe missing"));
  $("install").hidden = !!v.local && !old;
  $("install").textContent = v.local ? T("Actualizar a ", "Update to ") + v.latest : T("Descargar yt-dlp.exe", "Download yt-dlp.exe");
}

// Se ejecuta cada vez que el servidor pasa a estar encendido
async function load() {
  const c = await api("/config");
  $("parallel").value = c.parallel; $("downloads").value = c.downloads;
  version().catch(fail);
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (/^https?:/.test(tab?.url)) panel($("panel"), tab.url.includes("youtube.com/watch") ? "https://www.youtube.com/watch?v=" + new URL(tab.url).searchParams.get("v") : tab.url);
  else $("panel").replaceChildren(el("div", { className: "ytdl-muted" }, T("Abre la página de un vídeo para descargarlo.", "Open a video page to download it.")));
}

$("install").onclick = async () => {
  $("install").disabled = true; say(T("Descargando yt-dlp…", "Downloading yt-dlp…"));
  try { await api("/install"); await version(); say(T("yt-dlp instalado. Vuelve a abrir esta ventana.", "yt-dlp installed. Reopen this window.")); } catch (e) { fail(e); }
  $("install").disabled = false;
};
$("start").onclick = async () => {
  $("start").disabled = true; $("start").textContent = T("Encendiendo…", "Starting…"); say("");
  try { ignoreUntil = 0; await api("/start"); }
  catch (e) { fail(e); }
  $("start").disabled = false; $("start").textContent = T("Encender servidor", "Start server");
};
$("stop").onclick = async () => {
  $("stop").disabled = true; $("stop").textContent = T("Apagando…", "Stopping…");
  ignoreUntil = Date.now() + 4000;  // el servidor puede tardar un momento en cerrarse
  try {
    await api("/shutdown").catch(e => { if (!e.off) throw e; });
    setOnline(false, T("✔ Servidor apagado", "✔ Server off"), T("Se ha apagado correctamente. Ya puedes cerrar esta ventana.", "It was shut down correctly. You can close this window."));
  } catch (e) { ignoreUntil = 0; fail(e); }
  $("stop").disabled = false; $("stop").textContent = T("⏻ Apagar servidor", "⏻ Stop server");
};
$("open").onclick = () => api("/open").catch(fail);
$("clear").onclick = () => api("/clear").catch(fail);
$("save").onclick = async () => {
  try {
    await api("/config", { parallel: $("parallel").value, downloads: $("downloads").value });
    await chrome.storage.local.set({ auto: $("auto").checked });
    say(T("✔ Opciones guardadas", "✔ Options saved"));
  } catch (e) { fail(e); }
};
$("lang").onchange = async () => { await chrome.storage.local.set({ lang: $("lang").value }); location.reload(); };
(async () => {
  await ready;
  $("lang").value = (await chrome.storage.local.get({ lang: "auto" })).lang;
  document.documentElement.lang = LANG;
  if (LANG === "en") document.querySelectorAll("[data-en]").forEach(n => {
    const t = [...n.childNodes].find(c => c.nodeType === 3 && c.textContent.trim());
    if (t) t.textContent = n.dataset.en; else n.prepend(n.dataset.en);
  });
  $("auto").checked = (await chrome.storage.local.get({ auto: true })).auto;
  refresh();
})();
