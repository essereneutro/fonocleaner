#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert.py - motore "Converti" di FonoCleaner (sostituisce e assorbe Ricampiona).

Converte tra formati lossless (WAV / AIFF / FLAC / ALAC) e, se richiesto,
abbassa frequenza di campionamento e profondità in bit. Mai verso l'alto:
un 44.1 kHz resta 44.1, un 16 bit resta 16.

Catena:
  - solo cambio di formato: ffmpeg decodifica e ricodifica, bit per bit identico;
  - frequenza o bit da abbassare: ffmpeg decodifica alla profondità reale del file,
    SoX ricampiona ("rate -v -b 99.7": qualità altissima, banda passante massima) e, scendendo a 16 bit, aggiunge
    il dither TPDF; poi ffmpeg scrive il formato finale.
Tag e copertine passano da un formato all'altro (tagmap.py).
I WAV vengono scritti con l'intestazione PCM semplice (non WAV_EXTENSIBLE):
è quella che leggono tutti, CDJ compresi.

USO:
  convert.py --dir CARTELLA [--dry-run] [--format same|flac|aiff|wav|alac]
             [--rate 0|48000|44100] [--bits 0|24|16] [--inplace 0|1]
             [--copy-unchanged 0|1] [--flac-level 0..8] [--jobs 3] [--control DIR]
             [--sox PATH] [--ffmpeg PATH]

Protocollo su stdout (come gli altri motori):
  TOTAL n · DRY riga · PROGRESS fatti totali cat · SKIP lossy file ·
  FAIL tipo file · SUMMARY conv=.. copiati=.. saltati=.. · DONE ok fail · ERR msg
