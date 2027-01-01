import hashlib, json, os, re, shutil, signal, subprocess, threading, time, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
import smartcut

HERE = Path(__file__).resolve().parent
CFG_FILE = HERE / "config.json"
CFG = {"port": 8765, "downloads": "M:\\"}
if CFG_FILE.is_file():
    CFG.update(json.loads(CFG_FILE.read_text(encoding="utf-8-sig")))
CFG.setdefault("parallel", 2)
JOBS, PROCS, CACHE, LOCKS, TL = {}, {}, {}, {}, threading.local()
PINGS = 0  # latidos de los navegadores abiertos
SLOTS = threading.Semaphore(3)  # analisis simultaneos
REL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/"

def find(key):
    p = CFG.get(key) or key + ".exe"
    return str(HERE / p) if (HERE / p).is_file() else shutil.which(p)

def tool(key):
    if not find(key):
        raise RuntimeError(f"Falta {key}")
    return find(key)

def ytdlp(*args):
    return [tool("yt-dlp"), "--ignore-config", "--js-runtimes", "node", "--no-playlist", "--encoding", "utf-8",
            "--ffmpeg-location", str(Path(tool("ffmpeg")).parent), *args]

def run(cmd, timeout=90):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[-600:])
    return r.stdout

def analyze(url):
    d = json.loads(run(ytdlp("-J", "--", url)))
    size = lambda f: f.get("filesize") or f.get("filesize_approx") or 0
    fm = d.get("formats", [])
    audio = max([size(f) for f in fm if f.get("vcodec") == "none"], default=0)
    q = {}
    for f in sorted(fm, key=lambda f: (str(f.get("vcodec")).startswith("avc1"), f.get("tbr") or 0)):
        if f.get("width") and f.get("height") and f.get("vcodec") != "none":
            q[min(f["width"], f["height"])] = {"w": f["width"], "h": f["height"], "fps": f.get("fps"),
                                             "size": size(f) + audio if size(f) else 0}
    voices = {}
    for f in sorted(fm, key=lambda f: f.get("tbr") or 0):
        if f.get("vcodec") == "none" and f.get("acodec") not in (None, "none") and f.get("language"):
            v = voices.setdefault(f["language"], {"lang": f["language"], "note": f.get("format_note") or ""})
            v["m4a" if f.get("ext") == "m4a" else "opus"] = f["format_id"]
    manual = [k for k in d.get("subtitles", {}) if k != "live_chat"]
    autos = d.get("automatic_captions", {})
    auto = [k for k in dict.fromkeys([f"{d.get('language')}-orig", d.get("language"), "es", "en"]) if k in autos and k not in manual]
    return {"title": d.get("title"), "audio": audio, "duration": d.get("duration") or 0, "voices": list(voices.values()),
            "tracks": [{"code": k, "auto": False} for k in manual] + [{"code": k, "auto": True} for k in auto],
            "qualities": [dict(q[k], res=k) for k in sorted(q, reverse=True)],
            "subs": sorted(set(d.get("subtitles", {})) | {d.get("language") or "es", "es", "en"})}

def info(url):
    with LOCKS.setdefault(url, threading.Lock()):  # una sola consulta por video
        t, data = CACHE.get(url, (0, None))
        if time.time() - t > 1800:
            with SLOTS:
                data = analyze(url)
            CACHE[url] = (time.time(), data)
        return data

def version():
    local = run([tool("yt-dlp"), "--ignore-config", "--version"]).strip() if find("yt-dlp") else None
    t, latest = CACHE.get("ver", (0, None))
    if time.time() - t > 3600:
        try:
            with urllib.request.urlopen("https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest", timeout=8) as r:
                latest = json.load(r)["tag_name"]
            CACHE["ver"] = (time.time(), latest)
        except OSError:
            latest = None
    return {"local": local, "latest": latest, "ffmpeg": bool(find("ffmpeg") and find("ffprobe"))}

def busy():
    return any(j["state"] in ("wait", "run") for j in list(JOBS.values()))

