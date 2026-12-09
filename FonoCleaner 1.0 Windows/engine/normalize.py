"""
normalize.py - motore di normalizzazione (scheda Normalizza). Porting di engine.sh.

LOGICA: gain = min(TARGET - LUFS, CEILING - true_peak). Guadagno lineare puro,
nessuna compressione. Nessun brano resta sopra il ceiling (niente clipping ISP).

Bilanciamento L/R (solo stereo): se lo squilibrio RMS L/R è sotto soglia, lo raddrizza.

USO:
  python -I normalize.py --dir "CARTELLA" [--dry-run] [--target -16] [--ceiling -1]
         [--lr-mode correggi|off] [--lr-soglia 1.5] [--jobs 6]
         [--formati "wav aif aiff flac m4a"] [--inplace 0|1]
         [--control DIR] [--ffmpeg PATH] [--ffprobe PATH]
"""
import argparse
import math
import os
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock
from common import emit, control_should_stop, control_wait_if_paused, prune_dirs
import normtag


# --- tag e copertine -------------------------------------------------------
# ffmpeg riscrive l'audio ma su WAV e AIFF non riporta i tag ID3 né la
# copertina. Dopo la scrittura li ricopiamo tali e quali dall'originale.
try:
    import mutagen
    from mutagen.flac import FLAC
    from mutagen.id3 import ID3
    from mutagen.mp4 import MP4
except ImportError:          # senza mutagen l'audio si normalizza comunque
    mutagen = None


def _copia(src, dst):
    s = mutagen.File(src)
    d = mutagen.File(dst)
    if s is None or d is None:
        return False

    # FLAC: commenti Vorbis + immagini (blocchi PICTURE)
    if isinstance(s, FLAC) and isinstance(d, FLAC):
        if d.tags is None:
            d.add_tags()
        else:
            d.tags.clear()
        if s.tags:
            for k in s.tags.keys():
                d.tags[k] = s.tags[k]
        d.clear_pictures()
        for p in s.pictures:
            d.add_picture(p)
        d.save()
        return True

    if not s.tags:
        return True   # niente da copiare

    # WAV / AIFF: tag ID3 (la copertina è il frame APIC)
    if isinstance(s.tags, ID3):
        if d.tags is None:
            d.add_tags()
        d.tags.clear()
        for frame in s.tags.values():
            d.tags.add(frame)
        ver = s.tags.version[1] if s.tags.version[1] in (3, 4) else 4
        d.save(v2_version=ver)
        return True

    # M4A (ALAC): atomi MP4, copertina compresa ("covr")
    if isinstance(s, MP4) and isinstance(d, MP4):
        if d.tags is None:
            d.add_tags()
        d.tags.clear()
        for k, v in s.tags.items():
            d.tags[k] = v
        d.save()
        return True

    # altri formati: copia generica chiave per chiave
    if d.tags is None:
        d.add_tags()
    else:
        d.tags.clear()
    for k in list(s.tags.keys()):
        try:
            d.tags[k] = s.tags[k]
        except Exception:
            pass
    d.save()
    return True



def copia_tag(src, dst):
    if mutagen is None:
        return
    try:
        _copia(str(src), str(dst))
    except Exception:
        pass   # i tag sono un di più: l'audio resta valido


def run_ffmpeg_measure(ffmpeg, f, lr=False):
    """Esegue ffmpeg ebur128 (+ astats se serve il bilanciamento L/R: da solo
    quasi raddoppia il tempo) e ritorna lo stderr (dove scrive le misure)."""
    filtro = "ebur128=peak=true" + (",astats=metadata=1:reset=0" if lr else "")
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-threads", "1", "-i", str(f),
           "-map", "a:0", "-filter:a", filtro,
           "-f", "null", "-"]
    p = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                       text=True, errors="replace")
    return p.stderr


def parse_integrated(meas):
    seen = False
    for line in meas.splitlines():
        if "Integrated loudness:" in line:
            seen = True
        if seen and re.search(r"\bI:", line):
            m = re.search(r"I:\s*(-?[\d.]+)", line)
            if m:
                return m.group(1)
    return None


def parse_truepeak(meas):
    seen = False
    for line in meas.splitlines():
        if "True peak:" in line:
            seen = True
        if seen and "Peak:" in line:
            m = re.search(r"Peak:\s*(-?[\d.]+)", line)
            if m:
                return m.group(1)
    return None


def parse_rms_lr(meas):
    """Ritorna (rms_L, rms_R) dai due 'RMS level dB' di astats (per-canale)."""
    vals = []
    for line in meas.splitlines():
        if "RMS level dB" in line:
            m = re.search(r"(-?[\d.]+|-?inf)\s*$", line.strip())
            if m:
                vals.append(m.group(1))
    if len(vals) >= 2:
        return vals[0], vals[1]
    return None, None


