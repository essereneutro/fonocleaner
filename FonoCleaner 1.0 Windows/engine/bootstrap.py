"""
bootstrap.py - prepara gli strumenti esterni al 1° avvio su Windows.

Scarica (una volta) ffmpeg/ffprobe e sox nella cartella utente, e installa mutagen.
Gli strumenti vanno in:   %LOCALAPPDATA%\\FonoCleaner\\tools
Così restano fuori dalla cartella del programma (che potrebbe essere di sola lettura)
e sopravvivono agli aggiornamenti dell'app.

Fonti ufficiali (sempre ultima versione):
  - ffmpeg: gyan.dev  (ffmpeg-release-essentials.zip)
  - sox:    SourceForge (sox-14.4.2-win32.zip)

Emette righe di protocollo lette dalla GUI:
  BOOT <messaggio>     avanzamento leggibile
  FFMPEG <percorso>    percorso di ffmpeg trovato/scaricato
  FFPROBE <percorso>
  SOX <percorso>
  PY ok                mutagen presente/installato
  OK                   tutto pronto
  ERR <messaggio>      errore (con suggerimento)
"""
import os
import sys
import subprocess
import zipfile
import urllib.request
import shutil
from pathlib import Path

FFMPEG_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
SOX_URL = "https://sourceforge.net/projects/sox/files/sox/14.4.2/sox-14.4.2-win32.zip/download"


def tools_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    d = Path(base) / "FonoCleaner" / "tools"
    vecchia = Path(base) / "Diapason"          # nome precedente: riuso gli strumenti già scaricati
    if not d.parent.exists() and vecchia.is_dir():
        try:
            vecchia.rename(d.parent)
        except OSError:
            pass
    d.mkdir(parents=True, exist_ok=True)
    return d


def emit(line: str):
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def find_exe(root: Path, name: str):
    """Cerca ricorsivamente un .exe (name senza estensione) sotto root."""
    target = name.lower() + ".exe"
    for p in root.rglob("*.exe"):
        if p.name.lower() == target:
            return p
    return None


def download(url: str, dest: Path, etichetta: str):
    emit(f"BOOT Scarico {etichetta}...")
    req = urllib.request.Request(url, headers={"User-Agent": "FonoCleaner-bootstrap"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as out:
        shutil.copyfileobj(r, out)


def ensure_ffmpeg(td: Path):
    ff = find_exe(td, "ffmpeg")
    fp = find_exe(td, "ffprobe")
    if ff and fp:
        emit(f"FFMPEG {ff}")
        emit(f"FFPROBE {fp}")
        return True
    zip_path = td / "ffmpeg.zip"
    try:
        download(FFMPEG_URL, zip_path, "ffmpeg (ultima versione)")
        emit("BOOT Estraggo ffmpeg...")
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(td / "ffmpeg")
        zip_path.unlink(missing_ok=True)
    except Exception as e:
        emit(f"ERR Download ffmpeg fallito: {e}. Controlla la connessione o "
             f"l'antivirus, poi riapri l'app.")
        return False
    ff = find_exe(td, "ffmpeg")
    fp = find_exe(td, "ffprobe")
    if ff and fp:
        emit(f"FFMPEG {ff}")
        emit(f"FFPROBE {fp}")
        return True
    emit("ERR ffmpeg scaricato ma non trovato nello zip.")
    return False


def ensure_sox(td: Path):
    sx = find_exe(td, "sox")
    if sx:
        emit(f"SOX {sx}")
        return True
    zip_path = td / "sox.zip"
    try:
        download(SOX_URL, zip_path, "sox")
        emit("BOOT Estraggo sox...")
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(td / "sox")
        zip_path.unlink(missing_ok=True)
    except Exception as e:
        emit(f"ERR Download sox fallito: {e}. Controlla la connessione o "
             f"l'antivirus, poi riapri l'app.")
        return False
    sx = find_exe(td, "sox")
    if sx:
        emit(f"SOX {sx}")
        return True
    emit("ERR sox scaricato ma non trovato nello zip.")
    return False


def ensure_mutagen():
    try:
        import mutagen  # noqa
        emit("PY ok")
        return True
    except ImportError:
        # nell'exe mutagen è già incluso: se manca, pip non si può usare da lì
        if getattr(sys, "frozen", False):
            emit("ERR mutagen non incluso nell'app: ricompila con compila.bat")
            return False
        emit("BOOT Installo mutagen...")
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "mutagen"],
                           check=True)
            import importlib
            importlib.invalidate_caches()
            import mutagen  # noqa
            emit("PY ok")
            return True
        except Exception as e:
            emit(f"ERR Installazione mutagen fallita: {e}")
            return False


def main():
    td = tools_dir()
    ok_ff = ensure_ffmpeg(td)
    ok_sox = ensure_sox(td)
    ok_py = ensure_mutagen()
    if ok_ff and ok_sox and ok_py:
        emit("OK")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
