"""
rename.py - motore di rinomina (scheda Rinomina). Porting fedele di rename.sh,
INCLUSO il fix case-insensitive (fondamentale anche su Windows, il cui filesystem
è case-insensitive come macOS).

USO:
  python -I rename.py --dir "CARTELLA" [--dry-run] --ops "op1 op2 ..."

Le trasformazioni di nome sono funzioni pure (nome -> nome) applicate IN CATENA,
così l'anteprima mostra il nome FINALE.
"""
import argparse
import os
import re
import tempfile
from pathlib import Path
from common import emit, prune_dirs, blocchi_fini, is_service_dir, di_sistema

# --- caratteri speciali (gli stessi usati da rename.sh) ---
NBSP = " "; THINSP = " "; ENSP = " "; EMSP = " "
HAIRSP = " "; FOURSP = " "; NNBSP = " "; ZWSP = "​"
LRM = "‎"; RLM = "‏"; LRE = "‪"; RLE = "‫"; PDF = "‬"
LRO = "‭"; RLO = "‮"; LRI = "⁦"; RLI = "⁧"; FSI = "⁨"; PDI = "⁩"
FWOB = "［"; FWCB = "］"  # fullwidth [ ]
WOB = "〚"; WCB = "〛"    # white square brackets

SPACES = [NBSP, THINSP, ENSP, EMSP, HAIRSP, FOURSP, NNBSP]
ZERO = [ZWSP, LRM, RLM, LRE, RLE, PDF, LRO, RLO, LRI, RLI, FSI, PDI]


# ---------- trasformazioni pure ----------
def t_speciali(nb: str) -> str:
    for a, b in [(" :", ","), (":", ","), ("∕", ","), ("⁄", ",")]:
        nb = nb.replace(a, b)
    for d in ["–", "—", "‒", "―", "−", "‐"]:
        nb = nb.replace(d, "-")
    nb = nb.replace("…", "...")
    for q in ["“", "”", "„", "«", "»"]:
        nb = nb.replace(q, '"')
    for q in ["’", "‘", "‚", "‹", "›", "`"]:
        nb = nb.replace(q, "'")
    for s in SPACES:
        nb = nb.replace(s, " ")
    for z in ZERO:
        nb = nb.replace(z, "")
    return nb


def t_backslash(nb: str) -> str:
    return nb.replace("\\'", "'")


def t_underscore(nb: str) -> str:
    return nb.replace("_", " ")


def _strip(s: str) -> str:
    return s.strip(" ")


def t_marcatori(nn: str) -> str:
    nn = nn.replace(FWOB, "[").replace(FWCB, "]").replace(WOB, "[").replace(WCB, "]")
    # Solo queste diciture, intere e senza badare a maiuscole/minuscole.
    # "Original" da solo NON si tocca: (Original Album Version), (The Original),
    # (Original Version) restano come sono.
    prima = nn
    for m in (r"original\s*mix", r"vinyl\s+only", r"master\s+digital"):
        nn = re.sub(r"\s*[(\[]\s*" + m + r"\s*[)\]]", " ", nn, flags=re.I)   # (Original Mix) / [Original Mix]
        # senza parentesi: solo FUORI dalle parentesi, così "(Extended Original Mix)" resta intero
        parti = re.split(r"(\([^)]*\)|\[[^\]]*\])", nn)
        nn = "".join(p if i % 2 else re.sub(r"\b" + m + r"\b", " ", p, flags=re.I)
                     for i, p in enumerate(parti))
    if nn != prima:
        nn = re.sub(r"\(\s*\)|\[\s*\]", " ", nn)                              # parentesi rimaste vuote
        nn = re.sub(r"\s*[-–]\s*$", "", nn)                                     # "Track - Original Mix" -> "Track"
    for u in ["[Untitled]", "[untitled]", "[UNTITLED]"]:
        nn = nn.replace(u, "Untitled")
    nn = re.sub(r" {2,}", " ", nn)
    nn = _strip(nn)
    if not nn:
        nn = "Untitled"
    return nn


def t_virgola(nn: str) -> str:
    nn = nn.replace(" ,", ",")
    nn = nn.replace(",", ", ")
    nn = nn.replace(",   ", " , ").replace(",  ", ", ")
    nn = re.sub(r" {2,}", " ", nn)
    return _strip(nn)


def t_spazi(nb: str) -> str:
    return re.sub(r" +", " ", nb)


ROMAN = {"ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii"}
APOS = ("'", "’")
ENCLITIC = {"s", "t", "d", "m", "n", "ll", "ve", "re", "nt"}


