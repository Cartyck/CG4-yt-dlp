importScripts("i18n.js");
let port, waiting = [];
function start() {
  return new Promise(done => {
    if (!port) {
      port = chrome.runtime.connectNative("com.local.ytdl");  // mantiene vivo el servidor
      port.onMessage.addListener(r => waiting.splice(0).forEach(f => f(r.error ? { e: r.error } : { d: {} })));
      port.onDisconnect.addListener(() => {
        const e = T("No se pudo iniciar: ", "Could not start: ") + (chrome.runtime.lastError?.message || "INSTALAR.bat");
        port = null;
        waiting.splice(0).forEach(f => f({ e }));
      });
    }
    waiting.push(done);
    port.postMessage({});
  });
}
const post = m => fetch("http://127.0.0.1:8765" + m.path, { method: "POST", headers: { "X-Ytdl": "1" }, body: JSON.stringify(m.body) });
chrome.runtime.onStartup.addListener(() => {});
start();
chrome.runtime.onMessage.addListener((m, sender, reply) => {
  if (m.path === "/start") { start().then(reply); return true; }
  post(m).catch(() => new Promise(r => setTimeout(r, 1500)).then(() => post(m)))
    .then(async r => { const d = await r.json(); reply(r.ok ? { d } : { e: d.error }); })
    .catch(() => reply({ e: "offline", off: true }));
  return true;
});