def probe_channels(ffprobe, f):
    cmd = [ffprobe, "-v", "error", "-select_streams", "a:0",
           "-show_entries", "stream=channels",
           "-of", "default=noprint_wrappers=1:nokey=1", str(f)]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                       text=True, errors="replace")
    out = p.stdout.strip()
    return out


def probe_codec(ffprobe, f):
    cmd = [ffprobe, "-v", "error", "-select_streams", "a:0",
           "-show_entries", "stream=codec_name",
           "-of", "default=nk=1:nw=1", str(f)]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                       text=True, errors="replace")
    return p.stdout.strip()


def encopts_for(ext, ffprobe, f):
    extlc = ext.lower()
    if extlc == "flac":
        return ["-c:a", "flac"]
    if extlc == "m4a":
        return ["-c:a", "alac"]   # mai AAC (lossy): forzo ALAC
    if extlc in ("wav", "aif", "aiff"):
        cod = probe_codec(ffprobe, f)
        if cod.startswith("pcm_"):
            return ["-c:a", cod]
    return []


class Result:
    def __init__(self, cat, dry_line=None):
        self.cat = cat          # alzato/abbassato/copiato/lr/saltato/gia/fail
        self.dry_line = dry_line


def process_one(args, f):
    base = Path(args.dir)
    try:
        rel = f.relative_to(base)
    except ValueError:
        rel = f.name
    ext = f.suffix.lstrip(".")

    if args.inplace != "1":
        out = Path(args.dir + "-NORM") / rel
        if out.exists():
            return Result("saltato")
    else:
        out = f

    # brano già normalizzato con questo target (marcatore): lo salto senza
    # rimisurarlo. Lo leggo qui, file per file, così la barra avanza da subito.
    if args.salta_gia == "1" and normtag.leggi(str(f)) == args.mark:
        if args.dry_run:
            return Result("gia", f"DRY [gia] : {rel}")
        if args.inplace != "1":
            try:
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(str(f), str(out))
            except Exception:
                emit(f"FAIL copia {rel}")
                return Result("fail")
        return Result("gia")

    meas = run_ffmpeg_measure(args.ffmpeg, f, args.lr_on)
    in_i = parse_integrated(meas)
    in_tp = parse_truepeak(meas)
    nch = probe_channels(args.ffprobe, f) if args.lr_on else "1"

    if in_i is None or in_tp is None:
        emit(f"FAIL misura {rel}")
        return Result("fail")

    try:
        in_i_f = float(in_i); in_tp_f = float(in_tp)
    except ValueError:
        emit(f"FAIL misura {rel}")
        return Result("fail")

    # bilanciamento L/R
    cl = cr = 0.0
    if args.lr_on and nch == "2":
        rms_l, rms_r = parse_rms_lr(meas)
        try:
            if rms_l is not None and rms_r is not None:
                l = float(rms_l); r = float(rms_r)
                diff = l - r
                if abs(diff) <= float(args.lr_soglia):
                    cl = -diff / 2.0
                    cr = diff / 2.0
        except ValueError:
            pass

    gt = float(args.target) - in_i_f
    gmax = float(args.ceiling) - in_tp_f
    gain = round(min(gt, gmax), 2)

    need_lr = not (cl == 0 and cr == 0)
    need_gain = gain != 0

    if args.dry_run:
        if not need_gain and not need_lr:
            return Result("copiato", f"DRY [copia] {in_i} LUFS -> invariato : {rel}")
        lrtxt = f" L={cl:.3f} R={cr:.3f}" if need_lr else ""
        return Result("—", f"DRY [norm] {in_i} LUFS, gain {gain:.2f}dB{lrtxt} : {rel}")

    cat = "copiato"
    if need_gain:
        cat = "alzato" if gain > 0 else "abbassato"
    elif need_lr:
        cat = "lr"

    out.parent.mkdir(parents=True, exist_ok=True)

    # nessuna modifica necessaria
    if not need_gain and not need_lr:
        if args.inplace == "1":
            normtag.segna(str(f), args.mark)       # solo il marcatore: audio intatto
            return Result("copiato")
        try:
            shutil.copy2(str(f), str(out))
            normtag.segna(str(out), args.mark)
            return Result("copiato")
        except Exception:
            emit(f"FAIL copia {rel}")
            if out.exists():
                try: out.unlink()
                except OSError: pass
            return Result("fail")

    # costruzione filtro
    if need_lr:
        ml = math.exp(cl * math.log(10) / 20.0)
        mr = math.exp(cr * math.log(10) / 20.0)
        filtro = f"pan=stereo|c0={ml:.6f}*c0|c1={mr:.6f}*c1,volume={gain}dB"
    else:
        filtro = f"volume={gain}dB"

    encopts = encopts_for(ext, args.ffprobe, f)
    # WAV/AIFF: solo l'audio (un flusso video darebbe errore), tag e copertina
    # li ricopia copia_tag(). FLAC/M4A: ffmpeg tiene già la copertina.
    streams = ["-map", "0:a:0"] if ext.lower() in ("wav", "aif", "aiff") else ["-c:v", "copy"]

    if args.inplace == "1":
        tmp = out.parent / f".fonocleaner_tmp_{os.getpid()}_{os.urandom(3).hex()}.{ext}"
        cmd = [args.ffmpeg, "-hide_banner", "-nostats", "-loglevel", "error",
               "-threads", "1", "-i", str(f), "-af", filtro,
               "-map_metadata", "0"] + streams + encopts + [str(tmp)]
        p = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if p.returncode == 0:
            copia_tag(f, tmp)
            normtag.segna(str(tmp), args.mark)
            try:
                os.replace(str(tmp), str(f))
                return Result(cat)
            except OSError:
                emit(f"FAIL sostituzione {rel}")
                if tmp.exists():
                    try: tmp.unlink()
                    except OSError: pass
                return Result("fail")
        else:
            emit(f"FAIL scrittura {rel}")
            if tmp.exists():
                try: tmp.unlink()
                except OSError: pass
            return Result("fail")
    else:
        cmd = [args.ffmpeg, "-hide_banner", "-nostats", "-loglevel", "error",
               "-threads", "1", "-i", str(f), "-af", filtro,
               "-map_metadata", "0"] + streams + encopts + [str(out)]
        p = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if p.returncode == 0:
            copia_tag(f, out)
            normtag.segna(str(out), args.mark)
            return Result(cat)
        else:
            emit(f"FAIL scrittura {rel}")
            if out.exists():
                try: out.unlink()
                except OSError: pass
            return Result("fail")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--target", default="-16.0")
    ap.add_argument("--ceiling", default="-1.0")
    ap.add_argument("--lr-mode", default="correggi")
    ap.add_argument("--lr-soglia", "--lr", default="1.5")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--formati", default="wav aif aiff flac m4a")
    ap.add_argument("--inplace", default="0")
    ap.add_argument("--control", default="")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--ffprobe", default="ffprobe")
    ap.add_argument("--salta-gia", default="0")     # 1 = salta i brani già normalizzati
    args = ap.parse_args()
    args.mark = normtag.valore(args.target, args.ceiling)

    args.lr_on = args.lr_mode not in ("off", "OFF", "0", "no", "invariati")

    base = Path(args.dir)
    if not args.dir:
        emit("ERR nessuna cartella"); return 1
    if not base.is_dir():
        emit("ERR cartella non trovata"); return 1
    if not shutil.which(args.ffmpeg) and not os.path.isfile(args.ffmpeg):
        emit("ERR ffmpeg non trovato"); return 1
    if not shutil.which(args.ffprobe) and not os.path.isfile(args.ffprobe):
        emit("ERR ffprobe non trovato"); return 1

    formati = set(e.lower() for e in args.formati.split())

    # raccolta file
    files = []
    for root, dirs, fns in os.walk(base):
        prune_dirs(dirs)   # niente quarantene, -NORM, cartelle nascoste
        for fn in fns:
            if fn.startswith("._") or fn.startswith(".fonocleaner_tmp_"):
                continue
            ext = fn.rsplit(".", 1)[-1].lower() if "." in fn else ""
            if ext in formati:
                files.append(Path(root) / fn)

    total = len(files)
    emit(f"TOTAL {total}")


    lock = Lock()
    counts = {"alzato": 0, "abbassato": 0, "copiato": 0, "lr": 0, "saltato": 0, "gia": 0, "fail": 0}
    done = {"n": 0}

    def worker(f):
        if control_should_stop(args.control):
            return
        control_wait_if_paused(args.control)
        if control_should_stop(args.control):
            return
        res = process_one(args, f)
        with lock:
            done["n"] += 1
            if args.dry_run:
                if res.cat == "gia":
                    counts["gia"] += 1
                if res.dry_line:
                    emit(res.dry_line)
                emit(f"PROGRESS {done['n']} {total} -")     # la barra si muove anche in anteprima
            else:
                if res.cat in counts:
                    counts[res.cat] += 1
                emit(f"PROGRESS {done['n']} {total} {res.cat}")

    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as ex:
        list(ex.map(worker, files))
    if args.salta_gia == "1" and counts["gia"]:
        emit(f"GIA {counts['gia']}")        # per il registro

    if not args.dry_run:
        ok = counts["alzato"] + counts["abbassato"] + counts["copiato"] + counts["lr"] + counts["gia"]
        emit(f"SUMMARY alzati={counts['alzato']} abbassati={counts['abbassato']} "
             f"copiati={counts['copiato']} lr={counts['lr']} saltati={counts['saltato']} gia={counts['gia']}")
        emit(f"DONE {ok} {counts['fail']}")
    else:
        emit("DONE 0 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
