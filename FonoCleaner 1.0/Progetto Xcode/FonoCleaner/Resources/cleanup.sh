#!/bin/bash
###############################################################################
#  cleanup.sh  -  motore di pulizia per FonoCleaner (scheda Pulizia)
#  Rimuove (o mette in quarantena) i file-spazzatura di macOS e, a scelta,
#  file di estensioni indicate dall'utente.
#
#  USO:
#    cleanup.sh --dir "CARTELLA" [--dry-run] --mode quarantena|cancella
#               --tipi "dotunderscore dsstore nonaudio custom"
#               [--ext "mp3 txt jpg"]        (per il tipo 'custom')
#
#  TIPI:
#    dotunderscore  file ._* (AppleDouble)
#    dsstore        file .DS_Store (+ Thumbs.db, desktop.ini di Windows)
#    nonaudio       tutto ciò che NON è wav/flac/aif/aiff/m4a
#    custom         file con le estensioni in --ext (estensioni audio bloccate)
#
#  SICUREZZA:
#    - le estensioni audio (wav aif aiff flac m4a) sono SEMPRE protette nel
#      tipo 'custom': se richieste, vengono ignorate con un avviso.
#    - in quarantena i file sono spostati in _QUARANTENA_pulizia (reversibile).
#    - non entra mai nella cartella di quarantena.
#
#  Righe lette dalla GUI:
#    TOTAL <n>              numero file interessati
#    HIT <tipo> <percorso>  un file trovato (in dry-run) o trattato
#    BLOCK <ext>            un'estensione audio richiesta ma bloccata
#    PROGRESS <fatti> <tot>
#    DONE <trattati> <falliti>
#    ERR <messaggio>
###############################################################################
if locale -a 2>/dev/null | grep -qiE 'C\.UTF-?8'; then
  export LC_ALL=C.UTF-8 LANG=C.UTF-8
else
  export LC_ALL=C LANG=C
fi
set -u

DIR=""; DRY_RUN=0; MODE="quarantena"; TIPI=""; EXT=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dir) DIR="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    --mode) MODE="$2"; shift 2 ;;
    --tipi) TIPI="$2"; shift 2 ;;
    --ext) EXT="$2"; shift 2 ;;
    *) shift ;;
  esac
done
DIR="${DIR%/}"
[ -z "$DIR" ] && { echo "ERR nessuna cartella"; exit 1; }
[ ! -d "$DIR" ] && { echo "ERR cartella non trovata"; exit 1; }

QDIR="$DIR/_QUARANTENA_pulizia"
AUDIO="wav aif aiff flac m4a"   # estensioni SEMPRE protette

# è un'estensione audio protetta?
is_audio() {
  local e; for e in $AUDIO; do [ "$1" = "$e" ] && return 0; done; return 1
}

# costruisce la lista estensioni custom valide (audio bloccate -> BLOCK)
EXT_OK=""
if printf '%s' "$TIPI" | grep -qw custom; then
  for e in $EXT; do
    elc="$(printf '%s' "$e" | tr 'A-Z' 'a-z')"
    elc="${elc#.}"   # togli un eventuale punto iniziale
    [ -z "$elc" ] && continue
    if is_audio "$elc"; then
      echo "BLOCK $elc"
    else
      EXT_OK="$EXT_OK $elc"
    fi
  done
fi

# verifico quali tipi sono attivi
want() { case " $TIPI " in *" $1 "*) return 0 ;; *) return 1 ;; esac; }

# Raccolta veloce: un solo "find" per tipo, filtrato da find stesso (niente
# programmi esterni lanciati per ogni file: con decine di migliaia di file la
# versione precedente sembrava ferma a 0). Esclusi quarantena e copie.
# quarantene + cartelle di sistema dei dischi esterni (cestino, chkdsk…)
ESCL=( ! -path "*/_QUARANTENA_pulizia/*" ! -path "*/_ROTTI_quarantena/*" ! -ipath '*/$RECYCLE.BIN*' ! -ipath '*/RECYCLER/*' ! -ipath '*/RECYCLED/*' ! -ipath '*/System Volume Information/*' ! -path '*/FOUND.[0-9][0-9][0-9]/*' ! -path '*/lost+found/*' )
LIST="$(mktemp)"
: > "$LIST"
raccogli() {   # raccogli TIPO <predicati find…>
  local tipo="$1" p; shift
  find "$DIR" -type f "${ESCL[@]}" \( "$@" \) -print0 2>/dev/null |
  while IFS= read -r -d '' p; do printf '%s\t%s\0' "$tipo" "$p"; done >> "$LIST"
}
want dotunderscore && raccogli dotunderscore -name '._*'
want dsstore && raccogli dsstore -name '.DS_Store' -o -iname 'thumbs.db' -o -iname 'desktop.ini' -o -iname 'ehthumbs.db'
CUSTOM_PRED=()
if want custom && [ -n "$EXT_OK" ]; then
  for e in $EXT_OK; do
    [ ${#CUSTOM_PRED[@]} -gt 0 ] && CUSTOM_PRED+=( -o )
    CUSTOM_PRED+=( -iname "*.$e" )
  done
  # i file nascosti di sistema hanno già la loro voce
  raccogli custom \( "${CUSTOM_PRED[@]}" \) ! -name '._*' ! -name '.DS_Store'
fi
if want nonaudio; then
  # tutto ciò che non è audio, esclusi i nascosti e quanto già preso da "custom"
  NA=( ! -name '.*' ! -iname '*.wav' ! -iname '*.aif' ! -iname '*.aiff' ! -iname '*.flac' ! -iname '*.m4a' )
  NA+=( ! -iname 'thumbs.db' ! -iname 'desktop.ini' ! -iname 'ehthumbs.db' )
  if [ ${#CUSTOM_PRED[@]} -gt 0 ]; then NA+=( ! \( "${CUSTOM_PRED[@]}" \) ); fi
  raccogli nonaudio "${NA[@]}"
fi

total="$(tr -cd '\0' < "$LIST" | wc -c | tr -d ' ')"
echo "TOTAL $total"

OK=0; FAIL=0; n=0
while IFS= read -r -d '' rec; do
  t="${rec%%$'\t'*}"; p="${rec#*$'\t'}"
  rel="${p#"$DIR"/}"
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "HIT $t $rel"
    n=$((n+1)); echo "PROGRESS $n $total"
    continue
  fi
  if [ "$MODE" = "cancella" ]; then
    if rm -f "$p" 2>/dev/null; then OK=$((OK+1)); else echo "FAIL $rel"; FAIL=$((FAIL+1)); fi
  else
    dest="$QDIR/$rel"
    ddir="${dest%/*}"
    [ -d "$ddir" ] || mkdir -p "$ddir" 2>/dev/null
    if mv "$p" "$dest" 2>/dev/null; then OK=$((OK+1)); else echo "FAIL $rel"; FAIL=$((FAIL+1)); fi
  fi
  n=$((n+1)); echo "PROGRESS $n $total"
done < "$LIST"

rm -f "$LIST"
echo "DONE $OK $FAIL"
