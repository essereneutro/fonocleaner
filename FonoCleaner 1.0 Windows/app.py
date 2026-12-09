"""
FonoCleaner 1.0 per Windows.

Home verticale (Suono · Ordine · Salute · Avvio veloce), preset salvabili,
registro sotto il blocco usato, Interrompi/Pausa, tastiera, italiano/inglese.

I motori (cartella engine/) girano come processi separati. Nell'exe compilato
l'app richiama sé stessa con  --engine <nome> ...  : così non serve Python
installato e non si apre nessuna finestra di terminale.
"""
import os
import sys
import json
import time
import queue
import shutil
import tempfile
import threading
import subprocess
from pathlib import Path

APP_VERSION = "1.0"
MOTORI = ("cleanup", "rename", "normalize", "convert", "scan", "health", "bootstrap")


def base_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent


ENGINE_DIR = base_path() / "engine"
CREATE_NO_WINDOW = 0x08000000


# ════════════════════════════════════════════════════════════════════════════
#  MODALITÀ MOTORE (l'exe lanciato con --engine): niente finestra, solo lavoro
# ════════════════════════════════════════════════════════════════════════════
def _stdout_utf8():
    """Nell'exe senza console sys.stdout può essere None: recupero il canale
    passato dall'app (pipe) e lo apro in UTF-8, così i nomi con accenti passano."""
    if sys.stdout is None and os.name == "nt":
        try:
            import ctypes
            import msvcrt
            h = ctypes.windll.kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
            fd = msvcrt.open_osfhandle(h, os.O_WRONLY)
            sys.stdout = open(fd, "w", encoding="utf-8", errors="replace", buffering=1)
        except Exception:
            sys.stdout = open(os.devnull, "w")
    elif sys.stdout is not None:
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
        except Exception:
            pass
    if sys.stderr is None:
        sys.stderr = sys.stdout


def run_engine(nome: str, argv: list) -> None:
    _stdout_utf8()
    if nome not in MOTORI:
        print(f"ERR motore sconosciuto: {nome}", flush=True)
        sys.exit(2)
    if os.name == "nt":
        # ogni ffmpeg/sox lanciato dai motori: niente finestre nere che lampeggiano
        _init = subprocess.Popen.__init__

        def _senza_finestra(self, *a, **k):
            k.setdefault("creationflags", CREATE_NO_WINDOW)
            _init(self, *a, **k)
        subprocess.Popen.__init__ = _senza_finestra
    sys.path.insert(0, str(ENGINE_DIR))
    import importlib
    mod = importlib.import_module(nome)
    sys.argv = [nome + ".py"] + list(argv)
    try:
        rc = mod.main()
    except SystemExit as e:
        rc = e.code
    sys.stdout.flush()
    sys.exit(rc or 0)


if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "--engine":
    run_engine(sys.argv[2], sys.argv[3:])


# ════════════════════════════════════════════════════════════════════════════
#  INTERFACCIA
# ════════════════════════════════════════════════════════════════════════════
import tkinter as tk                                   # noqa: E402
from tkinter import ttk, filedialog                    # noqa: E402
from strings import L                                  # noqa: E402

# palette (come la versione Mac): due temi.
# Il chiaro non è il negativo dello scuro: fondi avorio caldi, testo prugna quasi nero
# e gli stessi colori più profondi (i pastello su fondo chiaro non si leggerebbero).
TEMI = {
    "scuro": dict(BG="#141218", BG2="#0e0c11", CARD="#1c1920", CARD_HI="#252029", BORDER="#302b35",
                  FG="#efeae4", MUTED="#a59ea9", FAINT="#7c7482",
                  ACCENT="#9cc7b0", AMBRA="#e6b087", BLU="#9aa6e0", ROSSO="#dc7f8a", VIOLA="#b4a3d9",
                  SCURO="#1a1420", LOG_BG="#0e0c11", LOG_FG="#b9b1bb"),
    "chiaro": dict(BG="#f3efe9", BG2="#e9e3db", CARD="#fbf9f6", CARD_HI="#ede7df", BORDER="#ddd5cc",
                   FG="#231d29", MUTED="#5f5766", FAINT="#8d8492",
                   ACCENT="#4f8a6e", AMBRA="#b5703c", BLU="#5866b0", ROSSO="#b4536a", VIOLA="#7a63b0",
                   SCURO="#fcfaf7", LOG_BG="#efe9e1", LOG_FG="#4a4250"),
}
# SCURO = testo sopra i pulsanti pieni di colore (scuro sul tema scuro, chiaro sul chiaro)
TEMA = "scuro"


def imposta_tema(nome):
    global TEMA
    TEMA = nome if nome in TEMI else "scuro"
    globals().update(TEMI[TEMA])


imposta_tema("scuro")

# Nitidezza su Windows: senza questo, con lo schermo al 125–200% Windows ingrandisce
# la finestra come un'immagine e tutto appare sfocato. Dichiaro l'app "DPI aware"
# e scalo io le misure in pixel (margini, caselle, icone) con il fattore S.
S = 1.0
if os.name == "nt":
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
        try:
            dpi = ctypes.windll.user32.GetDpiForSystem()
        except Exception:
            hdc = ctypes.windll.user32.GetDC(0)
            dpi = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)
            ctypes.windll.user32.ReleaseDC(0, hdc)
        S = max(1.0, (dpi or 96) / 96.0)
    except Exception:
        S = 1.0


def px(n):
    return int(round(n * S))


