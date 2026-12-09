#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tagmap.py - FonoCleaner: copia tag e copertine da un file audio a un altro,
anche tra formati diversi (FLAC <-> WAV/AIFF <-> ALAC).

- Stessa "famiglia" di tag (FLAC->FLAC, WAV/AIFF->WAV/AIFF, M4A->M4A):
  copia integrale, senza perdere nulla.
- Famiglie diverse (Vorbis <-> ID3 <-> MP4): passa per un dizionario comune
  con i campi usati da DJ e audiofili (titolo, artista, album, anno, genere,
  traccia, disco, etichetta, catalogo, BPM, tonalità, ISRC, commento...).
  I campi personalizzati sconosciuti viaggiano come TXXX / freeform / Vorbis.
- Copertine: FLAC PICTURE <-> ID3 APIC <-> MP4 covr.

Uso da riga di comando: tagmap.py ORIGINALE NUOVO  (exit 0 = ok)
"""
import sys

import mutagen
from mutagen.flac import FLAC, Picture
from mutagen.id3 import (ID3, Frames, TXXX, COMM, APIC, TRCK, TPOS, TBPM,
                         TIT2, TPE1, TALB, TPE2, TDRC, TCON, TCOM, TPUB,
                         TKEY, TSRC, TIT1, TCOP, TPE3, USLT)
from mutagen.mp4 import MP4, MP4Cover, MP4FreeForm

# campo comune -> (Vorbis, frame ID3, atomo MP4)
CAMPI = [
    ("title",       "TITLE",         TIT2, "\xa9nam"),
    ("artist",      "ARTIST",        TPE1, "\xa9ART"),
    ("album",       "ALBUM",         TALB, "\xa9alb"),
    ("albumartist", "ALBUMARTIST",   TPE2, "aART"),
    ("date",        "DATE",          TDRC, "\xa9day"),
    ("genre",       "GENRE",         TCON, "\xa9gen"),
    ("composer",    "COMPOSER",      TCOM, "\xa9wrt"),
    ("grouping",    "GROUPING",      TIT1, "\xa9grp"),
    ("copyright",   "COPYRIGHT",     TCOP, "cprt"),
    ("conductor",   "CONDUCTOR",     TPE3, None),
    ("label",       "LABEL",         TPUB, None),
    ("key",         "INITIALKEY",    TKEY, None),
    ("isrc",        "ISRC",          TSRC, None),
]
# alias Vorbis letti in ingresso
ALIAS_VORBIS = {
    "YEAR": "date", "ORGANIZATION": "label", "PUBLISHER": "label",
    "KEY": "key", "ALBUM ARTIST": "albumartist", "DESCRIPTION": "comment",
}
# chiavi MP4 freeform (iTunes) per i campi senza atomo standard
FREEFORM = {"label": "LABEL", "key": "initialkey", "isrc": "ISRC",
            "catalognumber": "CATALOGNUMBER", "conductor": "CONDUCTOR"}
FF = "----:com.apple.iTunes:"

TECNICI_VORBIS = {"ENCODER", "VENDOR", "REPLAYGAIN_TRACK_GAIN", "REPLAYGAIN_TRACK_PEAK",
                  "REPLAYGAIN_ALBUM_GAIN", "REPLAYGAIN_ALBUM_PEAK", "ENCODED_BY"}


def famiglia(m):
    if isinstance(m, FLAC):
        return "vorbis"
    if isinstance(m, MP4):
        return "mp4"
    if m is not None and (isinstance(m.tags, ID3) or type(m).__name__ in ("WAVE", "AIFF")):
        return "id3"
    return None


def _num(s):
    """'3/12' -> (3, 12); '3' -> (3, 0)"""
    try:
        a, _, b = str(s).partition("/")
        return int(a or 0), int(b or 0)
    except ValueError:
        return 0, 0


# ── lettura in un dizionario comune ──────────────────────────────────────────
def leggi(m):
    """Ritorna (campi: dict[str, list[str]], extra: dict[str, list[str]], immagini: list[(mime, tipo, desc, dati)])"""
    campi, extra, img = {}, {}, []
    fam = famiglia(m)
    t = m.tags
    if fam == "vorbis":
        noti = {v: c for c, v, _, _ in CAMPI}
        for k in (t.keys() if t else []):
            K = k.upper()
            vals = [str(x) for x in t[k]]
            if K in noti:
                campi[noti[K]] = vals
            elif K in ALIAS_VORBIS:
                campi.setdefault(ALIAS_VORBIS[K], vals)
            elif K == "TRACKNUMBER":
                campi["track"] = vals
            elif K in ("TRACKTOTAL", "TOTALTRACKS"):
                campi["tracktotal"] = vals
            elif K == "DISCNUMBER":
                campi["disc"] = vals
            elif K in ("DISCTOTAL", "TOTALDISCS"):
                campi["disctotal"] = vals
            elif K == "BPM":
                campi["bpm"] = vals
            elif K == "COMMENT":
                campi["comment"] = vals
            elif K == "LYRICS" or K == "UNSYNCEDLYRICS":
                campi["lyrics"] = vals
            elif K == "CATALOGNUMBER":
                campi["catalognumber"] = vals
            elif K not in TECNICI_VORBIS:
                extra[K] = vals
        for p in m.pictures:
            img.append((p.mime, p.type, p.desc, p.data))
    elif fam == "id3" and t is not None:
        for c, _, cls, _ in CAMPI:
            fr = t.get(cls.__name__)
            if fr is not None and fr.text:
                campi[c] = [str(x) for x in fr.text]
        if "TRCK" in t:
            n, tot = _num(t["TRCK"].text[0])
            if n: campi["track"] = [str(n)]
            if tot: campi["tracktotal"] = [str(tot)]
        if "TPOS" in t:
            n, tot = _num(t["TPOS"].text[0])
            if n: campi["disc"] = [str(n)]
            if tot: campi["disctotal"] = [str(tot)]
        if "TBPM" in t and t["TBPM"].text:
            campi["bpm"] = [str(t["TBPM"].text[0])]
        comm = [f for f in t.getall("COMM") if f.text]
        if comm:
            campi["comment"] = [str(comm[0].text[0])]
        usl = t.getall("USLT")
        if usl:
            campi["lyrics"] = [usl[0].text]
        for f in t.getall("TXXX"):
            K = f.desc.upper()
            if K in ("CATALOGNUMBER", "CATALOG NUMBER"):
                campi["catalognumber"] = [str(x) for x in f.text]
            elif K and K not in TECNICI_VORBIS:
                extra[K] = [str(x) for x in f.text]
        for f in t.getall("APIC"):
            img.append((f.mime, int(f.type), f.desc, f.data))
    elif fam == "mp4" and t is not None:
        for c, _, _, atom in CAMPI:
            if atom and atom in t:
                campi[c] = [str(x) for x in t[atom]]
        if "trkn" in t and t["trkn"]:
            n, tot = t["trkn"][0]
            if n: campi["track"] = [str(n)]
            if tot: campi["tracktotal"] = [str(tot)]
        if "disk" in t and t["disk"]:
            n, tot = t["disk"][0]
            if n: campi["disc"] = [str(n)]
            if tot: campi["disctotal"] = [str(tot)]
        if "tmpo" in t and t["tmpo"]:
            campi["bpm"] = [str(t["tmpo"][0])]
        if "\xa9cmt" in t:
            campi["comment"] = [str(t["\xa9cmt"][0])]
        if "\xa9lyr" in t:
            campi["lyrics"] = [str(t["\xa9lyr"][0])]
        inv = {v.upper(): k for k, v in FREEFORM.items()}
        for k in t.keys():
            if not k.startswith(FF):
                continue
            nome = k[len(FF):]
            vals = []
            for v in t[k]:
                try:
                    vals.append(bytes(v).decode("utf-8", "replace"))
                except Exception:
                    pass
            if nome.upper() in inv:
                campi[inv[nome.upper()]] = vals
            elif nome.upper() not in TECNICI_VORBIS and not nome.startswith("iTun"):
                extra[nome.upper()] = vals
        for c in t.get("covr", []):
            mime = "image/png" if c.imageformat == MP4Cover.FORMAT_PNG else "image/jpeg"
            img.append((mime, 3, "", bytes(c)))
    return campi, extra, img


# ── scrittura dal dizionario comune ──────────────────────────────────────────
def scrivi(m, campi, extra, img):
    fam = famiglia(m)
    if m.tags is None:
        m.add_tags()
    t = m.tags
    if fam == "vorbis":
        t.clear()
        mappa = {c: v for c, v, _, _ in CAMPI}
        for c, vals in campi.items():
            if c in mappa:
                t[mappa[c]] = vals
        speciali = {"track": "TRACKNUMBER", "tracktotal": "TRACKTOTAL", "disc": "DISCNUMBER",
                    "disctotal": "DISCTOTAL", "bpm": "BPM", "comment": "COMMENT",
                    "lyrics": "LYRICS", "catalognumber": "CATALOGNUMBER"}
        for c, k in speciali.items():
            if c in campi:
                t[k] = campi[c]
        for k, vals in extra.items():
            t[k] = vals
        m.clear_pictures()
        for mime, tipo, desc, dati in img:
            p = Picture()
            p.mime, p.type, p.desc, p.data = mime, tipo, desc or "", dati
            m.add_picture(p)
        m.save()
    elif fam == "id3":
        t.clear()
        for c, _, cls, _ in CAMPI:
            if c in campi:
                t.add(cls(encoding=3, text=campi[c]))
        if "track" in campi:
            v = campi["track"][0] + ("/" + campi["tracktotal"][0] if "tracktotal" in campi else "")
            t.add(TRCK(encoding=3, text=v))
        if "disc" in campi:
            v = campi["disc"][0] + ("/" + campi["disctotal"][0] if "disctotal" in campi else "")
            t.add(TPOS(encoding=3, text=v))
        if "bpm" in campi:
            t.add(TBPM(encoding=3, text=campi["bpm"][:1]))
        if "comment" in campi:
            t.add(COMM(encoding=3, lang="eng", desc="", text=campi["comment"][:1]))
        if "lyrics" in campi:
            t.add(USLT(encoding=3, lang="eng", desc="", text=campi["lyrics"][0]))
        if "catalognumber" in campi:
            t.add(TXXX(encoding=3, desc="CATALOGNUMBER", text=campi["catalognumber"]))
        for k, vals in extra.items():
            t.add(TXXX(encoding=3, desc=k, text=vals))
        for i, (mime, tipo, desc, dati) in enumerate(img):
            # descrizioni uguali si sovrascrivono in ID3: le rendo uniche
            d = desc or ("Cover" if i == 0 else "Cover %d" % (i + 1))
            t.add(APIC(encoding=3, mime=mime, type=tipo, desc=d, data=dati))
        m.save(v2_version=3)   # ID3v2.3: il più compatibile con Rekordbox/Serato
    elif fam == "mp4":
        t.clear()
        for c, _, _, atom in CAMPI:
            if atom and c in campi:
                t[atom] = campi[c]
        if "track" in campi:
            t["trkn"] = [(_num(campi["track"][0])[0], int(_num(campi.get("tracktotal", ["0"])[0])[0]))]
        if "disc" in campi:
            t["disk"] = [(_num(campi["disc"][0])[0], int(_num(campi.get("disctotal", ["0"])[0])[0]))]
        if "bpm" in campi:
            try:
                t["tmpo"] = [int(round(float(campi["bpm"][0])))]
            except ValueError:
                pass
        if "comment" in campi:
            t["\xa9cmt"] = campi["comment"][:1]
        if "lyrics" in campi:
            t["\xa9lyr"] = campi["lyrics"][:1]
        for c, nome in FREEFORM.items():
            if c in campi:
                t[FF + nome] = [MP4FreeForm(v.encode("utf-8")) for v in campi[c]]
        for k, vals in extra.items():
            t[FF + k] = [MP4FreeForm(v.encode("utf-8")) for v in vals]
        cover = []
        for mime, tipo, desc, dati in img:
            fmt = MP4Cover.FORMAT_PNG if "png" in (mime or "") else MP4Cover.FORMAT_JPEG
            cover.append(MP4Cover(dati, imageformat=fmt))
        if cover:
            t["covr"] = cover
        m.save()


def copia_identica(s, d):
    """Stessa famiglia di tag: copia integrale."""
    fam = famiglia(s)
    if fam == "vorbis":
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
    elif fam == "id3":
        if d.tags is None:
            d.add_tags()
        d.tags.clear()
        for frame in s.tags.values():
            d.tags.add(frame)
        ver = s.tags.version[1] if s.tags.version[1] in (3, 4) else 3
        d.save(v2_version=ver)
    elif fam == "mp4":
        if d.tags is None:
            d.add_tags()
        d.tags.clear()
        for k, v in s.tags.items():
            d.tags[k] = v
        d.save()


def copia(src, dst):
    """Copia tag e copertine da src a dst. True se riuscito (o niente da copiare)."""
    s = mutagen.File(src)
    d = mutagen.File(dst)
    if s is None or d is None:
        return False
    fs, fd = famiglia(s), famiglia(d)
    if fs is None or fd is None:
        return False
    if fs == "vorbis":
        vuoto = not (s.tags and len(s.tags.keys())) and not s.pictures
    else:
        vuoto = not s.tags or not len(s.tags.keys())
    if vuoto:
        return True
    if fs == fd:
        copia_identica(s, d)
    else:
        scrivi(d, *leggi(s))
    return True


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(1)
    try:
        sys.exit(0 if copia(sys.argv[1], sys.argv[2]) else 1)
    except Exception:
        sys.exit(1)
