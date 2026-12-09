"""
cleanup.py - motore di pulizia (scheda Pulizia). Porting fedele di cleanup.sh.

USO:
  python -I cleanup.py --dir "CARTELLA" [--dry-run] --mode quarantena|cancella
         --tipi "dotunderscore dsstore nonaudio custom" [--ext "mp3 txt jpg"]

TIPI: dotunderscore (._*), dsstore (.DS_Store), nonaudio (non wav/flac/aif/aiff/m4a),
      custom (estensioni in --ext; le estensioni audio sono SEMPRE protette).
MODE: quarantena (sposta in _QUARANTENA_pulizia, reversibile) | cancella.
"""
import argparse
import os
import shutil
from pathlib import Path
from common import emit, is_audio_ext, AUDIO_EXTS, di_sistema, blocchi_fini

QUARANTINE_NAME = "_QUARANTENA_pulizia"
SALTA = (QUARANTINE_NAME, "_ROTTI_quarantena")


def match_tipo(name: str, ext_ok: set, tipi: set):
    """Restituisce il tipo del file o None. Replica match_tipo di cleanup.sh."""
    # ._*  (AppleDouble)
    if name.startswith("._"):
        return "dotunderscore"
    # .DS_Store
    if name == ".DS_Store" or name.lower() in ("thumbs.db", "desktop.ini", "ehthumbs.db"):
        return "dsstore"      # anche i file di servizio di Windows
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    # custom
    if ext_ok and ext in ext_ok:
        return "custom"
    # nonaudio (solo se richiesto): non è audio e non è un file nascosto
    if "nonaudio" in tipi and not name.startswith("."):
        if not is_audio_ext(ext):
            return "nonaudio"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--mode", default="quarantena", choices=["quarantena", "cancella"])
    ap.add_argument("--tipi", default="")
    ap.add_argument("--ext", default="")
    args = ap.parse_args()

    base = Path(args.dir)
    if not args.dir:
        emit("ERR nessuna cartella"); return 1
    if not base.is_dir():
        emit("ERR cartella non trovata"); return 1

    tipi = set(args.tipi.split())

    # estensioni custom valide (audio bloccate -> BLOCK)
    ext_ok = set()
    if "custom" in tipi:
        for e in args.ext.split():
            elc = e.lower().lstrip(".")
            if not elc:
                continue
            if is_audio_ext(elc):
                emit(f"BLOCK {elc}")
            else:
                ext_ok.add(elc)

    qdir = base / QUARANTINE_NAME

    # lavoro a blocchi (file sciolti + una voce per sottocartella di primo
    # livello): la barra avanza mentre leggo la libreria, non solo alla fine
    salta = lambda d: d in SALTA or di_sistema(d)     # quarantene, cestino, FOUND.000…
    voci, _ = blocchi_fini(base, salta)
    total = len(voci)
    emit(f"TOTAL {total}")

    ok = fail = 0

    def tratta(p):
        nonlocal ok, fail
        t = match_tipo(p.name, ext_ok, tipi)
        if t is None or t not in tipi:        # rispetto le spunte
            return
        try:
            rel = p.relative_to(base)
        except ValueError:
            rel = p.name
        if args.dry_run:
            emit(f"HIT {t} {rel}")
            return
        try:
            if args.mode == "cancella":
                p.unlink()
            else:
                dest = qdir / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(p), str(dest))
            ok += 1
        except FileNotFoundError:
            # già sparito: su exFAT il Mac toglie da solo il "._" compagno
            # (es. ._.DS_Store) quando se ne va il file a cui appartiene
            pass
        except Exception as e:
            emit(f"FAIL {rel} ({getattr(e, 'strerror', None) or e})")
            fail += 1

    for k, (tipo, c, sciolti) in enumerate(voci, 1):
        if tipo == "sciolti":
            for p in sciolti:
                tratta(p)
        else:
            for root, dirs, files in os.walk(c):
                dirs[:] = [d for d in dirs if not salta(d)]
                for fn in files:
                    tratta(Path(root) / fn)
        emit(f"PROGRESS {k} {total}")

    emit(f"DONE {ok} {fail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