def install():
    if busy():
        raise RuntimeError("Espera a que termine la cola")
    get = lambda n: urllib.request.urlopen(REL + n, timeout=60).read()
    data = get("yt-dlp.exe")
    good = [l.split()[0] for l in get("SHA2-256SUMS").decode().splitlines() if l.split()[-1:] == ["yt-dlp.exe"]]
    if hashlib.sha256(data).hexdigest() not in good:
        raise RuntimeError("SHA-256 incorrecto: no se instala")
    dest = Path(find("yt-dlp") or HERE / "yt-dlp.exe")
    tmp = dest.with_suffix(".new")
    tmp.write_bytes(data)
    tmp.replace(dest)

def kill(p):
    if p and p.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        else:
            p.kill()

def track(p):
    PROCS[TL.jid] = p
    if JOBS[TL.jid]["state"] == "cancel":
        kill(p)

smartcut.HOOK = track

def download(jid, q):
    TL.jid, job = jid, JOBS[jid]
    out = Path(CFG["downloads"])
    tmp = out / ".tmp" / jid
    try:
        kind, fmt = q["kind"], q["format"]
        start, end = float(q.get("start") or 0), float(q.get("end") or 0)
        res, lang = int(q.get("res") or 1080), "".join(c for c in q.get("lang", "es") if c.isalnum() or c == "-")
        tag = {"video": f"{res}p", "audio": "audio", "subs": lang}[kind]
        if start or end:
            tag += f" {start:g}-{end:g}"
        ids = [i for i in q.get("audios", []) if re.fullmatch(r"[\w.-]+", i)]
        langs = [l for l in q.get("subs", []) if re.fullmatch(r"[\w-]+", l)]
        if ids or langs:
            tag += " pistas-" + hashlib.sha256(json.dumps([ids, langs, fmt]).encode()).hexdigest()[:4]
        tmp.mkdir(parents=True, exist_ok=True)
        args = ["-P", str(out), "-P", f"temp:{tmp}", "-o", f"%(title).100B [%(id)s] {tag}.%(ext)s",
                "--windows-filenames", "--newline", "--progress", "--progress-template",
                "download:PCT %(progress._percent_str)s", "--print", "after_move:FILE %(filepath)s", "--no-simulate"]
        if kind == "video" and fmt in ("mp4", "mkv", "webm"):
            codec = "vcodec:vp9,acodec:opus" if fmt == "webm" else "vcodec:h264,acodec:aac"
            args += ["-f", "bv*+ba/b", "-S", f"res:{res},{codec}", "--merge-output-format", fmt, "--remux-video", fmt]
            if ids:
                args += ["-f", "bv+" + "+".join(ids), "--audio-multistreams"]
            if langs:
                args += ["--embed-subs", "--sub-langs", ",".join(langs), "--compat-options", "no-keep-subs"]
                if q.get("autosubs"):
                    args += ["--write-auto-subs"]
        elif kind == "audio" and fmt in ("mp3", "m4a", "opus", "wav"):
            args += ["-f", "ba/b", "-x", "--audio-format", fmt, "--audio-quality", "0"]
        elif kind == "subs" and fmt in ("srt", "vtt", "ass"):
            args += ["--skip-download", "--write-subs", "--write-auto-subs", "--sub-langs", lang, "--convert-subs", fmt]
        else:
            raise ValueError("Formato no valido")
        p = subprocess.Popen(ytdlp(*args, "--", q["url"]), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding="utf-8", errors="replace")
        track(p)
        file, errors = None, []
        for line in p.stdout:
            if line.startswith("PCT "): job["progress"] = line[4:].strip()
            elif line.startswith(("[Merger]", "[ExtractAudio]", "[VideoRemuxer]", "[EmbedSubtitle]", "[SubtitlesConvertor]")):
                job["progress"] = "procesando"
            elif line.startswith("FILE "): file = line[5:].strip()
            elif line.startswith("ERROR"): errors.append(line.strip())
        if p.wait() or (kind != "subs" and not file):
            raise RuntimeError("\n".join(errors) or "yt-dlp fallo")
        if kind != "subs" and (start or end):
            job["progress"] = "cortando"
            source, file = file, smartcut.smart_cut(tool("ffmpeg"), tool("ffprobe"), file, start, end)
            Path(source).unlink()
        if job["state"] != "cancel":
            job.update(state="ok", file=file or str(out))
    except Exception as e:
        if job["state"] != "cancel":
            job.update(state="error", error=str(e))
    finally:
        PROCS.pop(jid, None)
        shutil.rmtree(tmp, ignore_errors=True)

