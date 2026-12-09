#!/bin/bash
###############################################################################
#  rename.sh  -  motore di rinomina per FonoCleaner (invocato dalla GUI)
#  Catena di pulizia nomi + strumenti singoli + report.
#
#  USO:
#    rename.sh --dir "CARTELLA" [--dry-run] --ops "op1 op2 ..."
#
#  Le trasformazioni di nome sono funzioni pure (nome -> nome) applicate IN
#  CATENA a ogni elemento: così l'anteprima (dry-run) mostra il nome FINALE,
#  non i passaggi intermedi.
#
#  Righe lette dalla GUI:
#    TOTAL <n>                 (indicativo)
#    REN <vecchio> => <nuovo>  una rinomina (fatta o prevista)
#    REPORT <riga>             una riga di report
#    SKIP esiste <nome>        saltato (target già presente)
#    FAIL <nome>               errore
#    DONE <rinominati> <falliti>
###############################################################################

if locale -a 2>/dev/null | grep -qiE 'C\.UTF-?8'; then
  export LC_ALL=C.UTF-8 LANG=C.UTF-8
elif locale -a 2>/dev/null | grep -qiE 'en_US\.UTF-?8'; then
  export LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
else
  export LC_ALL=C LANG=C
fi
set -u

DIR=""; DRY_RUN=0; OPS=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dir) DIR="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    --ops) OPS="$2"; shift 2 ;;
    *) shift ;;
  esac
done
DIR="${DIR%/}"
[ -z "$DIR" ] && { echo "ERR nessuna cartella"; exit 1; }
[ ! -d "$DIR" ] && { echo "ERR cartella non trovata"; exit 1; }
cd "$DIR" || { echo "ERR impossibile entrare nella cartella"; exit 1; }

# caratteri speciali riusati dalle trasformazioni
NBSP=$(printf '\302\240'); THINSP=$(printf '\342\200\211'); ENSP=$(printf '\342\200\202')
EMSP=$(printf '\342\200\203'); HAIRSP=$(printf '\342\200\212'); FOURSP=$(printf '\342\200\205')
NNBSP=$(printf '\342\200\257'); ZWSP=$(printf '\342\200\213')
LRM=$(printf '\342\200\216'); RLM=$(printf '\342\200\217'); LRE=$(printf '\342\200\252')
RLE=$(printf '\342\200\253'); PDF=$(printf '\342\200\254'); LRO=$(printf '\342\200\255')
RLO=$(printf '\342\200\256'); LRI=$(printf '\342\201\246'); RLI=$(printf '\342\201\247')
FSI=$(printf '\342\201\250'); PDI=$(printf '\342\201\251')
FWOB=$(printf '\357\274\273'); FWCB=$(printf '\357\274\275')
WOB=$(printf '\343\200\232'); WCB=$(printf '\343\200\233')

# ---- trasformazioni pure: ricevono un NOME, stampano il nuovo NOME ----
# Lavorano sull'intero basename; quelle che toccano solo il "nome senza
# estensione" ricevono già il nome giusto dal dispatcher (vedi sotto).