# sigle sempre maiuscole
SIGLE = {"dj", "ep", "lp", "ost", "usa", "uk", "mc", "vip", "nyc", "bpm"}   # niente "la"/"ny": sono anche parole
PUNT_INIZIO = "([{\"'"
PUNT_FINE = ".,;:!?)]}\"'"


def _cap_word(word: str, inbr: bool = False):
    """Capitalizza una singola parola. Ritorna (parola, inbr): il testo tra
    [quadre] resta MAIUSCOLO anche se va su più parole ("[FREE DL]")."""
    out = []
    for j, c in enumerate(word):
        prev = word[j - 1] if j > 0 else ""
        if c == "[":
            inbr = True
        if inbr:
            c = c.upper()
            if c == "]":
                inbr = False
            out.append(c)
            continue
        if prev in APOS:
            # frammento dopo l'apostrofo fino al prossimo apostrofo
            frag = ""
            k = j
            while k < len(word) and word[k] not in APOS:
                frag += word[k]
                k += 1
            if frag.lower() in ENCLITIC:
                c = c.lower()
            else:
                c = c.upper()
        elif j == 0 or prev in ("-", "(", '"', "_", ".", ",", "/"):
            c = c.upper()
        elif prev == "&":
            c = c.upper()
        elif prev.isdigit():
            two = word[j:j + 2].lower()
            if two in ("st", "nd", "rd", "th"):
                c = c.lower()
            else:
                c = c.upper()
        else:
            c = c.lower()
        out.append(c)
    res = "".join(out)
    if inbr or "[" in word:
        return res, inbr

    # le regole speciali guardano la parola senza punteggiatura intorno:
    # "(3pm" -> "(3PM", "ii," -> "II,", "(dj" -> "(DJ"
    i, k = 0, len(res)
    while i < k and res[i] in PUNT_INIZIO:
        i += 1
    while k > i and res[k - 1] in PUNT_FINE:
        k -= 1
    pre, core, post = res[:i], res[i:k], res[k:]
    lw = core.lower()

    m = re.match(r"^(1[0-2]|[1-9])(am|pm)$", lw)          # 9am / 12pm
    if m:
        core = m.group(1) + m.group(2).upper()
    elif lw in ROMAN:                                       # numeri romani
        core = lw.upper()
    elif lw in SIGLE:                                       # sigle
        core = lw.upper()
    elif lw[:2] == "mc" and len(core) > 2 and core[2].isalpha():   # McDonald
        core = core[:2].capitalize() + core[2].upper() + core[3:]
    return pre + core + post, inbr


def t_capitalizza(nn: str) -> str:
    # parole separate da spazi; il testo tra [quadre] resta come scritto, in maiuscolo
    out, inbr = [], False
    for w in nn.split(" "):
        if w:
            w, inbr = _cap_word(w, inbr)
        out.append(w)
    return " ".join(out)


# operazioni che agiscono sul NOME (senza estensione)
def op_su_nome(op: str) -> bool:
    return op in ("marcatori", "virgola", "capfile")


def applica_catena(tipo: str, base: str, ops: list) -> str:
    """Applica la catena di operazioni di rinomina a un elemento (file|dir)."""
    if tipo == "file":
        if "." in base:
            nome, ext = base.rsplit(".", 1)
            hasext = True
        else:
            nome, ext, hasext = base, "", False
    else:
        nome, ext, hasext = base, "", False

    cur = base    # per le op su basename intero
    curn = nome   # per le op su nome

    for op in ops:
        if op == "capcartelle" and tipo == "dir":
            curn = t_capitalizza(curn)
        elif op == "capfile" and tipo == "file":
            curn = t_capitalizza(curn)
        elif op == "speciali":
            cur = t_speciali(cur); curn = t_speciali(curn)
        elif op == "backslash" and tipo == "file":
            cur = t_backslash(cur); curn = t_backslash(curn)
        elif op == "underscore" and tipo == "file":
            cur = t_underscore(cur); curn = t_underscore(curn)
        elif op == "marcatori" and tipo == "file":
            curn = t_marcatori(curn)
        elif op == "virgola" and tipo == "file":
            curn = t_virgola(curn)
        elif op == "spazi":
            cur = t_spazi(cur); curn = t_spazi(curn)

    usato_nome = any(op_su_nome(o) for o in ops)
    if "capcartelle" in ops and tipo == "dir":
        usato_nome = True

    if usato_nome:
        if hasext:
            if "spazi" in ops:
                curn = curn.rstrip(" ")
            extout = ext.lower() if "capfile" in ops else ext
            return f"{curn}.{extout}"
        else:
            return curn
    else:
        if tipo == "file":
            cur = re.sub(r" ([.][A-Za-z0-9]+)$", r"\1", cur)
        return cur


class Counter:
    def __init__(self):
        self.ren = 0
        self.fail = 0


