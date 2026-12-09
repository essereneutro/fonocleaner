#!/bin/bash
###############################################################################
#  engine.sh  -  motore di normalizzazione (invocato dalla GUI)
#  Porting potenziato di normalizza.sh con parametri da riga di comando.
#
#  LOGICA
#    gain = min( TARGET - LUFS , CEILING - true_peak )
#    Normalizzazione PURA: solo guadagno lineare, nessuna compressione/limiter.
#    Nessun brano resta sopra il ceiling (niente inter-sample clipping).
#
#  BILANCIAMENTO L/R (solo stereo)
#    --lr-mode correggi : se lo squilibrio RMS L/R e' < soglia, lo raddrizza.
#    --lr-mode off      : canali lasciati INVARIATI (nessuna correzione).
#    I file MONO non vengono mai toccati sui canali ne' convertiti a stereo.
#
#  USO:
#    engine.sh --dir "CARTELLA" [--dry-run]
#              [--target -16] [--ceiling -1]
#              [--lr-mode correggi|off] [--lr-soglia 1.5]
#              [--jobs 6] [--flac 3]
#              [--formati "wav aif aiff flac m4a"]
#              [--ffmpeg PATH] [--ffprobe PATH]
#
#  Stampa righe strutturate che la GUI legge:
#    TOTAL <n>                      -> numero file da elaborare
#    PROGRESS <fatti> <totali>      -> avanzamento
#    DRY <riga>                     -> riga di anteprima (dry-run)
#    FAIL <tipo> <file>             -> fallimento su un file
#    DONE <ok> <fail>               -> fine, con conteggi
###############################################################################
# I NOMI FILE possono contenere accenti, emoji, caratteri non-ASCII: serve una
# locale UTF-8 perché bash/find/mv li gestiscano senza corromperli. Il parsing
# NUMERICO di ffmpeg/awk resta stabile perché usiamo il punto decimale esplicito.
if locale -a 2>/dev/null | grep -qiE 'C\.UTF-?8'; then
  export LC_ALL=C.UTF-8 LANG=C.UTF-8
elif locale -a 2>/dev/null | grep -qiE 'en_US\.UTF-?8'; then
  export LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
else
  export LC_ALL=C LANG=C
fi
set -u

# ----------------------- VALORI PREDEFINITI (consigliati) --------------------
TARGET_LUFS="-16.0"   # tetto di loudness consigliato per lossless da club
TP_CEILING="-1.0"     # tetto true peak (dBTP) consigliato: -1.0
LR_MODE="correggi"    # correggi | off  (off = canali invariati)
LR_SOGLIA="1.5"       # dB: squilibrio L/R sotto = difetto rip -> corregge
JOBS="6"              # processi paralleli consigliati
FORMATI="wav aif aiff flac m4a"   # estensioni audio da elaborare
CONTROL_DIR=""                    # cartella segnali (PAUSE / STOP) dalla GUI
INPLACE=0                         # 0 = crea -NORM ; 1 = sovrascrivi originali
FFMPEG="ffmpeg"
FFPROBE="ffprobe"
PYTHON=""                         # python con mutagen: ricopia tag e copertine
COPYTAGS="$(cd "$(dirname "$0")" && pwd)/copytags.py"
NORMTAG="$(cd "$(dirname "$0")" && pwd)/normtag.py"
SALTA_GIA=0                        # 1 = salta i brani già normalizzati con lo stesso target
DRY_RUN=0
DIR=""
# -----------------------------------------------------------------------------

while [ $# -gt 0 ]; do
  case "$1" in
    --dir) DIR="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    --target) TARGET_LUFS="$2"; shift 2 ;;
    --ceiling) TP_CEILING="$2"; shift 2 ;;
    --lr-mode) LR_MODE="$2"; shift 2 ;;
    --lr-soglia|--lr) LR_SOGLIA="$2"; shift 2 ;;   # --lr accettato per compat.
    --jobs) JOBS="$2"; shift 2 ;;
    --formati) FORMATI="$2"; shift 2 ;;
    --control) CONTROL_DIR="$2"; shift 2 ;;   # cartella con i segnali pausa/stop
    --inplace) INPLACE="$2"; shift 2 ;;       # 1 = sovrascrivi originali (no -NORM)
    --ffmpeg) FFMPEG="$2"; shift 2 ;;
    --ffprobe) FFPROBE="$2"; shift 2 ;;
    --python) PYTHON="$2"; shift 2 ;;
    --salta-gia) SALTA_GIA="$2"; shift 2 ;;
    *) shift ;;
  esac