t_speciali() {  # su basename intero
  local nb="$1"
  nb="${nb// :/,}"; nb="${nb//:/,}"; nb="${nb//∕/,}"; nb="${nb//⁄/,}"
  nb="${nb//–/-}"; nb="${nb//—/-}"; nb="${nb//‒/-}"; nb="${nb//―/-}"; nb="${nb//−/-}"; nb="${nb//‐/-}"
  nb="${nb//…/...}"
  nb="${nb//“/\"}"; nb="${nb//”/\"}"; nb="${nb//„/\"}"; nb="${nb//«/\"}"; nb="${nb//»/\"}"
  nb="${nb//’/\'}"; nb="${nb//‘/\'}"; nb="${nb//‚/\'}"; nb="${nb//‹/\'}"; nb="${nb//›/\'}"; nb="${nb//\`/\'}"
  nb="${nb//$NBSP/ }"; nb="${nb//$THINSP/ }"; nb="${nb//$ENSP/ }"; nb="${nb//$EMSP/ }"
  nb="${nb//$HAIRSP/ }"; nb="${nb//$FOURSP/ }"; nb="${nb//$NNBSP/ }"; nb="${nb//$ZWSP/}"
  nb="${nb//$LRM/}"; nb="${nb//$RLM/}"; nb="${nb//$LRE/}"; nb="${nb//$RLE/}"; nb="${nb//$PDF/}"
  nb="${nb//$LRO/}"; nb="${nb//$RLO/}"; nb="${nb//$LRI/}"; nb="${nb//$RLI/}"; nb="${nb//$FSI/}"; nb="${nb//$PDI/}"
  printf '%s' "$nb"
}
t_backslash() {  # su basename intero
  local AP; AP=$(printf '\047'); local BS; BS=$(printf '\134')
  local nb="$1"; nb="${nb//${BS}${AP}/$AP}"; printf '%s' "$nb"
}
t_underscore() { local nb="${1//_/ }"; printf '%s' "$nb"; }
t_marcatori() { # su NOME (senza estensione)
  local OP='(' CP=')' nn="$1" m
  nn="${nn//$FWOB/[}"; nn="${nn//$FWCB/]}"; nn="${nn//$WOB/[}"; nn="${nn//$WCB/]}"
  # "Original" da solo non si tocca: solo "Original Mix" (e Vinyl Only, Master Digital)
  for m in "Original Mix" "original mix" "Original mix" "ORIGINAL MIX" "Originalmix" "originalmix" \
           "Vinyl Only" "vinyl only" "Vinyl only" "VINYL ONLY" \
           "Master Digital" "master digital" "Master digital" "MASTER DIGITAL"; do
    nn="${nn//"${OP}${m}${CP}"/}"; nn="${nn//"[${m}]"/}"; nn="${nn%" - ${m}"}"; [ "$nn" = "$m" ] && nn=""
  done
  nn="${nn//"[Untitled]"/Untitled}"; nn="${nn//"[untitled]"/Untitled}"; nn="${nn//"[UNTITLED]"/Untitled}"
  nn="${nn//        / }"; nn="${nn//    / }"; nn="${nn//   / }"; nn="${nn//  / }"
  while [ "${nn# }" != "$nn" ]; do nn="${nn# }"; done
  while [ "${nn% }" != "$nn" ]; do nn="${nn% }"; done
  [ -z "$nn" ] && nn="Untitled"
  printf '%s' "$nn"
}
t_virgola() { # su NOME
  local nn="$1"
  nn="${nn// ,/,}"; nn="${nn//,/, }"; nn="${nn//,   / , }"; nn="${nn//,  /, }"; nn="${nn//  / }"
  while [ "${nn% }" != "$nn" ]; do nn="${nn% }"; done
  while [ "${nn# }" != "$nn" ]; do nn="${nn# }"; done
  printf '%s' "$nn"
}
t_spazi() { # su basename intero (gestisce lo spazio prima dell'estensione a parte)
  printf '%s' "$1" | sed -E 's/ +/ /g'
}
t_capitalizza() { # su NOME
  printf "%s" "$1" | LC_ALL=C awk '{
    inbr=0
    for(i=1;i<=NF;i++){
      out="";word=$i
      for(j=1;j<=length(word);j++){
        c=substr(word,j,1);prev=(j>1?substr(word,j-1,1):"")
        if(c=="[")inbr=1
        if(inbr){c=toupper(c);if(c=="]")inbr=0;out=out c;continue}
        if(prev=="'"'"'"||prev=="\342\200\231"){
          frag="";k=j
          while(k<=length(word)){ch=substr(word,k,1);if(ch=="'"'"'"||ch=="\342\200\231")break;frag=frag ch;k++}
          lf=tolower(frag)
          if(lf=="s"||lf=="t"||lf=="d"||lf=="m"||lf=="n"||lf=="ll"||lf=="ve"||lf=="re"||lf=="nt")c=tolower(c);else c=toupper(c)
        }else if(j==1||prev=="-"||prev=="("||prev=="\""||prev=="_"||prev=="."||prev==","||prev=="/"){c=toupper(c)
        }else if(prev=="&"){c=toupper(c)
        }else if(prev ~ /[0-9]/){two=tolower(substr(word,j,2));if(two=="st"||two=="nd"||two=="rd"||two=="th")c=tolower(c);else c=toupper(c)
        }else{c=tolower(c)}
        out=out c
      }
      lw=tolower(out)
      if(lw ~ /^(1[0-2]|[1-9])(am|pm)$/){num=substr(lw,1,length(lw)-2);suf=toupper(substr(lw,length(lw)-1));out=num suf}
      rcore=lw;rdot=0
      if(substr(rcore,length(rcore),1)=="."){rcore=substr(rcore,1,length(rcore)-1);rdot=1}
      if(rcore=="ii"||rcore=="iii"||rcore=="iv"||rcore=="v"||rcore=="vi"||rcore=="vii"||rcore=="viii"||rcore=="ix"||rcore=="x"||rcore=="xi"||rcore=="xii"){out=toupper(rcore);if(rdot)out=out"."}
      if(lw=="dj"||lw=="ep"||lw=="lp"||lw=="ost"||lw=="usa"||lw=="uk")out=toupper(lw)
      if(tolower(substr(out,1,2))=="mc"&&length(out)>2)out=substr(out,1,2) toupper(substr(out,3,1)) substr(out,4)
      if(lw=="mix")out="Mix"
      if(lw=="version")out="Version"
      $i=out
    }
    print
  }'
}

# Quali operazioni della catena agiscono sul NOME (senza estensione) e quali
# sul basename intero. speciali/backslash/underscore/spazi -> basename;
# marcatori/virgola/cap* -> nome.
op_su_nome() { case "$1" in marcatori|virgola|capfile) return 0 ;; *) return 1 ;; esac; }

