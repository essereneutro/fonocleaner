#!/usr/bin/env python3
"""
health.py - motore "Salute" di FonoCleaner.

Due funzioni:
  --mode doppioni : trova lo STESSO brano in più copie (anche formati/nomi diversi)
                    confrontando il CONTENUTO audio (impronta acustica via ffmpeg).
  --mode rotti    : trova file audio corrotti o troncati (ffmpeg non li decodifica).
  --mode mono     : trova il "falso stereo": file stereo con i due canali identici
                    (in realtà mono, pesano il doppio). Solo segnalazione.
  --mode rotti-azione --lista FILE : quarantena/cancella/ripara i file rotti già trovati
                    (percorsi relativi, uno per riga) senza ricontrollarli.
                    Con --mode-azione ripara: riscrive il file saltando i pezzi
                    rovinati (lossless, stesso formato, tag e copertina conservati);
                    l'originale va in _ROTTI_quarantena.
                    Con --mode-azione sistema: ripara se si può, altrimenti
                    (file troncato, troppo audio perso) mette in quarantena.

USO:
  python3 health.py --mode doppioni --dir "CARTELLA" --ffmpeg PATH [--ffprobe PATH]
  python3 health.py --mode rotti    --dir "CARTELLA" --ffmpeg PATH [--ffprobe PATH]
                    [--mode-azione quarantena|cancella|nessuna]   (solo per 'rotti', default quarantena;
                    nessuna = solo controllo, non sposta niente)

PROTOCOLLO stdout (coerente con gli altri motori):
  TOTAL <n>
  PROGRESS <fatti> <totali>
  PAIR <percorsoA> | <percorsoB> | <similarita%>     (doppioni: una coppia trovata)
  BROKEN <percorso>                                  (rotti: file illeggibile)
  MOVED <percorso>                                   (rotti: spostato in quarantena)
  RIPARATO <secondi persi> <percorso>                (ripara: file riscritto, originale in quarantena)
  NONRIPARATO <motivo> | <percorso>                  (ripara: lasciato com'era)
  QUARANTENA <motivo> | <percorso>                   (sistema: non riparabile, spostato in quarantena)
  MONO <percorso>                                    (mono: canali identici)
  DONE <ok> <fail>
  ERR <messaggio>

Niente file di riepilogo: l'app mostra tutto a schermo. (principio: immediata, per DJ/audiofili)
"""
import argparse
import re
import os
import struct
import subprocess
import sys
import shutil
from pathlib import Path

AUDIO_EXTS = (".wav", ".aif", ".aiff", ".flac", ".m4a", ".alac")
QUARANTINE_NAME = "_ROTTI_quarantena"
# cartelle di servizio di FonoCleaner da ignorare sempre durante la scansione
SKIP_DIRS = {"_ROTTI_quarantena", "_QUARANTENA_pulizia"}

# cartelle di sistema di Windows/macOS/Linux sui dischi esterni (cestino, chkdsk,
# indicizzazione): FonoCleaner non ci entra e non le rinomina mai
import re as _re
_SISTEMA = _re.compile(r"^(\$recycle\.bin|recycler|recycled|system volume information|"
                       r"found\.\d{3}|lost\+found|\$windows\.~bt|\$windows\.~ws|msocache)$", _re.I)


def di_sistema(nome):
    return bool(_SISTEMA.match(nome))
FP_BANDS = 32          # numero di finestre dell'impronta
FP_RATE = 8000         # frequenza di decodifica per l'impronta (bassa = veloce)


import threading
_EMIT_LOCK = threading.Lock()


def emit(s):
    with _EMIT_LOCK:                    # più file controllati insieme: righe intere
        sys.stdout.write(s + "\n")
        sys.stdout.flush()


LENTO_DOPO = 45.0      # secondi: oltre, scrivo nel registro quale file sto leggendo


def _limite(f):
    """Tetto di tempo per un file: dipende dal peso, non dalla durata scritta
    nell'intestazione (in un file rovinato può essere assurda). 5 MB/s è più
    lento di qualsiasi disco esterno; più 2 minuti di margine."""
    try:
        peso = f.stat().st_size
    except OSError:
        peso = 0
    return 120.0 + peso / 5e6


def _esegui(cmd, f, rel, timeout, **kw):
    """subprocess.run con tetto di tempo; se il file ci mette tanto lo segnala
    (riga LENTO) così si vede quale file sta leggendo."""
    avviso = threading.Timer(LENTO_DOPO, lambda: emit(f"LENTO {rel}"))
    avviso.daemon = True
    avviso.start()
    try:
        return subprocess.run(cmd, stdin=subprocess.DEVNULL, timeout=timeout, **kw)
    finally:
        avviso.cancel()


