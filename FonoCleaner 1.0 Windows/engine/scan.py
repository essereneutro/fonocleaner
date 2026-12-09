#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scan.py - motore del "Controllo libreria" di FonoCleaner (stile CleanMyMac).

Una scansione unica e veloce che NON modifica niente. Legge solo nomi, pesi e
intestazioni dei file (non decodifica l'audio). I controlli lenti (loudness,
file rotti, doppioni) li lancia la GUI con i motori che esistono già.

USO:
  scan.py --dir CARTELLA [--rate-target 48000] [--ffmpeg PATH]
  scan.py --dir CARTELLA --remove-empty        (elimina le cartelle vuote)
  scan.py --dir CARTELLA --remove-daw          (file di analisi delle DAW -> quarantena)
  scan.py --dir CARTELLA --bin-ripristina PERCORSO   (quarantena -> file al loro posto)
  scan.py --dir CARTELLA --bin-svuota PERCORSO       (elimina quarantena o copia di FonoCleaner)
  scan.py --dir CARTELLA --fix-traktor         (toglie dai WAV i dati Traktor salvati nel file)

Righe su stdout:
  TOTAL n                        file trovati (per l'avanzamento)
  PROGRESS fatti totali
  AUDIO n byte                   file audio lossless
  FMT formato n byte             wav / aiff / flac / alac
  RES sr bit n byte              risoluzione (es. RES 96000 24 120 8123456789)
  LOSSY n byte                   MP3, AAC e altri lossy
  JUNK tipo n byte               dotunderscore / dsstore / winjunk / daw / nonaudio
  EMPTY n                        cartelle vuote
  HIRES n byte risparmio         file sopra la frequenza target + GB che si liberano
  FLACSAVE n byte risparmio      WAV/AIFF che diventerebbero FLAC + spazio liberato (stima)
  NORMDA n byte                  brani senza il marcatore di normalizzazione (con --norm-valore)
  NORMGIA n                      brani già normalizzati col target attuale (con --norm-valore)
  BIN tipo n byte percorso       quarantene (quarantena / rotti) e copie create da FonoCleaner (copia)
  ELENCO tipo percorso           un file della voce (servizio/daw/nonaudio/lossy/vuote/danorm), max 500 per voce
  LUNGHI n                       percorsi oltre 240 caratteri contati dalla cartella scelta
  LUNGO percorso                 uno di quei percorsi (al massimo 200 righe)
  TRAKTOR n                      WAV con dati Traktor nel file (blocco NITR; solo con --traktor)
  TRAKFIX corretti falliti       (solo con --fix-traktor)
  EMPTYDIR percorso              (solo con --remove-empty) cartella eliminata
  DONE
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import mutagen
    from mutagen.mp4 import MP4
    import normtag
except ImportError:
    print("ERR Manca il modulo mutagen (verrà installato dall'app).", flush=True)
    sys.exit(1)

AUDIO = {".wav": "wav", ".aif": "aiff", ".aiff": "aiff", ".flac": "flac", ".m4a": "alac"}
LOSSY = {".mp3", ".aac", ".ogg", ".opus", ".wma", ".mp2", ".mpc"}
WINJUNK = {"thumbs.db", "desktop.ini", "ehthumbs.db"}
# file di analisi che DAW ed editor lasciano accanto a ogni brano
# (Ableton .asd, Reaper .reapeaks, Adobe Audition/Premiere .pkf e .pk,
#  Sound Forge .sfk, WaveLab .gpk): si rigenerano da soli, si possono togliere
DAW = {".asd", ".reapeaks", ".pkf", ".pk", ".sfk", ".gpk"}
SERVIZIO = ("_QUARANTENA_pulizia", "_ROTTI_quarantena")

# cartelle di sistema di Windows/macOS/Linux sui dischi esterni (cestino, chkdsk,
# indicizzazione): FonoCleaner non ci entra e non le rinomina mai
import re as _re
_SISTEMA = _re.compile(r"^(\$recycle\.bin|recycler|recycled|system volume information|"
                       r"found\.\d{3}|lost\+found|\$windows\.~bt|\$windows\.~ws|msocache)$", _re.I)


def di_sistema(nome):
    return bool(_SISTEMA.match(nome))


def out(riga):
    print(riga, flush=True)


def salta_dir(nome):
    return nome.startswith(".") or nome in SERVIZIO or nome.endswith("-NORM") or di_sistema(nome)


def rapporto_flac(campioni, ffmpeg):
    """Stima quanto pesa un FLAC rispetto al WAV/AIFF originale, comprimendo
    davvero 30 secondi di alcuni file. Ritorna None se non si può stimare."""
    if not campioni or not ffmpeg:
        return None
    tot_in = tot_out = 0
    for p, durata in campioni[:6]:
        fd, tmp = tempfile.mkstemp(suffix=".flac")
        os.close(fd)
        fd2, raw = tempfile.mkstemp(suffix=".wav")
        os.close(fd2)
        try:
            inizio = max(0.0, durata / 3) if durata else 0.0
            base = [ffmpeg, "-v", "error", "-y", "-ss", "%.1f" % inizio, "-t", "30", "-i", p,
                    "-map", "0:a:0", "-map_metadata", "-1"]
            r1 = subprocess.run(base + ["-c:a", "copy", raw], stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
            r2 = subprocess.run(base + ["-c:a", "flac", "-compression_level", "8", tmp],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if r1.returncode == 0 and r2.returncode == 0:
                a, b = os.path.getsize(raw), os.path.getsize(tmp)
                if a > 0 and b > 0:
                    tot_in += a
                    tot_out += b
        except Exception:
            pass
        finally:
            for x in (tmp, raw):
                try:
                    os.remove(x)
                except OSError:
                    pass
    if tot_in == 0:
        return None
    return min(1.0, tot_out / tot_in)


def _solo_spazzatura(nome):
    return nome == ".DS_Store" or nome.startswith("._") or nome.lower() in WINJUNK


def cartelle_vuote(base, rimuovi=False):
    """Cartelle senza file utili (al massimo .DS_Store, ._*, Thumbs.db), anche
    annidate: una cartella che contiene solo cartelle vuote è vuota anche lei.
    Con rimuovi=True le elimina (dal basso verso l'alto)."""
    vuote = set()
    for radice, dirs, files in os.walk(base, topdown=False):
        if radice == base:
            continue
        parti = os.path.relpath(radice, base).split(os.sep)
        if any(salta_dir(x) for x in parti):
            continue
        if all(_solo_spazzatura(f) for f in files) and \
           all(os.path.join(radice, d) in vuote for d in dirs):
            vuote.add(radice)
            if rimuovi:
                try:
                    for f in files:
                        os.remove(os.path.join(radice, f))
                    os.rmdir(radice)
                    out("EMPTYDIR " + os.path.relpath(radice, base))
                except OSError:
                    vuote.discard(radice)
    return vuote


# ── quarantene e copie ───────────────────────────────────────────────────────
QUARANTENE = {"_QUARANTENA_pulizia": "quarantena", "_ROTTI_quarantena": "rotti"}


def _peso_cartella(p):
    n = b = 0
    for radice, _d, files in os.walk(p):
        for f in files:
            try:
                b += os.path.getsize(os.path.join(radice, f))
                n += 1
            except OSError:
                pass
    return n, b


def _schema_copie(base):
    """Cartelle accanto alla libreria create da FonoCleaner: -NORM, quelle di
    Converti (-FLAC-48k-16bit…, -48k…) e le copie dell'Avvio veloce."""
    nome = re.escape(os.path.basename(base))
    pezzo = r"(NORM|FLAC|AIFF|WAV|ALAC|48k|441k|16bit|24bit)"
    return re.compile(r"^" + nome + r"(-" + pezzo + r")+$|^" + nome + r" - (FonoCleaner|Diapason)( \d+)?$")


def trova_bin(base):
    out = []
    for radice, dirs, _f in os.walk(base):
        for d in list(dirs):
            if d in QUARANTENE:
                p = os.path.join(radice, d)
                n, b = _peso_cartella(p)
                out.append((QUARANTENE[d], p, n, b))
                dirs.remove(d)
            elif d.startswith(".") or di_sistema(d):
                dirs.remove(d)
    padre = os.path.dirname(base)
    schema = _schema_copie(base)
    try:
        vicini = sorted(os.listdir(padre))
    except OSError:
        vicini = []
    for v in vicini:
        p = os.path.join(padre, v)
        if os.path.isdir(p) and schema.match(v):
            n, b = _peso_cartella(p)
            out.append(("copia", p, n, b))
    return out


def _bin_valido(base, p):
    p = os.path.normpath(p)
    nome = os.path.basename(p)
    if nome in QUARANTENE:
        return os.path.commonpath([base, p]) == base and p != base
    return os.path.dirname(p) == os.path.dirname(base) and bool(_schema_copie(base).match(nome))


def bin_ripristina(base, p):
    """Rimette i file della quarantena al loro posto (stesso percorso relativo
    rispetto alla cartella che contiene la quarantena). Non sovrascrive mai."""
    p = os.path.normpath(p)
    if not _bin_valido(base, p) or os.path.basename(p) not in QUARANTENE:
        out("ERR percorso non valido"); return
    dest_base = os.path.dirname(p)
    ok = fail = 0
    for radice, _d, files in os.walk(p):
        for f in files:
            src = os.path.join(radice, f)
            rel = os.path.relpath(src, p)
            dst = os.path.join(dest_base, rel)
            if os.path.exists(dst):
                out("FAIL esiste già " + rel); fail += 1; continue
            try:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.move(src, dst)
                ok += 1
            except OSError:
                out("FAIL " + rel); fail += 1
    # tolgo le cartelle rimaste vuote dentro la quarantena (e lei, se vuota)
    for radice, dirs, files in os.walk(p, topdown=False):
        try:
            if not os.listdir(radice):
                os.rmdir(radice)
        except OSError:
            pass
    out("SUMMARY ripristinati=%d" % ok)
    out("DONE %d %d" % (ok, fail))


def bin_svuota(base, p):
    p = os.path.normpath(p)
    if not _bin_valido(base, p):
        out("ERR percorso non valido"); return
    n, _b = _peso_cartella(p)
    try:
        shutil.rmtree(p)
    except OSError as e:
        out("ERR " + str(e)); return
    out("SUMMARY eliminati=%d" % n)
    out("DONE %d 0" % n)


# ── dati Traktor nei WAV ────────────────────────────────────────────────────
# Traktor salva griglia, cue e analisi dentro il WAV, in un sotto-blocco "NITR"
# del blocco LIST/INFO. Se quei dati sono di un'altra versione di Traktor o non
# corrispondono più al file, Traktor dà "ID3-Tags could not be read" e non salva
# i tag. Togliendo il blocco Traktor li ricrea alla prossima analisi (cue e
# griglie restano nella sua collection). L'audio non si tocca.
LIM_PERCORSO = 240


def _id_valido(b):
    return len(b) == 4 and all(32 <= c <= 126 for c in b)


def _blocchi(f):
    """([(id, dimensione, posizione dati)], rotto) dei blocchi di un WAV (solo intestazioni).
    Tollera il byte di riempimento mancante dopo un blocco di lunghezza dispari
    (alcuni programmi di tag non lo scrivono). rotto = True se la lettura si perde."""
    f.seek(0, 2)
    fine = f.tell()
    f.seek(0)
    h = f.read(12)
    if len(h) < 12 or h[:4] != b"RIFF" or h[8:12] != b"WAVE":
        return None, False
    out, pos = [], 12
    while pos + 8 <= fine:
        f.seek(pos)
        h = f.read(8)
        cid, sz = h[:4], int.from_bytes(h[4:8], "little")
        if not _id_valido(cid) or pos + 8 + sz > fine + 1:
            return out, True
        out.append((cid, sz, pos + 8))
        nxt = pos + 8 + sz + (sz & 1)
        if sz & 1 and nxt + 8 <= fine:
            f.seek(nxt)
            if not _id_valido(f.read(4)):
                f.seek(nxt - 1)
                if _id_valido(f.read(4)):
                    nxt -= 1                   # riempimento mancante
        pos = nxt
    return out, False


def _info_senza_nitr(d):
    """Contenuto di un LIST/INFO senza i sotto-blocchi NITR. None se non ce n'erano
    o se i sotto-blocchi non tornano esatti (allora non è un vero LIST/INFO)."""
    if d[:4] != b"INFO":
        return None
    j, keep, tolti = 4, b"INFO", False
    while j + 8 <= len(d):
        s = d[j:j + 4]
        ss = int.from_bytes(d[j + 4:j + 8], "little")
        if not _id_valido(s) or j + 8 + ss > len(d):
            return None
        blocco = d[j:j + 8 + ss] + (b"\0" if ss & 1 else b"")
        if s == b"NITR":
            tolti = True
        else:
            keep += blocco
        j += 8 + ss + (ss & 1)
    return keep if tolti else None


def _nitr_cercando(dati):
    """Ripiego per WAV con blocchi storti: cerca i LIST/INFO con NITR leggendo il
    file come byte. [(inizio, lunghezza, nuovo contenuto)]; solo LIST che tornano esatti."""
    trovati, i = [], dati.find(b"LIST", 12)
    while i != -1:
        sz = int.from_bytes(dati[i + 4:i + 8], "little")
        if dati[i + 8:i + 12] == b"INFO" and i + 8 + sz <= len(dati):
            k = _info_senza_nitr(dati[i + 8:i + 8 + sz])
            if k is not None:
                lung = 8 + sz + (1 if sz & 1 and dati[i + 8 + sz:i + 9 + sz] == b"\0" else 0)
                trovati.append((i, lung, k))
                i = dati.find(b"LIST", i + lung)
                continue
        i = dati.find(b"LIST", i + 4)
    return trovati


def _nitr_nei_blocchi(f, bl):
    nuovi = {}
    for cid, sz, pos in bl:
        if cid == b"LIST" and sz < 4 * 1024 * 1024:
            f.seek(pos)
            k = _info_senza_nitr(f.read(sz))
            if k is not None:
                nuovi[pos] = k
    return nuovi


def ha_nitr(p):
    """True se il WAV contiene dati Traktor (blocco NITR dentro LIST/INFO)."""
    try:
        with open(p, "rb") as f:
            bl, rotto = _blocchi(f)
            if bl is None:
                return False
            if _nitr_nei_blocchi(f, bl):
                return True
            if rotto:
                f.seek(0)
                dati = f.read()
                return b"NITR" in dati and bool(_nitr_cercando(dati))
    except OSError:
        pass
    return False


def _riscrivi_cercando(p):
    with open(p, "rb") as f:
        dati = f.read()
    trovati = _nitr_cercando(dati)
    if not trovati:
        return False
    out, da = bytearray(), 0
    for i, lung, k in trovati:
        out += dati[da:i]
        if len(k) > 4:
            out += b"LIST" + len(k).to_bytes(4, "little") + k + (b"\0" if len(k) & 1 else b"")
        da = i + lung
    out += dati[da:]
    out[4:8] = (len(out) - 8).to_bytes(4, "little")
    tmp = p + ".fonocleaner_tmp"
    with open(tmp, "wb") as fo:
        fo.write(out)
    shutil.copystat(p, tmp)
    os.replace(tmp, p)
    return True


def togli_nitr(p):
    """Toglie SOLO i blocchi NITR (dati Traktor); il resto del file resta uguale.
    Se LIST sta dopo l'audio riscrive solo la coda del file (veloce); altrimenti
    riscrive il file in una copia e la sostituisce."""
    with open(p, "rb") as f:
        bl, rotto = _blocchi(f)
        if not bl:
            return False
        nuovi = _nitr_nei_blocchi(f, bl)
    if not nuovi:
        return _riscrivi_cercando(p) if rotto else False
    if rotto:
        return _riscrivi_cercando(p)           # struttura storta: tocco solo i byte del NITR

    def scrivi_blocco(fo, fi, cid, sz, pos):
        if pos in nuovi:
            k = nuovi[pos]
            if len(k) > 4:                     # LIST vuoto: lo tolgo del tutto
                fo.write(b"LIST" + len(k).to_bytes(4, "little") + k + (b"\0" if len(k) & 1 else b""))
            return
        fo.write(cid + sz.to_bytes(4, "little"))
        fi.seek(pos)
        resto = sz
        while resto > 0:
            b = fi.read(min(resto, 1 << 20))
            if not b:
                break
            fo.write(b)
            resto -= len(b)
        if sz & 1:
            fo.write(b"\0")
    primo = min(nuovi)
    ultimo_audio = max((pos for cid, sz, pos in bl if cid == b"data"), default=0)
    if primo > ultimo_audio:
        # coda: tutti i blocchi da LIST in poi (piccoli: tag, copertina)
        import io
        with open(p, "rb") as fi:
            coda = io.BytesIO()
            for cid, sz, pos in bl:
                if pos >= primo:
                    scrivi_blocco(coda, fi, cid, sz, pos)
        with open(p, "r+b") as fo:
            fo.seek(primo - 8)
            fo.write(coda.getvalue())
            fo.truncate()
            tot = fo.tell()
            fo.seek(4)
            fo.write((tot - 8).to_bytes(4, "little"))
        return True
    tmp = p + ".fonocleaner_tmp"
    with open(p, "rb") as fi, open(tmp, "wb") as fo:
        fo.write(b"RIFF\0\0\0\0WAVE")
        for cid, sz, pos in bl:
            scrivi_blocco(fo, fi, cid, sz, pos)
        tot = fo.tell()
        fo.seek(4)
        fo.write((tot - 8).to_bytes(4, "little"))
    shutil.copystat(p, tmp)
    os.replace(tmp, p)
    return True


def correggi_traktor(base):
    ok = ko = 0
    elenco = []
    for radice, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if not salta_dir(d)]
        for n in files:
            if not n.startswith(".") and n.lower().endswith(".wav"):
                elenco.append(os.path.join(radice, n))
    out("TOTAL %d" % len(elenco))
    for i, p in enumerate(elenco, 1):
        if ha_nitr(p):
            try:
                if togli_nitr(p):
                    ok += 1
            except Exception:
                ko += 1
                out("FAIL " + os.path.relpath(p, base))
        if i % 50 == 0 or i == len(elenco):
            out("PROGRESS %d %d" % (i, len(elenco)))
    out("TRAKFIX %d %d" % (ok, ko))
    out("DONE")


def rimuovi_daw(base):
    """Sposta i file di analisi delle DAW in _QUARANTENA_pulizia (reversibile:
    si ripristinano o si svuotano da Quarantene e copie)."""
    q = os.path.join(base, "_QUARANTENA_pulizia")
    ok = fail = 0
    for radice, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if not salta_dir(d)]
        for n in files:
            if os.path.splitext(n)[1].lower() not in DAW:
                continue
            src = os.path.join(radice, n)
            dst = os.path.join(q, os.path.relpath(src, base))
            try:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                if os.path.exists(dst):
                    os.remove(src)            # copia identica già in quarantena
                else:
                    shutil.move(src, dst)
                ok += 1
            except OSError:
                fail += 1
    out("SUMMARY daw=%d" % ok)
    out("DONE %d %d" % (ok, fail))


def rimuovi_vuote(base):
    n = len(cartelle_vuote(base, rimuovi=True))
    out("SUMMARY vuote=%d" % n)
    out("DONE %d 0" % n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--rate-target", type=int, default=48000)
    ap.add_argument("--ffmpeg", default="")
    ap.add_argument("--remove-empty", action="store_true")
    ap.add_argument("--remove-daw", action="store_true")
    ap.add_argument("--norm-valore", default="")
    ap.add_argument("--bin-ripristina", default="")
    ap.add_argument("--bin-svuota", default="")
    ap.add_argument("--fix-traktor", action="store_true")
    ap.add_argument("--traktor", action="store_true")      # cerca i dati Traktor nei WAV (a scelta)
    ap.add_argument("--solo-traktor", action="store_true")  # conta solo i WAV con dati Traktor (Riparazioni)
    args = ap.parse_args()

    base = os.path.normpath(args.dir)
    if not os.path.isdir(base):
        out("ERR cartella non trovata")
        return 1
    if args.remove_empty:
        rimuovi_vuote(base)
        return 0
    if args.remove_daw:
        rimuovi_daw(base)
        return 0
    if args.bin_ripristina:
        bin_ripristina(base, args.bin_ripristina)
        return 0
    if args.bin_svuota:
        bin_svuota(base, args.bin_svuota)
        return 0
    if args.fix_traktor:
        correggi_traktor(base)
        return 0
    if args.solo_traktor:
        elenco = []
        for radice, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if not salta_dir(d)]
            elenco += [os.path.join(radice, n) for n in files
                       if not n.startswith(".") and n.lower().endswith(".wav")]
        out("TOTAL %d" % len(elenco))
        n = 0
        for i, p in enumerate(elenco, 1):
            n += ha_nitr(p)
            if i % 50 == 0 or i == len(elenco):
                out("PROGRESS %d %d" % (i, len(elenco)))
        out("TRAKTOR %d" % n)
        out("DONE")
        return 0

    # 1) elenco (veloce: solo nomi e pesi)
    tutti = []
    elenco_vuote = sorted(cartelle_vuote(base))
    vuote = len(elenco_vuote)
    elenchi = {k: [] for k in ("servizio", "daw", "nonaudio", "lossy", "vuote", "danorm")}
    MAXEL = 500

    def metti(tipo, percorso):
        if len(elenchi[tipo]) < MAXEL:
            elenchi[tipo].append(os.path.relpath(percorso, base).replace(os.sep, "/"))
    for v in elenco_vuote:
        metti("vuote", v)
    lunghi = []                  # percorsi troppo lunghi per Windows e chiavette
    nome_base = os.path.basename(base)
    for radice, dirs, files in os.walk(base):
        dirs[:] = sorted(d for d in dirs if not salta_dir(d))
        for nome in files:
            tutti.append(os.path.join(radice, nome))
        for nome in dirs + [f for f in files if not f.startswith(".")]:
            rel = nome_base + "/" + os.path.relpath(os.path.join(radice, nome), base).replace(os.sep, "/")
            if len(rel) > LIM_PERCORSO:
                lunghi.append(rel)
    out("TOTAL %d" % len(tutti))

    fmt = {}          # formato -> [n, byte]
    res = {}          # (sr, bit) -> [n, byte]
    junk = {"dotunderscore": [0, 0], "dsstore": [0, 0], "winjunk": [0, 0], "daw": [0, 0], "nonaudio": [0, 0]}
    lossy = [0, 0]
    audio = [0, 0]
    hires = [0, 0, 0]
    pcm = []          # (percorso, durata, byte) dei WAV/AIFF, per la stima FLAC
    pcm_byte = 0
    normda = [0, 0]
    normgia = 0                  # brani già marcati col target attuale
    traktor = 0                  # WAV con dati Traktor nel file

    for i, p in enumerate(tutti, 1):
        if i % 50 == 0 or i == len(tutti):
            out("PROGRESS %d %d" % (i, len(tutti)))
        nome = os.path.basename(p)
        try:
            peso = os.path.getsize(p)
        except OSError:
            continue
        ext = os.path.splitext(nome)[1].lower()
        if nome.startswith("._"):
            junk["dotunderscore"][0] += 1; junk["dotunderscore"][1] += peso; metti("servizio", p); continue
        if nome == ".DS_Store":
            junk["dsstore"][0] += 1; junk["dsstore"][1] += peso; metti("servizio", p); continue
        if nome.lower() in WINJUNK:
            junk["winjunk"][0] += 1; junk["winjunk"][1] += peso; metti("servizio", p); continue
        if nome.startswith("."):
            continue
        if ext in DAW:
            junk["daw"][0] += 1; junk["daw"][1] += peso; metti("daw", p); continue
        if ext in LOSSY:
            lossy[0] += 1; lossy[1] += peso; metti("lossy", p); continue
        if ext not in AUDIO:
            junk["nonaudio"][0] += 1; junk["nonaudio"][1] += peso; metti("nonaudio", p); continue
        try:
            m = mutagen.File(p)
        except Exception:
            m = None
        if m is None or not getattr(m, "info", None):
            # illeggibile: lo conto come audio, i file rotti li trova Salute
            audio[0] += 1; audio[1] += peso
            continue
        if isinstance(m, MP4) and not (getattr(m.info, "codec", "") or "").lower().startswith("alac"):
            lossy[0] += 1; lossy[1] += peso; metti("lossy", p); continue
        f = AUDIO[ext]
        audio[0] += 1; audio[1] += peso
        fmt.setdefault(f, [0, 0]); fmt[f][0] += 1; fmt[f][1] += peso
        sr = getattr(m.info, "sample_rate", 0) or 0
        bits = getattr(m.info, "bits_per_sample", 0) or 0
        res.setdefault((sr, bits), [0, 0]); res[(sr, bits)][0] += 1; res[(sr, bits)][1] += peso
        if sr > args.rate_target:
            hires[0] += 1
            hires[1] += peso
            hires[2] += int(peso * (1 - args.rate_target / sr))
        if args.norm_valore:
            if normtag.leggi_da(m) != args.norm_valore:
                normda[0] += 1
                normda[1] += peso
                metti("danorm", p)
            else:
                normgia += 1
        if args.traktor and f == "wav" and ha_nitr(p):
            traktor += 1
        if f in ("wav", "aiff"):
            pcm.append((p, getattr(m.info, "length", 0) or 0, peso))
            pcm_byte += peso

    out("AUDIO %d %d" % tuple(audio))
    for f, (n, b) in sorted(fmt.items()):
        out("FMT %s %d %d" % (f, n, b))
    for (sr, bits), (n, b) in sorted(res.items()):
        out("RES %d %d %d %d" % (sr, bits, n, b))
    out("LOSSY %d %d" % tuple(lossy))
    for k, (n, b) in junk.items():
        out("JUNK %s %d %d" % (k, n, b))
    out("EMPTY %d" % vuote)
    out("HIRES %d %d %d" % tuple(hires))
    if args.norm_valore:
        out("NORMDA %d %d" % tuple(normda))
        out("NORMGIA %d" % normgia)
    for tipo, righe in elenchi.items():
        for r in righe:
            out("ELENCO %s %s" % (tipo, r))
    out("LUNGHI %d" % len(lunghi))
    for rel in lunghi[:200]:
        out("LUNGO " + rel)
    if args.traktor:
        out("TRAKTOR %d" % traktor)
    for tipo, p, n, b in trova_bin(base):
        out("BIN %s %d %d %s" % (tipo, n, b, p))

    if pcm:
        # campioni distribuiti su tutta la libreria (non solo i primi file)
        passo = max(1, len(pcm) // 6)
        campioni = [(p, d) for p, d, _ in pcm[::passo]]
        r = rapporto_flac(campioni, args.ffmpeg)
        risparmio = int(pcm_byte * (1 - r)) if r is not None else 0
        out("FLACSAVE %d %d %d" % (len(pcm), pcm_byte, risparmio))
    else:
        out("FLACSAVE 0 0 0")
    out("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