# applica la catena di op (solo quelle di rinomina) a un elemento.
# $1 = tipo (file|dir), $2 = basename
applica_catena() {
  local tipo="$1" base="$2" nome ext hasext op res
  # separa nome/estensione solo per i file
  if [ "$tipo" = "file" ]; then
    nome="${base%.*}"; ext="${base##*.}"
    if [ "$nome" = "$base" ]; then hasext=0; ext=""; else hasext=1; fi
  else
    nome="$base"; ext=""; hasext=0
  fi
  local cur="$base"      # per le op su basename intero
  local curn="$nome"     # per le op su nome
  for op in $OPS; do
    case "$op" in
      # le cartelle NON ricevono le op pensate per i file
      capcartelle) [ "$tipo" = "dir" ] && curn="$(t_capitalizza "$curn")" ;;
      capfile)     [ "$tipo" = "file" ] && curn="$(t_capitalizza "$curn")" ;;
      speciali)    cur="$(t_speciali "$cur")"; curn="$(t_speciali "$curn")" ;;
      backslash)   [ "$tipo" = "file" ] && { cur="$(t_backslash "$cur")"; curn="$(t_backslash "$curn")"; } ;;
      underscore)  [ "$tipo" = "file" ] && { cur="$(t_underscore "$cur")"; curn="$(t_underscore "$curn")"; } ;;
      marcatori)   [ "$tipo" = "file" ] && curn="$(t_marcatori "$curn")" ;;
      virgola)     [ "$tipo" = "file" ] && curn="$(t_virgola "$curn")" ;;
      spazi)       cur="$(t_spazi "$cur")"; curn="$(t_spazi "$curn")" ;;
    esac
  done
  # ricompone: se c'è almeno un'op "su nome", uso curn + estensione;
  # altrimenti uso cur (basename intero, es. solo 'speciali'/'spazi').
  local usato_nome=0
  for op in $OPS; do op_su_nome "$op" && usato_nome=1; done
  # anche capcartelle agisce sul nome (di una dir)
  case " $OPS " in *" capcartelle "*) [ "$tipo" = "dir" ] && usato_nome=1 ;; esac

  if [ "$usato_nome" = "1" ]; then
    # applico eventuali op "su basename" (speciali/backslash/underscore/spazi) anche a curn già fatto sopra
    if [ "$hasext" = "1" ]; then
      # pulisco lo spazio prima dell'estensione se 'spazi' è attivo
      case " $OPS " in *" spazi "*) curn="${curn% }";; esac
      # estensione: minuscola solo se 'capfile' è attivo. Calcolata a parte
      # (niente command-substitution annidata, che si rompe con alcune shell).
      local extout="$ext"
      case " $OPS " in *" capfile "*) extout="$(printf '%s' "$ext" | tr 'A-Z' 'a-z')" ;; esac
      printf '%s' "${curn}.${extout}"
    else
      printf '%s' "$curn"
    fi
  else
    # solo op su basename intero
    if [ "$tipo" = "file" ]; then
      cur="$(printf '%s' "$cur" | sed -E 's/ ([.][A-Za-z0-9]+)$/\1/')"
    fi
    printf '%s' "$cur"
  fi
}