def rinomina(src: Path, nuovo: str, dry_run: bool, cnt: Counter):
    """Rinomina src nel nuovo basename. Include il fix case-insensitive."""
    b = src.name
    if b == nuovo:
        return
    final = src.parent / nuovo
    if dry_run:
        emit(f"REN {b} => {nuovo}")
        cnt.ren += 1
        return
    # Conflitto se il nuovo nome esiste già ED è un ALTRO file. Su dischi che non
    # distinguono maiuscole/minuscole (macOS, Windows) "nome" e "Nome" sono lo
    # stesso file: in quel caso non è un conflitto. Confronto i file, non i nomi,
    # così su dischi che le distinguono non si sovrascrive mai niente.
    if final.exists():
        try:
            stesso = os.path.samefile(str(src), str(final))
        except OSError:
            stesso = False
        if not stesso:
            emit(f"SKIP esiste {nuovo}")
            return
    # rinomina via file temporaneo (sicura anche per il solo-caso su FS case-insensitive)
    tmp = src.parent / f"{nuovo}_TMP_{os.getpid()}"
    i = 0
    while tmp.exists():
        i += 1
        tmp = src.parent / f"{nuovo}_TMP_{os.getpid()}.{i}"
    try:
        os.rename(str(src), str(tmp))
    except OSError:
        emit(f"FAIL {b}"); cnt.fail += 1
        return
    # src ora è in tmp: se final esiste ancora è per forza un altro file
    if final.exists():
        emit(f"SKIP esiste {nuovo}")
        try:
            os.rename(str(tmp), str(src))
        except OSError:
            pass
        return
    try:
        os.rename(str(tmp), str(final))
    except OSError:
        emit(f"FAIL {b}"); cnt.fail += 1
        try:
            os.rename(str(tmp), str(src))
        except OSError:
            pass
        return
    emit(f"REN {b} => {nuovo}")
    cnt.ren += 1


def _giro(base: Path):
    """os.walk che salta cartelle di servizio (quarantene, -NORM) e cartelle
    nascoste. Ritorna la lista (root, dirs, files) dal più profondo al più alto,
    così i figli si rinominano prima dei genitori."""
    righe = []
    for root, dirs, files in os.walk(base, topdown=True):
        prune_dirs(dirs)
        righe.append((root, list(dirs), list(files)))
    righe.sort(key=lambda r: r[0].count(os.sep), reverse=True)
    return righe


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--ops", default="")
    args = ap.parse_args()

    base = Path(args.dir)
    if not args.dir:
        emit("ERR nessuna cartella"); return 1
    if not base.is_dir():
        emit("ERR cartella non trovata"); return 1

    ops = args.ops.split()
    cnt = Counter()

    if ops:
        # lavoro a blocchi (file sciolti + una voce per sottocartella di primo
        # livello): la barra avanza mentre leggo la libreria. In ogni blocco
        # prima i file, poi le cartelle, sempre dal più profondo: i figli si
        # rinominano prima dei genitori; la cartella del blocco per ultima.
        con_cartelle = any(o in ops for o in ("capcartelle", "speciali", "spazi"))
        salta = lambda d: is_service_dir(d) or d.startswith(".") or di_sistema(d)
        voci, espanse = blocchi_fini(base, salta)
        tot = len(voci) + (1 if con_cartelle and espanse else 0)
        emit(f"TOTAL {tot}")
        for k, (tipo, c, sciolti) in enumerate(voci, 1):
            if tipo == "sciolti":
                for p in sciolti:
                    if not p.name.startswith("."):
                        rinomina(p, applica_catena("file", p.name, ops), args.dry_run, cnt)
                emit(f"PROGRESS {k} {tot}")
                continue
            giro = _giro(c)
            for root, dirs, files in giro:
                for fn in files:
                    if not fn.startswith("."):
                        p = Path(root) / fn
                        rinomina(p, applica_catena("file", fn, ops), args.dry_run, cnt)
            if con_cartelle:
                for root, dirs, files in giro:
                    for dn in dirs:
                        p = Path(root) / dn
                        rinomina(p, applica_catena("dir", dn, ops), args.dry_run, cnt)
                rinomina(c, applica_catena("dir", c.name, ops), args.dry_run, cnt)
            emit(f"PROGRESS {k} {tot}")
        if con_cartelle and espanse:
            # cartelle divise in blocchi: dopo tutto il loro contenuto, dalla più profonda
            for c in espanse:
                rinomina(c, applica_catena("dir", c.name, ops), args.dry_run, cnt)
            emit(f"PROGRESS {tot} {tot}")
    else:
        emit("TOTAL 0")

    emit(f"DONE {cnt.ren} {cnt.fail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
