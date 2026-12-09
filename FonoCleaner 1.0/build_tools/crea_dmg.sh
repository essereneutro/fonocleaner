#!/bin/bash
###############################################################################
#  crea_dmg.sh  -  crea il .dmg distribuibile a partire dall'app compilata
#
#  USO:
#    1. compila l'app in Xcode (Product > Archive, oppure build Release)
#    2. esporta/copia l'app (FonoCleaner.app) in questa cartella
#    3. bash crea_dmg.sh
#
#  Produce: "FonoCleaner 1.0.dmg" con l'app + collegamento ad Applicazioni
#           + le due guide HTML (bilingui IT/EN).
#  L'app dentro resta "FonoCleaner.app": cambia solo il nome del dmg.
###############################################################################
set -e
cd "$(dirname "$0")"

VERSIONE="1.0"     # <- per le prossime versioni cambia solo questo numero

# trova automaticamente l'unico .app nella cartella
APP="$(ls -d *.app 2>/dev/null | head -1)"
[ -z "$APP" ] && { echo "ERRORE: nessuna .app trovata in questa cartella."; echo "Compila l'app in Xcode e copiala qui."; exit 1; }
NAME="${APP%.app}"
DMG="${NAME} ${VERSIONE}.dmg"
VOL="${NAME} ${VERSIONE}"
STAGING="dmg_staging"

# cerca un file prima in "Guide e risorse", poi nella cartella sopra
trova() {
  for d in "../Guide e risorse" ".."; do
    [ -f "$d/$1" ] && { echo "$d/$1"; return 0; }
  done
  return 1
}

rm -rf "$STAGING" "$DMG"
mkdir -p "$STAGING"
cp -R "$APP" "$STAGING/"
ln -s /Applications "$STAGING/Applications"

# guide (bilingui IT/EN) con i nomi finali; l'icona serve agli HTML
mancanti=""
if f="$(trova README.html)";      then cp "$f" "$STAGING/Readme EN-ITA.html"; else mancanti="$mancanti README.html"; fi
if f="$(trova GUIDA_AUDIO.html)"; then cp "$f" "$STAGING/Guide EN-ITA.html";  else mancanti="$mancanti GUIDA_AUDIO.html"; fi
if f="$(trova icona.png)";        then cp "$f" "$STAGING/icona.png";          else mancanti="$mancanti icona.png"; fi

hdiutil create -volname "$VOL" -srcfolder "$STAGING" -ov -format UDZO "$DMG"
rm -rf "$STAGING"
echo ""
echo "FATTO: \"$DMG\" creato."
if [ -n "$mancanti" ]; then
  echo "ATTENZIONE: non ho trovato:$mancanti"
  echo "Mettili nella cartella \"Guide e risorse\" e rilancia lo script."
fi