def dispatcher():
    active = []
    while True:
        active = [t for t in active if t.is_alive()]
        for jid, job in list(JOBS.items()):
            if len(active) < CFG["parallel"] and job["state"] == "wait":
                job["state"] = "run"
                active.append(threading.Thread(target=download, args=(jid, job["q"]), daemon=True))
                active[-1].start()
        time.sleep(0.5)

def watchdog():  # se apaga cuando ya no queda ningun navegador abierto
    seen, missed = 0, 0
    while True:
        time.sleep(3)
        missed = 0 if PINGS != seen or not PINGS else missed + 1
        seen = PINGS
        if missed >= 4:
            api("/shutdown", {})

def api(path, q):
    if "url" in q and urlparse(q["url"]).scheme not in ("http", "https"):
        raise ValueError("URL no valida")
    if path == "/info": return info(q["url"])
    if path == "/ping":
        global PINGS
        PINGS += 1
        return {}
    if path == "/version": return version()
    if path == "/install": install()
    elif path == "/download":
        for i, j in list(JOBS.items()):
            if j["q"] == q and j["state"] in ("wait", "run"):
                return {"job": i}
        jid = uuid.uuid4().hex
        JOBS[jid] = {"state": "wait", "progress": "0%", "q": q, "name": f"{q.get('title') or q['url']} ({q['format']})"}
        return {"job": jid}
    elif path == "/jobs":
        return [{"id": i, "url": j["q"].get("url"), **{k: v for k, v in j.items() if k != "q"}} for i, j in list(JOBS.items())]
    elif path == "/cancel":
        job = JOBS.get(q.get("job"))
        if job and job["state"] in ("wait", "run"):
            job["state"] = "cancel"
            kill(PROCS.get(q["job"]))
    elif path == "/clear":
        for i, j in list(JOBS.items()):
            if j["state"] not in ("wait", "run"):
                del JOBS[i]
    elif path == "/config":
        if q:
            CFG["parallel"] = max(1, min(5, int(q["parallel"])))
            CFG["downloads"] = str(q["downloads"])
            CFG_FILE.write_text(json.dumps(CFG, indent=2), encoding="utf-8")
        return {"parallel": CFG["parallel"], "downloads": CFG["downloads"]}
    elif path == "/open":
        Path(CFG["downloads"]).mkdir(parents=True, exist_ok=True)
        os.startfile(CFG["downloads"])
    elif path == "/shutdown":
        for jid, p in list(PROCS.items()):
            JOBS[jid]["state"] = "cancel"
            kill(p)
        threading.Timer(0.5, os._exit, [0]).start()
    else:
        raise ValueError("Ruta desconocida")
    return {}

class H(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        origin = self.headers.get("Origin", "")
        if (self.headers.get("X-Ytdl") != "1" or self.headers.get("Host") != f"127.0.0.1:{CFG['port']}"
                or (origin and not origin.startswith("chrome-extension://"))):
            return self.send_error(403)
        try:
            data, code = api(self.path, json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")), 200
        except Exception as e:
            data, code = {"error": str(e)}, 500
            print(self.path, e, flush=True)
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

ThreadingHTTPServer.allow_reuse_address = False  # evita dos servidores a la vez
server = ThreadingHTTPServer(("127.0.0.1", CFG["port"]), H)
threading.Thread(target=dispatcher, daemon=True).start()
threading.Thread(target=watchdog, daemon=True).start()
print(f"Servidor en http://127.0.0.1:{CFG['port']}", flush=True)
server.serve_forever()