"""
import argparse
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time

try:
    import mutagen
    from mutagen.mp4 import MP4
except ImportError:
    print("ERR Manca il modulo mutagen (verrà installato dall'app).", flush=True)
    sys.exit(1)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tagmap  # noqa: E402

ESTENSIONI = {".wav": "wav", ".flac": "flac", ".aif": "aiff", ".aiff": "aiff", ".m4a": "alac"}
EXT_OUT = {"wav": ".wav", "flac": ".flac", "aiff": ".aiff", "alac": ".m4a"}
NOME_FMT = {"wav": "WAV", "flac": "FLAC", "aiff": "AIFF", "alac": "ALAC"}
SERVIZIO = ("_QUARANTENA_pulizia", "_ROTTI_quarantena")
# cartelle di uscita di conversioni precedenti ("Album-AIFF", "Album-FLAC-48k", "Album-16bit"…):
# se stanno dentro la cartella scelta non vanno contate né riconvertite
USCITA_PREC = re.compile(r"-(?:(?:WAV|AIFF|FLAC|ALAC)(?:-(?:48k|441k))?(?:-(?:16|24)bit)?"
                         r"|(?:48k|441k)(?:-(?:16|24)bit)?|(?:16|24)bit)$")

# cartelle di sistema di Windows/macOS/Linux sui dischi esterni (cestino, chkdsk,
# indicizzazione): FonoCleaner non ci entra e non le rinomina mai
import re as _re
_SISTEMA = _re.compile(r"^(\$recycle\.bin|recycler|recycled|system volume information|"
                       r"found\.\d{3}|lost\+found|\$windows\.~bt|\$windows\.~ws|msocache)$", _re.I)


def di_sistema(nome):
    return bool(_SISTEMA.match(nome))


def out(riga):
    print(riga, flush=True)


# ── informazioni sul file ────────────────────────────────────────────────────
def info_file(percorso):
    """(formato, sample_rate, bit, durata, float?) oppure None se illeggibile.
    formato = 'lossy' per gli M4A in AAC."""
    try:
        m = mutagen.File(percorso)
    except Exception:
        m = None
    if m is None or not getattr(m, "info", None):
        return info_ffprobe(percorso)
    i = m.info
    fmt = ESTENSIONI[os.path.splitext(percorso)[1].lower()]
    if isinstance(m, MP4):
        cod = (getattr(i, "codec", "") or "").lower()
        if not cod.startswith("alac"):
            return ("lossy", 0, 0, 0, False)
    sr = getattr(i, "sample_rate", 0) or 0
    bits = getattr(i, "bits_per_sample", 0) or 0
    durata = getattr(i, "length", 0) or 0
    flt = False
    if fmt == "wav":
        flt = wav_float(percorso)
    if not sr:
        return info_ffprobe(percorso)
    if not bits:
        bits = 16
    return (fmt, sr, bits, durata, flt)


FFPROBE = "ffprobe"


def info_ffprobe(percorso):
    """Riserva per i file che mutagen non sa leggere (per esempio AIFF con un
    blocco di tag fuori norma o AIFF-C): chiedo formato e bit a ffprobe.
    None solo se nemmeno ffprobe trova una traccia audio."""
    import json
    try:
        r = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "a:0", "-show_entries",
                            "stream=codec_name,sample_rate,bits_per_raw_sample,bits_per_sample:format=duration",
                            "-of", "json", percorso], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        d = json.loads((r.stdout or b"{}").decode("utf-8", "replace") or "{}")
    except (OSError, ValueError):
        return None
    st = (d.get("streams") or [None])[0]
    if not st:
        return None
    fmt = ESTENSIONI[os.path.splitext(percorso)[1].lower()]
    cod = (st.get("codec_name") or "").lower()
    if fmt == "alac" and cod != "alac":
        return ("lossy", 0, 0, 0, False)
    if not (cod.startswith("pcm_") or cod in ("flac", "alac")):
        return ("lossy", 0, 0, 0, False) if cod else None
    try:
        sr = int(st.get("sample_rate") or 0)
    except ValueError:
        sr = 0
    if not sr:
        return None
    bits = 0
    for k in ("bits_per_raw_sample", "bits_per_sample"):
        try:
            bits = int(st.get(k) or 0)
        except ValueError:
            bits = 0
        if bits:
            break
    if not bits:
        m = re.search(r"(\d+)", cod)
        bits = int(m.group(1)) if m else 16
    try:
        durata = float((d.get("format") or {}).get("duration") or 0)
    except ValueError:
        durata = 0
    return (fmt, sr, bits, durata, cod.startswith("pcm_f"))


def wav_float(percorso):
    """True se il WAV è in virgola mobile (formato 3, o extensible con sottotipo float)."""
    try:
        with open(percorso, "rb") as f:
            if f.read(4) != b"RIFF":
                return False
            f.read(4)
            if f.read(4) != b"WAVE":
                return False
            while True:
                h = f.read(8)
                if len(h) < 8:
                    return False
                cid, size = h[:4], struct.unpack("<I", h[4:])[0]
                if cid == b"fmt ":
                    dati = f.read(size)
                    tag = struct.unpack("<H", dati[:2])[0]
                    if tag == 3:
                        return True
                    if tag == 0xFFFE and len(dati) >= 26:
                        return struct.unpack("<H", dati[24:26])[0] == 3
                    return False
                f.seek(size + (size & 1), 1)
    except OSError:
        return False


def obiettivo(src, args):
    """Calcola (formato, sr, bit) di arrivo. Mai verso l'alto."""
    fmt, sr, bits, _, flt = src
    tfmt = fmt if args.format == "same" else args.format
    tsr = args.rate if (args.rate and sr > args.rate) else sr
    tbits = args.bits if (args.bits and bits > args.bits) else bits
    if tfmt in ("flac", "alac") and tbits > 24:
        tbits = 24                      # FLAC/ALAC: massimo 24 bit
    if flt and tbits >= 32:
        tbits = 24                      # niente float in uscita: 24 bit con dither
    return tfmt, tsr, tbits