done
CONTROL_DIR="${CONTROL_DIR:-}"
DIR="${DIR%/}"

[ -z "$DIR" ] && { echo "ERR nessuna cartella"; exit 1; }
[ ! -d "$DIR" ] && { echo "ERR cartella non trovata"; exit 1; }
command -v "$FFMPEG" >/dev/null 2>&1 || { echo "ERR ffmpeg non trovato"; exit 1; }
command -v "$FFPROBE" >/dev/null 2>&1 || { echo "ERR ffprobe non trovato"; exit 1; }

# normalizza LR_MODE a 0/1 (1 = correggi)
case "$LR_MODE" in
  off|OFF|0|no|invariati) LR_ON=0 ;;
  *) LR_ON=1 ;;
esac

OUTROOT="${DIR}-NORM"

# marcatore dei brani normalizzati (tag FONOCLEANER_NORM, vedi normtag.py)
MARK="$(LC_ALL=C printf '%.1f LUFS %.1f dBTP' "$TARGET_LUFS" "$TP_CEILING")"

# ricopia tag e copertine dall'originale al file appena scritto e lo marca
copia_tag() {
  [ -n "$PYTHON" ] && [ -f "$COPYTAGS" ] || return 0
  "$PYTHON" "$COPYTAGS" "$1" "$2" "$MARK" >/dev/null 2>&1 || true
}
export -f copia_tag
# marca un file che non aveva bisogno di modifiche (è già al target)
segna() {
  [ -n "$PYTHON" ] && [ -f "$NORMTAG" ] || return 0
  "$PYTHON" "$NORMTAG" segna "$1" "$MARK" >/dev/null 2>&1 || true
}
export -f segna


