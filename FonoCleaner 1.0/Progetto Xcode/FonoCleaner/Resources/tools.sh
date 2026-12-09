#!/bin/bash
###############################################################################
#  tools.sh  -  operazioni ausiliarie per la GUI
#  USO: tools.sh <comando> [argomenti]
###############################################################################
export LC_ALL=C LANG=C
cmd="$1"; shift 2>/dev/null

case "$cmd" in
  # spazio libero sul volume della cartella (in byte e human)
  space)
    dir="$1"
    df -k "$dir" 2>/dev/null | awk 'NR==2{print "AVAIL_KB "$4}'
    # dimensione della cartella sorgente
    du -sk "$dir" 2>/dev/null | awk '{print "SRC_KB "$1}'
    ;;

  # quarantena file ._ (AppleDouble)
  quarantine)
    root="$1"
    qdir="$root/_QUARANTENA_dotfiles"
    mkdir -p "$qdir"
    find "$root" -name '._*' -type f -not -path "*/_QUARANTENA_dotfiles/*" -print0 | while IFS= read -r -d '' f; do
      rel="${f#"$root"/}"
      dest="$qdir/$rel"
      mkdir -p "$(dirname "$dest")"
      mv "$f" "$dest" && echo "MOVED $rel"
    done
    echo "QDONE $qdir"
    ;;

  # verifica conteggi originale vs NORM
  # $3 (opzionale) = lista formati separati da spazio; default come l'engine
  verify)
    orig="$1"; norm="$2"; formati="${3:-wav aif aiff flac m4a}"
    # costruisce l'espressione find dai formati
    build_expr() {
      local first=1
      for e in $formati; do
        if [ "$first" = "1" ]; then printf -- "-iname *.%s " "$e"; first=0
        else printf -- "-o -iname *.%s " "$e"; fi
      done
    }
    # shellcheck disable=SC2046
    no=$(eval "find \"$orig\" -type f \\( $(build_expr) \\) ! -name '._*'" 2>/dev/null | wc -l | tr -d ' ')
    nn=$(find "$norm" -type f ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
    echo "ORIG $no"
    echo "NORM $nn"
    # elenco mancanti
    comm -23 \
      <(cd "$orig" && eval "find . -type f \\( $(build_expr) \\) ! -name '._*'" 2>/dev/null | sort) \
      <(cd "$norm" && find . -type f ! -name '._*' 2>/dev/null | sort) 2>/dev/null | while IFS= read -r m; do
        echo "MISSING $m"
      done
    ;;

  # trova file non-audio nella cartella (non tra i formati elaborati)
  # $2 (opzionale) = lista formati "audio" da escludere; default come l'engine
  nonaudio)
    root="$1"; formati="${2:-wav aif aiff flac m4a}"
    find "$root" -type f ! -name '._*' 2>/dev/null | while IFS= read -r p; do
      ext="${p##*.}"; extlc="$(printf '%s' "$ext" | tr 'A-Z' 'a-z')"
      isaudio=0
      for e in $formati; do [ "$extlc" = "$e" ] && isaudio=1 && break; done
      [ "$isaudio" = "0" ] && echo "NONAUDIO $p"
    done
    ;;

  # cancella la cartella sorgente (dopo doppia conferma lato GUI)
  delsrc)
    dir="$1"
    if [ -d "$dir" ]; then rm -rf "$dir" && echo "DELETED $dir"; else echo "ERR non esiste"; fi
    ;;
esac