# ── intestazione WAV semplice ────────────────────────────────────────────────
def wav_pcm_semplice(percorso):
    """Se il WAV ha l'intestazione WAV_EXTENSIBLE (mono o stereo, PCM intero),
    la riscrive come PCM semplice (formato 1). I campioni non cambiano."""
    with open(percorso, "rb") as f:
        if f.read(4) != b"RIFF":
            return
        f.read(4)
        if f.read(4) != b"WAVE":
            return
        chunks = []
        while True:
            h = f.read(8)
            if len(h) < 8:
                break
            cid, size = h[:4], struct.unpack("<I", h[4:])[0]
            pos = f.tell()
            chunks.append((cid, size, pos))
            f.seek(size + (size & 1), 1)
        fmt = [c for c in chunks if c[0] == b"fmt "]
        if not fmt:
            return
        f.seek(fmt[0][2])
        dati = f.read(fmt[0][1])
    tag, canali = struct.unpack("<HH", dati[:4])
    if tag != 0xFFFE or canali > 2 or len(dati) < 26:
        return
    if struct.unpack("<H", dati[24:26])[0] != 1:      # sottotipo non PCM intero
        return
    nuovo_fmt = struct.pack("<H", 1) + dati[2:16]
    tmp = percorso + ".hdr"
    with open(percorso, "rb") as fi, open(tmp, "wb") as fo:
        fo.write(b"RIFF\0\0\0\0WAVE")
        for cid, size, pos in chunks:
            if cid == b"fmt ":
                fo.write(b"fmt " + struct.pack("<I", 16) + nuovo_fmt)
                continue
            fo.write(cid + struct.pack("<I", size))
            fi.seek(pos)
            resto = size + (size & 1)
            while resto > 0:
                blocco = fi.read(min(resto, 1 << 20))
                if not blocco:
                    break
                fo.write(blocco)
                resto -= len(blocco)
        tot = fo.tell()
        fo.seek(4)
        fo.write(struct.pack("<I", tot - 8))
    os.replace(tmp, percorso)


# ── SoX: qualità massima e banda passante massima ───────────────────────────
# -v = filtro "very high quality" (fase lineare). -b 99.7 = banda passante al
# massimo consentito: a 48 kHz l'audio resta pieno fino a ~23,9 kHz (a 44,1 kHz
# fino a ~22 kHz). Senza -b SoX taglia al 95% (~22,8 kHz a 48 kHz).
# Sopra la nuova Nyquist la reiezione resta completa (niente aliasing).
RATE_OPZ = ["-v", "-b", "99.7"]


# ── codifica ─────────────────────────────────────────────────────────────────
FLAC_LIVELLO = 5      # impostato da --flac-level


def opzioni_codifica(tfmt, tbits):
    if tfmt == "wav":
        return ["-c:a", {16: "pcm_s16le", 24: "pcm_s24le"}.get(tbits, "pcm_s32le")]
    if tfmt == "aiff":
        return ["-c:a", {16: "pcm_s16be", 24: "pcm_s24be"}.get(tbits, "pcm_s32be"),
                "-write_id3v2", "1"]
    if tfmt == "flac":
        o = ["-c:a", "flac", "-compression_level", str(FLAC_LIVELLO)]
        return o + (["-sample_fmt", "s16"] if tbits == 16 else
                    ["-sample_fmt", "s32", "-bits_per_raw_sample", "24"])
    if tfmt == "alac":
        o = ["-c:a", "alac"]
        return o + (["-sample_fmt", "s16p"] if tbits == 16 else
                    ["-sample_fmt", "s32p", "-bits_per_raw_sample", "24"])
    raise ValueError(tfmt)


def pcm_decodifica(bits, flt):
    if flt:
        return "pcm_f32le" if bits <= 32 else "pcm_f64le"
    return {16: "pcm_s16le", 24: "pcm_s24le"}.get(bits, "pcm_s32le")