process_one() {
  f="$1"; dry="$2"
  # NB: NON reimpostiamo LC_ALL=C qui, così i nomi UTF-8 restano intatti.
  # L'aritmetica usa awk con numeri a punto decimale: indipendente dalla locale.
  rel="${f#"$DIR"/}"          # "$DIR" quotato: niente glob sui path strani
  ext="${f##*.}"
  if [ "$INPLACE" = "1" ]; then
    # sovrascrittura: nessuna cartella -NORM, niente "salta già fatto".
    out="$f"                                  # destinazione logica = l'originale
    outdir="$(dirname "$f")"
  else
    out="$OUTROOT/$rel"
    outdir="$(dirname "$out")"
    # già fatto in una sessione precedente -> si riprende saltandolo
    [ -e "$out" ] && { echo "CAT saltato"; return; }
  fi

  # già normalizzato con lo stesso target (marcatore): non lo rimisuro.
  # Lo leggo qui, file per file, così la barra avanza da subito.
  if [ "$SALTA_GIA" = "1" ] && [ -n "$PYTHON" ] && [ -f "$NORMTAG" ] \
     && "$PYTHON" "$NORMTAG" ha "$f" "$MARK" 2>/dev/null; then
    if [ "$dry" -eq 1 ]; then echo "DRY [gia] : $rel"; return; fi
    if [ "$INPLACE" != "1" ]; then
      mkdir -p "$outdir"
      cp "$f" "$out" 2>/dev/null || { echo "FAIL copia $rel"; return; }
    fi
    echo "CAT gia"; return
  fi

  # misura: ebur128 (loudness + true peak). astats (RMS per canale) solo se
  # serve il bilanciamento L/R: da solo quasi raddoppia il tempo di misura.
  mf="ebur128=peak=true"
  [ "$LR_ON" = "1" ] && mf="$mf,astats=metadata=1:reset=0"
  meas="$("$FFMPEG" -hide_banner -nostats -threads 1 -i "$f" \
          -map a:0 -filter:a "$mf" -f null - 2>&1)"
  in_i="$(printf '%s\n'  "$meas" | awk '/Integrated loudness:/{x=1} x&&/I:/{print $2; exit}')"
  in_tp="$(printf '%s\n' "$meas" | awk '/True peak:/{x=1} x&&/Peak:/{print $2; exit}')"
  nch=1
  [ "$LR_ON" = "1" ] && nch="$("$FFPROBE" -v error -select_streams a:0 -show_entries stream=channels \
         -of default=noprint_wrappers=1:nokey=1 "$f" 2>/dev/null)"

  if [ -z "${in_i:-}" ] || [ -z "${in_tp:-}" ]; then
    echo "FAIL misura $rel"; return
  fi

  # --- bilanciamento L/R: solo stereo E solo se abilitato ---
  cl=0; cr=0
  if [ "$LR_ON" = "1" ] && [ "${nch:-1}" = "2" ]; then
    rms_l="$(printf '%s\n' "$meas" | awk '/RMS level dB/{n++; if(n==1){print $NF; exit}}')"
    rms_r="$(printf '%s\n' "$meas" | awk '/RMS level dB/{n++; if(n==2){print $NF; exit}}')"
    if [ -n "${rms_l:-}" ] && [ -n "${rms_r:-}" ]; then
      lrout="$(LC_ALL=C awk -v l="$rms_l" -v r="$rms_r" -v s="$LR_SOGLIA" 'BEGIN{
        diff=l-r; ad=diff; if(ad<0)ad=-ad;
        if(ad<=s){ printf "%.3f %.3f", -diff/2.0, diff/2.0 } else { printf "0 0" }
      }')"
      cl="$(printf '%s' "$lrout" | awk '{print $1}')"
      cr="$(printf '%s' "$lrout" | awk '{print $2}')"
    fi
  fi

  gain="$(LC_ALL=C awk -v i="$in_i" -v tp="$in_tp" -v tgt="$TARGET_LUFS" -v ceil="$TP_CEILING" 'BEGIN{
    gt=tgt-i; gmax=ceil-tp; g=(gt<gmax)?gt:gmax; printf "%.2f", g;
  }')"

  need_lr=1;   LC_ALL=C awk -v a="$cl" -v b="$cr" 'BEGIN{exit !(a==0 && b==0)}' && need_lr=0
  need_gain=1; LC_ALL=C awk -v g="$gain" 'BEGIN{exit !(g==0)}' && need_gain=0

  if [ "$dry" -eq 1 ]; then
    if [ "$need_gain" -eq 0 ] && [ "$need_lr" -eq 0 ]; then
      echo "DRY [copia] $in_i LUFS -> invariato : $rel"
    else
      lrtxt=""
      [ "$need_lr" -eq 1 ] && lrtxt=" L=$cl R=$cr"
      echo "DRY [norm] $in_i LUFS, gain ${gain}dB$lrtxt : $rel"
    fi
    return
  fi

  # categoria dell'intervento (per conteggio live in GUI)
  cat="copiato"
  if [ "$need_gain" -eq 1 ]; then
    LC_ALL=C awk -v g="$gain" 'BEGIN{exit !(g>0)}' && cat="alzato" || cat="abbassato"
  elif [ "$need_lr" -eq 1 ]; then
    cat="lr"   # solo bilanciamento canali, loudness invariata
  fi

  mkdir -p "$outdir"
  # nessuna modifica necessaria:
  if [ "$need_gain" -eq 0 ] && [ "$need_lr" -eq 0 ]; then
    if [ "$INPLACE" = "1" ]; then
      # l'originale è già a posto: scrivo solo il marcatore (audio intatto)
      segna "$f"
      echo "CAT copiato"
    else
      if cp "$f" "$out"; then segna "$out"; echo "CAT copiato"
      else echo "FAIL copia $rel"; [ -e "$out" ] && rm -f "$out"; fi
    fi
    return
  fi

  if [ "$need_lr" -eq 1 ]; then
    ml="$(LC_ALL=C awk -v c="$cl" 'BEGIN{printf "%.6f", exp(c*log(10)/20.0)}')"
    mr="$(LC_ALL=C awk -v c="$cr" 'BEGIN{printf "%.6f", exp(c*log(10)/20.0)}')"
    filtro="pan=stereo|c0=${ml}*c0|c1=${mr}*c1,volume=${gain}dB"
  else
    filtro="volume=${gain}dB"
  fi

  # scelta encoder: MAI ricodificare un lossless in lossy.
  encopts=()
  extlc="$(printf '%s' "$ext" | tr 'A-Z' 'a-z')"
  case "$extlc" in
    flac)
      # FLAC è SEMPRE lossless: il "livello di compressione" cambia solo la
      # dimensione del file (0=grande/veloce .. 12=piccolo/lento), MAI la qualità,
      # ed è un'impostazione di codifica che il file non memorizza — quindi non è
      # rileggibile dall'originale. Usiamo il livello standard di ffmpeg (default),
      # che non alterna nulla di percepibile. L'audio resta identico bit-per-bit.
      encopts=(-c:a flac) ;;
    m4a)
      # il contenitore .m4a di default userebbe AAC (lossy): forzo ALAC.
      # (Se l'input fosse AAC, resta comunque ALAC: nessuna perdita aggiuntiva.)
      encopts=(-c:a alac) ;;
    wav)
      # mantiene PCM: lascio decidere a ffmpeg lo stesso codec dell'input copiandolo
      codin="$("$FFPROBE" -v error -select_streams a:0 -show_entries stream=codec_name \
               -of default=nk=1:nw=1 "$f" 2>/dev/null)"
      case "$codin" in
        pcm_*) encopts=(-c:a "$codin") ;;
      esac
      ;;
    aif|aiff)
      codin="$("$FFPROBE" -v error -select_streams a:0 -show_entries stream=codec_name \
               -of default=nk=1:nw=1 "$f" 2>/dev/null)"
      case "$codin" in
        pcm_*) encopts=(-c:a "$codin") ;;
      esac
      ;;
  esac

  # WAV e AIFF: ffmpeg non riporta i tag ID3 né la copertina e un flusso video
  # nel contenitore darebbe errore. Scrivo solo l'audio e poi copytags.py
  # ricopia tutto (tag e copertina) dall'originale. FLAC e M4A: ffmpeg tiene
  # già la copertina, copytags.py completa comunque i tag.
  case "$extlc" in
    wav|aif|aiff) streams=(-map 0:a:0) ;;
    *)            streams=(-c:v copy) ;;
  esac

  if [ "$INPLACE" = "1" ]; then
    # scrivo su file temporaneo NELLA STESSA CARTELLA (stesso filesystem ->
    # 'mv' atomico) e con la STESSA estensione (ffmpeg sceglie il contenitore
    # dall'estensione). L'originale viene sostituito solo a scrittura riuscita:
    # un crash a metà non lascia MAI un originale danneggiato.
    tmp="$outdir/.fonocleaner_tmp_$$_${RANDOM}.$ext"
    if "$FFMPEG" -hide_banner -nostats -loglevel error -threads 1 -i "$f" \
         -af "$filtro" -map_metadata 0 "${streams[@]}" "${encopts[@]}" "$tmp" 2>/dev/null; then
      copia_tag "$f" "$tmp"
      if mv -f "$tmp" "$f"; then echo "CAT $cat"
      else echo "FAIL sostituzione $rel"; [ -e "$tmp" ] && rm -f "$tmp"; fi
    else
      echo "FAIL scrittura $rel"; [ -e "$tmp" ] && rm -f "$tmp"
    fi
  else
    if "$FFMPEG" -hide_banner -nostats -loglevel error -threads 1 -i "$f" \
         -af "$filtro" -map_metadata 0 "${streams[@]}" "${encopts[@]}" "$out" 2>/dev/null; then
      copia_tag "$f" "$out"
      echo "CAT $cat"
    else
      echo "FAIL scrittura $rel"; [ -e "$out" ] && rm -f "$out"
    fi
  fi
}
export -f process_one
export DIR OUTROOT TARGET_LUFS TP_CEILING LR_ON LR_SOGLIA FFMPEG FFPROBE INPLACE PYTHON COPYTAGS NORMTAG MARK SALTA_GIA

