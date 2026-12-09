#!/usr/bin/env python3
# copytags.py — FonoCleaner
# Copia TUTTI i tag e le copertine da un file audio a un altro.
# Uso: python3 copytags.py ORIGINALE NUOVO [MARCATORE]
# Con MARCATORE scrive anche il tag FONOCLEANER_NORM (vedi normtag.py).
# Serve dopo la normalizzazione: ffmpeg riscrive l'audio ma su WAV e AIFF
# non riporta i tag ID3 né la copertina. Qui li ricopiamo tali e quali.
# Esce con 0 se tutto ok, 1 se non è riuscito (l'audio resta comunque valido).
import sys

try:
    import mutagen
    from mutagen.flac import FLAC
    from mutagen.id3 import ID3
    from mutagen.mp4 import MP4
except ImportError:
    sys.exit(1)


def copia(src, dst):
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


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit(1)
    try:
        ok = copia(sys.argv[1], sys.argv[2])
    except Exception:
        ok = False
    if len(sys.argv) == 4:
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import normtag
        normtag.segna(sys.argv[2], sys.argv[3])
    sys.exit(0 if ok else 1)