def esegui(cmd):
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if r.returncode != 0:
        err = (r.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        raise RuntimeError(err[-1] if err else "comando fallito")


def durata_reale(ffmpeg, percorso):
    """Decodifica tutto il file (senza scrivere niente) e restituisce
    (secondi di audio davvero presenti, True se la decodifica ha dato errori).
    Serve solo quando la durata scritta nell'intestazione non torna."""
    r = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-v", "error", "-i", percorso,
                        "-map", "0:a:0", "-vn", "-sn", "-dn", "-f", "null", "-progress", "pipe:1", "-"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    sec = 0.0
    for riga in (r.stdout or b"").decode("utf-8", "replace").splitlines():
        if riga.startswith("out_time_us="):
            try:
                sec = max(sec, int(riga.split("=", 1)[1]) / 1e6)
            except ValueError:
                pass
    # le righe dei decoder di immagini (copertina) non dicono niente sull'audio
    righe = [x for x in (r.stderr or b"").decode("utf-8", "replace").splitlines()
             if x.strip() and not re.match(r"^\[(mjpeg|mjpegb|png|apng|bmp|gif|tiff|webp|jpeg2000|jpegls|image2|qoi)\b",
                                           x.strip(), re.I)]
    errori = r.returncode != 0 or bool(righe)
    return sec, errori


def converti_file(percorso, src, args, outroot, srcroot):
    fmt, sr, bits, durata, flt = src
    tfmt, tsr, tbits = obiettivo(src, args)
    rel = os.path.relpath(percorso, srcroot)
    base = os.path.splitext(percorso)[0]
    # .aif resta .aif se il formato non cambia
    ext = os.path.splitext(percorso)[1] if tfmt == fmt else EXT_OUT[tfmt]
    cambia = (tfmt != fmt) or (tsr != sr) or (tbits != bits)

    if args.inplace:
        dest = base + ext
        if not cambia:
            return "saltato"
        if dest != percorso and os.path.exists(dest):
            raise FileExistsError("esiste già " + os.path.basename(dest))
    else:
        dest = os.path.join(outroot, os.path.splitext(rel)[0] + ext)
        if os.path.exists(dest):
            return "saltato"                         # ripresa: già fatto
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if not cambia:
            if not args.copy_unchanged:
                return "saltato"
            tmp = dest + ".fonocleaner_tmp"
            shutil.copy2(percorso, tmp)
            os.replace(tmp, dest)
            return "copiato"

    cartella = os.path.dirname(dest)
    temporanei = []

    def nuovo_tmp(suffisso):
        fd, p = tempfile.mkstemp(suffix=suffisso, prefix=".fonocleaner_cv_", dir=cartella)
        os.close(fd)
        temporanei.append(p)
        return p

    try:
        finale = nuovo_tmp(ext)
        ff = [args.ffmpeg, "-hide_banner", "-nostats", "-loglevel", "error", "-y"]
        if tsr != sr or tbits != bits:
            # 1) decodifica alla profondità reale  2) SoX  3) codifica finale
            grezzo = nuovo_tmp(".wav")
            esegui(ff + ["-i", percorso, "-map", "0:a:0", "-c:a", pcm_decodifica(bits, flt),
                         grezzo])
            lavorato = nuovo_tmp(".wav")
            cmd = [args.sox, "-G", grezzo, "-b", str(tbits)]
            if tbits >= 24 and not flt:
                cmd += ["-e", "signed-integer"]
            cmd += [lavorato]
            if tsr != sr:
                cmd += ["rate"] + RATE_OPZ + [str(tsr)]
            if flt:
                cmd = [args.sox, "-G", grezzo, "-b", str(tbits), "-e", "signed-integer",
                       lavorato] + (["rate"] + RATE_OPZ + [str(tsr)] if tsr != sr else [])
            esegui(cmd)
            esegui(ff + ["-i", lavorato, "-map", "0:a:0", "-map_metadata", "-1"]
                   + opzioni_codifica(tfmt, tbits) + [finale])
        else:
            esegui(ff + ["-i", percorso, "-map", "0:a:0", "-map_metadata", "-1"]
                   + opzioni_codifica(tfmt, tbits) + [finale])

        if tfmt == "wav":
            wav_pcm_semplice(finale)

        # verifica
        n = mutagen.File(finale)
        if n is None or getattr(n.info, "sample_rate", 0) != tsr:
            raise RuntimeError("verifica frequenza fallita")
        nb = getattr(n.info, "bits_per_sample", 0) or tbits
        if nb != tbits:
            raise RuntimeError("verifica bit fallita (%s invece di %s)" % (nb, tbits))
        lung = getattr(n.info, "length", 0) or 0
        if durata and abs(lung - durata) > 0.5:
            # La durata scritta nel file originale non torna. Due casi:
            #  - l'intestazione è sbagliata ma l'audio è integro: la copia contiene
            #    tutto l'audio, quindi va bene;
            #  - il file è rovinato (troncato, errori di decodifica): non lo scrivo.
            reale, errori = durata_reale(args.ffmpeg, percorso)
            if errori or durata - reale > 0.5:
                # manca audio rispetto a quello dichiarato: il file è danneggiato
                raise RuntimeError("file rovinato: riparalo in Salute › File rotti")
            if abs(lung - reale) > 0.5:
                raise RuntimeError("verifica durata fallita (%.1f s invece di %.1f s)" % (lung, reale))

        try:
            tagmap.copia(percorso, finale)
        except Exception:
            pass                                   # i tag sono un di più
        os.chmod(finale, 0o644)
        os.replace(finale, dest)
        temporanei.remove(finale)
        if args.inplace and dest != percorso:
            os.remove(percorso)                    # nuovo formato pronto: via il vecchio
        return "convertito"
    finally:
        for p in temporanei:
            try:
                os.remove(p)
            except OSError:
                pass


def pausa_stop(control):
    if not control:
        return False
    if os.path.exists(os.path.join(control, "STOP")):
        return True
    while os.path.exists(os.path.join(control, "PAUSE")):
        if os.path.exists(os.path.join(control, "STOP")):
            return True
        time.sleep(1)
    return False


def suffisso_uscita(args):
    parti = []
    if args.format != "same":
        parti.append(NOME_FMT[args.format])
    if args.rate:
        parti.append("48k" if args.rate == 48000 else "441k")
    if args.bits:
        parti.append("%dbit" % args.bits)
    return "-".join(parti)


def descrivi(src, tgt):
    fmt, sr, bits = src[0], src[1], src[2]
    tfmt, tsr, tbits = tgt
    a = "%s %g kHz %d bit" % (NOME_FMT[fmt], sr / 1000, bits)
    b = "%s %g kHz %d bit" % (NOME_FMT[tfmt], tsr / 1000, tbits)
    return a + " -> " + b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--format", default="same", choices=["same", "flac", "aiff", "wav", "alac"])
    ap.add_argument("--rate", type=int, default=0)        # 0 = uguale
    ap.add_argument("--bits", type=int, default=0)        # 0 = uguale
    ap.add_argument("--inplace", type=int, default=0)
    ap.add_argument("--copy-unchanged", type=int, default=1)
    ap.add_argument("--flac-level", type=int, default=5)        # 0 = più veloce, 8 = più piccolo
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--control", default="")
    ap.add_argument("--sox", default="sox")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--ffprobe", default="")
    args = ap.parse_args()
    global FFPROBE
    if args.ffprobe:
        FFPROBE = args.ffprobe
    else:
        cart = os.path.dirname(args.ffmpeg)
        cand = os.path.join(cart, "ffprobe.exe" if os.name == "nt" else "ffprobe") if cart else ""
        FFPROBE = cand if cand and os.path.exists(cand) else (shutil.which("ffprobe") or "ffprobe")
    args.inplace = bool(args.inplace)
    args.copy_unchanged = bool(args.copy_unchanged)
    global FLAC_LIVELLO
    FLAC_LIVELLO = max(0, min(8, args.flac_level))

    d = os.path.normpath(args.dir)
    if not os.path.isdir(d):
        out("ERR cartella non trovata"); return 1
    for nome, p in (("ffmpeg", args.ffmpeg), ("sox", args.sox)):
        if not shutil.which(p) and not os.path.exists(p):
            out("ERR %s non trovato" % nome); return 1
    suff = suffisso_uscita(args)
    if not suff:
        out("ERR Niente da cambiare: scegli un formato, una frequenza o una profondità.")
        return 1
    outroot = d + "-" + suff

    # elenco veloce (solo nomi): la lettura delle intestazioni avviene file per
    # file dentro il lavoro, così la barra avanza dall'inizio alla fine
    elenco = []
    for radice, dirs, files in os.walk(d):
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in SERVIZIO
                         and not x.endswith("-NORM") and not USCITA_PREC.search(x)
                         and not di_sistema(x))
        for nome in sorted(files):
            if nome.startswith(".") or os.path.splitext(nome)[1].lower() not in ESTENSIONI:
                continue
            elenco.append(os.path.join(radice, nome))

    out("TOTAL %d" % len(elenco))

    def leggi(p):
        """(src, riga da stampare) — src None se il file va saltato."""
        rel = os.path.relpath(p, d)
        src = info_file(p)
        if src is None:
            return None, "FAIL illeggibile " + rel
        if src[0] == "lossy":
            return None, "SKIP lossy " + rel
        return src, None

    if args.dry_run:
        conv = salt = 0
        for n, p in enumerate(elenco, 1):
            src, riga = leggi(p)
            if riga:
                out(riga)
            elif src is not None:
                tgt = obiettivo(src, args)
                if (tgt[0], tgt[1], tgt[2]) != (src[0], src[1], src[2]):
                    conv += 1
                    out("DRY %s : %s" % (descrivi(src, tgt), os.path.relpath(p, d)))
                else:
                    salt += 1
            out("PROGRESS %d %d -" % (n, len(elenco)))
        out("SUMMARY conv=%d copiati=0 saltati=%d" % (conv, salt))
        out("DONE 0 0")
        return 0

    def lavora(p):
        src, riga = leggi(p)
        if src is None:
            return ("fail" if riga.startswith("FAIL") else "lossy"), riga
        return converti_file(p, src, args, outroot, d), None

    from concurrent.futures import ThreadPoolExecutor, as_completed
    n = c_conv = c_cop = c_salt = c_fail = 0
    with ThreadPoolExecutor(max(1, args.jobs)) as ex:
        futuri = {}
        for p in elenco:
            if pausa_stop(args.control):
                break
            futuri[ex.submit(lavora, p)] = p
        for fut in as_completed(futuri):
            rel = os.path.relpath(futuri[fut], d)
            try:
                esito, riga = fut.result()
                if riga:
                    out(riga)
            except FileExistsError as e:
                esito = "fail"
                out("FAIL %s %s" % (str(e), rel))
            except Exception as e:
                esito = "fail"
                out("FAIL scrittura %s (%s)" % (rel, str(e)[:120]))
            n += 1
            if esito == "convertito":
                c_conv += 1
            elif esito == "copiato":
                c_cop += 1
            elif esito == "saltato":
                c_salt += 1
            elif esito == "fail":
                c_fail += 1
            out("PROGRESS %d %d %s" % (n, len(elenco), esito))
    out("SUMMARY conv=%d copiati=%d saltati=%d" % (c_conv, c_cop, c_salt))
    out("DONE %d %d" % (c_conv + c_cop, c_fail))
    return 0


if __name__ == "__main__":
    sys.exit(main())