# costruzione espressione find dai formati richiesti
FIND_EXPR=()
first=1
for e in $FORMATI; do
  if [ "$first" = "1" ]; then FIND_EXPR+=( -iname "*.$e" ); first=0
  else FIND_EXPR+=( -o -iname "*.$e" ); fi
done

LIST="$(mktemp)"
# escludo i file ._ (AppleDouble) e gli eventuali temporanei di una run in-place
# e le cartelle di servizio (quarantene) o nascoste
find "$DIR" -type f \( "${FIND_EXPR[@]}" \) ! -name '._*' ! -name '.fonocleaner_tmp_*' \
     ! -path '*/_QUARANTENA_pulizia/*' ! -path '*/_ROTTI_quarantena/*' ! -path '*/.*' \
     ! -ipath '*/$RECYCLE.BIN*' ! -ipath '*/RECYCLER/*' ! -ipath '*/RECYCLED/*' ! -ipath '*/System Volume Information/*' ! -path '*/FOUND.[0-9][0-9][0-9]/*' ! -path '*/lost+found/*' -print0 > "$LIST"
total="$(tr -cd '\0' < "$LIST" | wc -c | tr -d ' ')"
echo "TOTAL $total"


# PROG: contatore avanzamento (una riga 'x' appesa per ogni file finito, poi conto le righe)
# EXITLOG: log degli esiti per categoria (append atomico, conto a fine)
PROG="$(mktemp)"; : > "$PROG"
EXITLOG="$(mktemp)"; : > "$EXITLOG"

