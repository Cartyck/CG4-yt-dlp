"""Un host por navegador abierto: arranca el servidor y le envia latidos. Sin latidos, el servidor se apaga."""
import json, os, struct, subprocess, sys, threading, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ["PATH"] = os.pathsep.join([str(HERE.parent / "runtime" / "node"), str(HERE), os.environ["PATH"]])

def ping():
    try:
        port = json.loads((HERE / "config.json").read_text(encoding="utf-8-sig"))["port"]
        urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/ping", b"{}", {"X-Ytdl": "1"}), timeout=2)
        return True
    except (OSError, ValueError, KeyError):
        return False

def start():
    if ping():
        return
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    # BREAKAWAY: el servidor no muere si se cierra este navegador y queda otro abierto
    for extra in (getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0), 0):
        try:
            with open(HERE / "server.log", "a") as log:
                subprocess.Popen([sys.executable, "-u", str(HERE / "server.py")], cwd=HERE, stdin=subprocess.DEVNULL,
                                 stdout=log, stderr=log, creationflags=flags | extra)
            return
        except OSError:
            if not extra:
                raise

def beat():
    while True:
        ping()
        time.sleep(3)

threading.Thread(target=beat, daemon=True).start()
while True:
    head = sys.stdin.buffer.read(4)
    if len(head) < 4:
        break  # este navegador se ha cerrado
    sys.stdin.buffer.read(struct.unpack("<I", head)[0])
    try:
        start()
        data = b'{"ok": true}'
    except Exception as e:
        data = json.dumps({"error": str(e)}).encode()
    sys.stdout.buffer.write(struct.pack("<I", len(data)) + data)
    sys.stdout.buffer.flush()
