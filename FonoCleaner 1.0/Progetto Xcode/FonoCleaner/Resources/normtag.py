#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
normtag.py - FonoCleaner: il "marcatore" dei brani già normalizzati.

Dopo la normalizzazione FonoCleaner scrive nel file un tag invisibile
FONOCLEANER_NORM = "-16.0 LUFS -1.0 dBTP" (target e ceiling usati).
Così sa quali brani sono già a posto: li salta e il Controllo conta solo
quelli nuovi. Se cambi target o ceiling, il marcatore non corrisponde più
e il brano viene normalizzato di nuovo.

  FLAC  -> commento Vorbis FONOCLEANER_NORM
  WAV/AIFF -> frame ID3 TXXX:FONOCLEANER_NORM
  M4A   -> atomo ----:com.apple.iTunes:FONOCLEANER_NORM

USO:
  normtag.py valore TARGET CEILING            -> stampa il valore del marcatore
  normtag.py segna FILE VALORE                -> scrive il marcatore
  normtag.py list --dir CARTELLA --valore V   -> stampa (relativi) i file già marcati con V
"""
import os
import sys

CHIAVE = "FONOCLEANER_NORM"
FF = "----:com.apple.iTunes:" + CHIAVE
# nome precedente dell'app: i brani segnati da Diapason restano riconosciuti
VECCHIE = ("DIAPASON_NORM",)
AUDIO = {".wav", ".aif", ".aiff", ".flac", ".m4a"}
SERVIZIO = ("_QUARANTENA_pulizia", "_ROTTI_quarantena")

# cartelle di sistema di Windows/macOS/Linux sui dischi esterni (cestino, chkdsk,
# indicizzazione): FonoCleaner non ci entra e non le rinomina mai
import re as _re
_SISTEMA = _re.compile(r"^(\$recycle\.bin|recycler|recycled|system volume information|"
                       r"found\.\d{3}|lost\+found|\$windows\.~bt|\$windows\.~ws|msocache)$", _re.I)


def di_sistema(nome):
    return bool(_SISTEMA.match(nome))

try:
    import mutagen
    from mutagen.flac import FLAC
    from mutagen.id3 import ID3, TXXX
    from mutagen.mp4 import MP4, MP4FreeForm
except ImportError:          # senza mutagen: nessun marcatore, si normalizza tutto
    mutagen = None


def valore(target, ceiling):
    return "%.1f LUFS %.1f dBTP" % (float(target), float(ceiling))


def leggi_da(m):
    """Marcatore da un oggetto mutagen già aperto (o None)."""
    if m is None or m.tags is None:
        return None
    t = m.tags
    try:
        for k in (CHIAVE,) + VECCHIE:
            if isinstance(m, FLAC):
                v = t.get(k)
                if v:
                    return str(v[0])
            elif isinstance(m, MP4):
                v = t.get("----:com.apple.iTunes:" + k)
                if v:
                    return bytes(v[0]).decode("utf-8", "replace")
            elif isinstance(t, ID3):
                fr = t.get("TXXX:" + k)
                if fr and fr.text:
                    return str(fr.text[0])
    except Exception:
        return None
    return None


def leggi(percorso):
    if mutagen is None:
        return None
    try:
        return leggi_da(mutagen.File(percorso))
    except Exception:
        return None


def segna(percorso, val):
    """Scrive il marcatore. True se riuscito."""
    if mutagen is None:
        return False
    try:
        m = mutagen.File(percorso)
        if m is None:
            return False
        if m.tags is None:
            m.add_tags()
        if isinstance(m, FLAC):
            for k in VECCHIE:                  # tolgo il marcatore col nome vecchio
                if k in m.tags:
                    del m.tags[k]
            m.tags[CHIAVE] = val
            m.save()
        elif isinstance(m, MP4):
            for k in VECCHIE:
                m.tags.pop("----:com.apple.iTunes:" + k, None)
            m.tags[FF] = [MP4FreeForm(val.encode("utf-8"))]
            m.save()
        elif isinstance(m.tags, ID3):
            for k in VECCHIE:
                m.tags.delall("TXXX:" + k)
            m.tags.setall("TXXX:" + CHIAVE, [TXXX(encoding=3, desc=CHIAVE, text=[val])])
            ver = m.tags.version[1] if m.tags.version[1] in (3, 4) else 3
            m.save(v2_version=ver)
        else:
            return False
        return True
    except Exception:
        return False


def elenco_marcati(base, val):
    for radice, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in SERVIZIO
                   and not d.endswith("-NORM") and not di_sistema(d)]
        for n in files:
            if n.startswith(".") or os.path.splitext(n)[1].lower() not in AUDIO:
                continue
            p = os.path.join(radice, n)
            if leggi(p) == val:
                yield os.path.relpath(p, base)


def main(argv):
    if len(argv) >= 3 and argv[0] == "valore":
        print(valore(argv[1], argv[2]))
        return 0
    if len(argv) == 3 and argv[0] == "ha":
        # già marcato con questo valore? (uscita 0 = sì) — controllo file per file
        return 0 if leggi(argv[1]) == argv[2] else 1
    if len(argv) == 3 and argv[0] == "segna":
        return 0 if segna(argv[1], argv[2]) else 1
    if argv and argv[0] == "list":
        import argparse
        ap = argparse.ArgumentParser()
        ap.add_argument("--dir", required=True)
        ap.add_argument("--valore", required=True)
        a = ap.parse_args(argv[1:])
        for rel in elenco_marcati(os.path.normpath(a.dir), a.valore):
            # su Windows / Mac i separatori del sistema; bash confronta con "$rel"
            print(rel.replace(os.sep, "/"), flush=True)
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
