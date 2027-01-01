let last, box;
const videoUrl = () => {
  const v = location.pathname === "/watch" && new URLSearchParams(location.search).get("v");
  return v ? "https://www.youtube.com/watch?v=" + v : null;
};
setInterval(async () => {
  if (!chrome.runtime?.id) return;
  const url = videoUrl();
  if (url !== last) {
    last = url; box?.remove();
    if (url && (await chrome.storage.local.get({ auto: true })).auto) api("/info", { url }).catch(() => {});
  }
  const owner = document.querySelector("ytd-watch-metadata #owner");
  if (url && owner && !owner.querySelector("#ytdl-btn")) {
    owner.append(el("button", { id: "ytdl-btn", textContent: T("⬇ Descargar", "⬇ Download"), onclick: e => {
      if (box?.isConnected) return box.remove();
      box = el("div", { id: "ytdl-box" });
      const r = e.target.getBoundingClientRect();
      box.style.top = r.bottom + scrollY + 8 + "px";
      box.style.left = Math.max(8, Math.min(r.left, document.documentElement.clientWidth - 372)) + scrollX + "px";
      document.body.append(box);
      e.stopPropagation();
      panel(box, videoUrl());
    } }));
  }
}, 1000);

document.addEventListener("pointerdown", e => {
  const path = e.composedPath();
  if (box?.isConnected && !path.includes(box) && !path.some(n => n.id === "ytdl-btn")) box.remove();
}, true);

setInterval(async () => {
  const btn = document.querySelector("#ytdl-btn"), url = videoUrl();
  if (!btn || !url || document.hidden || !chrome.runtime?.id) return;
  const mine = (await api("/jobs").catch(() => [])).filter(j => j.url === url);
  const job = mine.find(j => j.state === "run") || mine.find(j => j.state === "wait") || mine.at(-1);
  let [state, text] = ["", T("⬇ Descargar", "⬇ Download")];
  if (job?.state === "run") [state, text] = ["cortando", "procesando"].includes(job.progress) ? ["proc", "✂ " + tr(job.progress)] : ["down", "⬇ " + job.progress];
  else if (job?.state === "wait") [state, text] = ["down", T("En cola", "Queued")];
  else if (job?.state === "ok") [state, text] = ["ok", T("✔ Descargado", "✔ Downloaded")];
  else if (job?.state === "error") [state, text] = ["err", "✖ Error"];
  if (btn.className !== state) btn.className = state;
  if (btn.textContent !== text) btn.textContent = text;
  btn.title = job?.error || "";
}, 1000);