RENF="$(mktemp)"; echo 0 > "$RENF"
FAILF="$(mktemp)"; echo 0 > "$FAILF"
inc() { local n; n=$(( $(cat "$1") + 1 )); echo "$n" > "$1"; }

# rinomina "$1"=percorso in base "$2"=nuovo basename (rispetta dry-run)
rinomina() {
  local src="$1" nuovo="$2"
  local d="${src%/*}" b="${src##*/}"
  [ "$b" = "$nuovo" ] && return 0
  local final="$d/$nuovo"
  if [ "$DRY_RUN" -eq 1 ]; then echo "REN $b => $nuovo"; inc "$RENF"; return 0; fi
  # Conflitto se il nuovo nome esiste già ED è un ALTRO file (-ef = stesso file).
  # Su dischi che non distinguono maiuscole/minuscole "nome" e "Nome" sono lo
  # stesso file: non è un conflitto. Su quelli che le distinguono non si
  # sovrascrive mai niente.
  if [ -e "$final" ] && ! [ "$src" -ef "$final" ]; then echo "SKIP esiste $nuovo"; return 0; fi
  local tmp="${final}_TMP_$$" i=0
  while [ -e "$tmp" ]; do i=$((i+1)); tmp="${final}_TMP_$$.$i"; done
  if ! mv -- "$src" "$tmp" 2>/dev/null; then echo "FAIL $b"; inc "$FAILF"; return 1; fi
  # dopo aver spostato src in tmp, final esiste solo se è un altro file
  if [ -e "$final" ]; then echo "SKIP esiste $nuovo"; mv -- "$tmp" "$src" 2>/dev/null; return 0; fi
  if ! mv -- "$tmp" "$final" 2>/dev/null; then echo "FAIL $b"; inc "$FAILF"; mv -- "$tmp" "$src" 2>/dev/null; return 1; fi
  echo "REN $b => $nuovo"; inc "$RENF"
}

# c'è almeno un'operazione di rinomina?
ha_rinomina=0; [ -n "$OPS" ] && ha_rinomina=1

echo "TOTAL 0"

# ---- esecuzione catena di rinomina ----
# Ordine: prima i FILE (profondità), poi le CARTELLE (profondità), così i
# rinominati non spostano il terreno sotto ai successivi.
if [ "$ha_rinomina" = "1" ]; then
  # Escludo le cartelle di servizio di FonoCleaner (quarantene / -NORM): non vanno
  # rinominate né il loro contenuto va toccato. Il filtro è un grep sul percorso.
  # Salto anche file e cartelle nascosti (.DS_Store, .Trashes…): sono di sistema,
  # rinominarli li rovinerebbe (es. ".DS_Store" -> "Untitled.ds_store").
  salta_servizio() {
    # + cartelle di sistema dei dischi esterni (cestino, chkdsk…): mai rinominate
    grep -viE '(^|/)(_QUARANTENA_pulizia|_ROTTI_quarantena)(/|$)|-NORM(/|$)|/\.[^/]*(/|$)|(^|/)(\$RECYCLE\.BIN|RECYCLER|RECYCLED|System Volume Information|FOUND\.[0-9]{3}|lost\+found|MSOCACHE)(/|$)'
  }
  # FILE
  find . -depth -type f ! -name "._*" | salta_servizio | while IFS= read -r p; do
    b="${p##*/}"; d="${p%/*}"
    nuovo="$(applica_catena file "$b")"
    rinomina "$d/$b" "$nuovo"
  done
  # CARTELLE (solo se capcartelle o op generiche sui nomi cartella sono attive)
  case " $OPS " in
    *" capcartelle "*|*" speciali "*|*" spazi "*)
      find . -depth -type d ! -name "._*" | salta_servizio | while IFS= read -r dir; do
        [ "$dir" = "." ] && continue
        b="${dir##*/}"; d="${dir%/*}"
        nuovo="$(applica_catena dir "$b")"
        rinomina "$d/$b" "$nuovo"
      done
      ;;
  esac
fi

renc="$(cat "$RENF")"; failc="$(cat "$FAILF")"
rm -f "$RENF" "$FAILF"
echo "DONE $renc $failc"
