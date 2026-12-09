#!/bin/bash
###############################################################################
#  bootstrap.sh  -  prepara l'ambiente per FonoCleaner
#  Installa ciò che manca: Homebrew, ffmpeg (normalizzazione),
#  sox + mutagen (ricampionamento).
#
#  Stampa righe che la GUI legge:
#    STATUS <messaggio>      -> messaggio di stato da mostrare
#    NEED_NET                -> manca connessione
#    FFMPEG <percorso>       -> ffmpeg pronto
#    FFPROBE <percorso>      -> ffprobe pronto
#    SOX <percorso>          -> sox pronto
#    PY <percorso>           -> python3 con mutagen pronto
#    OK                      -> tutto il necessario è pronto
#    ERR <messaggio>         -> errore
###############################################################################
export LC_ALL=C LANG=C

BREW_ARM="/opt/homebrew/bin/brew"
BREW_INTEL="/usr/local/bin/brew"

find_brew() {
  if [ -x "$BREW_ARM" ]; then echo "$BREW_ARM"; return; fi
  if [ -x "$BREW_INTEL" ]; then echo "$BREW_INTEL"; return; fi
  command -v brew 2>/dev/null
}

check_net() {
  # prima via HTTPS (molte reti bloccano il ping), poi il ping come riserva
  if /usr/bin/curl -sI --max-time 8 https://github.com >/dev/null 2>&1; then return 0; fi
  if ping -c 1 -t 3 github.com >/dev/null 2>&1; then return 0; fi
  if ping -c 1 -t 3 1.1.1.1 >/dev/null 2>&1; then return 0; fi
  return 1
}

# cerca un eseguibile nei percorsi noti + PATH
find_bin() {
  name="$1"
  for base in /opt/homebrew/bin /usr/local/bin; do
    [ -x "$base/$name" ] && { echo "$base/$name"; return; }
  done
  command -v "$name" 2>/dev/null
}

# python3 che abbia il modulo mutagen (restituisce il percorso o vuoto)
find_python_mutagen() {
  for py in /opt/homebrew/bin/python3 /usr/local/bin/python3 "$(command -v python3 2>/dev/null)"; do
    [ -n "$py" ] && [ -x "$py" ] || continue
    if "$py" -c "import mutagen" >/dev/null 2>&1; then echo "$py"; return; fi
  done
  echo ""
}

# -------------------------------------------------------------------
# 1) stato attuale
# -------------------------------------------------------------------
echo "STATUS Controllo strumenti già presenti..."
FFMPEG="$(find_bin ffmpeg)"
FFPROBE="$(find_bin ffprobe)"
SOX="$(find_bin sox)"
PYM="$(find_python_mutagen)"

manca=0
[ -z "$FFMPEG" ] && manca=1
[ -z "$FFPROBE" ] && manca=1
[ -z "$SOX" ] && manca=1
[ -z "$PYM" ] && manca=1

# se c'è già tutto, esci subito
if [ "$manca" = "0" ]; then
  echo "FFMPEG $FFMPEG"
  echo "FFPROBE $FFPROBE"
  echo "SOX $SOX"
  echo "PY $PYM"
  echo "STATUS Tutti gli strumenti sono già installati."
  echo "OK"
  exit 0
fi

# -------------------------------------------------------------------
# 2) serve installare qualcosa: controlla connessione
# -------------------------------------------------------------------
echo "STATUS Verifica connessione a internet..."
if ! check_net; then
  echo "NEED_NET"
  echo "ERR Serve una connessione a internet per installare i componenti."
  exit 1
fi

# Homebrew
BREW="$(find_brew)"
if [ -z "$BREW" ]; then
  # Homebrew la prima volta ha bisogno della password del Mac (utente amministratore).
  # Senza un terminale l'installatore non può chiederla: gliela fa chiedere macOS
  # con una finestra di sistema (SUDO_ASKPASS). La password non viene salvata.
  ASKPASS="$(mktemp -t fonocleaner_askpass)"
  cat > "$ASKPASS" <<'EOS'
#!/bin/bash
/usr/bin/osascript \
  -e 'display dialog "FonoCleaner deve installare gli strumenti audio (Homebrew, ffmpeg, sox): serve la password del Mac." & return & return & "FonoCleaner needs your Mac password to install the audio tools (Homebrew, ffmpeg, sox)." default answer "" with hidden answer with title "FonoCleaner" with icon caution' \
  -e 'text returned of result' 2>/dev/null
EOS
  chmod 700 "$ASKPASS"
  echo "STATUS Installo Homebrew: il Mac ti chiederà la password (può richiedere 10–20 minuti)..."
  SUDO_ASKPASS="$ASKPASS" NONINTERACTIVE=1 /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)" 2>&1 | while IFS= read -r line; do
    echo "STATUS $line"
  done
  rm -f "$ASKPASS"
  BREW="$(find_brew)"
  if [ -z "$BREW" ]; then
    echo "ERR Homebrew non installato: serve la password di un utente amministratore del Mac. Riapri l'app e inseriscila quando viene chiesta."
    exit 1
  fi
fi

echo "STATUS Aggiorno Homebrew..."
"$BREW" update 2>&1 | while IFS= read -r line; do echo "STATUS $line"; done

# ffmpeg
if [ -z "$FFMPEG" ] || [ -z "$FFPROBE" ]; then
  echo "STATUS Installo ffmpeg..."
  "$BREW" install ffmpeg 2>&1 | while IFS= read -r line; do echo "STATUS $line"; done
fi

# sox
if [ -z "$SOX" ]; then
  echo "STATUS Installo sox..."
  "$BREW" install sox 2>&1 | while IFS= read -r line; do echo "STATUS $line"; done
fi

# python3 + mutagen
if [ -z "$PYM" ]; then
  echo "STATUS Installo Python e il modulo mutagen..."
  # assicura un python3 (di solito c'è già su macOS / via brew)
  if [ -z "$(find_bin python3)" ]; then
    "$BREW" install python 2>&1 | while IFS= read -r line; do echo "STATUS $line"; done
  fi
  PY3="$(find_bin python3)"
  if [ -n "$PY3" ]; then
    # --break-system-packages serve sulle installazioni gestite (PEP 668)
    "$PY3" -m pip install --user --break-system-packages mutagen 2>&1 | while IFS= read -r line; do echo "STATUS $line"; done
    "$PY3" -m pip install --user mutagen 2>&1 | while IFS= read -r line; do echo "STATUS $line"; done
  fi
fi

# -------------------------------------------------------------------
# 3) verifica finale
# -------------------------------------------------------------------
FFMPEG="$(find_bin ffmpeg)"
FFPROBE="$(find_bin ffprobe)"
SOX="$(find_bin sox)"
PYM="$(find_python_mutagen)"

mancanti=""
[ -z "$FFMPEG" ] && mancanti="$mancanti ffmpeg"
[ -z "$FFPROBE" ] && mancanti="$mancanti ffprobe"
[ -z "$SOX" ] && mancanti="$mancanti sox"
[ -z "$PYM" ] && mancanti="$mancanti mutagen"

if [ -n "$mancanti" ]; then
  echo "ERR Non installati:$mancanti"
  exit 1
fi

echo "FFMPEG $FFMPEG"
echo "FFPROBE $FFPROBE"
echo "SOX $SOX"
echo "PY $PYM"
echo "STATUS Tutto pronto."
echo "OK"
exit 0
