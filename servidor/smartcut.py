"""Corte preciso: recodifica solo desde el inicio al primer keyframe y desde el ultimo keyframe al final."""
import json, subprocess, tempfile
from pathlib import Path

HOOK = lambda p: None  # el servidor registra aqui el proceso para poder cancelarlo

def _run(cmd):
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    HOOK(p)
    out, err = p.communicate()
    if p.returncode:
        raise RuntimeError(err.strip()[-600:])
    return out

def smart_cut(ffmpeg, ffprobe, src, start, end):
    src = Path(src)
    out = src.with_name(f"{src.stem}_corte.mp4")
    info = json.loads(_run([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(src)]))
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    dur = float(info["format"]["duration"])
    end = min(end or dur, dur)
    if not 0 <= start < end:
        raise ValueError("Tiempos de corte no validos")
    if v is None:  # solo audio
        out = src.with_name(f"{src.stem}_corte{src.suffix}")
        _run([ffmpeg, "-y", "-v", "error", "-ss", str(start), "-i", str(src), "-t", str(end - start), "-c", "copy", str(out)])
        return str(out)
    codec = v["codec_name"]
    enc = {"h264": "libx264", "hevc": "libx265"}.get(codec)
    encode = ["-c:v", enc or "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", v.get("pix_fmt", "yuv420p")]
    pkts = _run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time,flags",
                 "-of", "csv=p=0", str(src)])
    t0 = float(v.get("start_time", 0))
    rows = [(float(p[0]) - t0, "K" in p[1]) for p in (l.split(",") for l in pkts.split()) if p[0] != "N/A"]
    keys = sorted(t for t, k in rows if k and start - .001 <= t <= end)
    with tempfile.TemporaryDirectory(dir=src.parent) as tmp:
        parts = []
        def piece(a, length, args):
            p = Path(tmp) / f"p{len(parts)}.ts"
            _run([ffmpeg, "-y", "-v", "error", "-ss", f"{a:.6f}", "-i", str(src), "-map", "0:v:0", *args,
                  *([] if length is None else ["-t", f"{length:.6f}"]), "-an", "-f", "mpegts", str(p)])
            parts.append(p)
        if enc and len(keys) >= 2:
            k1, k2 = keys[0], keys[-1]
            if k1 - start > .001:
                piece(start, k1 - start, encode)
            frames = sum(1 for t, _ in rows if k1 - .001 <= t < k2 - .001)
            piece(k1 + .001, None, ["-c:v", "copy", "-frames:v", str(frames)])
            if end - k2 > .001:
                piece(k2, end - k2, encode)
        else:  # tramo sin 2 keyframes o codec VP9/AV1: recodifica el tramo
            piece(start, end - start, encode)
        lst = Path(tmp) / "list.txt"
        lst.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
        _run([ffmpeg, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
              "-ss", str(start), "-t", str(end - start), "-i", str(src),
              "-map", "0:v:0", "-map", "1:a?", "-map", "1:s?", "-c:s", "mov_text", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
              "-movflags", "+faststart", str(out)])
    return str(out)