def _scala_val(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return px(v)
    if isinstance(v, (tuple, list)) and all(isinstance(x, (int, float)) for x in v):
        return tuple(px(x) for x in v)
    return v


if S != 1.0:
    # margini e a-capo in pixel: li scalo tutti in un punto solo
    _CHIAVI_PX = ("padx", "pady", "ipadx", "ipady", "wraplength")
    _opzioni_orig = tk.Misc._options

    def _opzioni_scalate(self, cnf, kw=None):
        def fix(d):
            if isinstance(d, dict) and any(k in d for k in _CHIAVI_PX):
                d = dict(d)
                for k in _CHIAVI_PX:
                    if k in d:
                        d[k] = _scala_val(d[k])
            return d
        return _opzioni_orig(self, fix(cnf), fix(kw))

    tk.Misc._options = _opzioni_scalate

IS_WIN = os.name == "nt"
F_UI = "Segoe UI" if IS_WIN else "DejaVu Sans"
F_SERIF = "Georgia" if IS_WIN else "DejaVu Serif"
F_MONO = "Consolas" if IS_WIN else "DejaVu Sans Mono"


def logo_file():
    """logo.png (52 px) o la versione più grande adatta alla scala dello schermo."""
    for f, soglia in (("logo_200.png", 1.75), ("logo_150.png", 1.4), ("logo_125.png", 1.15)):
        if S >= soglia and (base_path() / f).exists():
            return base_path() / f
    return base_path() / "logo.png"


def font(size, weight="normal", fam=None):
    return (fam or F_UI, size, weight)


def dati_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    d = Path(base) / "FonoCleaner"
    vecchia = Path(base) / "Diapason"          # nome precedente: porto con me i preset
    if not d.exists() and vecchia.is_dir():
        try:
            vecchia.rename(d)
        except OSError:
            pass
    d.mkdir(parents=True, exist_ok=True)
    return d


def carica_ignorati():
    """Voci del Controllo che l'utente ha scelto di ignorare."""
    try:
        return set(json.loads((dati_dir() / "controllo_ignora.json").read_text(encoding="utf-8")))
    except Exception:
        return set()


def salva_ignorati(s):
    try:
        (dati_dir() / "controllo_ignora.json").write_text(json.dumps(sorted(s)), encoding="utf-8")
    except OSError:
        pass


def marcatore_norm(target, ceiling):
    """Come normtag.valore(): il tag FONOCLEANER_NORM per questo target."""
    return "%.1f LUFS %.1f dBTP" % (float(target), float(ceiling))


def apri_in_esplora(p: Path):
    try:
        if IS_WIN:
            os.startfile(str(p))  # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p)])
    except Exception:
        pass


def engine_cmd(nome: str, args: list) -> list:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--engine", nome] + args
    py = sys.executable
    if IS_WIN and py.lower().endswith("pythonw.exe"):
        cand = py[:-len("pythonw.exe")] + "python.exe"
        if os.path.exists(cand):
            py = cand
    return [py, str(Path(__file__).resolve()), "--engine", nome] + args


class Runner:
    """Lancia un motore e gira le righe di output al thread della GUI."""

    def __init__(self, q: "queue.Queue"):
        self.q = q
        self.proc = None

    def start(self, nome, args, on_line, on_end):
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        kw = dict(stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env)
        if IS_WIN:
            kw["creationflags"] = CREATE_NO_WINDOW
        try:
            self.proc = subprocess.Popen(engine_cmd(nome, args), **kw)
        except Exception as e:
            self.q.put((on_line, f"ERR impossibile avviare: {e}"))
            self.q.put((on_end, 1))
            return
        proc = self.proc

        def leggi():
            for raw in proc.stdout:
                self.q.put((on_line, raw.decode("utf-8", "replace").rstrip("\r\n")))
            proc.wait()
            self.q.put((on_end, proc.returncode))
        threading.Thread(target=leggi, daemon=True).start()

    def stop(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.terminate()
            except Exception:
                pass


# ── preset ──────────────────────────────────────────────────────────────────
# stessi campi della versione Mac
PRESET_DEFAULT = {
    "targetLUFS": -16.0, "ceiling": -1.0, "lrEnabled": False, "lrThreshold": 1.5,
    "normInplace": False, "resampleTarget": 48000, "resampleInplace": False,
    "convFormato": "same", "convBits": 0,          # Ricampiona e converti
    "convFlacLivello": 5.0,                        # compressione FLAC 0…8
    "normSaltaGia": True,                          # salta i brani già normalizzati
    "renSpeciali": True, "renBackslash": True, "renUnderscore": True, "renSpazi": True,
    "renMarcatori": False, "renVirgola": False, "renCapCartelle": False, "renCapFile": False,
    "pulDotUnderscore": True, "pulDsStore": True, "pulNonAudio": False, "pulCustom": False,
    "pulExt": "", "pulCancella": False,
    "salDoppioni": True, "salRotti": True, "salRottiCancella": False,
    # voci del Controllo (Salute): le veloci accese, le lente e Traktor spente
    "ctlServizio": False, "ctlDaw": False, "ctlVuote": True, "ctlNonAudio": False, "ctlNomi": False,
    "ctlLunghi": True, "ctlDaNorm": False, "ctlLossy": True,
    "ctlLoud": False, "ctlRotti": False, "ctlDop": False, "ctlMono": False,
}


class StimaTempo:
    """Stima del tempo rimanente (come sul Mac).
    - I file saltati in un attimo (già fatti, già normalizzati) non contano nel ritmo.
    - Il ritmo è quello degli ultimi file elaborati, così segue i cambi di velocità.
    - Compare solo dopo qualche file e qualche secondo."""

    def __init__(self):
        self.inizio = time.time()
        self.tempi = []
        self.lavori = 0
        self.recenti = []

    def passo(self, cat):
        istantaneo = cat in ("saltato", "gia")
        self.recenti = (self.recenti + [not istantaneo])[-60:]
        if istantaneo:
            return
        self.lavori += 1
        self.tempi = (self.tempi + [time.time()])[-25:]

    def secondi(self, n, t):
        trascorso = time.time() - self.inizio
        if not t or n >= t or self.lavori < 3 or trascorso < 10:
            return 0
        ritmo = trascorso / self.lavori
        if len(self.tempi) >= 6 and self.tempi[-1] > self.tempi[0]:
            ritmo = (self.tempi[-1] - self.tempi[0]) / (len(self.tempi) - 1)
        quota = sum(self.recenti) / max(1, len(self.recenti))
        return (t - n) * max(quota, 0.05) * ritmo


class PresetStore:
    def __init__(self):
        self.file = dati_dir() / "presets.json"
        self.last = dati_dir() / "ultimo_preset.txt"

    def carica(self):
        std = dict(PRESET_DEFAULT, nome="Standard", builtin=True, id="standard")
        utente = []
        try:
            for p in json.loads(self.file.read_text(encoding="utf-8")):
                if p.get("builtin"):
                    continue
                utente.append(dict(PRESET_DEFAULT, **p))
        except Exception:
            pass
        return [std] + utente

    def salva(self, presets):
        utente = [p for p in presets if not p.get("builtin")]
        try:
            self.file.write_text(json.dumps(utente, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception:
            pass

    def ultimo(self):
        try:
            return self.last.read_text(encoding="utf-8").strip()
        except Exception:
            return ""

    def segna_ultimo(self, pid):
        try:
            self.last.write_text(pid, encoding="utf-8")
        except Exception:
            pass


# ── pulsanti e controlli disegnati a mano (look scuro coerente) ─────────────
# voci tolte da Salute (21/11): restano spente anche se un vecchio preset le aveva accese
CTL_TOLTE = {"ctlServizio", "ctlDaw", "ctlNonAudio", "ctlNomi", "ctlDaNorm", "ctlLoud"}


class Bottone(tk.Label):
    def __init__(self, master, testo, comando, colore=None, testo_col=None,
                 piccolo=False, pieno=True, **kw):
        colore = colore or ACCENT
        testo_col = testo_col or SCURO
        self.colore, self.testo_col, self.pieno = colore, testo_col, pieno
        self.comando, self.attivo = comando, True
        super().__init__(master, text=testo, cursor="hand2",
                         font=font(10 if piccolo else 11, "bold"),
                         padx=12 if piccolo else 18, pady=5 if piccolo else 9, **kw)
        self._colora(False)
        self.bind("<Button-1>", lambda e: self.attivo and self.comando and self.comando())
        self.bind("<Enter>", lambda e: self._colora(True))
        self.bind("<Leave>", lambda e: self._colora(False))

    def _colora(self, hover):
        if not self.attivo:
            # spento: grigio con testo chiaro, leggibile anche sul fondo scuro
            self.config(bg=CARD_HI if self.pieno else self.master["bg"], fg=MUTED, cursor="arrow")
            return
        if self.pieno:
            self.config(bg=_schiarisci(self.colore) if hover else self.colore, fg=self.testo_col, cursor="hand2")
        else:
            self.config(bg=CARD_HI if hover else self.master["bg"], fg=self.colore, cursor="hand2")

    def abilita(self, si=True):
        self.attivo = bool(si)
        self._colora(False)


def lega(widget, var, cb):
    """Collega cb ai cambi di var finché widget esiste; poi lo sgancia
    (i controlli vengono ricreati a ogni cambio di schermata)."""
    tid = var.trace_add("write", cb)

    def via(e):
        if e.widget is widget:
            try:
                var.trace_remove("write", tid)
            except (tk.TclError, ValueError):
                pass
    widget.bind("<Destroy>", via, add="+")


def icona_(master, tipo, colore, bg, lato=40, fondo=None):
    """Icone disegnate come forme (non simboli di testo): si vedono uguali
    su qualunque PC, anche se il carattere di sistema non ha quel simbolo."""
    lato = px(lato)
    c = tk.Canvas(master, width=lato, height=lato, bg=bg, highlightthickness=0, bd=0)
    if fondo:
        r = lato * 0.22
        _rett_tondo(c, 0, 0, lato, lato, r, fondo)
    s = lato / 40.0
    w = max(1.6, 2.6 * s)
    if tipo == "suono":
        pts = [(9, 20), (13, 20), (16, 11), (20, 29), (24, 15), (27, 24), (31, 20)]
        c.create_line(*[v * s for p in pts for v in p], fill=colore, width=w, capstyle="round", joinstyle="round")
    elif tipo == "ordine":
        c.create_text(20 * s, 20 * s, text="Aa", fill=colore, font=(F_UI, max(7, int(13 * s / S)), "bold"))   # i punti li scala già Tk
    elif tipo == "salute":
        c.create_line(20 * s, 11 * s, 20 * s, 29 * s, fill=colore, width=w * 1.5, capstyle="round")
        c.create_line(11 * s, 20 * s, 29 * s, 20 * s, fill=colore, width=w * 1.5, capstyle="round")
    elif tipo == "avvio":
        pts = [(22, 8), (12, 22), (19, 22), (17, 32), (28, 17), (21, 17), (23, 8)]
        c.create_polygon(*[v * s for p in pts for v in p], fill=colore, outline=colore, joinstyle="round")
    elif tipo == "casa":
        c.create_polygon(20 * s, 9 * s, 31 * s, 19 * s, 28 * s, 19 * s, 28 * s, 30 * s, 12 * s, 30 * s,
                         12 * s, 19 * s, 9 * s, 19 * s, fill=colore, outline=colore, joinstyle="round")
    elif tipo == "cartella":
        c.create_polygon(8 * s, 13 * s, 17 * s, 13 * s, 19 * s, 16 * s, 32 * s, 16 * s, 32 * s, 29 * s,
                         8 * s, 29 * s, fill=colore, outline=colore, joinstyle="round")
    elif tipo == "controllo":       # lente: controllo della libreria
        c.create_oval(10 * s, 10 * s, 25 * s, 25 * s, outline=colore, width=w)
        c.create_line(23.5 * s, 23.5 * s, 31 * s, 31 * s, fill=colore, width=w * 1.4, capstyle="round")
    elif tipo == "ok":
        c.create_oval(2 * s, 2 * s, 38 * s, 38 * s, fill=colore, outline=colore)
        c.create_line(12 * s, 21 * s, 18 * s, 27 * s, 29 * s, 14 * s, fill=SCURO, width=w * 1.3,
                      capstyle="round", joinstyle="round")
    elif tipo == "punto":
        c.create_oval(lato * .25, lato * .25, lato * .75, lato * .75, fill=colore, outline=colore)
    return c


def _rett_tondo(c, x0, y0, x1, y1, r, colore, contorno=None):
    """Rettangolo con angoli arrotondati su un Canvas."""
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
           x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return c.create_polygon(pts, smooth=True, fill=colore, outline=contorno or colore)


def peso(b):
    """Byte in forma leggibile (come il Finder/Esplora file)."""
    b = float(b or 0)
    for u in ("B", "KB", "MB", "GB"):
        if b < 1000:
            return ("%.0f %s" if u in ("B", "KB") else "%.1f %s") % (b, u)
        b /= 1000
    return "%.2f TB" % b


def fuori_target(riga):
    """'DRY [norm] -9.3 LUFS, gain -6.70dB L=… : file' -> fuori target se il
    guadagno è di almeno 1 dB o serve la correzione L/R."""
    if " L=" in riga:
        return True
    i = riga.find("gain ")
    if i < 0:
        return True
    num = ""
    for ch in riga[i + 5:]:
        if ch in "-+.0123456789":
            num += ch
        else:
            break
    try:
        return abs(float(num)) >= 1.0
    except ValueError:
        return True


def _schiarisci(hexcol, f=0.12):
    h = hexcol.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    r, g, b = (min(255, int(c + (255 - c) * f)) for c in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


class Spunta(tk.Frame):
    """Casella con titolo e suggerimento, tutta cliccabile."""

    def __init__(self, master, var, titolo, hint="", badge=None, on_change=None, colore=None, wrap=560):
        super().__init__(master, bg=master["bg"], cursor="hand2")
        self.var, self.colore = var, colore or ACCENT
        # casella disegnata (non un simbolo di testo)
        self.icona = tk.Canvas(self, width=px(17), height=px(17), bg=self["bg"], highlightthickness=0, bd=0)
        self.icona.grid(row=0, column=0, rowspan=2, sticky="n", padx=(0, 10), pady=(2, 0))
        riga = tk.Frame(self, bg=self["bg"])
        riga.grid(row=0, column=1, sticky="w")
        tk.Label(riga, text=titolo, bg=self["bg"], fg=FG, font=font(10, "bold")).pack(side="left")
        if badge:
            t, c = badge
            tk.Label(riga, text=t, bg=CARD_HI, fg=c, font=font(7, "bold"), padx=5).pack(side="left", padx=6)
        if hint:
            tk.Label(self, text=hint, bg=self["bg"], fg=FAINT, font=font(9),
                     justify="left", wraplength=wrap).grid(row=1, column=1, sticky="w")
        for w in [self, self.icona, riga] + list(riga.winfo_children()) + list(self.grid_slaves(row=1)):
            w.bind("<Button-1>", self._clic)
        lega(self, var, lambda *a: self._disegna())
        self.on_change = on_change
        self._disegna()

    def _clic(self, _e=None):
        self.var.set(not self.var.get())
        if self.on_change:
            self.on_change()

    def _disegna(self):
        on = bool(self.var.get())
        c = self.icona
        c.delete("all")
        if on:
            _rett_tondo(c, 1, 1, 16, 16, 4, self.colore)
            c.create_line(4.5, 9, 7.5, 12, 13, 5.5, fill=SCURO, width=2.2 * S, capstyle="round", joinstyle="round")
        else:
            _rett_tondo(c, 1, 1, 16, 16, 4, self["bg"], FAINT)
        if S != 1.0:
            c.scale("all", 0, 0, S, S)


class Scelta(tk.Frame):
    """Gruppo di opzioni esclusive (radio) disegnato a mano."""

    def __init__(self, master, var, opzioni, on_change=None, orizzontale=False):
        super().__init__(master, bg=master["bg"])
        self.var, self.voci, self.on_change = var, [], on_change
        for valore, testo in opzioni:
            riga = tk.Frame(self, bg=self["bg"], cursor="hand2")
            riga.pack(side="left" if orizzontale else "top", anchor="w", padx=(0, 22) if orizzontale else 0, pady=2)
            pallino = tk.Canvas(riga, width=px(16), height=px(16), bg=self["bg"], highlightthickness=0, bd=0)
            pallino.pack(side="left", padx=(0, 7))
            lb = tk.Label(riga, text=testo, bg=self["bg"], fg=FG, font=font(10), anchor="w")
            lb.pack(side="left")
            for w in (riga, pallino, lb):
                w.bind("<Button-1>", lambda e, v=valore: self._scegli(v))
            self.voci.append((valore, pallino, lb))
        lega(self, var, lambda *a: self._disegna())
        self._disegna()

    def _scegli(self, v):
        if self.on_change and self.on_change(v) is False:
            return
        self.var.set(v)

    def _disegna(self):
        for valore, pallino, lb in self.voci:
            on = self.var.get() == valore
            pallino.delete("all")
            pallino.create_oval(1, 1, 15, 15, outline=ACCENT if on else FAINT, width=1.5 * S)
            if on:
                pallino.create_oval(4.5, 4.5, 11.5, 11.5, fill=ACCENT, outline=ACCENT)
            if S != 1.0:
                pallino.scale("all", 0, 0, S, S)
            lb.config(fg=FG if on else MUTED)


class Cursore(tk.Frame):
    """Slider con nome, valore e suggerimento."""

    def __init__(self, master, var, nome, da, a, passo, fmt, hint="", on_change=None):
        super().__init__(master, bg=master["bg"])
        top = tk.Frame(self, bg=self["bg"])
        top.pack(fill="x")
        tk.Label(top, text=nome, bg=self["bg"], fg=FG, font=font(10, "bold")).pack(side="left")
        self.val = tk.Label(top, bg=self["bg"], fg=ACCENT, font=font(10, "bold", F_MONO))
        self.val.pack(side="right")
        self.fmt, self.var, self.passo, self.da = fmt, var, passo, da
        self.intero = isinstance(var, tk.IntVar)
        # il cursore lavora su una copia interna e scrive valori "a scatti"
        self.sv = tk.DoubleVar(value=float(var.get()))
        s = ttk.Scale(self, from_=da, to=a, orient="horizontal", variable=self.sv,
                      style="D.Horizontal.TScale", command=self._mosso)
        s.pack(fill="x", pady=(4, 2))
        if hint:
            tk.Label(self, text=hint, bg=self["bg"], fg=FAINT, font=font(9), justify="left",
                     wraplength=560).pack(anchor="w")
        lega(self, var, lambda *a: self._aggiorna(on_change))
        self._aggiorna(None)

    def _mosso(self, _v):
        v = round((self.sv.get() - self.da) / self.passo) * self.passo + self.da
        v = int(round(v)) if self.intero else round(v, 2)
        try:
            if float(self.var.get()) != float(v):
                self.var.set(v)
        except (tk.TclError, ValueError):
            self.var.set(v)

    def _aggiorna(self, cb):
        try:
            v = float(self.var.get())
        except (tk.TclError, ValueError):
            return
        self.val.config(text=self.fmt % v)
        if abs(self.sv.get() - v) > self.passo / 2:   # cambio da preset: sposto il cursore
            self.sv.set(v)
        if cb:
            cb()


# ════════════════════════════════════════════════════════════════════════════
class FonoCleaner(tk.Tk):
    HOME_DEST = ("suono", "ordine", "salute", "avvio")

    def __init__(self):
        super().__init__()
        self.L = L("it")
        self.q = queue.Queue()
        self.runner = Runner(self.q)
        self.boot_runner = Runner(self.q)
        self.preview_runner = Runner(self.q)
        self.ctl_runner = Runner(self.q)
        self.store = PresetStore()

        # stato
        self.schermata = "home"
        self.home_sel = 0
        self.folder = None
        self.tools = {"ffmpeg": "", "ffprobe": "", "sox": ""}
        self.py_ok = False
        self.boot_running = True
        self.boot_msg = ""
        self.running = False
        self.is_dry = False
        self.op = None             # operazione che ha prodotto il registro
        self.log_lines = []
        self.fails = []
        self.solo_errori = tk.BooleanVar(value=False)
        self.done = self.total = 0
        self.cnt = {}
        self.eta = ""
        self.stima = StimaTempo()
        self.start_t = 0.0
        self.finished = False
        self.paused = False
        self.control_dir = None
        self.coppie = []
        self.rotti = []
        self.bloccate = []
        self.verifica_txt = ""
        # Avvio veloce
        self.avvio_calcolo = False
        self.avvio_in_corso = False
        self.avvio_annullato = False
        self.avvio_copia = tk.BooleanVar(value=True)
        self.avvio_info = {}
        self.dialogo_aperto = False
        # Controllo libreria
        self.ctl_mostra_mono = False
        self.ctl_mostra_lunghi = False
        self.ctl_sezioni_aperte = set()      # Salute › Resoconto: sezioni aperte
        self.ctl_mostra_spazio = False       # Salute › Dove va lo spazio (chiuso di base)
        self.ctl_mostra_bins = False         # Salute › Quarantene e copie
        self.rip_esito = None                # Riparazioni: ultimo esito
        self.rip_in_corso = False
        self.traktor_trovati = None        # Riparazioni: WAV con dati Traktor (None = non cercati)
        self.traktor_in_corso = False
        self.ctl_running = False
        self.ctl_annullato = False
        self.ctl_fase = ""
        self.ctl_fasi = {}
        self.ctl_prog = 0.0
        self.ctl_dati = None
        self.ctl_msg = ""
        self.ctl_ignorati = carica_ignorati()

        # variabili delle impostazioni (= il preset)
        self.v = {}
        for k, d in PRESET_DEFAULT.items():
            if isinstance(d, bool):
                self.v[k] = tk.BooleanVar(value=d)
            elif isinstance(d, float):
                self.v[k] = tk.DoubleVar(value=d)
            elif isinstance(d, int):
                self.v[k] = tk.IntVar(value=d)
            else:
                self.v[k] = tk.StringVar(value=d)
        # spuntare o togliere una voce di Pulizia/Rinomina accende o spegne il pulsante
        for k in ("pulDotUnderscore", "pulDsStore", "pulNonAudio", "pulCustom", "renSpeciali", "renBackslash",
                  "renUnderscore", "renSpazi", "renMarcatori", "renVirgola", "renCapCartelle", "renCapFile"):
            self.v[k].trace_add("write", lambda *a: self.after_idle(self.aggiorna_stato))
        # le spunte del Controllo stanno nel preset
        self.ctl_loud, self.ctl_rotti = self.v["ctlLoud"], self.v["ctlRotti"]
        self.ctl_dop, self.ctl_mono = self.v["ctlDop"], self.v["ctlMono"]
        cores = os.cpu_count() or 4
        self.cores = cores
        self.jobs = tk.IntVar(value=max(2, min(8, cores // 2)))
        self.rs_jobs = tk.IntVar(value=max(2, min(6, cores // 2)))
        self.ctl_jobs = tk.IntVar(value=max(2, min(8, cores // 2)))     # Salute › file rotti, come Normalizza

        self.presets = self.store.carica()
        self.preset_id = "standard"
        self.modificato = False
        ultimo = self.store.ultimo()
        p = next((p for p in self.presets if p["id"] == ultimo), self.presets[0])
        self.applica_preset(p)
        for var in self.v.values():
            var.trace_add("write", lambda *a: self.controlla_modifiche())
        for k in ("resampleTarget", "convFormato", "convBits"):
            self.v[k].trace_add("write", lambda *a: self._hint_freq())
        self.v["pulCancella"].trace_add("write", lambda *a: self._hint_pulizia())
        self.v["lrEnabled"].trace_add("write", lambda *a: self._hint_lr())

        self.title(f"FonoCleaner {APP_VERSION}")
        try:
            self.tk.call("tk", "scaling", S * 96 / 72)    # caratteri alla stessa scala delle misure
        except tk.TclError:
            pass
        imposta_tema(self._leggi_tema())
        self.geometry(f"{px(900)}x{px(780)}")
        self.minsize(px(760), px(600))
        self.configure(bg=BG)
        try:
            ico = base_path() / "icona.ico"
            if ico.exists():
                self.iconbitmap(str(ico))
        except Exception:
            pass
        self._stile()
        self.costruisci()
        self.bind_all("<KeyPress>", self._tasto, add="+")
        self.after(60, self._svuota_coda)
        self.after(200, self._boot)

    # ── stile ttk (solo barra di avanzamento) ───────────────────────────────
    def _stile(self):
        s = ttk.Style(self)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        s.configure("D.Horizontal.TProgressbar", background=ACCENT, troughcolor=CARD_HI,
                    bordercolor=CARD, lightcolor=ACCENT, darkcolor=ACCENT, thickness=px(8))
        # cursori: manopola teal su binario scuro
        s.configure("D.Horizontal.TScale", background=ACCENT, troughcolor=CARD_HI,
                    bordercolor=CARD, lightcolor=ACCENT, darkcolor=ACCENT, sliderlength=px(16),
                    sliderthickness=px(16), troughrelief="flat", gripcount=0)
        s.map("D.Horizontal.TScale", background=[("active", _schiarisci(ACCENT, .2))])

    # ════════════════════════════════════════════════════════════════════════
    #  costruzione (rifatta da capo quando cambia lingua)
    # ════════════════════════════════════════════════════════════════════════
    def costruisci(self):
        self.ctl_msg = ""        # messaggio del Controllo: era nella lingua di prima
        for w in self.winfo_children():
            if not isinstance(w, tk.Toplevel):
                w.destroy()
        self.slot = {}
        self.wid = {}
        self._header()
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=22)
        self._statusbar()
        self._area_scorrevole()
        self.mostra()

    def _header(self):
        h = tk.Frame(self, bg=BG)
        h.pack(fill="x", padx=22, pady=(16, 12))
        # logo = la stessa immagine dell'icona dell'app (logo.png accanto a icona.ico)
        try:
            self._logo_img = tk.PhotoImage(file=str(logo_file()))
            tk.Label(h, image=self._logo_img, bg=BG, bd=0).pack(side="left")
        except Exception:
            # ripiego: le stesse barre verdi su fondo scuro, disegnate
            logo = tk.Canvas(h, width=52, height=52, bg=BG, highlightthickness=0)
            logo.pack(side="left")
            _rett_tondo(logo, 1, 1, 51, 51, 12, CARD, BORDER)
            for i in range(13):
                x = 11 + i * 2.5
                alt = 15 * (1 - ((i - 6) / 7) ** 2)
                logo.create_line(x, 29 - alt, x, 29 + alt, fill=ACCENT, width=1.4)
            for x in range(10, 43, 4):
                logo.create_line(x, 10, x + 2, 10, fill=MUTED)
        box = tk.Frame(h, bg=BG)
        box.pack(side="left", padx=13)
        riga = tk.Frame(box, bg=BG)
        riga.pack(anchor="w")
        tk.Label(riga, text="FonoCleaner", bg=BG, fg=FG, font=(F_SERIF, 21)).pack(side="left")
        tk.Label(riga, text=APP_VERSION, bg=BG, fg=FAINT, font=font(9)).pack(side="left", padx=(8, 0), pady=(8, 0))
        tk.Label(box, text=self.L("app.sub"), bg=BG, fg=MUTED, font=font(10)).pack(anchor="w")

        # chip lingua
        lingua = tk.Menubutton(h, text=(("IT" if self.L.lang == "it" else "EN") + "  ▾"),
                               bg=CARD, fg=FG, activebackground=CARD_HI, activeforeground=FG,
                               font=font(10, "bold"), relief="flat", padx=11, pady=8, cursor="hand2",
                               highlightthickness=1, highlightbackground=BORDER)
        m = tk.Menu(lingua, tearoff=0, bg=CARD, fg=FG, activebackground=BLU, activeforeground="white")
        m.add_command(label="Italiano", command=lambda: self.cambia_lingua("it"))
        m.add_command(label="English", command=lambda: self.cambia_lingua("en"))
        m.add_separator()
        m.add_command(label=self.L("about.menu"), command=self.informazioni)
        lingua.config(menu=m)
        lingua.pack(side="right")

        # chip preset
        self.preset_btn = tk.Menubutton(h, bg=CARD, fg=FG, activebackground=CARD_HI, activeforeground=FG,
                                        font=font(10, "bold"), relief="flat", padx=13, pady=8,
                                        cursor="hand2", highlightthickness=1, highlightbackground=BORDER,
                                        justify="left")
        self.preset_btn.pack(side="right", padx=10)
        self.preset_menu = tk.Menu(self.preset_btn, tearoff=0, bg=CARD, fg=FG,
                                   activebackground=BLU, activeforeground="white",
                                   postcommand=self._riempi_menu_preset)
        self.preset_btn.config(menu=self.preset_menu)
        self._aggiorna_chip_preset()

    def _aggiorna_chip_preset(self):
        if not hasattr(self, "preset_btn") or not self.preset_btn.winfo_exists():
            return
        p = self.preset_attivo()
        segno = "  ●" if self.modificato else ""
        self.preset_btn.config(text=f"{self.L('preset.label').upper()}:  {p['nome']}{segno}  ▾",
                               fg=AMBRA if self.modificato else FG)

    def _riempi_menu_preset(self):
        m = self.preset_menu
        m.delete(0, "end")
        for p in self.presets:
            m.add_command(label=("✓  " if p["id"] == self.preset_id else "     ") + p["nome"],
                          command=lambda p=p: self.scegli_preset(p))
        m.add_separator()
        m.add_command(label=self.L("preset.nuovo") + "…", command=self.nuovo_preset)
        att = self.preset_attivo()
        if self.modificato and not att.get("builtin"):
            m.add_command(label=self.L("preset.salva"), command=self.salva_preset)
        if self.modificato:
            m.add_command(label=self.L("preset.salvaNuovo") + "…", command=self.nuovo_preset)
        if not att.get("builtin"):
            m.add_separator()
            m.add_command(label=f"{self.L('preset.elimina')} “{att['nome']}”", command=self.elimina_preset)

    def _statusbar(self):
        sb = tk.Frame(self, bg=BG2)
        sb.pack(side="bottom", fill="x")
        self.status_dot = tk.Canvas(sb, width=px(10), height=px(10), bg=BG2, highlightthickness=0)
        self.status_dot.pack(side="left", padx=(22, 7), pady=8)
        self.status_lbl = tk.Label(sb, bg=BG2, fg=MUTED, font=font(9))
        self.status_lbl.pack(side="left")
        # tema: Dark · Light (quello attivo è evidenziato), a destra nella stessa riga
        sel = tk.Frame(sb, bg=CARD_HI, padx=2, pady=2)
        sel.pack(side="right", padx=(10, 22), pady=4)
        for nome, chiaro in (("☾ Dark", False), ("☀ Light", True)):
            attivo = (TEMA == "chiaro") == chiaro
            b = tk.Label(sel, text=nome, bg=BG2 if attivo else CARD_HI, fg=FG if attivo else FAINT,
                         font=font(8, "bold" if attivo else "normal"), padx=8, pady=1,
                         cursor="arrow" if attivo else "hand2")
            b.pack(side="left")
            if not attivo:
                b.bind("<Button-1>", lambda e: self.cambia_tema())
        tk.Label(sb, text="ffmpeg · sox · mutagen", bg=BG2, fg=FAINT, font=font(8)).pack(side="right", padx=(22, 0))
        self._aggiorna_status()

    def _aggiorna_status(self):
        if not hasattr(self, "status_lbl") or not self.status_lbl.winfo_exists():
            return
        if self.boot_running:
            col, txt = AMBRA, self.boot_msg or self.L("env.preparing")
        elif not self.env_ok():
            col, txt = ROSSO, self.L("tools.missing")
        else:
            col, txt = ACCENT, self.L("status.ready") + (" " + self.L("status.busy") if self.running else "")
        self.status_dot.delete("all")
        self.status_dot.create_oval(px(1), px(1), px(9), px(9), fill=col, outline=col)
        self.status_lbl.config(text=txt)

    def _area_scorrevole(self):
        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(wrap, bg=BG, highlightthickness=0, bd=0)
        sb = tk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview, width=12,
                          bg=BG, troughcolor=BG, activebackground=CARD_HI, relief="flat", bd=0)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=BG)
        self._body_id = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._body_id, width=e.width))
        # rotellina: scorrimento morbido
        self.bind_all("<MouseWheel>", self._rotella, add="+")
        self.bind_all("<Button-4>", lambda e: self._scorri(-1), add="+")
        self.bind_all("<Button-5>", lambda e: self._scorri(1), add="+")

    def _rotella(self, e):
        if self.dialogo_aperto:
            return
        w = e.widget
        if isinstance(w, tk.Text):   # il registro scorre da solo
            return
        self._scorri(-1 if e.delta > 0 else 1, passi=max(1, abs(int(e.delta)) // 120))

    def _scorri(self, verso, passi=1):
        if self.dialogo_aperto:
            return
        self.canvas.yview_scroll(verso * 2 * passi, "units")

    # ════════════════════════════════════════════════════════════════════════
    #  schermate
    # ════════════════════════════════════════════════════════════════════════
    def mostra(self):
        for w in self.body.winfo_children():
            w.destroy()
        self.slot = {}
        self.wid = {}
        inner = tk.Frame(self.body, bg=BG)
        inner.pack(fill="both", expand=True, padx=22, pady=18)
        self.inner = inner
        if self.schermata == "home":
            self._home(inner)
        else:
            self._riga_home(inner)
            if self._serve_env() and (self.boot_running or not self._env_per_schermata()):
                self._banner_env(inner)
            self._cartella(inner)
            getattr(self, "_p_" + self.schermata)(inner)
        self.canvas.yview_moveto(0)
        self.aggiorna_stato()

    def vai(self, dove):
        self.schermata = dove
        self.mostra()

    # ── home ────────────────────────────────────────────────────────────────
    def _home(self, f):
        voci = [
            ("suono", "suono", ACCENT, "sez.suono", "sez.suono.sub"),
            ("ordine", "ordine", BLU, "sez.ordine", "sez.ordine.sub"),
            ("salute", "salute", AMBRA, "sez.salute", "sez.salute.sub"),
        ]
        self.home_righe = []
        for i, (dest, ic, col, t, s) in enumerate(voci):
            self.home_righe.append(self._riga_home_voce(f, i, dest, ic, col, self.L(t), self.L(s)))
        self.home_righe.append(self._riga_home_voce(f, 3, "avvio", "avvio", SCURO, self.L("sez.avvio"),
                                                    self.L("sez.avvio.sub"), pieno=True))
        tk.Label(f, text=self.L("home.hint"), bg=BG, fg=FAINT, font=font(9)).pack(pady=(8, 0))
        self._evidenzia_home()

    def _riga_home_voce(self, f, idx, dest, icona, col, titolo, sotto, pieno=False):
        bg = ACCENT if pieno else CARD
        fr = tk.Frame(f, bg=bg, cursor="hand2", highlightthickness=2, highlightbackground=BG)
        fr.pack(fill="x", pady=7)
        dentro = tk.Frame(fr, bg=bg)
        dentro.pack(fill="x", padx=16, pady=14)
        ic = icona_(dentro, icona, SCURO if pieno else col, bg, 42,
                    fondo=_schiarisci(bg, 0.22) if pieno else CARD_HI)
        ic.pack(side="left")
        tx = tk.Frame(dentro, bg=bg)
        tx.pack(side="left", padx=14)
        tk.Label(tx, text=titolo, bg=bg, fg=SCURO if pieno else FG, font=font(13, "bold")).pack(anchor="w")
        tk.Label(tx, text=sotto, bg=bg, fg=SCURO if pieno else MUTED, font=font(10)).pack(anchor="w")
        tk.Label(dentro, text="›", bg=bg, fg=SCURO if pieno else FAINT, font=font(18)).pack(side="right")
        for w in [fr, dentro, ic, tx] + list(tx.winfo_children()) + list(dentro.winfo_children()):
            w.bind("<Button-1>", lambda e, d=dest, i=idx: (setattr(self, "home_sel", i), self.vai(d)))
            w.bind("<Enter>", lambda e, i=idx: self._seleziona_home(i))
        return fr, (SCURO if pieno else col)

    def _seleziona_home(self, i):
        self.home_sel = i
        self._evidenzia_home()

    def _evidenzia_home(self):
        if self.schermata != "home":
            return
        for i, (fr, col) in enumerate(getattr(self, "home_righe", [])):
            if fr.winfo_exists():
                fr.config(highlightbackground=(col if col != SCURO else FG) if i == self.home_sel else BG)

    # ── pezzi comuni dei pannelli ──────────────────────────────────────────
    def _riga_home(self, f):
        r = tk.Frame(f, bg=BG)
        r.pack(fill="x", pady=(0, 6))
        b = tk.Frame(r, bg=CARD, cursor="hand2", highlightthickness=1, highlightbackground=BORDER)
        b.pack(side="right")
        ic = icona_(b, "casa", BLU, CARD, 22)
        ic.pack(side="left", padx=(10, 0), pady=4)
        tx = tk.Label(b, text=self.L("home.back"), bg=CARD, fg=BLU, font=font(10, "bold"), padx=8)
        tx.pack(side="left", padx=(0, 6))
        for w in (b, ic, tx):     # tutta l'area è cliccabile, non solo il testo
            w.bind("<Button-1>", lambda e: self.vai("home"))
            w.bind("<Enter>", lambda e: [x.config(bg=CARD_HI) for x in (b, ic, tx)])
            w.bind("<Leave>", lambda e: [x.config(bg=CARD) for x in (b, ic, tx)])

    def _card(self, f, pady=8):
        c = tk.Frame(f, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
        c.pack(fill="x", pady=pady)
        d = tk.Frame(c, bg=CARD)
        d.pack(fill="x", padx=18, pady=15)
        return d

    def _titolo_card(self, f, testo, sotto=None):
        tk.Label(f, text=testo.upper(), bg=f["bg"], fg=MUTED, font=font(9, "bold")).pack(anchor="w")
        if sotto:
            tk.Label(f, text=sotto, bg=f["bg"], fg=FAINT, font=font(9), justify="left",
                     wraplength=600).pack(anchor="w", pady=(2, 8))

    def _sezione(self, f, testo, icona, col):
        r = tk.Frame(f, bg=BG)
        r.pack(fill="x", pady=(10, 2))
        icona_(r, icona, col, BG, 26).pack(side="left")
        tk.Label(r, text=testo, bg=BG, fg=FG, font=font(14, "bold")).pack(side="left", padx=8)

    def _azioni(self, f, *bottoni):
        r = tk.Frame(f, bg=BG)
        r.pack(fill="x", pady=(4, 2))
        out = []
        for testo, cmd, col, pieno in bottoni:
            b = Bottone(r, testo, cmd, colore=col, pieno=pieno)
            b.pack(side="left", padx=(0, 10))
            out.append(b)
        return out

    def _slot(self, f, *ops):
        s = tk.Frame(f, bg=BG)
        s.pack(fill="x")
        for o in ops:
            self.slot[o] = s
        return s

    def _serve_env(self):
        return self.schermata in ("suono", "salute", "avvio")

    def _env_per_schermata(self):
        if self.schermata == "salute":
            return self.py_ok and self.env_ok()
        return self.env_ok()

    def env_ok(self):
        return bool(self.tools["ffmpeg"] and self.tools["ffprobe"])

    def rs_ok(self):
        return bool(self.tools["sox"] and self.py_ok and self.env_ok())

    def _banner_env(self, f):
        c = self._card(f)
        c.master.config(highlightbackground=AMBRA)
        txt = self.boot_msg or self.L("env.preparing") if self.boot_running else self.L("tools.missing")
        tk.Label(c, text=txt, bg=CARD,
                 fg=AMBRA, font=font(10, "bold"), justify="left", wraplength=600).pack(anchor="w")
        tk.Label(c, text=self.L("boot.need_net"), bg=CARD, fg=FAINT, font=font(9)).pack(anchor="w")

    def _cartella(self, f):
        c = self._card(f)
        tk.Label(c, text=self.L("folder.label").upper(), bg=CARD, fg=MUTED, font=font(9, "bold")).pack(anchor="w")
        r = tk.Frame(c, bg=CARD)
        r.pack(fill="x", pady=(8, 0))
        icona_(r, "cartella", BLU, CARD, 30).pack(side="left")
        testo = str(self.folder) if self.folder else self.L("folder.none")
        tk.Label(r, text=testo, bg=CARD, fg=FG if self.folder else FAINT, font=font(10),
                 anchor="w", justify="left", wraplength=470).pack(side="left", padx=10, fill="x", expand=True)
        b = Bottone(r, self.L("folder.choose"), self.scegli_cartella, colore=BLU, pieno=False, piccolo=True)
        b.pack(side="right")
        self.wid["scegli"] = b
        if self.folder:
            a = Bottone(c, self.L("folder.open"), lambda: apri_in_esplora(self.folder),
                        colore=MUTED, pieno=False, piccolo=True)
            a.pack(anchor="w", pady=(8, 0))

    # ── CONTROLLO LIBRERIA (stile CleanMyMac) ───────────────────────────────
    def _p_salute(self, f):
        """Salute = controllo della libreria (stile CleanMyMac): una scansione,
        poi si sistema voce per voce."""
        self._sezione(f, self.L("sez.salute"), "salute", AMBRA)
        lento = (self.L("ctl.tag.lento"), AMBRA)
        tl = "%.1f" % self.v["targetLUFS"].get()

        def gruppo(c, titolo):
            tk.Label(c, text=titolo.upper(), bg=CARD, fg=FAINT, font=font(8, "bold")).pack(anchor="w", pady=(10, 2))

        def voce(c, var, titolo, desc, badge=None):
            Spunta(c, var, titolo, desc, badge=badge).pack(fill="x", pady=2)

        # una sola scheda: a sinistra il controllo rapido, a destra l'approfondito
        c = self._card(f)
        self._titolo_card(c, self.L("ctl.label"), self.L("ctl.desc"))
        colonne = tk.Frame(c, bg=CARD)
        colonne.pack(fill="x")
        colonne.columnconfigure(0, weight=1, uniform="col")
        colonne.columnconfigure(1, weight=1, uniform="col")
        sx = tk.Frame(colonne, bg=CARD)
        sx.grid(row=0, column=0, sticky="nw", padx=(0, 14))
        dx = tk.Frame(colonne, bg=CARD)
        dx.grid(row=0, column=1, sticky="nw")

        def voce(c, var, titolo, desc, badge=None):
            Spunta(c, var, titolo, desc, badge=badge, wrap=270).pack(fill="x", pady=2)

        gruppo(sx, self.L("ctl.rapido"))
        voce(sx, self.v["ctlVuote"], self.L("ctl.vuote"), self.L("ctl.vuote.d"))
        voce(sx, self.v["ctlLunghi"], self.L("ctl.lunghi"), self.L("ctl.lunghi.d"))
        voce(sx, self.v["ctlLossy"], self.L("ctl.lossy"), self.L("ctl.lossy.d"))
        gruppo(dx, self.L("ctl.appro"))
        voce(dx, self.ctl_rotti, self.L("ctl.chk.rotti"), self.L("ctl.chk.rotti.h"), lento)
        voce(dx, self.ctl_dop, self.L("ctl.chk.dop"), self.L("ctl.chk.dop.h"), lento)
        voce(dx, self.ctl_mono, self.L("ctl.chk.mono"), self.L("ctl.chk.mono.h"), lento)
        # file ascoltati insieme (file rotti): default sul computer, come in Normalizza
        Cursore(c, self.ctl_jobs, self.L("norm.jobs"), 1, max(4, self.cores), 1, "%.0f",
                self.L("ctl.jobs.h", max(2, min(8, self.cores // 2)), self.cores)).pack(fill="x", pady=(12, 0))
        self.wid["ctl_stato"] = tk.Frame(c, bg=CARD)
        self.wid["ctl_stato"].pack(fill="x", pady=(10, 0))
        self.wid["ctl_ris"] = tk.Frame(f, bg=BG)
        self.wid["ctl_ris"].pack(fill="x")
        self._ctl_disegna()
        # coppie di doppioni trovate dal controllo (scegli tu quale tenere)
        self.wid["coppie"] = tk.Frame(f, bg=BG)
        self.wid["coppie"].pack(fill="x")
        self._mostra_coppie()
        # 3. riparazioni: interventi sui file (i controlli non toccano niente)
        self.wid["rip"] = tk.Frame(f, bg=BG)
        self.wid["rip"].pack(fill="x")
        self._rip_disegna()
        self._slot(f, "salute")          # riquadro di avanzamento, come nelle altre schede

    def _op_salute(self, inizio, motore, args, su_riga, alla_fine):
        """Le operazioni di Salute usano lo stesso riquadro di avanzamento delle
        altre schede (barra, registro, Interrompi), sotto le Riparazioni."""
        if not self.folder or self.running:
            return
        self.ctl_msg = ""
        self._inizia("salute", False)
        self.log(inizio)

        def riga(r):
            if r.startswith("PROGRESS "):
                self._progresso(r[9:])
            elif not self._riga_comune(r):
                su_riga(r)
            self._aggiorna_numeri()

        def fine(rc):
            alla_fine(rc)
            msg, self.ctl_msg = self.ctl_msg, ""
            self._fine(None, [msg])
            if self.schermata == "salute":
                self._ctl_disegna()
                self._ctl_risultati()
                self._rip_disegna()
        self.runner.start(motore, args, riga, fine)

    def _apribile(self, c, titolo, attr):
        """Intestazione di una scheda che si apre e si chiude (attr = nome dello stato)."""
        aperto = getattr(self, attr)
        r = tk.Frame(c, bg=CARD, cursor="hand2")
        r.pack(fill="x")
        a = tk.Label(r, text=titolo.upper(), bg=CARD, fg=MUTED, font=font(9, "bold"), cursor="hand2")
        a.pack(side="left")
        b = tk.Label(r, text="−" if aperto else "+", bg=CARD, fg=FAINT, font=font(12, "bold"), cursor="hand2")
        b.pack(side="right")

        def gira(_e=None):
            setattr(self, attr, not getattr(self, attr))
            self._ctl_risultati()
        for w in (r, a, b):
            w.bind("<Button-1>", gira)

    def _rip_disegna(self):
        box = self.wid.get("rip")
        if not box or not box.winfo_exists():
            return
        for w in box.winfo_children():
            w.destroy()
        c = self._card(box)
        self._titolo_card(c, self.L("rip.label"), self.L("rip.desc"))
        bottoni = []

        def voce(titolo, desc, esito, col_esito, testo, cmd, colore):
            tk.Label(c, text=titolo, bg=CARD, fg=FG, font=font(10, "bold")).pack(anchor="w", pady=(4, 0))
            tk.Label(c, text=desc, bg=CARD, fg=FAINT, font=font(9), justify="left",
                     wraplength=600).pack(anchor="w")
            if esito:
                tk.Label(c, text=esito, bg=CARD, fg=col_esito, font=font(9, "bold"), justify="left",
                         wraplength=600).pack(anchor="w", pady=(4, 0))
            b = Bottone(c, testo, cmd, colore=colore)
            b.pack(anchor="w", pady=(10, 0))
            bottoni.append(b)

        n = self.traktor_trovati
        voce(self.L("ctl.traktor"), self.L("ctl.traktor.d"),
             None if n is None else (self.L("rip.traktor.trovati", n) if n else self.L("rip.traktor.nessuno")),
             AMBRA if n else ACCENT,
             self.L("ctl.correggi") if n else self.L("rip.cerca"),
             self.correggi_traktor if n else self.cerca_traktor, AMBRA if n else ACCENT)
        self.wid["rip_btn"] = bottoni
        self.aggiorna_stato()

    def cerca_traktor(self):
        n = [0]

        def riga(r):
            if r.startswith("TRAKTOR "):
                try:
                    n[0] = int(r[8:])
                except ValueError:
                    pass

        def fine(_rc):
            self.traktor_trovati = n[0]
            self.ctl_msg = self.L("rip.traktor.trovati", n[0]) if n[0] else self.L("rip.traktor.nessuno")
        self.traktor_trovati = None
        self._op_salute(self.L("ctl.traktor"), "scan", ["--dir", str(self.folder), "--solo-traktor"], riga, fine)

    def _riga_ripara(self, r):
        """Righe comuni a Cerca e correggi e a Correggi (file già trovati)."""
        if r.startswith("BROKEN "):
            self.log(self.L("log.brokenfile", r[7:]))
        elif r.startswith("LENTO "):
            self.log(self.L("log.lento", r[6:]))
        elif r.startswith("RIPARATO "):
            q = r.split(" ", 2)
            if len(q) == 3:
                self.cnt["riparati"] = self.cnt.get("riparati", 0) + 1
                self.log(self.L("rip.log.ok", q[1], q[2]))
        elif r.startswith("QUARANTENA "):
            q = r[11:].split(" | ", 1)
            if len(q) == 2:
                self.cnt["quar"] = self.cnt.get("quar", 0) + 1
                self.log(self.L("rip.log.quar", q[0], q[1]))
        elif r.startswith("NONRIPARATO "):
            q = r[12:].split(" | ", 1)
            if len(q) == 2:
                self.cnt.setdefault("rimasti", []).append(q[1])
                self.log(self.L("rip.log.no", q[0], q[1]))

    def _fine_ripara(self, _rc):
        ok, quar = self.cnt.get("riparati", 0), self.cnt.get("quar", 0)
        rimasti = list(self.cnt.get("rimasti", []))
        self.rotti = rimasti
        if self.ctl_dati:
            self.ctl_dati["rotti"] = len(rimasti)
            self.ctl_dati["elenchi"]["rotti"] = list(rimasti)
        self.rip_esito = self.ctl_msg = (self.L("rip.fatto", ok, quar) if ok or quar or rimasti
                                         else self.L("rip.nessuno"))
        self._ctl_aggiorna_bins()

    def ripara_rotti(self):
        """Corregge i file rotti trovati dal controllo; gli originali in _ROTTI_quarantena."""
        if not self.folder or not self.rotti or self.running:
            return
        fd, lista = tempfile.mkstemp(suffix=".txt", prefix="fonocleaner_ripara_")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("\n".join(self.rotti))

        def fine(rc):
            try:
                os.remove(lista)
            except OSError:
                pass
            self._fine_ripara(rc)
        self._op_salute(self.L("rip.rotti"), "health",
                        ["--mode", "rotti-azione", "--dir", str(self.folder), "--lista", lista,
                         "--ffmpeg", self.tools["ffmpeg"], "--ffprobe", self.tools["ffprobe"],
                         "--mode-azione", "sistema"], self._riga_ripara, fine)

    def _ctl_disegna(self):
        st = self.wid.get("ctl_stato")
        if not st or not st.winfo_exists():
            return
        for w in st.winfo_children():
            w.destroy()
        b = Bottone(st, self.L("ctl.avvia"), self.start_controllo, colore=ACCENT)
        b.pack(anchor="w")
        b.abilita(self.folder is not None and not self.running and not self.ctl_running and self.py_ok)
        self.wid["ctl_btn"] = b
        self._ctl_risultati()

    def _ctl_avanza(self, fase=None, prog=None):
        if fase is not None:
            self.ctl_fase = fase
            w = self.wid.get("ctl_fase")
            if w and w.winfo_exists():
                w.config(text=fase)
        if prog is not None:
            self.ctl_prog = prog
            b = self.wid.get("ctl_bar")
            if b and b.winfo_exists():
                b["value"] = 1000 * prog
            c = self.wid.get("ctl_cont")
            if c and c.winfo_exists():
                c.config(text=f"{round(100 * prog)}%")

    def _ctl_prog_riga(self, r, fase, etichetta=None):
        """Avanza la barra dentro lo spazio della fase; con un'etichetta scrive
        anche il conteggio (es. "File rotti · 120 / 3400") così si vede che lavora."""
        da, a = self.ctl_fasi.get(fase, (0.0, 1.0))
        p = r.split()
        try:
            n, t = int(p[1]), int(p[2])
        except (ValueError, IndexError):
            return
        if t:
            testo = f"{etichetta.rstrip('…').rstrip('.')} ({n} / {t} file)" if etichetta else None
            self._ctl_avanza(testo, da + (a - da) * n / t)

    def _ctl_calcola_fasi(self):
        """Spazio della barra per ogni fase, in proporzione a quanto pesa davvero:
        leggere le intestazioni è veloce, ascoltare ogni file (rotti, doppioni,
        falso stereo) è lento. Così la barra non corre e poi si ferma."""
        pesi = [("scan", 1)]
        if self.env_ok():
            pesi += [(k, w) for k, w, v in (("rotti", 8, self.ctl_rotti), ("dop", 4, self.ctl_dop),
                                            ("mono", 2, self.ctl_mono)) if v.get()]
        tot = sum(w for _, w in pesi)
        fasi, da = {}, 0.0
        for k, w in pesi:
            fasi[k] = (da, da + w / tot)
            da += w / tot
        fine_scan = fasi["scan"][1]
        fasi.setdefault("nomi", (fine_scan, fine_scan))
        fasi.setdefault("loud", (fine_scan, fine_scan))
        self.ctl_fasi = fasi

    def start_controllo(self):
        if not self.folder or self.running or self.ctl_running or not self.py_ok:
            return
        self.ctl_running, self.ctl_annullato = True, False
        self._ctl_calcola_fasi()
        self.ctl_fase, self.ctl_prog = self.L("ctl.fase.scan"), 0.0
        d = dict(audio=(0, 0), formati=[], ris=[], lossy=(0, 0), serv=[0, 0], nonaudio=(0, 0),
                 vuote=0, hires=(0, 0), pcm=(0, 0), ren=0, loud=None, rotti=None, dop=None,
                 danorm=(0, 0), normgia=0, bins=[], daw=(0, 0), mono=None,
                 lunghi=[], lunghiN=0, elenchi={})
        self.ctl_dati = None
        self._ctl_disegna()
        rt = int(self.v["resampleTarget"].get()) or 48000
        base = str(self.folder)

        def num(p, i):
            try:
                return int(p[i])
            except (ValueError, IndexError):
                return 0

        def riga_scan(r):
            p = r.split()
            if not p:
                return
            k = p[0]
            if k == "PROGRESS":
                self._ctl_prog_riga(r, "scan", self.L("ctl.fase.scan"))
            elif k == "AUDIO":
                d["audio"] = (num(p, 1), num(p, 2))
            elif k == "FMT" and len(p) >= 4:
                d["formati"].append((p[1], num(p, 2), num(p, 3)))
            elif k == "RES" and len(p) >= 5:
                d["ris"].append((num(p, 1), num(p, 2), num(p, 3), num(p, 4)))
            elif k == "LOSSY":
                d["lossy"] = (num(p, 1), num(p, 2))
            elif k == "JUNK" and len(p) >= 4:
                if p[1] == "nonaudio":
                    d["nonaudio"] = (num(p, 2), num(p, 3))
                elif p[1] == "daw":
                    d["daw"] = (num(p, 2), num(p, 3))
                else:
                    d["serv"][0] += num(p, 2)
                    d["serv"][1] += num(p, 3)
            elif k == "EMPTY":
                d["vuote"] = num(p, 1)
            elif k == "HIRES":
                d["hires"] = (num(p, 1), num(p, 3))
            elif k == "FLACSAVE":
                d["pcm"] = (num(p, 1), num(p, 3))
            elif k == "NORMDA":
                d["danorm"] = (num(p, 1), num(p, 2))
            elif k == "NORMGIA":
                d["normgia"] = num(p, 1)
            elif k == "LUNGHI":
                d["lunghiN"] = num(p, 1)
            elif k == "LUNGO":
                d["lunghi"].append(r[6:])
            elif k == "ELENCO" and len(p) >= 3:
                q = r.split(" ", 2)                  # "ELENCO tipo percorso" (spazi nel percorso)
                d["elenchi"].setdefault(q[1], []).append(q[2])
            elif k == "BIN":
                q = r.split(" ", 4)          # "BIN tipo n byte percorso" (spazi nel percorso)
                if len(q) == 5:
                    d["bins"].append((q[1], num(q, 2), num(q, 3), q[4]))

        def passo_nomi(_rc):
            if self.ctl_annullato:
                return self._ctl_fine(None)
            # le voci spente non compaiono nei risultati e non contano
            on = lambda k: k not in CTL_TOLTE and self.v[k].get()
            if not on("ctlServizio"):
                d["serv"] = [0, 0]
            if not on("ctlDaw"):
                d["daw"] = (0, 0)
            if not on("ctlVuote"):
                d["vuote"] = 0
            if not on("ctlNonAudio"):
                d["nonaudio"] = (0, 0)
            if not on("ctlLunghi"):
                d["lunghiN"], d["lunghi"] = 0, []
            if not on("ctlDaNorm"):
                d["danorm"], d["normgia"] = (0, 0), 0
            if not on("ctlLossy"):
                d["lossy"] = (0, 0)
            ops = self.ops_rinomina()
            if not ops or not on("ctlNomi"):
                return passo_loud()
            self._ctl_avanza(self.L("ctl.fase.nomi"), self.ctl_fasi["nomi"][0])
            n = [0]

            def riga(r):
                if r.startswith("REN "):
                    n[0] += 1
                    if n[0] <= 500:
                        d["elenchi"].setdefault("nomi", []).append(r[4:])

            def fine(_rc):
                d["ren"] = n[0]
                passo_loud()
            self.ctl_runner.start("rename", ["--dir", base, "--ops", " ".join(ops), "--dry-run"], riga, fine)

        def passo_loud():
            if self.ctl_annullato:
                return self._ctl_fine(None)
            if "ctlLoud" in CTL_TOLTE or not (self.ctl_loud.get() and self.env_ok()):
                return passo_rotti()
            self._ctl_avanza(self.L("ctl.fase.loud"), self.ctl_fasi["loud"][0])
            n = [0]

            def riga(r):
                if r.startswith("DRY [norm]") and fuori_target(r):
                    n[0] += 1
                    if n[0] <= 500 and " : " in r:
                        misura, nome = r[len("DRY [norm] "):].split(" : ", 1)
                        d["elenchi"].setdefault("loud", []).append(f"{misura}  ·  {nome}")
                elif r.startswith("PROGRESS "):
                    self._ctl_prog_riga(r, "loud")

            def fine(_rc):
                d["loud"] = n[0]
                passo_rotti()
            args = ["--dir", base, "--target", "%.1f" % self.v["targetLUFS"].get(),
                    "--ceiling", "%.1f" % self.v["ceiling"].get(),
                    "--lr-mode", "correggi" if self.v["lrEnabled"].get() else "off",
                    "--lr-soglia", "%.1f" % self.v["lrThreshold"].get(), "--jobs", str(int(self.jobs.get())),
                    "--formati", "wav aif aiff flac m4a", "--salta-gia", "1",
                    "--ffmpeg", self.tools["ffmpeg"], "--ffprobe", self.tools["ffprobe"], "--dry-run"]
            self.ctl_runner.start("normalize", args, riga, fine)

        def passo_rotti():
            if self.ctl_annullato:
                return self._ctl_fine(None)
            if not (self.ctl_rotti.get() and self.env_ok()):
                return passo_dop()
            self._ctl_avanza(self.L("ctl.fase.rotti"), self.ctl_fasi["rotti"][0])
            n = [0]
            self.rotti = []

            def riga(r):
                if r.startswith("BROKEN "):
                    n[0] += 1
                    self.rotti.append(r[7:])
                elif r.startswith("LENTO "):           # file lungo o disco lento: dico quale
                    self._ctl_avanza(self.L("log.lento", r[6:]))
                elif r.startswith("PROGRESS "):
                    self._ctl_prog_riga(r, "rotti", self.L("ctl.fase.rotti"))

            def fine(_rc):
                d["rotti"] = n[0]
                d["elenchi"]["rotti"] = list(self.rotti)
                passo_dop()
            self.ctl_runner.start("health", ["--mode", "rotti", "--dir", base, "--ffmpeg", self.tools["ffmpeg"],
                                             "--ffprobe", self.tools["ffprobe"], "--mode-azione", "nessuna", "--jobs", str(int(self.ctl_jobs.get()))], riga, fine)

        def passo_dop():
            if self.ctl_annullato:
                return self._ctl_fine(None)
            if not (self.ctl_dop.get() and self.env_ok()):
                return passo_mono()
            self._ctl_avanza(self.L("ctl.fase.dop"), self.ctl_fasi["dop"][0])
            n = [0]
            self.coppie = []

            def riga(r):
                if r.startswith("PAIR "):
                    n[0] += 1
                    parti = r[5:].split(" | ")
                    if len(parti) >= 3:
                        try:
                            sim = int(parti[2])
                        except ValueError:
                            sim = 0
                        self.coppie.append((parti[0], parti[1], sim))
                elif r.startswith("PROGRESS "):
                    self._ctl_prog_riga(r, "dop", self.L("ctl.fase.dop"))

            def fine(_rc):
                d["dop"] = n[0]
                d["elenchi"]["doppioni"] = [f"{s}%  {a}  ⇆  {b}" for a, b, s in self.coppie]
                passo_mono()
            self.ctl_runner.start("health", ["--mode", "doppioni", "--dir", base, "--ffmpeg", self.tools["ffmpeg"],
                                             "--ffprobe", self.tools["ffprobe"]], riga, fine)

        def passo_mono():
            if self.ctl_annullato:
                return self._ctl_fine(None)
            if not (self.ctl_mono.get() and self.env_ok()):
                return self._ctl_fine(d)
            self._ctl_avanza(self.L("ctl.fase.mono"), self.ctl_fasi["mono"][0])
            lista = []

            def riga(r):
                if r.startswith("MONO "):
                    lista.append(r[5:])
                elif r.startswith("PROGRESS "):
                    self._ctl_prog_riga(r, "mono", self.L("ctl.fase.mono"))

            def fine(_rc):
                d["mono"] = lista
                self._ctl_fine(d)
            self.ctl_runner.start("health", ["--mode", "mono", "--dir", base, "--ffmpeg", self.tools["ffmpeg"]],
                                  riga, fine)

        mark = marcatore_norm(self.v["targetLUFS"].get(), self.v["ceiling"].get())
        self.ctl_runner.start("scan", ["--dir", base, "--ffmpeg", self.tools["ffmpeg"], "--rate-target", str(rt),
                                       "--norm-valore", mark], riga_scan, passo_nomi)

    def _ctl_fine(self, dati):
        self.ctl_running = False
        self.ctl_prog = 1.0
        if dati is not None:
            self.ctl_dati = dati
        if self.schermata == "salute":
            self._ctl_disegna()
            self._mostra_coppie()

    def correggi_traktor(self):
        """Toglie dai WAV i dati che Traktor salva nel file (blocco NITR)."""
        if not self.folder or self.running:
            return
        if not self.chiedi(self.L("rip.conferma.titolo"), self.L("rip.conferma.testo", self.traktor_trovati or 0),
                           self.L("ctl.correggi"), self.L("confirm.no"), pericolo=True):
            return
        esito = [0, 0]

        def riga(r):
            p = r.split()
            if p and p[0] == "TRAKFIX" and len(p) >= 3:
                esito[0], esito[1] = int(p[1]), int(p[2])

        def fine(_rc):
            self.traktor_trovati = esito[1]
            self.ctl_msg = self.L("ctl.traktor.fatto", esito[0], esito[1])
        self._op_salute(self.L("ctl.traktor"), "scan", ["--dir", str(self.folder), "--fix-traktor"], riga, fine)

    def _ctl_aggiorna_bins(self):
        """Dopo un'azione rileggo quarantene e copie (veloce) e ridisegno."""
        bins = []

        def riga(r):
            if r.startswith("BIN "):
                q = r.split(" ", 4)
                if len(q) == 5:
                    try:
                        bins.append((q[1], int(q[2]), int(q[3]), q[4]))
                    except ValueError:
                        pass

        def fine(_rc):
            if self.ctl_dati:
                self.ctl_dati["bins"] = bins
            if self.schermata == "salute":
                self._ctl_disegna()
        self.ctl_runner.start("scan", ["--dir", str(self.folder), "--ffmpeg", ""], riga, fine)

    def stop_controllo(self):
        if self.ctl_running:
            self.ctl_annullato = True
            self.ctl_runner.stop()

    def elimina_vuote(self):
        if not self.folder or self.running:
            return
        n = [0]

        def riga(r):
            if r.startswith("EMPTYDIR "):
                n[0] += 1
                self.log(r[9:])

        def fine(_rc):
            if self.ctl_dati:
                self.ctl_dati["vuote"] = 0
            self.ctl_msg = f"{self.L('ctl.vuote.fatto')} {n[0]}"
        self._op_salute(self.L("ctl.vuote"), "scan", ["--dir", str(self.folder), "--remove-empty"], riga, fine)

    def _da_sistemare(self, d):
        voci = (("servizio", d["serv"][0]), ("daw", d["daw"][0]), ("vuote", d["vuote"]), ("nomi", d["ren"]),
                ("danorm", d["danorm"][0]), ("loud", d["loud"] or 0), ("rotti", d["rotti"] or 0),
                ("doppioni", d["dop"] or 0), ("lunghi", d.get("lunghiN", 0)))
        return sum(1 for k, v in voci if v and k not in self.ctl_ignorati)

    def _ignora(self, voce):
        if voce:
            self.ctl_ignorati.add(voce)
        else:
            self.ctl_ignorati.clear()
        salva_ignorati(self.ctl_ignorati)
        self._ctl_disegna()

    def _ctl_risultati(self):
        box = self.wid.get("ctl_ris")
        if not box or not box.winfo_exists():
            return
        for w in box.winfo_children():
            w.destroy()
        d = self.ctl_dati
        if not d and not self.ctl_running:
            return
        # una sola scheda, come Ordine e Suono: avanzamento in alto, poi i risultati
        c = self._card(box)
        testa = tk.Frame(c, bg=CARD)
        testa.pack(fill="x")
        tk.Label(testa, text=self.L("prog.progress"), bg=CARD, fg=MUTED, font=font(9, "bold")).pack(side="left")
        if self.ctl_running:
            Bottone(testa, self.L("ctrl.interrompi"), self.stop_controllo, colore=ROSSO,
                    pieno=False, piccolo=True).pack(side="right", padx=4)
        cont = tk.Label(testa, text=f"{round(100 * (self.ctl_prog if self.ctl_running else 1))}%",
                        bg=CARD, fg=FG, font=font(10, "normal", F_MONO))
        cont.pack(side="right")
        self.wid["ctl_cont"] = cont
        bar = ttk.Progressbar(c, style="D.Horizontal.TProgressbar", maximum=1000)
        bar.pack(fill="x", pady=(10, 8))
        bar["value"] = 1000 * (self.ctl_prog if self.ctl_running else 1)
        self.wid["ctl_bar"] = bar
        if self.ctl_running:
            # a che punto è: una riga che cambia a ogni fase ("Leggo la libreria (120 / 3400 file)")
            fr = tk.Frame(c, bg=LOG_BG)
            fr.pack(fill="x")
            self.wid["ctl_fase"] = tk.Label(fr, text=self.ctl_fase, bg=LOG_BG, fg=LOG_FG,
                                            font=(F_MONO, 9), anchor="w", padx=10, pady=8)
            self.wid["ctl_fase"].pack(fill="x")
            return
        n = self._da_sistemare(d)
        top = tk.Frame(c, bg=CARD)
        top.pack(fill="x", pady=(4, 8))
        icona_(top, "ok" if n == 0 else "punto", ACCENT if n == 0 else AMBRA, CARD, 30).pack(side="left")
        tt = tk.Frame(top, bg=CARD)
        tt.pack(side="left", padx=10)
        tk.Label(tt, text=self.L("ctl.ok") if n == 0 else self.L("ctl.dasistemare", n), bg=CARD, fg=FG,
                 font=font(14, "bold")).pack(anchor="w")
        tk.Label(tt, text=self.L("ctl.riassunto", d["audio"][0], peso(d["audio"][1])), bg=CARD, fg=MUTED,
                 font=font(9)).pack(anchor="w")

        ign = self.ctl_ignorati

        def riga(col, titolo, valore, azione=None, cmd=None, voce=None, desc=None, azione2=None, cmd2=None, dove=None):
            dove = dove or c
            if voce and voce in ign:
                return
            r = tk.Frame(dove, bg=CARD)
            r.pack(fill="x", pady=2)
            icona_(r, "punto", col, CARD, 14).pack(side="left", padx=(2, 10))
            if voce:
                x = tk.Label(r, text=self.L("ctl.ignora.breve"), bg=CARD, fg=FAINT, font=font(9), cursor="hand2")
                x.pack(side="right", padx=(8, 0))
                x.bind("<Button-1>", lambda e, v=voce: self._ignora(v))
            if azione:                       # stesso pulsante del resto dell'app
                b = Bottone(r, azione, cmd, colore=ACCENT)
                b.pack(side="right")
                b.abilita(not self.running)
            if azione2:
                b2 = Bottone(r, azione2, cmd2, colore=ACCENT)
                b2.pack(side="right", padx=(0, 6))
                b2.abilita(not self.running)
            tk.Label(r, text=valore, bg=CARD, fg=MUTED, font=font(10, "bold", F_MONO)).pack(side="right", padx=10)
            tk.Label(r, text=titolo, bg=CARD, fg=FG, font=font(10), anchor="w").pack(side="left")

        tl = "%.1f" % self.v["targetLUFS"].get()
        # riepilogo: una riga per voce. I pulsanti agiscono qui, solo per ciò che fa Salute
        if d["vuote"]:
            riga(AMBRA, self.L("ctl.vuote"), str(d["vuote"]), self.L("ctl.elimina"), self.elimina_vuote, "vuote")
        if d["lunghiN"]:
            riga(AMBRA, self.L("ctl.lunghi"), str(d["lunghiN"]), voce="lunghi")
        if d["rotti"]:
            riga(ROSSO, self.L("ctl.rotti"), str(d["rotti"]), self.L("ctl.correggi"), self.ripara_rotti, "rotti")
        if d["dop"]:
            riga(AMBRA, self.L("ctl.doppioni"), str(d["dop"]), voce="doppioni")
        if d["mono"]:
            riga(FAINT, self.L("ctl.mono"), str(len(d["mono"])), voce="mono")
        if d["lossy"][0]:
            riga(FAINT, self.L("ctl.lossy"), f"{d['lossy'][0]} · {peso(d['lossy'][1])}", voce="lossy")
        if ign:
            r = tk.Frame(c, bg=CARD)
            r.pack(anchor="w", pady=(6, 0))
            tk.Label(r, text=self.L("ctl.ignorate", len(ign)), bg=CARD, fg=FAINT, font=font(9)).pack(side="left")
            m = tk.Label(r, text=self.L("ctl.mostra"), bg=CARD, fg=BLU, font=font(9, "bold"), cursor="hand2")
            m.pack(side="left", padx=6)
            m.bind("<Button-1>", lambda e: self._ignora(None))
        non = [self.L(k) for k, v in (("ctl.chk.rotti", d["rotti"]),
                                      ("ctl.chk.dop", d["dop"]), ("ctl.chk.mono", d["mono"])) if v is None]
        non += [self.L(k) for chiave, k in (("ctlVuote", "ctl.vuote"), ("ctlLunghi", "ctl.lunghi"),
                                             ("ctlLossy", "ctl.lossy"))
                if not self.v[chiave].get()]
        if non:
            tk.Label(c, text=self.L("ctl.nonfatti") + " " + ", ".join(non).lower(), bg=CARD, fg=FAINT,
                     font=font(9), justify="left", wraplength=600).pack(anchor="w", pady=(6, 0))

        # resoconto: i file di ogni voce, in sezioni che si aprono e si chiudono
        el = d["elenchi"]
        sezioni = [("vuote", self.L("ctl.vuote"), d["vuote"], el.get("vuote", [])),
                   ("lunghi", self.L("ctl.lunghi"), d["lunghiN"], d["lunghi"]),
                   ("rotti", self.L("ctl.rotti"), d["rotti"] or 0, el.get("rotti", [])),
                   ("doppioni", self.L("ctl.doppioni"), d["dop"] or 0, el.get("doppioni", [])),
                   ("mono", self.L("ctl.mono"), len(d["mono"] or []), d["mono"] or []),
                   ("lossy", self.L("ctl.lossy"), d["lossy"][0], el.get("lossy", []))]
        sezioni = [s for s in sezioni if s[2] and s[0] not in ign]
        if sezioni:
            tk.Label(c, text=self.L("ctl.resoconto").upper(), bg=CARD, fg=FAINT,
                     font=font(8, "bold")).pack(anchor="w", pady=(10, 0))
            fr = tk.Frame(c, bg=LOG_BG)
            fr.pack(fill="x", pady=(6, 0))
            txt = tk.Text(fr, height=14, bg=LOG_BG, fg=LOG_FG, font=(F_MONO, 9), relief="flat", bd=0,
                          wrap="none", padx=10, pady=8, cursor="arrow", highlightthickness=0)
            sy = tk.Scrollbar(fr, command=txt.yview, width=10, bg=BG, troughcolor=LOG_BG, relief="flat", bd=0)
            txt.configure(yscrollcommand=sy.set)
            sy.pack(side="right", fill="y")
            txt.pack(side="left", fill="both", expand=True)
            aperte = self.ctl_sezioni_aperte
            for chiave, titolo, nn, righe in sezioni:
                head = "h_" + chiave
                corpo = "b_" + chiave
                aperta = chiave in aperte
                txt.insert("end", ("[-] " if aperta else "[+] ") + f"{titolo}  ({nn})\n", (head,))
                for x in righe:
                    txt.insert("end", "    " + x + "\n", (corpo,))
                if nn > len(righe):
                    txt.insert("end", "    " + self.L("ctl.altri", nn - len(righe)) + "\n", (corpo,))
                txt.tag_configure(head, foreground=FG, font=(F_MONO, 9, "bold"))
                txt.tag_configure(corpo, elide=not aperta)

                def apri(_e, k=chiave):
                    if k in self.ctl_sezioni_aperte:
                        self.ctl_sezioni_aperte.discard(k)
                    else:
                        self.ctl_sezioni_aperte.add(k)
                    self._ctl_risultati()
                txt.tag_bind(head, "<Button-1>", apri)
                txt.tag_bind(head, "<Enter>", lambda e: txt.configure(cursor="hand2"))
                txt.tag_bind(head, "<Leave>", lambda e: txt.configure(cursor="arrow"))
            txt.configure(state="disabled")

    # ── SUONO ───────────────────────────────────────────────────────────────
    def _p_suono(self, f):
        self._sezione(f, self.L("sez.suono"), "suono", ACCENT)
        # Ricampiona e converti: scopo principale 192/96 -> 48 o 44.1
        c = self._card(f)
        self._titolo_card(c, self.L("rs.label"), self.L("rs.desc"))
        tk.Label(c, text=self.L("rs.freq"), bg=CARD, fg=FG, font=font(10, "bold")).pack(anchor="w")
        Scelta(c, self.v["resampleTarget"], [(48000, "48 kHz"), (44100, "44.1 kHz"), (0, self.L("cv.uguale"))],
               orizzontale=True).pack(anchor="w", pady=3)
        self.wid["rs_hint"] = tk.Label(c, bg=CARD, fg=FAINT, font=font(9), justify="left", wraplength=600)
        self.wid["rs_hint"].pack(anchor="w", pady=(0, 10))
        tk.Label(c, text=self.L("cv.formato"), bg=CARD, fg=FG, font=font(10, "bold")).pack(anchor="w")
        Scelta(c, self.v["convFormato"], [("same", self.L("cv.uguale")), ("flac", "FLAC"), ("aiff", "AIFF"),
                                          ("wav", "WAV")], orizzontale=True).pack(anchor="w", pady=3)
        tk.Label(c, text=self.L("cv.formato.h"), bg=CARD, fg=FAINT, font=font(9), justify="left",
                 wraplength=600).pack(anchor="w", pady=(0, 6))
        # compressione FLAC: compare solo scegliendo FLAC
        self.wid["flac_box"] = tk.Frame(c, bg=CARD)
        self.wid["flac_box"].pack(fill="x", pady=(0, 4))
        tk.Label(c, text=self.L("cv.bit"), bg=CARD, fg=FG, font=font(10, "bold")).pack(anchor="w")
        Scelta(c, self.v["convBits"], [(0, self.L("cv.uguale")), (24, "24 bit"), (16, "16 bit")],
               orizzontale=True).pack(anchor="w", pady=3)
        self.wid["bit_hint"] = tk.Label(c, bg=CARD, fg=FAINT, font=font(9), justify="left", wraplength=600)
        self.wid["bit_hint"].pack(anchor="w", pady=(0, 6))
        self.wid["cv_niente"] = tk.Label(c, bg=CARD, fg=AMBRA, font=font(9), justify="left", wraplength=600)
        self.wid["cv_niente"].pack(anchor="w", pady=(0, 6))
        self._hint_freq()
        Cursore(c, self.rs_jobs, self.L("norm.jobs"), 1, 8, 1, "%.0f", self.L("cv.jobs.h")).pack(fill="x", pady=(0, 10))
        Spunta(c, self.v["resampleInplace"], self.L("rs.inplace"), self.L("rs.inplace.off"),
               on_change=lambda: self._conferma_inplace("resampleInplace", "confirm.rs.body"), colore=ROSSO).pack(fill="x")
        self.wid["rs_btn"] = self._azioni(f, (self.L("act.preview"), lambda: self.start_resample(True), BLU, False),
                                          (self.L("rs.resample"), lambda: self.start_resample(False), ACCENT, True))
        if not self.boot_running and not self.rs_ok():
            # spiego perché il pulsante è spento
            tk.Label(f, text=self.L("rs.nosox"), bg=BG, fg=AMBRA, font=font(9), justify="left",
                     wraplength=640).pack(anchor="w", pady=(2, 0))
        self._slot(f, "ricampiona")

        # Normalizza
        c = self._card(f, pady=(16, 8))
        self._titolo_card(c, self.L("norm.params"))
        Cursore(c, self.v["targetLUFS"], self.L("norm.target"), -24, -9, 0.5, "%.1f LUFS",
                self.L("norm.target.hint")).pack(fill="x", pady=(4, 10))
        Cursore(c, self.v["ceiling"], self.L("norm.ceiling"), -3, 0, 0.1, "%.1f dBTP",
                self.L("norm.ceiling.hint")).pack(fill="x", pady=(0, 10))
        self.wid["lr"] = Spunta(c, self.v["lrEnabled"], self.L("norm.lr"),
                                self.L("norm.lr.on") if self.v["lrEnabled"].get() else self.L("norm.lr.off"))
        self.wid["lr"].pack(fill="x", pady=(0, 8))
        Cursore(c, self.v["lrThreshold"], self.L("norm.lrthr"), 0, 3, 0.1, "%.1f dB",
                self.L("norm.lrthr.hint")).pack(fill="x", pady=(0, 10))
        Cursore(c, self.jobs, self.L("norm.jobs"), 1, max(4, self.cores), 1, "%.0f",
                self.L("norm.jobs.hint", self.cores)).pack(fill="x", pady=(0, 10))
        Spunta(c, self.v["normSaltaGia"], self.L("norm.gia"), self.L("norm.gia.h")).pack(fill="x", pady=(0, 10))
        Spunta(c, self.v["normInplace"], self.L("norm.inplace"), self.L("norm.inplace.off"),
               on_change=lambda: self._conferma_inplace("normInplace", "confirm.norm.body"), colore=ROSSO).pack(fill="x")
        self.wid["nm_btn"] = self._azioni(f, (self.L("act.preview"), lambda: self.start_normalize(True), BLU, False),
                                          (self.L("norm.normalize"), lambda: self.start_normalize(False), ACCENT, True))
        self._slot(f, "normalizza")
        self.wid["fine"] = tk.Frame(f, bg=BG)
        self.wid["fine"].pack(fill="x")
        self._passo_finale()

    def conv_suffisso(self):
        """Suffisso della cartella di uscita, uguale a quello di convert.py."""
        parti = []
        fmt = self.v["convFormato"].get()
        if fmt != "same":
            parti.append(fmt.upper())
        rt = int(self.v["resampleTarget"].get())
        if rt:
            parti.append("48k" if rt == 48000 else "441k")
        bits = int(self.v["convBits"].get())
        if bits:
            parti.append("%dbit" % bits)
        return "-".join(parti)

    def _hint_freq(self):
        wid = getattr(self, "wid", {})
        w = wid.get("rs_hint")
        if w and w.winfo_exists():
            rt = int(self.v["resampleTarget"].get())
            w.config(text=self.L("cv.freq.0") if rt == 0 else
                     self.L("rs.freq.48") if rt == 48000 else self.L("rs.freq.441"))
        w = wid.get("bit_hint")
        if w and w.winfo_exists():
            w.config(text=self.L("cv.bit.16") if int(self.v["convBits"].get()) == 16 else self.L("cv.bit.h"))
        w = wid.get("cv_niente")
        if w and w.winfo_exists():
            w.config(text="" if self.conv_suffisso() else self.L("cv.niente"))
        box = wid.get("flac_box")
        if box and box.winfo_exists():
            vuoto = not box.winfo_children()
            if self.v["convFormato"].get() == "flac" and vuoto:
                Cursore(box, self.v["convFlacLivello"], self.L("cv.flac"), 0, 8, 1, "%.0f",
                        self.L("cv.flac.h")).pack(fill="x", pady=(4, 6))
            elif self.v["convFormato"].get() != "flac" and not vuoto:
                for x in box.winfo_children():
                    x.destroy()
                box.config(height=1)
        if "rs_btn" in wid:
            self.aggiorna_stato()

    def _hint_lr(self):
        lr = getattr(self, "wid", {}).get("lr")
        if lr and lr.winfo_exists():
            for w in lr.grid_slaves(row=1, column=1):
                w.config(text=self.L("norm.lr.on") if self.v["lrEnabled"].get() else self.L("norm.lr.off"))

    def _conferma_inplace(self, chiave, corpo):
        """Accendere "sovrascrivi gli originali" chiede conferma, come sul Mac."""
        if not self.v[chiave].get():
            return
        ok = self.chiedi(self.L("confirm.overwrite.title"), self.L(corpo),
                         self.L("confirm.yes"), self.L("confirm.no"), pericolo=True)
        if not ok:
            self.v[chiave].set(False)

    def _passo_finale(self):
        """Verifica e cancellazione originali: dopo una normalizzazione vera in -NORM."""
        f = self.wid.get("fine")
        if not f or not f.winfo_exists():
            return
        for w in f.winfo_children():
            w.destroy()
        if not (self.op == "normalizza" and self.finished and not self.is_dry
                and not self.v["normInplace"].get() and self.folder):
            return
        c = self._card(f)
        self._titolo_card(c, self.L("fin.label"), self.L("fin.desc"))
        r = tk.Frame(c, bg=CARD)
        r.pack(fill="x")
        Bottone(r, self.L("fin.verify"), self.verifica_norm, colore=BLU, pieno=False, piccolo=True).pack(side="left")
        Bottone(r, self.L("folder.openNorm"), self.apri_norm, colore=MUTED, pieno=False, piccolo=True).pack(side="left", padx=8)
        Bottone(r, self.L("fin.delete"), self.cancella_originali, colore=ROSSO, pieno=False, piccolo=True).pack(side="right")
        if self.verifica_txt:
            tk.Label(c, text=self.verifica_txt, bg=CARD, fg=ACCENT if self.verifica_txt.startswith("✓") else AMBRA,
                     font=font(10, "bold")).pack(anchor="w", pady=(8, 0))
        tk.Label(c, text=self.L("fin.delete.sub"), bg=CARD, fg=FAINT, font=font(9)).pack(anchor="w", pady=(6, 0))

    # ── ORDINE ──────────────────────────────────────────────────────────────
    def _p_ordine(self, f):
        self._sezione(f, self.L("sez.ordine"), "ordine", BLU)
        c = self._card(f)
        self._titolo_card(c, self.L("cl.what"), self.L("cl.desc"))
        for k, t, h in [("pulDotUnderscore", self.L("cl.dotunder"), self.L("cl.dotunder.h")),
                        ("pulDsStore", self.L("cl.dsstore"), self.L("cl.dsstore.h")),
                        ("pulNonAudio", self.L("cl.nonaudio"), self.L("cl.nonaudio.h")),
                        ("pulCustom", self.L("cl.custom"), self.L("cl.custom.h"))]:
            Spunta(c, self.v[k], t, h).pack(fill="x", pady=4)
        e = tk.Entry(c, textvariable=self.v["pulExt"], bg=BG, fg=FG, insertbackground=FG, relief="flat",
                     font=font(10), highlightthickness=1, highlightbackground=BORDER, highlightcolor=BLU)
        e.pack(fill="x", padx=(28, 0), pady=(2, 0), ipady=4)
        tk.Label(c, text=self.L("cl.custom.note"), bg=CARD, fg=FAINT, font=font(9), justify="left",
                 wraplength=580).pack(anchor="w", padx=(28, 0), pady=(2, 10))
        tk.Label(c, text=self.L("cl.mode"), bg=CARD, fg=FG, font=font(10, "bold")).pack(anchor="w")
        Scelta(c, self.v["pulCancella"], [(False, self.L("cl.mode.quar")), (True, self.L("cl.mode.del"))],
               orizzontale=True).pack(anchor="w", pady=3)
        self.wid["cl_hint"] = tk.Label(c, bg=CARD, font=font(9), justify="left", wraplength=600)
        self.wid["cl_hint"].pack(anchor="w")
        self._hint_pulizia()
        self.wid["cl_btn"] = self._azioni(
            f, (self.L("cl.delete") if self.v["pulCancella"].get() else self.L("cl.quar"),
             lambda: self.start_cleanup(False), ROSSO if self.v["pulCancella"].get() else ACCENT, True))
        self._slot(f, "pulizia")

        c = self._card(f, pady=(16, 8))
        self._titolo_card(c, self.L("ren.chain"), self.L("ren.chain.desc"))
        for k, t, h in [("renSpeciali", "ren.special", "ren.special.h"),
                        ("renBackslash", "ren.backslash", "ren.backslash.h"),
                        ("renUnderscore", "ren.underscore", "ren.underscore.h"),
                        ("renMarcatori", "ren.markers", "ren.markers.h"),
                        ("renVirgola", "ren.comma", "ren.comma.h"),
                        ("renSpazi", "ren.spaces", "ren.spaces.h"),
                        ("renCapCartelle", "ren.capfold", "ren.capfold.h"),
                        ("renCapFile", "ren.capfile", "ren.capfile.h")]:
            Spunta(c, self.v[k], self.L(t), self.L(h)).pack(fill="x", pady=3)
        self.wid["ren_btn"] = self._azioni(f, (self.L("act.apply"), lambda: self.start_rename(False), ACCENT, True))
        self._slot(f, "rinomina")

    def _hint_pulizia(self):
        w = getattr(self, "wid", {}).get("cl_hint")
        if w and w.winfo_exists():
            cancella = self.v["pulCancella"].get()
            w.config(text=self.L("cl.mode.del.h") if cancella else self.L("cl.mode.quar.h"),
                     fg=AMBRA if cancella else FAINT)
            b = self.wid.get("cl_btn")
            if b and b[0].winfo_exists():
                b[0].config(text=self.L("cl.delete") if cancella else self.L("cl.quar"))
                b[0].colore = ROSSO if cancella else ACCENT
                b[0]._colora(False)

    # ── SALUTE ──────────────────────────────────────────────────────────────
    def _salute_click(self, quale):
        if self.running and self.op == quale:
            self.interrompi()
        elif not self.running:
            self.start_health(quale)

    def _mostra_coppie(self):
        f = self.wid.get("coppie")
        if not f or not f.winfo_exists():
            return
        for w in f.winfo_children():
            w.destroy()
        if not self.coppie:
            return
        c = self._card(f)
        tk.Label(c, text=f"{self.L('sal.coppie')} ({len(self.coppie)})", bg=CARD, fg=FG,
                 font=font(11, "bold")).pack(anchor="w", pady=(0, 6))
        for a, b, sim in self.coppie[:300]:
            r = tk.Frame(c, bg=CARD)
            r.pack(fill="x", pady=3)
            tk.Label(r, text=f"{sim}% — {a}", bg=CARD, fg=FG, font=font(9), anchor="w",
                     justify="left", wraplength=620).pack(anchor="w")
            tk.Label(r, text=f"↔ {b}", bg=CARD, fg=MUTED, font=font(9), anchor="w",
                     justify="left", wraplength=620).pack(anchor="w")
        tk.Label(c, text=self.L("sal.coppie.nota"), bg=CARD, fg=FAINT, font=font(9),
                 justify="left", wraplength=620).pack(anchor="w", pady=(8, 0))

    # ── AVVIO VELOCE ────────────────────────────────────────────────────────
    def _p_avvio(self, f):
        c = self._card(f)
        tk.Label(c, text=self.L("sez.avvio"), bg=CARD, fg=FG, font=font(14, "bold")).pack(anchor="w")
        tk.Label(c, text=f"{self.L('avvio.usa')} “{self.preset_attivo()['nome']}”", bg=CARD, fg=ACCENT,
                 font=font(10, "bold")).pack(anchor="w", pady=(8, 6))
        for ic, col, k in [("suono", ACCENT, "sez.suono"), ("ordine", BLU, "sez.ordine"), ("salute", AMBRA, "sez.salute")]:
            r = tk.Frame(c, bg=CARD)
            r.pack(anchor="w", pady=2)
            icona_(r, ic, col, CARD, 22).pack(side="left", padx=(0, 8))
            tk.Label(r, text=self.L(k), bg=CARD, fg=FG, font=font(10)).pack(side="left")
        r = tk.Frame(c, bg=CARD)
        r.pack(fill="x", pady=(12, 4))
        if self.avvio_calcolo:
            tk.Label(r, text=self.L("avv.preparo"), bg=CARD, fg=MUTED, font=font(10)).pack(anchor="w")
        else:
            self.wid["avvio_btn"] = Bottone(r, self.L("avvio.vai"), self.prepara_avvio, colore=ACCENT)
            self.wid["avvio_btn"].pack(anchor="w")
        tk.Label(c, text=self.L("avvio.conferma"), bg=CARD, fg=FAINT, font=font(9)).pack(anchor="w")
        self._slot(f, "avvio", "ricampiona", "normalizza", "pulizia", "rinomina", "doppioni", "rotti")

    # ════════════════════════════════════════════════════════════════════════
    #  stato dei pulsanti e riquadro di avanzamento
    # ════════════════════════════════════════════════════════════════════════
    def aggiorna_stato(self):
        cart = self.folder is not None
        libero = not self.running
        for b in self.wid.get("rs_btn", []):
            b.abilita(cart and libero and self.rs_ok() and bool(self.conv_suffisso()))
        if "ctl_btn" in self.wid and self.wid["ctl_btn"].winfo_exists():
            self.wid["ctl_btn"].abilita(cart and libero and self.py_ok and not self.ctl_running)
        for b in self.wid.get("nm_btn", []):
            b.abilita(cart and libero and self.env_ok())
        # Pulizia e Rinomina: spenti se non c'è niente di spuntato
        pul = any(self.v[k].get() for k in ("pulDotUnderscore", "pulDsStore", "pulNonAudio", "pulCustom"))
        for b in self.wid.get("cl_btn", []):
            if b.winfo_exists():
                b.abilita(cart and libero and pul)
        for b in self.wid.get("ren_btn", []):
            if b.winfo_exists():
                b.abilita(cart and libero and bool(self.ops_rinomina()))
        for b in self.wid.get("rip_btn", []):
            if b.winfo_exists():
                b.abilita(cart and libero and self.env_ok() and not self.ctl_running)
        if "scegli" in self.wid and self.wid["scegli"].winfo_exists():
            self.wid["scegli"].abilita(libero)
        if "avvio_btn" in self.wid and self.wid["avvio_btn"].winfo_exists():
            self.wid["avvio_btn"].abilita(cart and libero and self.env_ok())
        for quale, chiave, testo, col in [("doppioni", "dop_btn", "sal.cerca.doppioni", ACCENT),
                                          ("rotti", "rot_btn", "sal.cerca.rotti", AMBRA)]:
            b = self.wid.get(chiave)
            if not b or not b.winfo_exists():
                continue
            if self.running and self.op == quale:
                # solo il pulsante premuto diventa "Interrompi"
                b.config(text=self.L("sal.interrompi"))
                b.colore = ROSSO
                b.abilita(True)
            else:
                b.config(text=self.L(testo))
                b.colore = col
                b.abilita(cart and libero and self.env_ok())   # l'altro resta opaco
        self._hint_lr()
        self._pannello_avanzamento()
        self._aggiorna_status()

    def _pannello_avanzamento(self):
        for s in set(self.slot.values()):
            if s.winfo_exists():
                for w in s.winfo_children():
                    w.destroy()
        self.pw = None
        if not (self.running or self.finished) or self.op is None:
            return
        s = self.slot.get(self.op) or self.slot.get("avvio")
        if not s or not s.winfo_exists():
            return
        c = self._card(s)
        top = tk.Frame(c, bg=CARD)
        top.pack(fill="x")
        tk.Label(top, text=self.L("prog.preview") if self.is_dry else self.L("prog.progress"),
                 bg=CARD, fg=MUTED, font=font(9, "bold")).pack(side="left")
        cont = tk.Label(top, bg=CARD, fg=FG, font=font(10, "normal", F_MONO))
        cont.pack(side="right")
        eta = tk.Label(top, bg=CARD, fg=AMBRA, font=font(9, "bold"))
        eta.pack(side="right", padx=10)
        if self.running:
            Bottone(top, self.L("ctrl.interrompi"), self.interrompi, colore=ROSSO,
                    pieno=False, piccolo=True).pack(side="right", padx=4)
            if self.op in ("normalizza", "ricampiona"):
                Bottone(top, self.L("ctrl.riprendi") if self.paused else self.L("ctrl.pausa"),
                        self.pausa, colore=AMBRA, pieno=False, piccolo=True).pack(side="right", padx=4)
        bar = ttk.Progressbar(c, style="D.Horizontal.TProgressbar", maximum=1000)
        if self.op != "rinomina":
            bar.pack(fill="x", pady=(10, 6))
        chips = tk.Frame(c, bg=CARD)
        chips.pack(fill="x", pady=(2, 6))
        lr = tk.Frame(c, bg=CARD)
        lr.pack(fill="x")
        tk.Label(lr, text="LOG", bg=CARD, fg=FAINT, font=font(8, "bold")).pack(side="left")
        nerr = tk.Label(lr, bg=CARD, fg=AMBRA, font=font(8, "bold"))
        nerr.pack(side="left", padx=8)
        Spunta(lr, self.solo_errori, self.L("log.onlyerr"), colore=AMBRA,
               on_change=self._riempi_log).pack(side="right")
        box = tk.Frame(c, bg=LOG_BG)
        box.pack(fill="both", pady=(6, 0))
        txt = tk.Text(box, height=10, bg=LOG_BG, fg=LOG_FG, font=(F_MONO, 9), relief="flat",
                      wrap="none", bd=0, padx=8, pady=6, insertbackground=FG, highlightthickness=0)
        sy = tk.Scrollbar(box, command=txt.yview, width=10, bg=BG, troughcolor=LOG_BG, relief="flat", bd=0)
        txt.configure(yscrollcommand=sy.set)
        sy.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        txt.tag_configure("fail", foreground=AMBRA)
        warn = tk.Label(c, bg=CARD, fg=AMBRA, font=font(9))
        warn.pack(anchor="w", pady=(6, 0))
        self.pw = dict(cont=cont, eta=eta, bar=bar, chips=chips, nerr=nerr, txt=txt, warn=warn)
        self._riempi_log()
        self._aggiorna_numeri()

    def _righe_log(self):
        if not self.solo_errori.get():
            return self.log_lines
        e = [x for x in self.log_lines if x.startswith("FAIL") or "rror" in x or "rrore" in x]
        return e or [self.L("log.noerr")]

    def _riempi_log(self):
        if not self.pw:
            return
        t = self.pw["txt"]
        t.config(state="normal")
        t.delete("1.0", "end")
        for r in self._righe_log()[-3000:]:
            t.insert("end", r + "\n", ("fail",) if r.startswith("FAIL") else ())
        t.see("end")
        t.config(state="disabled")

    def _aggiungi_log_vista(self, riga):
        if not self.pw or self.solo_errori.get():
            return
        t = self.pw["txt"]
        if not t.winfo_exists():
            return
        t.config(state="normal")
        t.insert("end", riga + "\n", ("fail",) if riga.startswith("FAIL") else ())
        if int(t.index("end-1c").split(".")[0]) > 3000:
            t.delete("1.0", "500.0")
        t.see("end")
        t.config(state="disabled")

    def _aggiorna_numeri(self):
        if not self.pw or not self.pw["cont"].winfo_exists():
            return
        p = self.pw
        if self.op in ("rinomina", "pulizia"):     # avanzano per cartelle: percentuale
            p["cont"].config(text=f"{round(100 * self.done / self.total) if self.total else 0}%")
        elif self.op == "salute" and not self.total:
            p["cont"].config(text="")          # operazioni istantanee (es. Togli, Elimina)
        else:
            p["cont"].config(text=f"{self.done} / {self.total}")
        p["eta"].config(text=self.eta if self.running else "")
        if self.total:
            p["bar"]["value"] = 1000 * self.done / self.total
        elif self.finished:
            p["bar"]["value"] = 1000
        for w in p["chips"].winfo_children():
            w.destroy()
        if not self.is_dry:
            for k, n, col in self._contatori():
                if n:
                    tk.Label(p["chips"], text=f"{n} {self.L(k)}", bg=CARD_HI, fg=col, font=font(9, "bold"),
                             padx=8, pady=2).pack(side="left", padx=(0, 6))
        p["nerr"].config(text=f"{len(self.fails)} {self.L('log.errors')}" if self.fails else "")
        p["warn"].config(text=f"{len(self.fails)} {self.L('warn.fails')}" if self.fails else "")

    def _contatori(self):
        c = self.cnt
        op = self.op
        if op == "normalizza":
            return [("cnt.raised", c.get("alzati", 0), ACCENT), ("cnt.lowered", c.get("abbassati", 0), ACCENT),
                    ("cnt.unchanged", c.get("copiati", 0), MUTED), ("cnt.lronly", c.get("lr", 0), AMBRA),
                    ("cnt.gia", c.get("gia", 0), ACCENT), ("cnt.skipped", c.get("saltati", 0), MUTED)]
        if op == "ricampiona":
            return [("cnt.resampled", c.get("conv", 0), ACCENT), ("cnt.unchanged", c.get("copiati", 0), MUTED),
                    ("cnt.skipped", c.get("saltati", 0), MUTED)]
        if op == "rinomina":
            return [("cnt.renamed", c.get("ren", 0), ACCENT)]
        if op == "pulizia":
            return [("cnt.deleted" if self.v["pulCancella"].get() else "cnt.quarantined", c.get("ok", 0), ACCENT)]
        if op == "doppioni":
            return [("cnt.pairs", len(self.coppie), ACCENT)]
        if op in ("rotti", "salute"):
            return [("cnt.repaired", c.get("riparati", 0), ACCENT), ("cnt.quarantined", c.get("quar", 0), AMBRA)]
        return []

    # ════════════════════════════════════════════════════════════════════════
    #  esecuzione dei motori
    # ════════════════════════════════════════════════════════════════════════
    def log(self, riga):
        self.log_lines.append(riga)
        if len(self.log_lines) > 5000:
            del self.log_lines[:1000]
        self._aggiungi_log_vista(riga)

    def _inizia(self, op, dry):
        self.running, self.is_dry, self.op = True, dry, op
        self.finished, self.paused = False, False
        self.done = self.total = 0
        self.cnt, self.eta, self.start_t = {}, "", time.time()
        self.stima = StimaTempo()
        self.verifica_txt = ""
        if not self.avvio_in_corso:
            self.log_lines, self.fails = [], []
        self.aggiorna_stato()

    def _crea_controllo(self):
        self.control_dir = tempfile.mkdtemp(prefix="fonocleaner_ctrl_")
        return self.control_dir

    def _fine(self, then=None, messaggi=()):
        self.running = False
        self.finished = True
        self.paused = False
        self.eta = ""
        for m in messaggi:
            if m:
                self.log(m)
        if self.control_dir:
            shutil.rmtree(self.control_dir, ignore_errors=True)
            self.control_dir = None
        self.aggiorna_stato()
        self._passo_finale()
        if then:
            self.after(50, then)

    def _progresso(self, resto):
        parti = resto.split()
        try:
            n, t = int(parti[0]), int(parti[1])
        except (ValueError, IndexError):
            return None
        self.done, self.total = n, t
        cat = parti[2] if len(parti) > 2 else None
        self.stima.passo(cat)
        rest = self.stima.secondi(n, t)
        self.eta = self._fmt_eta(rest) if rest else ""
        return cat

    def _fmt_eta(self, s):
        s = int(s)
        it = self.L.lang == "it"
        if s < 60:
            return f"~{max(1, s)} {'sec rimasti' if it else 'sec left'}"
        m = s // 60
        if m < 60:
            return f"~{m} min {'rimasti' if it else 'left'}"
        return f"~{m // 60} h {m % 60} min {'rimasti' if it else 'left'}"

    def _riga_comune(self, riga):
        """Righe uguali per tutti i motori. True se gestita."""
        if riga.startswith("TOTAL "):
            try:
                self.total = int(riga[6:])
            except ValueError:
                pass
        elif riga.startswith("FAIL "):
            self.fails.append(riga[5:])
            self.log("FAIL: " + riga[5:])
        elif riga.startswith("ERR "):
            self.log(self.L("log.error", riga[4:]))
        elif riga.startswith("DONE"):
            p = riga.split()
            if len(p) >= 3:
                self.cnt["ok"], self.cnt["fail"] = int(p[1]), int(p[2])
        else:
            return False
        return True

    def _summary(self, riga):
        for tok in riga[8:].split():
            if "=" in tok:
                k, v = tok.split("=", 1)
                try:
                    self.cnt[k] = int(v)
                except ValueError:
                    pass

    # ── converti (ex ricampiona) ────────────────────────────────────────────
    def start_resample(self, dry, inplace=None, then=None):
        if not self.folder or self.running or not self.rs_ok():
            return False
        suff = self.conv_suffisso()
        if not suff:
            if not self.avvio_in_corso:
                self.log(self.L("cv.niente"))
            return False          # nell'Avvio veloce: fase saltata
        fmt = self.v["convFormato"].get()
        inplace = self.v["resampleInplace"].get() if inplace is None else inplace
        self._inizia("ricampiona", dry)
        self.log(self.L("log.start.rs.dry") if dry else self.L("log.start.rs", suff))
        args = ["--dir", str(self.folder), "--format", fmt,
                "--rate", str(int(self.v["resampleTarget"].get())),
                "--bits", str(int(self.v["convBits"].get())),
                "--inplace", "1" if inplace else "0",
                "--copy-unchanged", "0" if fmt == "same" else "1",
                "--flac-level", str(int(round(self.v["convFlacLivello"].get()))),
                "--jobs", str(int(self.rs_jobs.get())), "--control", self._crea_controllo(),
                "--sox", self.tools["sox"], "--ffmpeg", self.tools["ffmpeg"]]
        if dry:
            args.append("--dry-run")

        def riga(r):
            if self._riga_comune(r):
                pass
            elif r.startswith("PROGRESS "):
                self._progresso(r[9:])
            elif r.startswith("DRY "):
                self.log(r[4:])
            elif r.startswith("SKIP lossy "):
                self.log(self.L("cv.lossy") + " " + r[11:])
            elif r.startswith("SUMMARY "):
                self._summary(r)
            self._aggiorna_numeri()

        def fine(_rc):
            if dry:
                msg = [self.L("cv.anteprima.ok") + " " + str(self.cnt.get("conv", 0))]
            else:
                dove = self.L("log.inplace.done", self.folder.name) if inplace else \
                    self.L("log.out", f"{self.folder.name}-{suff}")
                msg = [self.L("log.done", self.cnt.get("ok", 0), self.cnt.get("fail", 0)), dove]
            self._fine(then, msg)
        self.runner.start("convert", args, riga, fine)
        return True

    # ── normalizza ──────────────────────────────────────────────────────────
    def start_normalize(self, dry, inplace=None, then=None):
        if not self.folder or self.running or not self.env_ok():
            return False
        inplace = self.v["normInplace"].get() if inplace is None else inplace
        if not dry and not inplace and not self.avvio_in_corso and not self._spazio_ok_per(self.folder):
            if not self.chiedi(self.L("confirm.overwrite.title"), self.L("avv.spazio.no"),
                               self.L("confirm.yes"), self.L("confirm.no"), pericolo=True):
                return False
        self._inizia("normalizza", dry)
        self.log(self.L("log.start.norm.dry") if dry else self.L("log.start.norm"))
        args = ["--dir", str(self.folder), "--target", "%.1f" % self.v["targetLUFS"].get(),
                "--ceiling", "%.1f" % self.v["ceiling"].get(),
                "--lr-mode", "correggi" if self.v["lrEnabled"].get() else "off",
                "--lr-soglia", "%.1f" % self.v["lrThreshold"].get(), "--jobs", str(int(self.jobs.get())),
                "--formati", "wav aif aiff flac m4a", "--control", self._crea_controllo(),
                "--inplace", "1" if inplace else "0",
                "--salta-gia", "1" if self.v["normSaltaGia"].get() else "0",
                "--ffmpeg", self.tools["ffmpeg"], "--ffprobe", self.tools["ffprobe"]]
        if dry:
            args.append("--dry-run")

        def riga(r):
            if self._riga_comune(r):
                pass
            elif r.startswith("PROGRESS "):
                cat = self._progresso(r[9:])
                if cat:
                    k = {"alzato": "alzati", "abbassato": "abbassati", "copiato": "copiati",
                         "lr": "lr", "saltato": "saltati", "gia": "gia"}.get(cat)
                    if k:
                        self.cnt[k] = self.cnt.get(k, 0) + 1
            elif r.startswith("GIA "):
                n = int(r[4:]) if r[4:].strip().isdigit() else 0
                if n:
                    self.log(self.L("log.gia", n, "%.1f" % self.v["targetLUFS"].get()))
            elif r.startswith("DRY "):
                self.log(r[4:])
            elif r.startswith("SUMMARY "):
                self._summary(r)
            self._aggiorna_numeri()

        def fine(_rc):
            if dry:
                msg = [self.L("log.preview.done")]
            else:
                dove = self.L("log.inplace.done", self.folder.name) if inplace else \
                    self.L("log.out", self.folder.name + "-NORM")
                det = [f"{n} {self.L(k)}" for k, n, _c in self._contatori() if n]
                msg = [self.L("log.done", self.cnt.get("ok", 0), self.cnt.get("fail", 0)), dove,
                       self.L("log.detail", ", ".join(det)) if det else ""]
            self._fine(then, msg)
        self.runner.start("normalize", args, riga, fine)
        return True

    def _spazio_ok_per(self, cartella):
        try:
            serve = sum(f.stat().st_size for f in Path(cartella).rglob("*") if f.is_file())
            return serve < shutil.disk_usage(Path(cartella).parent).free
        except Exception:
            return True

    # ── pulizia ─────────────────────────────────────────────────────────────
    def _tipi_pulizia(self):
        t = []
        if self.v["pulDotUnderscore"].get():
            t.append("dotunderscore")
        if self.v["pulDsStore"].get():
            t.append("dsstore")
        if self.v["pulNonAudio"].get():
            t.append("nonaudio")
        if self.v["pulCustom"].get():
            t.append("custom")
        return t

    def start_cleanup(self, dry, then=None):
        if not self.folder or self.running:
            return False
        tipi = self._tipi_pulizia()
        if not tipi:
            if not self.avvio_in_corso:
                self.log_lines = [self.L("log.notypes")]
                self.op, self.finished = "pulizia", True
                self.aggiorna_stato()
            return False
        cancella = self.v["pulCancella"].get()
        self._inizia("pulizia", dry)
        self.bloccate = []
        self.log(self.L("log.start.cl.dry") if dry else self.L("log.start.cl"))
        args = ["--dir", str(self.folder), "--mode", "cancella" if cancella else "quarantena",
                "--tipi", " ".join(tipi)]
        if self.v["pulCustom"].get():
            args += ["--ext", self.v["pulExt"].get()]
        if dry:
            args.append("--dry-run")

        def riga(r):
            if self._riga_comune(r):
                pass
            elif r.startswith("BLOCK "):
                self.bloccate.append(r[6:])
                self.log(self.L("log.blocked", r[6:]))
            elif r.startswith("HIT "):
                self.log(r[4:])
            elif r.startswith("PROGRESS "):
                self._progresso(r[9:])
            self._aggiorna_numeri()

        def fine(_rc):
            msg = [self.L("log.cl.preview", self.total) if dry else
                   self.L("log.done", self.cnt.get("ok", 0), self.cnt.get("fail", 0))]
            if self.bloccate:
                msg.append(self.L("log.protected", " ".join("." + b for b in self.bloccate)))
            self._fine(then, msg)
        self.runner.start("cleanup", args, riga, fine)
        return True

    # ── rinomina ────────────────────────────────────────────────────────────
    def ops_rinomina(self):
        ops = []
        for k, op in [("renSpeciali", "speciali"), ("renBackslash", "backslash"), ("renUnderscore", "underscore"),
                      ("renMarcatori", "marcatori"), ("renVirgola", "virgola"), ("renSpazi", "spazi"),
                      ("renCapCartelle", "capcartelle"), ("renCapFile", "capfile")]:
            if self.v[k].get():
                ops.append(op)
        return ops

    def start_rename(self, dry, then=None):
        if not self.folder or self.running:
            return False
        ops = self.ops_rinomina()
        if not ops:
            if not self.avvio_in_corso:
                self.log_lines = [self.L("log.nosel")]
                self.op, self.finished = "rinomina", True
                self.aggiorna_stato()
            return False
        self._inizia("rinomina", dry)
        self.log(self.L("log.start.ren.dry") if dry else self.L("log.start.ren"))
        args = ["--dir", str(self.folder), "--ops", " ".join(ops)] + (["--dry-run"] if dry else [])

        nren = [0]

        def riga(r):
            if r.startswith("REN "):
                self.log(r[4:])
                nren[0] += 1
                self.cnt["ren"] = nren[0]
            elif r.startswith("PROGRESS "):
                self._progresso(r[9:])
            elif r.startswith("REPORT "):
                self.log(r[7:])
            elif r.startswith("SKIP "):
                self.log(self.L("log.skip", r[5:]))
            else:
                self._riga_comune(r)
            self._aggiorna_numeri()

        def fine(_rc):
            msg = [self.L("log.ren.preview", nren[0]) if dry else
                   self.L("log.done", self.cnt.get("ok", nren[0]), self.cnt.get("fail", 0))]
            self._fine(then, msg)
        self.runner.start("rename", args, riga, fine)
        return True

    # ── salute ──────────────────────────────────────────────────────────────
    def start_health(self, quale, then=None):
        if not self.folder or self.running or not self.env_ok():
            return False
        self._inizia(quale, False)
        if quale == "doppioni":
            self.coppie = []
            self._mostra_coppie()
        else:
            self.rotti = []
        self.log(self.L("log.start.dop") if quale == "doppioni" else self.L("log.start.rot"))
        args = ["--mode", quale, "--dir", str(self.folder), "--ffmpeg", self.tools["ffmpeg"],
                "--ffprobe", self.tools["ffprobe"]]
        if quale == "rotti":
            args += ["--mode-azione", "sistema", "--jobs", str(int(self.ctl_jobs.get()))]     # come Salute › Correggi

        def riga(r):
            if self._riga_comune(r):
                pass
            elif r.startswith("PROGRESS "):
                self._progresso(r[9:])
            elif r.startswith("PAIR "):
                parti = r[5:].split(" | ")
                if len(parti) >= 3:
                    sim = int(parti[2]) if parti[2].isdigit() else 0
                    self.coppie.append((parti[0], parti[1], sim))
                    self.log(self.L("log.dup", sim, parti[0], parti[1]))
            elif r.startswith("BROKEN "):
                self.rotti.append(r[7:])
                self.log(self.L("log.brokenfile", r[7:]))
            else:
                self._riga_ripara(r)
            self._aggiorna_numeri()

        def fine(_rc):
            msg = self.L("log.pairs", len(self.coppie)) if quale == "doppioni" else self.L("log.broken", len(self.rotti))
            self._fine(then, [msg])
            self._mostra_coppie()
        self.runner.start("health", args, riga, fine)
        return True

    # ── interrompi / pausa ──────────────────────────────────────────────────
    def interrompi(self):
        if self.avvio_in_corso:
            self.avvio_annullato = True
        if not self.running:
            return
        if self.op in ("normalizza", "ricampiona") and self.control_dir:
            # stop morbido: il file in corso viene finito
            Path(self.control_dir, "STOP").touch()
            self.log(self.L("log.stopped"))
            self.after(1500, self.runner.stop)
        else:
            self.runner.stop()
            self.log(self.L("log.stopped"))

    def pausa(self):
        if not self.running or not self.control_dir:
            return
        p = Path(self.control_dir, "PAUSE")
        if self.paused:
            p.unlink(missing_ok=True)
            self.paused = False
            self.log(self.L("log.resumed"))
        else:
            p.touch()
            self.paused = True
            self.log(self.L("log.paused"))
        self._pannello_avanzamento()

    # ── passo finale normalizzazione ───────────────────────────────────────
    def _norm_dir(self):
        return Path(str(self.folder) + "-NORM") if self.folder else None

    def apri_norm(self):
        d = self._norm_dir()
        if d and d.exists():
            apri_in_esplora(d)
        else:
            self.log(self.L("fin.nonorm"))

    def verifica_norm(self):
        d = self._norm_dir()
        if not d or not d.exists():
            self.verifica_txt = self.L("fin.nonorm")
            self._passo_finale()
            return
        est = {".wav", ".aif", ".aiff", ".flac", ".m4a"}

        def conta(base):
            return {str(p.relative_to(base)) for p in base.rglob("*")
                    if p.is_file() and p.suffix.lower() in est and not p.name.startswith(".")}
        o, n = conta(self.folder), conta(d)
        mancano = sorted(o - n)
        self.verifica_txt = self.L("fin.ok", len(o)) if not mancano else self.L("fin.ko", len(o), len(n), len(mancano))
        for m in mancano[:50]:
            self.log("FAIL: " + m)
        self._passo_finale()

    def cancella_originali(self):
        if not self.folder:
            return
        parola = self.L("del.word")
        scritto = self.chiedi_testo(self.L("del.title"), self.L("del.body"), self.L("del.type"),
                                    self.L("del.confirm"), self.L("del.cancel"))
        if scritto is None or scritto.strip().upper() != parola:
            return
        try:
            shutil.rmtree(self.folder)
            self.log(self.L("fin.deleted"))
            self.folder = None
            self.mostra()
        except Exception as e:
            self.log(self.L("log.error", str(e)))

    # ════════════════════════════════════════════════════════════════════════
    #  AVVIO VELOCE
    # ════════════════════════════════════════════════════════════════════════
    def nome_copia(self, orig: Path) -> Path:
        base = orig.name + " - FonoCleaner"
        dest, i = orig.parent / base, 2
        while dest.exists():
            dest, i = orig.parent / f"{base} {i}", i + 1
        return dest

    def prepara_avvio(self):
        """1° passo: conta cosa verrà fatto (senza toccare nulla), poi conferma."""
        if not self.folder or self.running:
            return
        self.avvio_calcolo = True
        self.mostra()
        base = self.folder
        audio_ext = {"wav", "aif", "aiff", "flac", "m4a"}
        p_dot, p_ds, p_non, p_cus = (self.v[k].get() for k in ("pulDotUnderscore", "pulDsStore", "pulNonAudio", "pulCustom"))
        cus = {e.strip(".").lower() for e in self.v["pulExt"].get().split()}

        def conta():
            audio = serv = byte = 0
            for root, dirs, files in os.walk(base):
                dirs[:] = [d for d in dirs if d not in ("_QUARANTENA_pulizia", "_ROTTI_quarantena")
                           and not d.endswith("-NORM")]
                for fn in files:
                    try:
                        byte += os.path.getsize(os.path.join(root, fn))
                    except OSError:
                        pass
                    ext = fn.rsplit(".", 1)[-1].lower() if "." in fn else ""
                    e_audio = ext in audio_ext and not fn.startswith("._")
                    audio += e_audio
                    if (p_dot and fn.startswith("._")) or (p_ds and fn == ".DS_Store") \
                            or (p_non and not e_audio and not fn.startswith(".")) \
                            or (p_cus and not e_audio and ext in cus):
                        serv += 1
            try:
                liberi = shutil.disk_usage(base.parent).free
            except Exception:
                liberi = 0
            self.q.put((self._conta_rinomine, (audio, serv, byte, liberi)))
        threading.Thread(target=conta, daemon=True).start()

    def _conta_rinomine(self, dati):
        audio, serv, byte, liberi = dati
        self.avvio_info = dict(audio=audio, serv=serv, byte=byte, liberi=liberi, ren=0)
        ops = self.ops_rinomina()
        if not ops:
            self._apri_conferma()
            return
        n = [0]

        def riga(r):
            if r.startswith("REN "):
                n[0] += 1

        def fine(_rc):
            self.avvio_info["ren"] = n[0]
            self._apri_conferma()
        self.preview_runner.start("rename", ["--dir", str(self.folder), "--ops", " ".join(ops), "--dry-run"], riga, fine)

    def _apri_conferma(self):
        self.avvio_calcolo = False
        self.mostra()
        info = self.avvio_info
        gb = lambda b: f"{b / 1e9:.1f} GB" if b >= 1e9 else f"{b / 1e6:.0f} MB"   # noqa: E731
        kHz = self.conv_suffisso().replace("-", " · ") or self.L("cv.nessuna")
        lufs = "%.0f" % self.v["targetLUFS"].get()
        salute = [self.L(k) for k, on in (("avv.salute.rot", self.v["salRotti"].get()),
                                          ("avv.salute.dop", self.v["salDoppioni"].get())) if on]

        d = tk.Toplevel(self, bg=BG)
        d.title(self.L("avv.titolo"))
        d.transient(self)
        d.resizable(False, False)
        self.dialogo_aperto = True
        box = tk.Frame(d, bg=BG)
        box.pack(fill="both", expand=True, padx=26, pady=22)
        tt = tk.Frame(box, bg=BG)
        tt.pack(anchor="w")
        icona_(tt, "avvio", ACCENT, BG, 26).pack(side="left")
        tk.Label(tt, text=self.L("avv.titolo"), bg=BG, fg=FG, font=font(15, "bold")).pack(side="left", padx=6)
        tk.Label(box, text=self.folder.name, bg=BG, fg=FG, font=font(10, "bold")).pack(anchor="w", pady=(10, 0))
        tk.Label(box, text=f"{self.L('avvio.usa')} “{self.preset_attivo()['nome']}”", bg=BG, fg=MUTED,
                 font=font(9)).pack(anchor="w")
        rie = tk.Frame(box, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
        rie.pack(fill="x", pady=14)
        for ic, col, tit, testo in [
                ("suono", ACCENT, self.L("sez.suono"), self.L("avv.suono", info["audio"], kHz, lufs)),
                ("ordine", BLU, self.L("sez.ordine"), self.L("avv.ordine", info["serv"], info["ren"])),
                ("salute", AMBRA, self.L("sez.salute"),
                 self.L("avv.salute", info["audio"], " + ".join(salute)) if salute else self.L("avv.salute.off"))]:
            r = tk.Frame(rie, bg=CARD)
            r.pack(fill="x", padx=14, pady=7)
            icona_(r, ic, col, CARD, 24).pack(side="left", anchor="n", padx=(0, 8))
            t = tk.Frame(r, bg=CARD)
            t.pack(side="left", fill="x")
            tk.Label(t, text=tit, bg=CARD, fg=FG, font=font(10, "bold")).pack(anchor="w")
            tk.Label(t, text=testo, bg=CARD, fg=MUTED, font=font(9), justify="left", wraplength=360).pack(anchor="w")

        tk.Label(box, text=self.L("avv.dove"), bg=BG, fg=MUTED, font=font(9, "bold")).pack(anchor="w")
        self.avvio_copia.set(True)
        Scelta(box, self.avvio_copia, [(True, self.L("avv.copia")), (False, self.L("avv.originali"))]).pack(anchor="w", pady=4)
        spiega = tk.Label(box, bg=BG, font=font(9), justify="left", wraplength=420)
        spiega.pack(anchor="w")
        spazio = tk.Label(box, bg=BG, font=font(9), justify="left")
        spazio.pack(anchor="w")
        bot = tk.Frame(box, bg=BG)
        bot.pack(fill="x", pady=(18, 0))
        vai = Bottone(bot, self.L("avvio.vai"), lambda: chiudi(True), colore=ACCENT)
        vai.pack(side="right")
        Bottone(bot, self.L("annulla"), lambda: chiudi(False), colore=MUTED, pieno=False).pack(side="right", padx=10)
        spazio_ok = info["liberi"] == 0 or info["byte"] < info["liberi"]

        def aggiorna(*_):
            if self.avvio_copia.get():
                spiega.config(text=self.L("avv.copia.desc", self.nome_copia(self.folder).name), fg=MUTED)
                testo = self.L("avv.spazio", gb(info["byte"]), gb(info["liberi"])) if info["liberi"] else ""
                if not spazio_ok:
                    testo += "\n" + self.L("avv.spazio.no")
                spazio.config(text=testo, fg=FAINT if spazio_ok else ROSSO)
                vai.abilita(spazio_ok)
            else:
                spiega.config(text=self.L("avv.originali.desc"), fg=AMBRA)
                spazio.config(text="")
                vai.abilita(True)
        lega(d, self.avvio_copia, aggiorna)
        aggiorna()

        def chiudi(parti):
            if parti and not vai.attivo:
                return
            self.dialogo_aperto = False
            try:
                d.grab_release()
            except tk.TclError:
                pass
            d.destroy()
            if parti:
                self.esegui_avvio()
        d.bind("<Return>", lambda e: chiudi(True))
        d.bind("<KP_Enter>", lambda e: chiudi(True))
        d.bind("<Escape>", lambda e: chiudi(False))
        d.protocol("WM_DELETE_WINDOW", lambda: chiudi(False))
        self._centra(d)
        d.grab_set()
        d.focus_set()

    def esegui_avvio(self):
        """Tutte le fasi lavorano sulla STESSA cartella (copia o originali):
        niente -48k / -NORM separati."""
        orig = self.folder
        self.log_lines, self.fails = [], []
        self.avvio_annullato = False
        self.avvio_in_corso = True
        self.op = "avvio"
        self.log(self.L("log.avvio.start"))

        def fine():
            self.avvio_in_corso = False
            self.running = False
            self.finished = True
            self.log(self.L("log.avvio.stop") if self.avvio_annullato else
                     self.L("log.avvio.done", self.folder.name if self.folder else ""))
            self.aggiorna_stato()

        def passo(fasi):
            if self.avvio_annullato or not fasi:
                fine()
                return
            prima, resto = fasi[0], fasi[1:]
            if not prima(lambda: passo(resto)):
                passo(resto)      # fase senza niente da fare: avanti

        fasi = [
            lambda then: self.start_resample(False, inplace=True, then=then),
            lambda then: self.start_normalize(False, inplace=True, then=then),
            lambda then: self.start_cleanup(False, then=then),
            lambda then: self.start_rename(False, then=then),
            lambda then: self.v["salRotti"].get() and self.start_health("rotti", then=then),
            lambda then: self.v["salDoppioni"].get() and self.start_health("doppioni", then=then),
        ]

        if not self.avvio_copia.get():
            passo(fasi)
            return
        dest = self.nome_copia(orig)
        self.log(self.L("log.copy", dest.name))
        self.running, self.finished = True, False
        self.aggiorna_stato()

        def copia():
            try:
                shutil.copytree(orig, dest)
                err = None
            except Exception as e:
                err = str(e)
            self.q.put((dopo_copia, err))

        def dopo_copia(err):
            self.running = False
            if err:
                self.log(self.L("log.copy.err", err))
                self.avvio_annullato = True
                fine()
                return
            self.folder = dest
            self.log(self.L("log.copy.ok"))
            if self.schermata != "home":
                self.mostra()
            passo(fasi)
        threading.Thread(target=copia, daemon=True).start()

    # ════════════════════════════════════════════════════════════════════════
    #  preset
    # ════════════════════════════════════════════════════════════════════════
    def preset_attivo(self):
        return next((p for p in self.presets if p["id"] == self.preset_id), self.presets[0])

    def stato_corrente(self):
        d = {}
        for k in PRESET_DEFAULT:
            d[k] = self.v[k].get()
        return d

    def applica_preset(self, p):
        self._applicando = True
        for k in PRESET_DEFAULT:
            self.v[k].set(p.get(k, PRESET_DEFAULT[k]))
        self._applicando = False
        self.preset_id = p["id"]
        self.modificato = False
        self.store.segna_ultimo(p["id"])

    def scegli_preset(self, p):
        self.applica_preset(p)
        self.mostra()
        self._aggiorna_chip_preset()

    def controlla_modifiche(self):
        if getattr(self, "_applicando", False):
            return
        att = self.preset_attivo()
        corr = self.stato_corrente()
        mod = any(_ugual(corr[k], att.get(k, PRESET_DEFAULT[k])) is False for k in PRESET_DEFAULT)
        if mod != self.modificato:
            self.modificato = mod
            self._aggiorna_chip_preset()

    def salva_preset(self):
        att = self.preset_attivo()
        if att.get("builtin"):
            return
        att.update(self.stato_corrente())
        self.store.salva(self.presets)
        self.modificato = False
        self._aggiorna_chip_preset()

    def nuovo_preset(self):
        nome = self.chiedi_testo(self.L("preset.nuovo"), "", self.L("preset.nome"),
                                 self.L("preset.crea"), self.L("annulla"))
        if nome is None:
            return
        p = dict(self.stato_corrente(), nome=nome.strip() or "Senza nome", builtin=False,
                 id="p%d" % int(time.time() * 1000))
        self.presets.append(p)
        self.store.salva(self.presets)
        self.applica_preset(p)
        self._aggiorna_chip_preset()
        if self.schermata == "avvio":
            self.mostra()

    def elimina_preset(self):
        att = self.preset_attivo()
        if att.get("builtin"):
            return
        self.presets = [p for p in self.presets if p["id"] != att["id"]]
        self.store.salva(self.presets)
        self.scegli_preset(self.presets[0])

    # ════════════════════════════════════════════════════════════════════════
    #  varie: cartella, lingua, tastiera, dialoghi, avvio strumenti
    # ════════════════════════════════════════════════════════════════════════
    def scegli_cartella(self):
        if self.running:
            return
        d = filedialog.askdirectory(parent=self, title=self.L("folder.pick.win"), mustexist=True)
        if d:
            self.folder = Path(d)
            self.op, self.finished, self.log_lines, self.fails = None, False, [], []
            self.coppie, self.rotti, self.verifica_txt = [], [], ""
            self.ctl_dati, self.ctl_msg = None, ""
            self.mostra()

    def cambia_lingua(self, lang):
        self.L.set(lang)
        self.costruisci()

    # ── tema chiaro / scuro (ricordato tra un avvio e l'altro) ─────────────
    def _leggi_tema(self):
        try:
            return (dati_dir() / "tema.txt").read_text(encoding="utf-8").strip()
        except Exception:
            return "scuro"

    def cambia_tema(self):
        imposta_tema("chiaro" if TEMA == "scuro" else "scuro")
        try:
            (dati_dir() / "tema.txt").write_text(TEMA, encoding="utf-8")
        except Exception:
            pass
        self.configure(bg=BG)
        self._stile()
        self.costruisci()

    def _tasto(self, e):
        if self.dialogo_aperto:
            return
        w = self.focus_get()
        if isinstance(w, (tk.Entry, tk.Text)) and e.keysym in ("Left", "Right", "Up", "Down", "Return"):
            return
        if e.state & 0x4 or e.state & 0x8 or e.state & 0x20000:   # Ctrl / Alt / Alt(Win)
            return
        k = e.keysym
        if self.schermata == "home":
            n = len(self.HOME_DEST)
            if k == "Up":
                self._seleziona_home((self.home_sel - 1) % n)
            elif k == "Down":
                self._seleziona_home((self.home_sel + 1) % n)
            elif k in ("Right", "Return", "KP_Enter"):
                self.vai(self.HOME_DEST[self.home_sel])
        elif k == "Left":
            self.vai("home")

    def _centra(self, win):
        win.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - win.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - win.winfo_height()) // 3
        win.geometry(f"+{max(0, x)}+{max(0, y)}")

    def informazioni(self):
        """Informazioni su FonoCleaner (sul Mac è il pannello standard del menu)."""
        d = tk.Toplevel(self, bg=BG)
        d.title(self.L("about.menu"))
        d.transient(self)
        d.resizable(False, False)
        self.dialogo_aperto = True
        box = tk.Frame(d, bg=BG)
        box.pack(padx=28, pady=24)
        try:
            self._logo_info = tk.PhotoImage(file=str(logo_file()))
            tk.Label(box, image=self._logo_info, bg=BG).pack(anchor="w")
        except Exception:
            pass
        tk.Label(box, text=f"FonoCleaner {APP_VERSION}", bg=BG, fg=FG, font=(F_SERIF, 18)).pack(anchor="w", pady=(10, 0))
        import webbrowser
        # autore: clic = scrivi una mail
        aut = tk.Label(box, text=self.L("about.autore"), bg=BG, fg=BLU, font=font(10), cursor="hand2")
        aut.pack(anchor="w", pady=(2, 0))
        aut.bind("<Button-1>", lambda e: webbrowser.open("mailto:alessandrogiustiniano@proton.me"))
        for k in ("about.desc", "about.open", "about.privacy", "about.terzi", "about.avviso"):
            lb = tk.Label(box, text=self.L(k), bg=BG, fg=MUTED if k != "about.desc" else FG, font=font(10),
                          justify="left", wraplength=420)
            lb.pack(anchor="w", pady=(10, 0))
            if k == "about.open":           # clic = apre la pagina del progetto
                lb.config(fg=BLU, cursor="hand2")
                lb.bind("<Button-1>", lambda e: webbrowser.open("https://github.com/essereneutro/FonoCleaner"))

        def chiudi():
            self.dialogo_aperto = False
            d.destroy()
        Bottone(box, "OK", chiudi, colore=ACCENT).pack(anchor="e", pady=(18, 0))
        d.bind("<Escape>", lambda e: chiudi())
        d.bind("<Return>", lambda e: chiudi())
        d.protocol("WM_DELETE_WINDOW", chiudi)
        self._centra(d)
        d.grab_set()
        d.focus_set()

    def chiedi(self, titolo, testo, si, no, pericolo=False):
        """Domanda sì/no con il look dell'app. Ritorna True/False."""
        d = tk.Toplevel(self, bg=BG)
        d.title(titolo)
        d.transient(self)
        d.resizable(False, False)
        self.dialogo_aperto = True
        box = tk.Frame(d, bg=BG)
        box.pack(padx=26, pady=22)
        tk.Label(box, text=titolo, bg=BG, fg=FG, font=font(13, "bold")).pack(anchor="w")
        tk.Label(box, text=testo, bg=BG, fg=MUTED, font=font(10), justify="left",
                 wraplength=420).pack(anchor="w", pady=(10, 18))
        esito = [False]

        def fine(v):
            esito[0] = v
            self.dialogo_aperto = False
            d.destroy()
        r = tk.Frame(box, bg=BG)
        r.pack(fill="x")
        Bottone(r, si, lambda: fine(True), colore=ROSSO if pericolo else ACCENT).pack(side="right")
        Bottone(r, no, lambda: fine(False), colore=MUTED, pieno=False).pack(side="right", padx=10)
        d.bind("<Escape>", lambda e: fine(False))
        d.protocol("WM_DELETE_WINDOW", lambda: fine(False))
        self._centra(d)
        d.grab_set()
        d.focus_set()
        self.wait_window(d)
        self.dialogo_aperto = False
        return esito[0]

    def chiedi_testo(self, titolo, testo, etichetta, ok, annulla):
        d = tk.Toplevel(self, bg=BG)
        d.title(titolo)
        d.transient(self)
        d.resizable(False, False)
        self.dialogo_aperto = True
        box = tk.Frame(d, bg=BG)
        box.pack(padx=26, pady=22)
        tk.Label(box, text=titolo, bg=BG, fg=FG, font=font(13, "bold")).pack(anchor="w")
        if testo:
            tk.Label(box, text=testo, bg=BG, fg=MUTED, font=font(10), justify="left",
                     wraplength=420).pack(anchor="w", pady=(10, 0))
        tk.Label(box, text=etichetta, bg=BG, fg=FG, font=font(10)).pack(anchor="w", pady=(12, 4))
        var = tk.StringVar()
        e = tk.Entry(box, textvariable=var, bg=CARD, fg=FG, insertbackground=FG, relief="flat",
                     font=font(11), width=34, highlightthickness=1, highlightbackground=BORDER, highlightcolor=BLU)
        e.pack(fill="x", ipady=5)
        esito = [None]

        def fine(v):
            esito[0] = v
            self.dialogo_aperto = False
            d.destroy()
        r = tk.Frame(box, bg=BG)
        r.pack(fill="x", pady=(18, 0))
        Bottone(r, ok, lambda: fine(var.get()), colore=ACCENT).pack(side="right")
        Bottone(r, annulla, lambda: fine(None), colore=MUTED, pieno=False).pack(side="right", padx=10)
        d.bind("<Return>", lambda ev: fine(var.get()))
        d.bind("<Escape>", lambda ev: fine(None))
        d.protocol("WM_DELETE_WINDOW", lambda: fine(None))
        self._centra(d)
        d.grab_set()
        e.focus_set()
        self.wait_window(d)
        self.dialogo_aperto = False
        return esito[0]

    def _boot(self):
        self.boot_running = True
        self.boot_msg = self.L("env.preparing")
        self._aggiorna_status()

        def riga(r):
            if r.startswith("FFMPEG "):
                self.tools["ffmpeg"] = r[7:].strip()
            elif r.startswith("FFPROBE "):
                self.tools["ffprobe"] = r[8:].strip()
            elif r.startswith("SOX "):
                self.tools["sox"] = r[4:].strip()
            elif r.startswith("PY "):
                self.py_ok = True
            elif r.startswith("BOOT "):
                self.boot_msg = r[5:]
                self._aggiorna_status()
            elif r.startswith("ERR "):
                self.boot_msg = r[4:]

        def fine(_rc):
            self.boot_running = False
            if self.schermata != "home":
                self.mostra()
            else:
                self.aggiorna_stato()
        self.boot_runner.start("bootstrap", [], riga, fine)

    def _svuota_coda(self):
        try:
            for _ in range(400):
                fn, arg = self.q.get_nowait()
                try:
                    fn(arg)
                except Exception as e:   # un errore nella GUI non deve bloccare la coda
                    print("errore GUI:", e, file=sys.stderr)
        except queue.Empty:
            pass
        self.after(50, self._svuota_coda)


def _ugual(a, b):
    if isinstance(a, float) or isinstance(b, float):
        try:
            return abs(float(a) - float(b)) < 1e-6
        except (TypeError, ValueError):
            return False
    if isinstance(a, list) or isinstance(b, list):
        return sorted(a or []) == sorted(b or [])
    return a == b


if __name__ == "__main__":
    FonoCleaner().mainloop()