def audio_files(base: Path):
    out = []
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if not di_sistema(d)]
        # non entro nelle cartelle di servizio (anche -NORM parallela)
        if SKIP_DIRS & set(Path(root).parts) or any(p.endswith("-NORM") for p in Path(root).parts):
            continue
        for fn in files:
            if fn.startswith("._"):
                continue
            if Path(fn).suffix.lower() in AUDIO_EXTS:
                out.append(Path(root) / fn)
    return out


# ---------------- IMPRONTA ACUSTICA ----------------
def fingerprint(ffmpeg: str, f: Path):
    """
    Decodifica il file a PCM mono 16-bit a FP_RATE Hz e costruisce un'impronta:
    l'energia media (RMS) su FP_BANDS finestre temporali uguali, normalizzata.
    Due copie dello stesso brano (anche WAV vs FLAC, 44.1 vs 48 kHz) danno
    impronte quasi identiche perché il contenuto sonoro è lo stesso.
    Ritorna (durata_stimata, lista_di_FP_BANDS_float) oppure None se illeggibile.
    """
    cmd = [ffmpeg, "-v", "error", "-i", str(f),
           "-map", "a:0", "-ac", "1", "-ar", str(FP_RATE),
           "-f", "s16le", "-"]
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except Exception:
        return None
    data = p.stdout
    if p.returncode != 0 or len(data) < 2 * FP_RATE:   # meno di ~1s: scarto
        return None
    n = len(data) // 2
    samples = struct.unpack("<%dh" % n, data[:n * 2])
    dur = n / FP_RATE
    band = max(1, n // FP_BANDS)
    rms = []    # inviluppo di volume per finestra
    zcr = []    # zero-crossing rate per finestra (indice di frequenza media)
    for b in range(FP_BANDS):
        seg = samples[b * band:(b + 1) * band]
        if not seg:
            rms.append(0.0); zcr.append(0.0)
            continue
        s = 0
        crossings = 0
        prev = seg[0]
        for v in seg:
            s += v * v
            if (v >= 0) != (prev >= 0):
                crossings += 1
            prev = v
        rms.append((s / len(seg)) ** 0.5)
        zcr.append(crossings / len(seg))   # 0..1, proporzionale alla frequenza
    # normalizzo l'inviluppo di volume (il volume diverso non deve contare)
    m = max(rms) or 1.0
    rms = [x / m for x in rms]
    # zcr è già una grandezza relativa (0..1): non la rinormalizzo, così
    # distingue brani con contenuto in frequenza diverso.
    return dur, (rms, zcr)


def similar(fpA, fpB):
    """Similarità 0..1 tra due impronte (1 = identiche).
    Combina inviluppo di volume (rms) e contenuto in frequenza (zcr):
    due brani vanno considerati uguali solo se COINCIDONO su entrambi."""
    rmsA, zcrA = fpA
    rmsB, zcrB = fpB
    d_rms = sum(abs(a - b) for a, b in zip(rmsA, rmsB)) / len(rmsA)
    d_zcr = sum(abs(a - b) for a, b in zip(zcrA, zcrB)) / len(zcrA)
    sim_rms = max(0.0, 1.0 - d_rms)
    sim_zcr = max(0.0, 1.0 - min(1.0, d_zcr * 4))   # zcr pesato: piccole diff contano
    # entrambi devono essere alti: uso il minimo (AND logico "morbido")
    return min(sim_rms, sim_zcr)


def run_doppioni(args):
    base = Path(args.dir)
    files = audio_files(base)
    total = len(files)
    emit(f"TOTAL {total}")

    # calcolo le impronte
    fps = []   # (path, durata, fp)
    done = 0
    for f in files:
        r = fingerprint(args.ffmpeg, f)
        done += 1
        emit(f"PROGRESS {done} {total}")
        if r is not None:
            dur, fp = r
            fps.append((f, dur, fp))

    # confronto a coppie: stessa durata (±2s) e impronta simile (>= soglia)
    SOGLIA = 0.92
    coppie = 0
    n = len(fps)
    for i in range(n):
        fi, di, pi = fps[i]
        for j in range(i + 1, n):
            fj, dj, pj = fps[j]
            if abs(di - dj) > 2.0:      # durate troppo diverse: non è lo stesso brano
                continue
            s = similar(pi, pj)
            if s >= SOGLIA:
                try:
                    ra = fi.relative_to(base)
                except ValueError:
                    ra = fi
                try:
                    rb = fj.relative_to(base)
                except ValueError:
                    rb = fj
                emit(f"PAIR {ra} | {rb} | {int(s * 100)}")
                coppie += 1

    emit(f"DONE {coppie} 0")
    return 0


# decoder di immagini (copertine): i loro messaggi non dicono niente sull'audio
_IMMAGINI = re.compile(r"^\[(mjpeg|mjpegb|png|apng|bmp|gif|tiff|webp|jpeg2000|jpegls|image2|qoi)\b", re.I)


def errori_audio(stderr):
    """Righe di errore che riguardano davvero l'audio."""
    return [r for r in (stderr or "").splitlines() if r.strip() and not _IMMAGINI.match(r.strip())]


def _file_sano(ffmpeg, ffprobe, f, rel=""):
    """Decodifica completa "a vuoto" dell'audio: False se il file è rotto o troncato.
    Solo l'AUDIO: la copertina non conta. Una copertina rovinata o strana
    (frequente nei download hi-res) fa scrivere errori al decoder delle
    immagini anche se l'audio è perfetto: quelle righe le ignoro.
    Oltre agli errori conto quanto audio esce davvero: se mancano pezzi
    rispetto alla durata scritta nel file (blocchi rovinati che ffmpeg salta
    in silenzio), il file è danneggiato anche se non dà errori."""
    dichiarati = (_probe(ffprobe, f) or {}).get("durata", 0.0)
    cmd = [ffmpeg, "-nostdin", "-v", "error", "-i", str(f), "-map", "0:a:0", "-vn", "-sn", "-dn",
           "-f", "null", "-progress", "pipe:1", "-"]
    try:
        p = _esegui(cmd, f, rel, _limite(f), stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE, text=True, errors="replace")
    except Exception:
        return False                    # tetto superato o file illeggibile: rotto
    if p.returncode != 0 or errori_audio(p.stderr):
        return False
    usciti = 0.0
    for r in (p.stdout or "").splitlines():
        if r.startswith("out_time_us="):
            try:
                usciti = max(usciti, int(r[12:]) / 1e6)
            except ValueError:
                pass
    # 0.5 s di margine: il tempo dell'ultimo blocco non viene contato
    return not (dichiarati and usciti and dichiarati - usciti > 0.5)


def _rel(base, f):
    try:
        return str(f.relative_to(base))
    except ValueError:
        return f.name


def _quanti_insieme(args=None):
    """File controllati in parallelo: lo sceglie l'utente in Salute (default
    calcolato sul computer, come in Normalizza); senza scelta metà dei core."""
    n = getattr(args, "jobs", 0) or 0
    return max(1, n if n > 0 else (os.cpu_count() or 2) // 2)


def run_rotti(args):
    from concurrent.futures import ThreadPoolExecutor, as_completed
    base = Path(args.dir)
    files = audio_files(base)
    total = len(files)
    emit(f"TOTAL {total}")

    qdir = base / QUARANTINE_NAME
    rotti = 0
    spostati = 0
    done = 0
    with ThreadPoolExecutor(max_workers=_quanti_insieme(args)) as ex:
        lavori = {ex.submit(_file_sano, args.ffmpeg, args.ffprobe, f, _rel(base, f)): f for f in files}
        for fut in as_completed(lavori):
            f = lavori[fut]
            try:
                ok = fut.result()
            except Exception:
                ok = False
            done += 1
            emit(f"PROGRESS {done} {total}")
            if not ok:
                try:
                    rel = f.relative_to(base)
                except ValueError:
                    rel = f.name
                emit(f"BROKEN {rel}")
                rotti += 1
                if args.mode_azione == "nessuna":
                    pass                      # solo controllo (Controllo libreria)
                elif args.mode_azione == "sistema":
                    # come Salute › Correggi: ripara se mancano pochi secondi,
                    # altrimenti (troncato) in quarantena, reversibile
                    try:
                        fatto, x = ripara(base, str(rel), args.ffmpeg, args.ffprobe)
                        if fatto:
                            emit("RIPARATO %.1f %s" % (x, rel))
                        else:
                            _sposta_o_cancella(base, str(rel), "quarantena")
                            emit("QUARANTENA %s | %s" % (x, rel))
                        spostati += 1
                    except Exception:
                        pass
                elif args.mode_azione == "cancella":
                    try:
                        f.unlink()
                        spostati += 1
                    except OSError:
                        pass
                else:
                    try:
                        dest = qdir / rel
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        shutil.move(str(f), str(dest))
                        emit(f"MOVED {rel}")
                        spostati += 1
                    except Exception:
                        pass

    emit(f"DONE {rotti} 0")
    return 0


def _sposta_o_cancella(base, rel, azione):
    f = base / rel
    if azione == "cancella":
        f.unlink()
    else:
        dest = base / QUARANTINE_NAME / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(f), str(dest))
        emit(f"MOVED {rel}")


# ── ripara ──────────────────────────────────────────────────────────────────
MAX_PERSI = 5.0      # oltre questi secondi persi il file è troppo rovinato: non lo tocco


def _probe(ffprobe, f):
    import json
    try:
        r = subprocess.run([ffprobe, "-v", "error", "-select_streams", "a:0", "-show_entries",
                        "stream=codec_name,sample_fmt,bits_per_raw_sample,bits_per_sample,duration"
                            ":format=duration", "-of", "json", str(f)],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           text=True, errors="replace", timeout=60)
    except Exception:
        return None                     # ffprobe bloccato su un file strano
    try:
        j = json.loads(r.stdout or "{}")
    except ValueError:
        return None
    s = (j.get("streams") or [{}])[0]
    def num(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return 0.0
    bits = int(num(s.get("bits_per_raw_sample")) or num(s.get("bits_per_sample")) or 0)
    return {"codec": s.get("codec_name", ""), "fmt": s.get("sample_fmt", ""), "bits": bits,
            "durata": num(s.get("duration")) or num((j.get("format") or {}).get("duration"))}


def _codifica(info):
    c, bits = info["codec"], info["bits"]
    if c == "flac":
        return ["-c:a", "flac", "-compression_level", "5"] + (
            ["-sample_fmt", "s16"] if bits == 16 else ["-sample_fmt", "s32", "-bits_per_raw_sample", str(bits or 24)])
    if c == "alac":
        return ["-c:a", "alac"] + (
            ["-sample_fmt", "s16p"] if bits == 16 else ["-sample_fmt", "s32p", "-bits_per_raw_sample", str(bits or 24)])
    if c.startswith("pcm_"):
        return ["-c:a", c]
    return None


def ripara(base, rel, ffmpeg, ffprobe):
    """Riscrive il file saltando i blocchi rovinati. Un buco in mezzo diventa
    silenzio (così il tempo resta giusto); un danno in fondo accorcia il brano.
    Ritorna (True, secondi persi) oppure (False, motivo)."""
    src = base / rel
    info = _probe(ffprobe, src)
    enc = _codifica(info) if info else None
    if not enc:
        return False, "formato non riparabile"
    fd, tmp = __import__("tempfile").mkstemp(suffix=src.suffix, prefix=".fonocleaner_rip_", dir=str(src.parent))
    os.close(fd)
    try:
        cmd = [ffmpeg, "-nostdin", "-hide_banner", "-nostats", "-v", "error", "-y", "-err_detect", "ignore_err",
               "-i", str(src), "-map", "0:a:0", "-vn", "-sn", "-dn",
               "-af", "aresample=async=1:min_hard_comp=0.001:first_pts=0",
               "-map_metadata", "-1"] + enc + [tmp]
        try:
            _esegui(cmd, src, rel, 2 * _limite(src), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return False, "lettura troppo lenta"
        if not os.path.getsize(tmp):
            return False, "non leggibile"
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        if src.suffix.lower() == ".wav":
            try:
                import convert
                convert.wav_pcm_semplice(tmp)
            except Exception:
                pass
        try:
            import tagmap
            tagmap.copia(str(src), tmp)
        except Exception:
            pass                                        # i tag sono un di più
        # la copia deve essere pulita
        try:
            r = _esegui([ffmpeg, "-nostdin", "-v", "error", "-i", tmp, "-map", "0:a:0", "-f", "null", "-"],
                        src, rel, _limite(src), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                        text=True, errors="replace")
        except subprocess.TimeoutExpired:
            return False, "lettura troppo lenta"
        if r.returncode != 0 or errori_audio(r.stderr):
            return False, "non riparabile"
        nuova = (_probe(ffprobe, tmp) or {}).get("durata", 0.0)
        persi = max(0.0, info["durata"] - nuova) if info["durata"] else 0.0
        if not nuova or persi > MAX_PERSI:
            return False, "troppo rovinato (%.0f s persi)" % persi
        shutil.copystat(str(src), tmp)
        _sposta_o_cancella(base, rel, "quarantena")      # originale da parte (reversibile)
        os.replace(tmp, str(src))
        tmp = None
        return True, persi
    finally:
        if tmp and os.path.exists(tmp):
            os.remove(tmp)


def run_rotti_azione(args):
    """Agisce sui file rotti già trovati dal controllo (niente nuova scansione)."""
    base = Path(args.dir)
    try:
        righe = [r.strip() for r in Path(args.lista).read_text(encoding="utf-8").splitlines() if r.strip()]
    except OSError:
        emit("ERR elenco non trovato")
        return 1
    emit(f"TOTAL {len(righe)}")
    ok = fail = 0
    for i, rel in enumerate(righe, 1):
        try:
            # niente percorsi fuori dalla cartella
            if (base / rel).resolve().relative_to(base.resolve()) and (base / rel).is_file():
                if args.mode_azione in ("ripara", "sistema"):
                    fatto, x = ripara(base, rel, args.ffmpeg, args.ffprobe)
                    if fatto:
                        emit("RIPARATO %.1f %s" % (x, rel))
                        ok += 1
                    elif args.mode_azione == "sistema":
                        # troppo rovinato (troncato): in quarantena, reversibile
                        _sposta_o_cancella(base, rel, "quarantena")
                        emit("QUARANTENA %s | %s" % (x, rel))
                        ok += 1
                    else:
                        emit("NONRIPARATO %s | %s" % (x, rel))
                        fail += 1
                    emit(f"PROGRESS {i} {len(righe)}")
                    continue
                _sposta_o_cancella(base, rel, args.mode_azione)
                ok += 1
            else:
                fail += 1
        except Exception:
            fail += 1
        emit(f"PROGRESS {i} {len(righe)}")
    emit(f"DONE {ok} {fail}")
    return 0


def run_mono(args):
    """Falso stereo: L e R identici. Decodifica fino a 90 s e misura il picco di L-R:
    se è nullo (sotto -90 dB) i canali sono uguali."""
    base = Path(args.dir)
    files = audio_files(base)
    emit(f"TOTAL {len(files)}")
    trovati = 0
    for i, f in enumerate(files, 1):
        try:
            p = subprocess.run([args.ffmpeg, "-hide_banner", "-nostats", "-t", "90", "-i", str(f),
                                "-map", "0:a:0", "-af", "pan=mono|c0=c0-c1,volumedetect", "-f", "null", "-"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace")
            err = p.stderr or ""
            # prima traccia audio in ingresso (le copertine sono flussi video, da saltare)
            audio = [r for r in err.splitlines() if "Stream #0:" in r and "Audio:" in r]
            stereo = bool(audio) and ("stereo" in audio[0] or " 2 channels" in audio[0])
            picco = None
            for riga in err.splitlines():
                if "max_volume:" in riga:
                    v = riga.split("max_volume:")[1].strip().split()[0]
                    picco = float("-inf") if v == "-inf" else float(v)
            if p.returncode == 0 and stereo and picco is not None and picco < -90:
                try:
                    rel = f.relative_to(base)
                except ValueError:
                    rel = f.name
                emit(f"MONO {rel}")
                trovati += 1
        except Exception:
            pass
        emit(f"PROGRESS {i} {len(files)}")
    emit(f"DONE {trovati} 0")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=["doppioni", "rotti", "mono", "rotti-azione"])
    ap.add_argument("--lista", default="")
    ap.add_argument("--dir", required=True)
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--ffprobe", default="ffprobe")
    ap.add_argument("--mode-azione", dest="mode_azione", default="quarantena",
                    choices=["quarantena", "cancella", "nessuna", "ripara", "sistema"])
    ap.add_argument("--jobs", type=int, default=0)     # file controllati in parallelo
    args = ap.parse_args()

    base = Path(args.dir)
    if not args.dir or not base.is_dir():
        emit("ERR cartella non trovata")
        return 1
    if not shutil.which(args.ffmpeg) and not os.path.isfile(args.ffmpeg):
        emit("ERR ffmpeg non trovato")
        return 1

    if args.mode == "doppioni":
        return run_doppioni(args)
    if args.mode == "mono":
        return run_mono(args)
    if args.mode == "rotti-azione":
        return run_rotti_azione(args)
    return run_rotti(args)


if __name__ == "__main__":
    raise SystemExit(main())
