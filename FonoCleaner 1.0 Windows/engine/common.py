"""
common.py - utilità condivise dai motori di FonoCleaner (versione Windows).

Il protocollo di output su stdout è IDENTICO alla versione Mac, così la GUI usa
lo stesso parser: righe TOTAL / PROGRESS / DRY / CAT / SUMMARY / DONE / HIT /
BLOCK / REN / REPORT / SKIP / FAIL / ERR.

Tutto multipiattaforma: usa pathlib, niente shell, niente comandi esterni se non
ffmpeg/ffprobe/sox passati come percorso.
"""
import sys
from pathlib import Path
import os

AUDIO_EXTS = ("wav", "aif", "aiff", "flac", "m4a")  # estensioni audio protette

# cartelle create da FonoCleaner: i motori non ci entrano mai
SERVICE_DIRS = {"_QUARANTENA_pulizia", "_ROTTI_quarantena"}

# cartelle di sistema di Windows/macOS/Linux sui dischi esterni (cestino, chkdsk,
# indicizzazione): FonoCleaner non ci entra e non le rinomina mai
import re as _re
_SISTEMA = _re.compile(r"^(\$recycle\.bin|recycler|recycled|system volume information|"
                       r"found\.\d{3}|lost\+found|\$windows\.~bt|\$windows\.~ws|msocache)$", _re.I)


def di_sistema(nome):
    return bool(_SISTEMA.match(nome))


def is_service_dir(name: str) -> bool:
    return name in SERVICE_DIRS or name.endswith("-NORM")


def prune_dirs(dirs: list) -> None:
    """Da usare dentro os.walk(topdown=True): toglie (sul posto) le cartelle di
    servizio e quelle nascoste, così il giro non ci entra."""
    dirs[:] = [d for d in dirs if not is_service_dir(d) and not d.startswith(".") and not di_sistema(d)]


def blocchi(base, salta):
    """Divide il lavoro in blocchi per l'avanzamento, senza dover prima leggere
    tutta la libreria: i file sciolti nella cartella scelta e una voce per ogni
    sottocartella di primo livello (salta(nome) -> True per quelle da ignorare).
    La barra avanza a ogni blocco finito, dall'inizio alla fine del lavoro."""
    try:
        voci = sorted(os.scandir(str(base)), key=lambda e: e.name.lower())
    except OSError:
        return [], []
    sciolti, cartelle = [], []
    for e in voci:
        try:
            if e.is_dir(follow_symlinks=False):
                if not salta(e.name):
                    cartelle.append(Path(e.path))
            elif e.is_file(follow_symlinks=False):
                sciolti.append(Path(e.path))
        except OSError:
            pass
    return sciolti, cartelle


def blocchi_fini(base, salta, minimo=200, prof_max=3):
    """Come blocchi(), ma più fitti: se le cartelle di primo livello sono poche
    (es. una cartella per genere con migliaia di album dentro) scende di livello
    finché i blocchi sono almeno `minimo`. Così la barra avanza a passi piccoli.
    Restituisce (voci, espanse):
      voci    = [("sciolti", cartella, [file]) | ("albero", cartella, None)]
      espanse = cartelle divise in blocchi, dalla più profonda (per la rinomina:
                vanno rinominate dopo tutto il loro contenuto)."""
    sciolti, cartelle = blocchi(base, salta)
    voci = [("sciolti", Path(base), sciolti)]
    alberi = [(c, 1) for c in cartelle]
    espanse = []
    while len(voci) + len(alberi) < minimo:
        nuovi, cambiato = [], False
        for c, liv in alberi:
            if liv < prof_max:
                s2, c2 = blocchi(c, salta)
                if c2:
                    voci.append(("sciolti", c, s2))
                    espanse.append((liv, c))
                    nuovi += [(x, liv + 1) for x in c2]
                    cambiato = True
                    continue
            nuovi.append((c, liv))
        alberi = nuovi
        if not cambiato:
            break
    voci += [("albero", c, None) for c, _ in sorted(alberi, key=lambda x: str(x[0]).lower())]
    espanse.sort(key=lambda x: -x[0])
    return voci, [c for _, c in espanse]


def emit(line: str) -> None:
    """Stampa una riga di protocollo e forza il flush (la GUI legge in tempo reale)."""
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def is_audio_ext(ext: str) -> bool:
    return ext.lower().lstrip(".") in AUDIO_EXTS


def control_should_stop(control_dir: str) -> bool:
    """True se la GUI ha chiesto lo STOP (file STOP nella cartella di controllo)."""
    return bool(control_dir) and os.path.exists(os.path.join(control_dir, "STOP"))


def control_wait_if_paused(control_dir: str) -> None:
    """Se esiste il file PAUSE, attende finché non sparisce (o arriva STOP)."""
    import time
    if not control_dir:
        return
    while os.path.exists(os.path.join(control_dir, "PAUSE")):
        if os.path.exists(os.path.join(control_dir, "STOP")):
            return
        time.sleep(1)
