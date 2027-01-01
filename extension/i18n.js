let LANG = chrome.i18n.getUILanguage().startsWith("es") ? "es" : "en";
const T = (es, en) => LANG === "es" ? es : en;
const pickLang = v => { if (v && v !== "auto") LANG = v; };
const ready = chrome.storage.local.get({ lang: "auto" }).then(s => pickLang(s.lang));
chrome.storage.onChanged.addListener(c => c.lang && pickLang(c.lang.newValue));
// Mensajes que llegan del servidor en español
const SERVER = { "cortando": "trimming", "procesando": "processing", "Falta yt-dlp": "yt-dlp is missing", "Falta ffmpeg": "ffmpeg is missing",
  "Espera a que termine la cola": "Wait for the queue to finish", "Tiempos de corte no validos": "Invalid trim times",
  "URL no valida": "Invalid URL", "Formato no valido": "Invalid format", "yt-dlp fallo": "yt-dlp failed", "SHA-256 incorrecto: no se instala": "Wrong SHA-256: not installed" };
const tr = s => LANG === "es" ? s : SERVER[s] || s;