run_and_count() {
  # --- controllo pausa/stop (file-segnale creati dalla GUI) ---
  if [ -n "$CONTROL_DIR" ]; then
    # STOP: non elaboro più nulla (i worker già avviati finiscono il loro file)
    [ -e "$CONTROL_DIR/STOP" ] && return
    # PAUSA: attendo finché il file PAUSE non sparisce (o arriva STOP)
    while [ -e "$CONTROL_DIR/PAUSE" ]; do
      [ -e "$CONTROL_DIR/STOP" ] && return
      sleep 1
    done
  fi
  res="$(process_one "$1" "$2")"
  [ -n "$res" ] && printf '%s\n' "$res"
  # registro l'esito per i conteggi finali (append: scrittura breve, atomica)
  printf '%s\n' "$res" >> "$EXITLOG"
  # avanzamento: una riga per ogni file completato (conteggio robusto in parallelo)
  printf 'x\n' >> "$PROG"
  n=$(wc -l < "$PROG" | tr -d ' ')
  # PROGRESS <fatti> <totali> <categoria-di-questo-file> (anche in anteprima,
  # così la barra si muove; in anteprima la categoria è "-")
  c="$(printf '%s' "$res" | awk '/^CAT /{print $2} /^FAIL/{print "fail"}')"
  [ -z "$c" ] && c="-"
  echo "PROGRESS $n $TOTAL_FILES $c"
}
export -f run_and_count
export PROG EXITLOG TOTAL_FILES="$total" CONTROL_DIR

xargs -0 -P "$JOBS" -I{} bash -c 'run_and_count "$1" "$2"' _ {} "$DRY_RUN" < "$LIST"

# conteggi finali per categoria (grep -c esce 1 se zero: 'true' evita set -u / errori)
count() { grep -c "$1" "$EXITLOG" 2>/dev/null; true; }
c_alz=$(count '^CAT alzato');    c_alz=${c_alz:-0}
c_abb=$(count '^CAT abbassato'); c_abb=${c_abb:-0}
c_cop=$(count '^CAT copiato');   c_cop=${c_cop:-0}
c_lr=$(count '^CAT lr');         c_lr=${c_lr:-0}
c_salt=$(count '^CAT saltato');  c_salt=${c_salt:-0}
c_gia=$(count '^CAT gia');       c_gia=${c_gia:-0}
c_fail=$(count '^FAIL');         c_fail=${c_fail:-0}
ok=$(( c_alz + c_abb + c_cop + c_lr + c_gia ))
# brani già normalizzati saltati (per il registro)
if [ "$SALTA_GIA" = "1" ]; then
  if [ "$DRY_RUN" -eq 1 ]; then g=$(count '^DRY \[gia\]'); else g=$c_gia; fi
  [ "${g:-0}" -gt 0 ] && echo "GIA $g"
fi
rm -f "$LIST" "$PROG" "$EXITLOG"
# riepilogo per categoria + DONE finale
echo "SUMMARY alzati=$c_alz abbassati=$c_abb copiati=$c_cop lr=$c_lr saltati=$c_salt gia=$c_gia"
echo "DONE $ok $c_fail"
