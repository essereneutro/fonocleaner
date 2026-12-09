"""strings.py - testi IT/EN di FonoCleaner per Windows.
Generato dalla tabella della versione Mac (Localization.swift), così le due
versioni dicono le stesse cose; poche voci adattate a Windows."""

LANGS = ("it", "en")

T = {
 "sub.normalizza": [
  "Loudness allo stesso livello · dinamica preservata",
  "Same perceived loudness · dynamics preserved"
 ],
 "sub.ricampiona": [
  "Da 96/192 kHz a 48 o 44.1 · converte tra WAV, AIFF e FLAC",
  "From 96/192 kHz to 48 or 44.1 · converts between WAV, AIFF and FLAC"
 ],
 "sub.rinomina": [
  "Nomi ordinati e coerenti · con anteprima",
  "Tidy, consistent names · with preview"
 ],
 "sub.pulizia": [
  "Rimuovi i file di sistema inutili · audio al sicuro",
  "Remove useless system files · audio stays safe"
 ],
 "tab.pulizia": [
  "1 · Pulizia",
  "1 · Cleanup"
 ],
 "tab.ricampiona": [
  "2 · Ricampiona",
  "2 · Resample"
 ],
 "tab.normalizza": [
  "3 · Normalizza",
  "3 · Normalize"
 ],
 "tab.rinomina": [
  "4 · Rinomina",
  "4 · Rename"
 ],
 "flow.help": [
  "Flusso consigliato: **Pulizia** (togli i file inutili) → **Ricampiona** (prima della normalizzazione) → **Normalizza** → **Rinomina**. Su ogni scheda la cartella è la stessa scelta in alto.",
  "Suggested flow: **Cleanup** (remove useless files) → **Resample** (before normalizing) → **Normalize** → **Rename**. The folder chosen at the top is shared by every tab."
 ],
 "lang.label": [
  "Lingua",
  "Language"
 ],
 "env.ready": [
  "Ambiente pronto",
  "Environment ready"
 ],
 "env.preparing": [
  "Preparazione ambiente…",
  "Preparing environment…"
 ],
 "env.notready": [
  "Ambiente non pronto",
  "Environment not ready"
 ],
 "env.retry": [
  "Riprova",
  "Retry"
 ],
 "folder.label": [
  "CARTELLA MUSICALE",
  "MUSIC FOLDER"
 ],
 "folder.empty": [
  "Trascina qui la cartella dei brani (o un brano), o usa “Scegli…”",
  "Drag your music folder (or a track) here, or use “Choose…”"
 ],
 "folder.pick": [
  "Scegli la cartella con i brani. Se scegli un brano, uso la sua cartella.",
  "Choose the folder with your tracks. If you pick a track, its folder is used."
 ],
 "folder.fromfile": [
  "Hai scelto un file: uso la cartella che lo contiene.",
  "You picked a file: using the folder that contains it."
 ],
 "folder.choose": [
  "Scegli…",
  "Choose…"
 ],
 "folder.drop": [
  "rilascia qui",
  "drop here"
 ],
 "folder.openNorm": [
  "Apri la cartella -NORM in Esplora file",
  "Open the -NORM folder in File Explorer"
 ],
 "folder.open": [
  "Apri la cartella in Esplora file",
  "Open the folder in File Explorer"
 ],
 "act.preview": [
  "Anteprima",
  "Preview"
 ],
 "act.stop": [
  "Interrompi",
  "Stop"
 ],
 "act.pause": [
  "Pausa",
  "Pause"
 ],
 "act.resume": [
  "Riprendi",
  "Resume"
 ],
 "act.apply": [
  "Applica",
  "Apply"
 ],
 "norm.params": [
  "PARAMETRI",
  "PARAMETERS"
 ],
 "norm.target": [
  "Target LUFS",
  "Target LUFS"
 ],
 "norm.target.hint": [
  "LUFS = quanto forte suona il brano all'orecchio. Il livello a cui portarli tutti · consigliato: -16",
  "LUFS = how loud a track sounds to the ear. The level to bring them all to · recommended: -16"
 ],
 "norm.ceiling": [
  "Ceiling (dBTP)",
  "Ceiling (dBTP)"
 ],
 "norm.ceiling.hint": [
  "dBTP = quanto vicino al “traboccare” (distorsione). Nessun brano lo supera · consigliato: -1.0",
  "dBTP = how close to “overflowing” (distortion). No track goes past it · recommended: -1.0"
 ],
 "tema.chiaro": [
  "Tema chiaro",
  "Light theme"
 ],
 "tema.scuro": [
  "Tema scuro",
  "Dark theme"
 ],
 "norm.lr": [
  "Correggi bilanciamento L/R",
  "Fix L/R balance"
 ],
 "norm.lr.on": [
  "Pareggia i canali solo se lo sbilanciamento è sotto la soglia",
  "Evens the channels only if the imbalance is below the threshold"
 ],
 "norm.lr.off": [
  "Canali sinistro e destro lasciati INVARIATI",
  "Left and right channels left UNCHANGED"
 ],
 "norm.lrthr": [
  "Soglia L/R (dB)",
  "L/R threshold (dB)"
 ],
 "norm.lrthr.hint": [
  "Corregge solo sotto questa differenza · consigliato: 1.5",
  "Corrects only below this difference · recommended: 1.5"
 ],
 "norm.jobs": [
  "Processi paralleli",
  "Parallel jobs"
 ],
 "norm.normalize": [
  "Normalizza",
  "Normalize"
 ],
 "norm.inplace": [
  "Sovrascrivi gli originali (non creare -NORM)",
  "Overwrite originals (don't create -NORM)"
 ],
 "norm.inplace.on": [
  "⚠︎ I file verranno modificati sul posto. Assicurati di avere un backup.",
  "⚠︎ Files will be changed in place. Make sure you have a backup."
 ],
 "norm.inplace.off": [
  "Sconsigliato. Normalmente l'app crea una cartella -NORM e lascia intatti gli originali.",
  "Not recommended. Normally the app creates a -NORM folder and leaves originals untouched."
 ],
 "fin.label": [
  "PASSO FINALE",
  "FINAL STEP"
 ],
 "fin.desc": [
  "Controlla che la cartella -NORM sia completa, poi — solo se sei sicuro — libera spazio eliminando gli originali.",
  "Check that the -NORM folder is complete, then — only if you're sure — free up space by deleting the originals."
 ],
 "fin.verify": [
  "Verifica conteggi",
  "Verify counts"
 ],
 "fin.verify.sub": [
  "Confronta originale e cartella -NORM",
  "Compares the original with the -NORM folder"
 ],
 "fin.delete": [
  "Cancella cartella originale",
  "Delete original folder"
 ],
 "fin.delete.sub": [
  "Solo dopo aver verificato la -NORM. Doppia conferma richiesta.",
  "Only after checking the -NORM. Double confirmation required."
 ],
 "del.title": [
  "Cancellare gli originali?",
  "Delete the originals?"
 ],
 "del.body": [
  "Stai per eliminare DEFINITIVAMENTE la cartella originale.\n\nAssicurati di aver verificato la cartella -NORM. L'operazione non è reversibile.",
  "You're about to PERMANENTLY delete the original folder.\n\nMake sure you've checked the -NORM folder. This cannot be undone."
 ],
 "del.type": [
  "Scrivi ELIMINA per confermare:",
  "Type DELETE to confirm:"
 ],
 "del.word": [
  "ELIMINA",
  "DELETE"
 ],
 "del.cancel": [
  "Annulla",
  "Cancel"
 ],
 "del.confirm": [
  "Elimina",
  "Delete"
 ],
 "rs.label": [
  "RICAMPIONA E CONVERTI",
  "RESAMPLE AND CONVERT"
 ],
 "rs.desc": [
  "Porta i file ad alta risoluzione (96, 192 kHz…) a 48 o 44.1 kHz con SoX in altissima qualità, restando lossless. Se vuoi, converte anche tra WAV, AIFF e FLAC. Tag e copertine restano; se cambia solo il formato l'audio è identico bit per bit.",
  "Brings high-resolution files (96, 192 kHz…) down to 48 or 44.1 kHz with SoX at very high quality, staying lossless. If you want, it also converts between WAV, AIFF and FLAC. Tags and artwork stay; if only the format changes the audio is bit-for-bit identical."
 ],
 "rs.freq": [
  "Frequenza",
  "Sample rate"
 ],
 "rs.freq.48": [
  "Abbassa la frequenza di campionamento a 48 kHz restando in alta qualità (lossless). Tocca solo i file sopra i 48 kHz (96, 192…); gli altri restano come sono.",
  "Lowers the sample rate to 48 kHz while staying high quality (lossless). Only files above 48 kHz (96, 192…) change; the others stay as they are."
 ],
 "rs.freq.441": [
  "Abbassa la frequenza di campionamento a 44.1 kHz (quella dei CD) restando in alta qualità. Tocca solo i file sopra i 44.1 kHz; gli altri restano come sono.",
  "Lowers the sample rate to 44.1 kHz (CD rate) while staying high quality. Only files above 44.1 kHz change; the others stay as they are."
 ],
 "rs.jobs.hint": [
  "il ricampionamento è pesante su disco",
  "resampling is disk-heavy"
 ],
 "rs.resample": [
  "Ricampiona e converti",
  "Resample and convert"
 ],
 "rs.inplace": [
  "Sovrascrivi gli originali (non creare cartella a parte)",
  "Overwrite originals (don't create a separate folder)"
 ],
 "rs.inplace.on": [
  "⚠︎ I file verranno modificati sul posto. Assicurati di avere un backup.",
  "⚠︎ Files will be changed in place. Make sure you have a backup."
 ],
 "rs.inplace.off": [
  "Sconsigliato. Normalmente crea una cartella a parte e lascia intatti gli originali.",
  "Not recommended. Normally creates a separate folder and leaves originals untouched."
 ],
 "p.jobs.hint": [
  "Quanti file insieme. Più alti = più veloce ma più carico; su disco esterno tienilo basso (3–4).",
  "How many files at once. Higher = faster but heavier; on an external drive keep it low (3–4)."
 ],
 "ren.chain": [
  "CATENA DI RINOMINA",
  "RENAME CHAIN"
 ],
 "ren.chain.desc": [
  "Spunta i passaggi da applicare ai nomi di file e cartelle. Girano in sequenza, nell'ordine qui sotto.",
  "Tick the steps to apply to file and folder names. They run in sequence, in the order below."
 ],
 "ren.special": [
  "Caratteri speciali",
  "Special characters"
 ],
 "ren.special.h": [
  "Uniforma trattini, virgolette, apostrofi e spazi invisibili.",
  "Normalizes dashes, quotes, apostrophes and invisible spaces."
 ],
 "ren.backslash": [
  "Backslash prima dell'apostrofo",
  "Backslash before apostrophe"
 ],
 "ren.backslash.h": [
  "Toglie le barre rovesciate rimaste nei nomi (Track\\'s → Track's).",
  "Removes leftover backslashes from names (Track\\'s → Track's)."
 ],
 "ren.underscore": [
  "Underscore → spazi",
  "Underscores → spaces"
 ],
 "ren.underscore.h": [
  "Trasforma i trattini bassi in spazi.",
  "Turns underscores into spaces."
 ],
 "ren.markers": [
  "Rimuovi diciture superflue",
  "Remove superfluous tags"
 ],
 "ren.markers.h": [
  "Toglie “Original Mix”, “Vinyl Only”, “Master Digital”.",
  "Removes “Original Mix”, “Vinyl Only”, “Master Digital”."
 ],
 "ren.comma": [
  "Virgola coerente",
  "Consistent commas"
 ],
 "ren.comma.h": [
  "Niente spazio prima, uno spazio dopo la virgola.",
  "No space before, one space after the comma."
 ],
 "ren.spaces": [
  "Spazi di troppo",
  "Extra spaces"
 ],
 "ren.spaces.h": [
  "Riduce gli spazi doppi e quello prima dell'estensione.",
  "Collapses double spaces and the one before the extension."
 ],
 "ren.capfold": [
  "Maiuscole alle cartelle",
  "Title Case for folders"
 ],
 "ren.capfold.h": [
  "Iniziali maiuscole nei nomi delle cartelle (“daft punk - discovery” → “Daft Punk - Discovery”).",
  "Capital initials in folder names (“daft punk - discovery” → “Daft Punk - Discovery”)."
 ],
 "ren.capfile": [
  "Maiuscole ai file",
  "Title Case for files"
 ],
 "ren.capfile.h": [
  "Iniziali maiuscole nei nomi dei file. Rispetta sigle (DJ, EP), numeri romani e il testo tra [quadre].",
  "Capital initials in file names. Keeps acronyms (DJ, EP), roman numerals and text in [brackets]."
 ],
 "tag.modifica": [
  "modifica",
  "changes"
 ],
 "tag.report": [
  "solo report",
  "report only"
 ],
 "cl.what": [
  "COSA RIMUOVERE",
  "WHAT TO REMOVE"
 ],
 "cl.desc": [
  "File di servizio e nascosti che Mac e Windows lasciano nelle cartelle musicali. I file audio non vengono mai toccati.",
  "Service and hidden files that Mac and Windows leave in music folders. Audio files are never touched."
 ],
 "cl.dotunder": [
  "File ._* (AppleDouble)",
  "._* files (AppleDouble)"
 ],
 "cl.dotunder.h": [
  "File-sosia invisibili (._nome) che i Mac creano su chiavette e dischi exFAT. Sui lettori DJ possono comparire come brani illeggibili.",
  "Invisible twin files (._name) that Macs create on USB sticks and exFAT drives. On DJ players they can show up as unreadable tracks."
 ],
 "cl.dsstore": [
  "File di sistema (.DS_Store, Thumbs.db)",
  "System files (.DS_Store, Thumbs.db)"
 ],
 "cl.dsstore.h": [
  "File invisibili di Mac e Windows (.DS_Store, Thumbs.db, desktop.ini) che ricordano la vista delle cartelle.",
  "Invisible Mac and Windows files (.DS_Store, Thumbs.db, desktop.ini) that store the folder view."
 ],
 "cl.nonaudio": [
  "File non-audio",
  "Non-audio files"
 ],
 "cl.nonaudio.h": [
  "Tutto ciò che non è wav, flac, aif, aiff, m4a.",
  "Anything that isn't wav, flac, aif, aiff, m4a."
 ],
 "cl.check": [
  "Controlla prima (solo elenco, non rimuove)",
  "Check first (list only, removes nothing)"
 ],
 "cl.check.h": [
  "Elenca i file non-audio senza toccarli, così decidi cosa tenere.",
  "Lists non-audio files without touching them, so you decide what to keep."
 ],
 "cl.custom": [
  "Estensioni personalizzate",
  "Custom extensions"
 ],
 "cl.custom.h": [
  "Rimuovi anche file con le estensioni indicate qui sotto.",
  "Also remove files with the extensions listed below."
 ],
 "cl.custom.ph": [
  "es. mp3 txt jpg",
  "e.g. mp3 txt jpg"
 ],
 "cl.custom.note": [
  "Separate da spazio. Le estensioni audio (wav aif aiff flac m4a) sono protette e vengono ignorate.",
  "Space-separated. Audio extensions (wav aif aiff flac m4a) are protected and ignored."
 ],
 "cl.mode": [
  "Cosa farne",
  "What to do with them"
 ],
 "cl.mode.quar": [
  "Quarantena",
  "Quarantine"
 ],
 "cl.mode.del": [
  "Cancella",
  "Delete"
 ],
 "cl.mode.del.h": [
  "⚠︎ Elimina i file definitivamente: la cancellazione non si annulla.",
  "⚠︎ Deletes the files for good: it can't be undone."
 ],
 "cl.mode.quar.h": [
  "Sposta i file in una cartella _QUARANTENA_pulizia. Reversibile: li cancelli tu dopo aver controllato.",
  "Moves files into a _QUARANTENA_pulizia folder. Reversible: you delete them yourself after checking."
 ],
 "cl.delete": [
  "Cancella",
  "Delete"
 ],
 "cl.quar": [
  "Metti in quarantena",
  "Move to quarantine"
 ],
 "confirm.overwrite.title": [
  "Sovrascrivere gli originali?",
  "Overwrite the originals?"
 ],
 "confirm.no": [
  "No, annulla",
  "No, cancel"
 ],
 "confirm.yes": [
  "Sì, procedo",
  "Yes, go ahead"
 ],
 "confirm.norm.body": [
  "È un'operazione rischiosa: i tuoi file originali verranno modificati direttamente, senza la rete di sicurezza della cartella -NORM.\n\nConviene avere una cartella di backup prima di procedere.\n\nVuoi attivare questa modalità?",
  "This is a risky operation: your original files will be changed directly, without the safety net of the -NORM folder.\n\nIt's best to have a backup folder before proceeding.\n\nDo you really want to enable this mode?"
 ],
 "confirm.rs.body": [
  "È un'operazione rischiosa: i file ad alta risoluzione verranno ricampionati e sostituiti direttamente, senza la cartella a parte di sicurezza.\n\nConviene avere un backup. Il ricampionamento non è reversibile.\n\nVuoi attivare questa modalità?",
  "This is a risky operation: high-resolution files will be resampled and replaced directly, without the separate safety folder.\n\nIt's best to have a backup. Resampling can't be undone.\n\nDo you really want to enable this mode?"
 ],
 "log.label": [
  "LOG",
  "LOG"
 ],
 "log.onlyerr": [
  "solo errori",
  "errors only"
 ],
 "log.noerr": [
  "(nessun errore)",
  "(no errors)"
 ],
 "log.errors": [
  "errori",
  "errors"
 ],
 "prog.preview": [
  "ANTEPRIMA",
  "PREVIEW"
 ],
 "prog.progress": [
  "AVANZAMENTO",
  "PROGRESS"
 ],
 "cnt.raised": [
  "alzati",
  "raised"
 ],
 "cnt.lowered": [
  "abbassati",
  "lowered"
 ],
 "cnt.unchanged": [
  "invariati",
  "unchanged"
 ],
 "cnt.lronly": [
  "solo L/R",
  "L/R only"
 ],
 "cnt.resampled": [
  "elaborati",
  "processed"
 ],
 "cnt.renamed": [
  "rinominati",
  "renamed"
 ],
 "cnt.skipped": [
  "saltati",
  "skipped"
 ],
 "cnt.pairs": [
  "coppie",
  "pairs"
 ],
 "cnt.quarantined": [
  "in quarantena",
  "quarantined"
 ],
 "cnt.deleted": [
  "cancellati",
  "deleted"
 ],
 "cnt.repaired": [
  "riparati",
  "repaired"
 ],
 "about.menu": [
  "Informazioni su FonoCleaner",
  "About FonoCleaner"
 ],
 "about.desc": [
  "Strumenti per librerie musicali lossless: normalizzazione del loudness senza compressione, ricampionamento con SoX, pulizia, rinomina e controllo dei file.",
  "Tools for lossless music libraries: loudness normalization without compression, SoX resampling, cleanup, renaming and file checks."
 ],
 "about.autore": [
  "Alessandro Giustiniano · alessandrogiustiniano@proton.me",
  "Alessandro Giustiniano · alessandrogiustiniano@proton.me"
 ],
 "about.open": [
  "Software libero e gratuito: open source con licenza GPL-3.0. Codice e aggiornamenti: github.com/essereneutro/FonoCleaner",
  "Free software: open source under the GPL-3.0 license. Code and updates: github.com/essereneutro/FonoCleaner"
 ],
 "about.privacy": [
  "Privacy. Tutto avviene sul tuo computer. FonoCleaner non raccoglie dati e va su internet solo per scaricare gli strumenti al primo avvio.",
  "Privacy. Everything happens on your computer. FonoCleaner collects no data and goes online only to download its tools on first launch."
 ],
 "about.terzi": [
  "Componenti di terze parti: FFmpeg (LGPL/GPL), SoX (GPL), mutagen (GPL), ognuno con la sua licenza.",
  "Third-party components: FFmpeg (LGPL/GPL), SoX (GPL), mutagen (GPL), each under its own license."
 ],
 "about.avviso": [
  "FonoCleaner è fornito così com'è, senza garanzie. Prima di modificare gli originali, fai un backup.",
  "FonoCleaner is provided as is, without warranty. Back up your files before changing the originals."
 ],
 "ctl.jobs.h": [
  "File ascoltati insieme nella ricerca dei file rotti. Consigliato %ld (questo computer ha %ld core). Su un disco esterno a piatti conviene tenerlo basso (2–3).",
  "Files checked at once when looking for broken files. Recommended %ld (this computer has %ld cores). On an external spinning drive keep it low (2–3)."
 ],
 "log.lento": [
  "Sto ancora leggendo un file lungo (o il disco è lento): %@",
  "Still reading a long file (or the disk is slow): %@"
 ],
 "warn.fails": [
  "file non elaborati. Gli originali sono intatti.",
  "files not processed. The originals are intact."
 ],
 "app.sub": [
  "Cura la tua libreria lossless",
  "Care for your lossless library"
 ],
 "sez.suono": [
  "Suono",
  "Sound"
 ],
 "sez.suono.sub": [
  "Ricampiona e converti · Normalizza",
  "Resample and convert · Normalize"
 ],
 "sez.ordine": [
  "Ordine",
  "Order"
 ],
 "sez.ordine.sub": [
  "Pulizia · Rinomina e maiuscole",
  "Cleanup · Rename and capitalize"
 ],
 "sez.salute": [
  "Salute",
  "Health"
 ],
 "sez.salute.sub": [
  "Controllo · Doppioni e file rotti",
  "Check · Duplicates and broken files"
 ],
 "sez.avvio": [
  "Avvio veloce",
  "Quick run"
 ],
 "sez.avvio.sub": [
  "Fa tutte e tre col tuo preset",
  "Runs all three with your preset"
 ],
 "home.back": [
  "Home",
  "Home"
 ],
 "preset.label": [
  "Preset",
  "Preset"
 ],
 "preset.nuovo": [
  "Nuovo preset",
  "New preset"
 ],
 "preset.crea": [
  "Crea",
  "Create"
 ],
 "preset.salva": [
  "Salva",
  "Save"
 ],
 "preset.salvaNuovo": [
  "Salva come nuovo",
  "Save as new"
 ],
 "preset.elimina": [
  "Elimina",
  "Delete"
 ],
 "preset.nome": [
  "Nome del preset",
  "Preset name"
 ],
 "annulla": [
  "Annulla",
  "Cancel"
 ],
 "sal.doppioni.tit": [
  "Doppioni",
  "Duplicates"
 ],
 "sal.doppioni.desc": [
  "Trova lo stesso brano in più copie, anche con nomi o formati diversi.",
  "Finds the same track in multiple copies, even with different names or formats."
 ],
 "sal.cerca.doppioni": [
  "Cerca doppioni",
  "Find duplicates"
 ],
 "sal.rotti.tit": [
  "File rotti",
  "Broken files"
 ],
 "sal.rotti.desc": [
  "Trova file corrotti o troncati che un giorno non partiranno.",
  "Finds corrupt or truncated files that may fail to play."
 ],
 "sal.rotti.cancella": [
  "Cancella invece di mettere in quarantena",
  "Delete instead of quarantine"
 ],
 "sal.cerca.rotti": [
  "Cerca file rotti",
  "Find broken files"
 ],
 "sal.interrompi": [
  "Interrompi",
  "Stop"
 ],
 "sal.coppie": [
  "Coppie trovate",
  "Pairs found"
 ],
 "sal.coppie.nota": [
  "Confronta le due copie e tieni la migliore. FonoCleaner non cancella da solo.",
  "Compare the two copies and keep the better one. FonoCleaner won't delete on its own."
 ],
 "ctrl.pausa": [
  "Pausa",
  "Pause"
 ],
 "ctrl.riprendi": [
  "Riprendi",
  "Resume"
 ],
 "ctrl.interrompi": [
  "Interrompi",
  "Stop"
 ],
 "avvio.usa": [
  "Userà il preset:",
  "Will use preset:"
 ],
 "avvio.vai": [
  "Vai",
  "Go"
 ],
 "avvio.conferma": [
  "Ti chiede conferma prima di toccare i file.",
  "It asks for confirmation before touching your files."
 ],
 "avv.titolo": [
  "Pronto a partire",
  "Ready to go"
 ],
 "avv.preparo": [
  "Preparo il riepilogo…",
  "Preparing the summary…"
 ],
 "avv.suono": [
  "%ld file audio · converto (%@) e normalizzo tutto a %@ LUFS",
  "%ld audio files · convert (%@) and normalize everything to %@ LUFS"
 ],
 "avv.ordine": [
  "%ld file di servizio da togliere · %ld nomi da sistemare",
  "%ld service files to remove · %ld names to fix"
 ],
 "avv.salute": [
  "%ld file da controllare: %@",
  "%ld files to check: %@"
 ],
 "avv.salute.dop": [
  "doppioni",
  "duplicates"
 ],
 "avv.salute.rot": [
  "file rotti",
  "broken files"
 ],
 "avv.salute.off": [
  "Spenta in questo preset",
  "Off in this preset"
 ],
 "avv.dove": [
  "DOVE LAVORARE",
  "WHERE TO WORK"
 ],
 "avv.copia": [
  "Su una copia (consigliato)",
  "On a copy (recommended)"
 ],
 "avv.copia.desc": [
  "Creo “%@” accanto all'originale e lavoro lì. Gli originali restano intatti.",
  "I create “%@” next to the original and work there. The originals stay untouched."
 ],
 "avv.spazio": [
  "Servono circa %@ · liberi %@",
  "Needs about %@ · %@ free"
 ],
 "avv.spazio.no": [
  "Spazio insufficiente per la copia.",
  "Not enough space for the copy."
 ],
 "avv.originali": [
  "Sugli originali",
  "On the originals"
 ],
 "avv.originali.desc": [
  "⚠︎ I tuoi file verranno modificati direttamente. Scegli questa strada solo se hai un backup.",
  "⚠︎ Your files will be changed directly. Only choose this if you have a backup."
 ],
 "cv.formato": [
  "Formato",
  "Format"
 ],
 "cv.formato.h": [
  "Cambia il tipo di file senza perdere qualità: WAV, AIFF e FLAC sono tutti lossless. FLAC occupa circa la metà. Uguale = ogni file resta nel suo formato.",
  "Changes the file type without losing quality: WAV, AIFF and FLAC are all lossless. FLAC takes about half the space. Same = every file keeps its format."
 ],
 "cv.uguale": [
  "Uguale",
  "Same"
 ],
 "cv.freq.0": [
  "La frequenza di campionamento resta quella di ogni file.",
  "Each file keeps its own sample rate."
 ],
 "cv.bit": [
  "Profondità",
  "Bit depth"
 ],
 "cv.bit.h": [
  "Quanti bit per campione. 24 bit è alta qualità (studio, DJ); 16 bit è la qualità CD e occupa meno. Si scende soltanto, mai verso l'alto.",
  "Bits per sample. 24-bit is high quality (studio, DJ); 16-bit is CD quality and takes less space. It only goes down, never up."
 ],
 "cv.bit.16": [
  "16 bit = qualità CD, file più leggeri. SoX aggiunge il dither (TPDF), un rumore impercettibile che evita distorsioni, come si fa in mastering.",
  "16-bit = CD quality, smaller files. SoX adds dither (TPDF), an inaudible noise that prevents distortion, as in mastering."
 ],
 "cv.jobs.h": [
  "Consigliato 3 · la conversione è pesante su disco",
  "Recommended 3 · converting is disk-heavy"
 ],
 "cv.niente": [
  "Niente da cambiare: scegli un formato, una frequenza o una profondità.",
  "Nothing to change: pick a format, a sample rate or a bit depth."
 ],
 "cv.nessuna": [
  "nessuna conversione",
  "no conversion"
 ],
 "cv.anteprima": [
  "Anteprima",
  "Preview"
 ],
 "cv.anteprima.ok": [
  "Anteprima completata. File da convertire:",
  "Preview done. Files to convert:"
 ],
 "cv.lossy": [
  "Saltato (lossy, FonoCleaner lavora solo sui lossless):",
  "Skipped (lossy, FonoCleaner only works on lossless):"
 ],
 "cv.fatto": [
  "Completato. File elaborati:",
  "Done. Files processed:"
 ],
 "cv.dove.orig": [
  "originali sostituiti in",
  "originals replaced in"
 ],
 "cv.dove.out": [
  "Output in",
  "Output in"
 ],
 "sez.controllo": [
  "Controllo libreria",
  "Library check"
 ],
 "sez.controllo.sub": [
  "Cosa c'è da sistemare e quanto spazio puoi liberare",
  "What needs fixing and how much space you can free"
 ],
 "ctl.label": [
  "CONTROLLO",
  "CHECK"
 ],
 "ctl.desc": [
  "Una scansione che non modifica niente. A sinistra le voci rapide (leggono solo nomi e intestazioni, pochi secondi), a destra quelle approfondite (ascoltano ogni file, lente). Spunta quello che vuoi controllare: le scelte si salvano nel preset.",
  "A scan that changes nothing. On the left the quick items (they only read names and headers, a few seconds), on the right the deep ones (they read every file, slow). Tick what you want to check: your choices are saved in the preset."
 ],
 "ctl.lenti": [
  "Controlli approfonditi (più lenti: ascoltano ogni file)",
  "Deep checks (slower: they read every file)"
 ],
 "ctl.chk.loud": [
  "Volume lontano dal target (%@ LUFS)",
  "Loudness off target (%@ LUFS)"
 ],
 "ctl.chk.loud.h": [
  "Misura il volume percepito di ogni brano e conta quelli a 1 dB o più dal target di Normalizza. Non modifica niente. I brani già normalizzati li salta.",
  "Measures the perceived loudness of each track and counts those 1 dB or more away from the Normalize target. It changes nothing. Tracks already normalized are skipped."
 ],
 "ctl.chk.rotti": [
  "File rotti",
  "Broken files"
 ],
 "ctl.chk.dop": [
  "Doppioni",
  "Duplicates"
 ],
 "ctl.avvia": [
  "Avvia il controllo",
  "Run the check"
 ],
 "ctl.fase.scan": [
  "Leggo la libreria…",
  "Reading the library…"
 ],
 "ctl.fase.nomi": [
  "Controllo i nomi…",
  "Checking names…"
 ],
 "ctl.fase.loud": [
  "Misuro il loudness…",
  "Measuring loudness…"
 ],
 "ctl.fase.rotti": [
  "Cerco file rotti…",
  "Looking for broken files…"
 ],
 "ctl.fase.dop": [
  "Cerco doppioni…",
  "Looking for duplicates…"
 ],
 "ctl.serve.cartella": [
  "Scegli prima una cartella.",
  "Choose a folder first."
 ],
 "ctl.non.pronto": [
  "Ambiente non pronto: serve Python con mutagen.",
  "Environment not ready: Python with mutagen is needed."
 ],
 "ctl.ok": [
  "Tutto in ordine",
  "All good"
 ],
 "ctl.dasistemare": [
  "%ld voci da guardare",
  "%ld items to look at"
 ],
 "ctl.riassunto": [
  "%ld file audio · %@",
  "%ld audio files · %@"
 ],
 "ctl.servizio": [
  "File di servizio (._, .DS_Store, Thumbs.db)",
  "Service files (._, .DS_Store, Thumbs.db)"
 ],
 "ctl.vuote": [
  "Cartelle vuote",
  "Empty folders"
 ],
 "ctl.nomi": [
  "Nomi da sistemare",
  "Names to fix"
 ],
 "ctl.loud": [
  "Brani lontani dal target di %@ LUFS (1 dB o più)",
  "Tracks away from the %@ LUFS target (1 dB or more)"
 ],
 "ctl.rotti": [
  "File rotti",
  "Broken files"
 ],
 "ctl.doppioni": [
  "Coppie di doppioni",
  "Duplicate pairs"
 ],
 "ctl.nonaudio": [
  "File non audio (copertine, testi…)",
  "Non-audio files (artwork, text…)"
 ],
 "ctl.lossy": [
  "File lossy",
  "Lossy files"
 ],
 "ctl.nonfatti": [
  "Non controllati:",
  "Not checked:"
 ],
 "ctl.vai.pulizia": [
  "Pulizia",
  "Cleanup"
 ],
 "ctl.vai.rinomina": [
  "Rinomina",
  "Rename"
 ],
 "ctl.vai.norm": [
  "Normalizza",
  "Normalize"
 ],
 "ctl.vai.salute": [
  "Salute",
  "Health"
 ],
 "ctl.vai.converti": [
  "Converti",
  "Convert"
 ],
 "ctl.elimina": [
  "Elimina",
  "Delete"
 ],
 "ctl.vuote.fatto": [
  "Cartelle vuote eliminate:",
  "Empty folders deleted:"
 ],
 "ctl.sistema": [
  "Sistema tutto",
  "Fix everything"
 ],
 "ctl.sistema.sub": [
  "Apre l'Avvio veloce col tuo preset: ti chiede conferma e puoi lavorare su una copia.",
  "Opens Quick run with your preset: it asks for confirmation and can work on a copy."
 ],
 "ctl.spazio": [
  "DOVE VA LO SPAZIO",
  "WHERE THE SPACE GOES"
 ],
 "ctl.risoluzioni": [
  "Risoluzioni",
  "Resolutions"
 ],
 "ctl.liberabili": [
  "Puoi liberare circa %@",
  "You can free about %@"
 ],
 "ctl.hires": [
  "%ld file sopra la frequenza scelta",
  "%ld files above the chosen sample rate"
 ],
 "ctl.flac": [
  "%ld WAV/AIFF convertiti in FLAC",
  "%ld WAV/AIFF converted to FLAC"
 ],
 "ctl.stima": [
  "Stime: il FLAC è misurato comprimendo davvero alcuni brani della tua libreria.",
  "Estimates: FLAC is measured by actually compressing a few tracks from your library."
 ],
 "norm.gia": [
  "Salta i brani già normalizzati",
  "Skip tracks already normalized"
 ],
 "norm.gia.h": [
  "FonoCleaner segna con un tag invisibile i brani che normalizza. Con lo stesso target li salta, così lavora solo sui nuovi. Se cambi target o ceiling, li rifà.",
  "FonoCleaner marks the tracks it normalizes with an invisible tag. With the same target it skips them, so it only works on new ones. If you change target or ceiling, it redoes them."
 ],
 "cnt.gia": [
  "già normalizzati",
  "already normalized"
 ],
 "ctl.danorm": [
  "Brani da normalizzare (target %@ LUFS)",
  "Tracks to normalize (target %@ LUFS)"
 ],
 "ctl.normgia": [
  "Già normalizzati a %@ LUFS (Normalizza li salta)",
  "Already normalized to %@ LUFS (Normalize skips them)"
 ],
 "log.gia": [
  "%ld brani già normalizzati a %@ LUFS: li salto.",
  "%ld tracks already normalized to %@ LUFS: skipping them."
 ],
 "ctl.ignora": [
  "Ignora questa voce",
  "Ignore this item"
 ],
 "ctl.ignorate": [
  "%ld voci ignorate ·",
  "%ld items ignored ·"
 ],
 "ctl.mostra": [
  "Mostra di nuovo",
  "Show again"
 ],
 "bin.label": [
  "QUARANTENE E COPIE",
  "QUARANTINES AND COPIES"
 ],
 "bin.desc": [
  "Cartelle create da FonoCleaner: quarantene (file tolti da Pulizia e file rotti) e copie (-NORM, Converti, Avvio veloce). Puoi aprirle, rimettere i file al loro posto o eliminarle.",
  "Folders created by FonoCleaner: quarantines (files removed by Cleanup and broken files) and copies (-NORM, Convert, Quick run). You can open them, put the files back or delete them."
 ],
 "bin.tipo.quar": [
  "Quarantena Pulizia",
  "Cleanup quarantine"
 ],
 "bin.tipo.rotti": [
  "Quarantena file rotti",
  "Broken files quarantine"
 ],
 "bin.tipo.copia": [
  "Copia creata da FonoCleaner",
  "Copy made by FonoCleaner"
 ],
 "bin.apri": [
  "Apri",
  "Open"
 ],
 "bin.ripristina": [
  "Ripristina",
  "Restore"
 ],
 "bin.elimina": [
  "Elimina",
  "Delete"
 ],
 "bin.conferma.titolo": [
  "Eliminare definitivamente?",
  "Delete permanently?"
 ],
 "bin.conferma.testo": [
  "“%@” e tutto il suo contenuto verranno eliminati. Non si può annullare.",
  "“%@” and everything inside will be deleted. This can't be undone."
 ],
 "bin.ripristinati": [
  "File rimessi al loro posto:",
  "Files put back:"
 ],
 "bin.eliminati": [
  "File eliminati:",
  "Files deleted:"
 ],
 "cv.flac": [
  "Compressione FLAC",
  "FLAC compression"
 ],
 "cv.flac.h": [
  "Consigliato 5 · 8 = file un po' più piccoli ma più lento. La qualità è identica a ogni livello.",
  "Recommended 5 · 8 = slightly smaller files but slower. Quality is identical at every level."
 ],
 "ctl.chk.mono": [
  "Falso stereo (canali identici)",
  "Fake stereo (identical channels)"
 ],
 "ctl.fase.mono": [
  "Cerco il falso stereo…",
  "Looking for fake stereo…"
 ],
 "ctl.mono": [
  "Falso stereo",
  "Fake stereo"
 ],
 "ctl.mono.h": [
  "Sono file mono salvati come stereo: pesano il doppio. FonoCleaner li segnala soltanto.",
  "They're mono files saved as stereo: they take twice the space. FonoCleaner only reports them."
 ],
 "ctl.vedi": [
  "Vedi",
  "Show"
 ],
 "rip.log.quar": [
  "In quarantena (%@): %@",
  "Quarantined (%@): %@"
 ],
 "ctl.resoconto": [
  "RESOCONTO",
  "REPORT"
 ],
 "rip.vai": [
  "Cerca e correggi",
  "Find and fix"
 ],
 "rip.nessuno": [
  "Nessun file rotto: niente da riparare.",
  "No broken files: nothing to repair."
 ],
 "ctl.rapido": [
  "CONTROLLO RAPIDO",
  "QUICK CHECK"
 ],
 "ctl.rapido.desc": [
  "Legge solo nomi e intestazioni dei file: pochi secondi anche su librerie grandi. Non modifica niente. Spunta quello che vuoi controllare.",
  "It only reads file names and headers: a few seconds even on big libraries. It changes nothing. Tick what you want to check."
 ],
 "ctl.appro": [
  "CONTROLLO APPROFONDITO",
  "DEEP CHECK"
 ],
 "ctl.appro.desc": [
  "Ascolta ogni file, quindi è lento: spunta solo quello che ti serve. Non modifica niente. Il pulsante qui sotto avvia tutte le voci spuntate, rapide e approfondite.",
  "It reads every file, so it's slow: tick only what you need. It changes nothing. The button below runs every ticked item, quick and deep."
 ],
 "ctl.g.formati": [
  "Volume e formati",
  "Loudness and formats"
 ],
 "rip.label": [
  "RIPARAZIONI",
  "REPAIRS"
 ],
 "rip.desc": [
  "Interventi che modificano i file. Tengono sempre una copia degli originali o si possono rifare.",
  "Actions that change your files. They always keep the originals or can be redone."
 ],
 "rip.cerca": [
  "Cerca",
  "Search"
 ],
 "rip.traktor.trovati": [
  "%ld WAV con dati Traktor",
  "%ld WAVs with Traktor data"
 ],
 "rip.traktor.nessuno": [
  "Nessun WAV con dati Traktor.",
  "No WAVs with Traktor data."
 ],
 "rip.conferma.titolo": [
  "Togliere i dati Traktor?",
  "Remove the Traktor data?"
 ],
 "rip.conferma.testo": [
  "Da %ld WAV. Traktor li ricrea alla prossima analisi; cue e griglie restano nella sua collezione. L'audio non si tocca.",
  "From %ld WAVs. Traktor rebuilds it on the next analysis; cues and grids stay in its collection. The audio isn't touched."
 ],
 "rip.rotti": [
  "Correggi file rotti",
  "Fix broken files"
 ],
 "rip.rotti.d": [
  "Cerca i file rotti e li corregge in un colpo solo. Se il danno è di pochi secondi riscrive il file saltando i pezzi rovinati (stesso formato, tag e copertina; il buco diventa silenzio se è in mezzo). Se il file è troncato (oltre 5 secondi persi) lo mette in quarantena. Gli originali restano in _ROTTI_quarantena.",
  "It finds the broken files and fixes them in one go. If the damage is a few seconds, it rewrites the file skipping the damaged parts (same format, tags and artwork; the gap becomes silence if it's in the middle). If the file is truncated (more than 5 seconds lost) it goes to quarantine. The originals stay in _ROTTI_quarantena."
 ],
 "ctl.ripara": [
  "Ripara",
  "Repair"
 ],
 "rip.log.ok": [
  "Riparato (persi %@ s): %@",
  "Repaired (lost %@ s): %@"
 ],
 "rip.log.no": [
  "Non riparato (%@): %@",
  "Not repaired (%@): %@"
 ],
 "rip.fatto": [
  "Riparati: %ld. In quarantena perché troncati: %ld. Gli originali sono in _ROTTI_quarantena (li ripristini da Quarantene e copie).",
  "Repaired: %ld. Quarantined because truncated: %ld. The originals are in _ROTTI_quarantena (restore them from Quarantines and copies)."
 ],
 "ctl.tag.sempre": [
  "sempre",
  "always"
 ],
 "ctl.tag.lento": [
  "lento",
  "slow"
 ],
 "ctl.tag.scelta": [
  "a scelta",
  "optional"
 ],
 "ctl.chk.danorm": [
  "Brani da normalizzare",
  "Tracks to normalize"
 ],
 "ctl.chk.rotti.h": [
  "Corrotti o troncati: prova a leggere ogni file fino in fondo. Con Correggi, quelli con pochi secondi rovinati vengono riparati; quelli troncati vanno in quarantena.",
  "Corrupt or truncated: it tries to read every file to the end. With Fix, those with a few damaged seconds are repaired; truncated ones go to quarantine."
 ],
 "ctl.chk.dop.h": [
  "Lo stesso brano in più copie, anche con nomi o formati diversi: confronta il suono, non i nomi.",
  "The same track in several copies, even with different names or formats: it compares the sound, not the names."
 ],
 "ctl.chk.mono.h": [
  "File stereo con i due canali identici: in realtà sono mono e occupano il doppio.",
  "Stereo files with identical channels: they're actually mono and take twice the space."
 ],
 "ctl.chk.danorm.h": [
  "Brani non ancora normalizzati al target di Normalizza (letto dal marcatore, è veloce).",
  "Tracks not yet normalized to the Normalize target (read from the marker, it's quick)."
 ],
 "ctl.g.pulizia": [
  "Pulizia e spazio",
  "Cleanup and space"
 ],
 "ctl.g.nomi": [
  "Nomi e percorsi",
  "Names and paths"
 ],
 "ctl.g.volume": [
  "Volume",
  "Loudness"
 ],
 "ctl.g.file": [
  "File",
  "Files"
 ],
 "ctl.servizio.d": [
  "File nascosti che Mac e Windows lasciano nelle cartelle. Alla musica non servono.",
  "Hidden files that Mac and Windows leave in folders. Your music doesn't need them."
 ],
 "ctl.daw.d": [
  "Lasciati da Ableton, Reaper e simili. Si rigenerano da soli: Togli li mette in quarantena.",
  "Left by Ableton, Reaper and similar. They rebuild themselves: Remove moves them to quarantine."
 ],
 "ctl.vuote.d": [
  "Cartelle senza niente dentro (o solo file di servizio).",
  "Folders with nothing inside (or only service files)."
 ],
 "ctl.nonaudio.d": [
  "Immagini, pdf, testi… Con Pulizia li sposti in quarantena.",
  "Images, pdf, text… Cleanup moves them to quarantine."
 ],
 "ctl.nomi.d": [
  "Nomi che Rinomina sistemerebbe con le impostazioni attuali.",
  "Names that Rename would fix with the current settings."
 ],
 "ctl.lunghi": [
  "Percorsi troppo lunghi",
  "Paths too long"
 ],
 "ctl.lunghi.d": [
  "Oltre 240 caratteri contando dalla cartella scelta. Su Windows e su alcune chiavette danno problemi: accorcia i nomi.",
  "Over 240 characters counting from the chosen folder. They cause trouble on Windows and some USB sticks: shorten the names."
 ],
 "ctl.altri": [
  "…e altri %ld",
  "…and %ld more"
 ],
 "ctl.danorm.d": [
  "Non ancora normalizzati a questo target.",
  "Not yet normalized to this target."
 ],
 "ctl.normgia.d": [
  "Normalizza li salta: non serve rifarli.",
  "Normalize skips them: no need to redo them."
 ],
 "ctl.loud.d": [
  "Misurati uno per uno: sono a 1 dB o più dal target.",
  "Measured one by one: they're 1 dB or more away from the target."
 ],
 "ctl.rotti.d": [
  "Corrotti o troncati: non si leggono fino in fondo.",
  "Corrupt or truncated: they can't be read to the end."
 ],
 "ctl.traktor": [
  "WAV con dati Traktor nel file",
  "WAVs with Traktor data in the file"
 ],
 "ctl.traktor.d": [
  "Se Traktor dice “ID3-Tags could not be read” e non salva i tag, la causa sono i dati che Traktor stesso salva nel WAV. Cerca trova solo i WAV che li hanno; Correggi toglie solo quei dati: gli altri tag e l'audio non si toccano, gli altri file nemmeno. Traktor li rifà alla prossima analisi; cue e griglie restano nella sua collezione.",
  "If Traktor says “ID3-Tags could not be read” and won't save tags, the cause is the data Traktor itself saves in the WAV. Search finds only the WAVs that have it; Fix removes only that data: other tags and the audio aren't touched, nor are other files. Traktor rebuilds it on the next analysis; cues and grids stay in its collection."
 ],
 "ctl.correggi": [
  "Correggi",
  "Fix"
 ],
 "ctl.traktor.fatto": [
  "Dati Traktor tolti da %ld WAV (non riusciti: %ld). Reimporta i brani in Traktor.",
  "Traktor data removed from %ld WAVs (failed: %ld). Re-import the tracks in Traktor."
 ],
 "ctl.doppioni.d": [
  "Lo stesso brano in più copie: confronta il suono, non i nomi. Le coppie sono qui sotto, scegli tu cosa tenere.",
  "The same track in several copies: it compares the sound, not the names. The pairs are below, you choose what to keep."
 ],
 "ctl.mono.d": [
  "File stereo con i due canali identici: in realtà sono mono e occupano il doppio.",
  "Stereo files with identical channels: they're actually mono and take twice the space."
 ],
 "ctl.lossy.d": [
  "MP3, AAC e simili. Non sono lossless: FonoCleaner non li tocca.",
  "MP3, AAC and similar. Not lossless: FonoCleaner leaves them alone."
 ],
 "ctl.nascondi": [
  "Nascondi",
  "Hide"
 ],
 "ctl.daw": [
  "File di analisi delle DAW (.asd, .reapeaks…)",
  "DAW analysis files (.asd, .reapeaks…)"
 ],
 "ctl.togli": [
  "Togli",
  "Remove"
 ],
 "ctl.daw.fatto": [
  "File delle DAW spostati in quarantena:",
  "DAW files moved to quarantine:"
 ],
 "ctl.quarantena": [
  "Quarantena",
  "Quarantine"
 ],
 "ctl.rotti.spostati": [
  "File rotti messi in quarantena:",
  "Broken files quarantined:"
 ],
 "ctl.rotti.cancellati": [
  "File rotti eliminati:",
  "Broken files deleted:"
 ],
 "status.ready": [
  "Pronto",
  "Ready"
 ],
 "status.busy": [
  "· in elaborazione…",
  "· processing…"
 ],
 "norm.jobs.hint": [
  "Quanti file insieme. Il tuo PC ha %d core: default impostato di conseguenza. Più alti = più veloce ma più carico; su disco esterno tienilo basso (3–4).",
  "How many files at once. Your PC has %d cores: default set accordingly. Higher = faster but heavier; on an external drive keep it low (3–4)."
 ],
 "boot.need_net": [
  "Primo avvio: scarico ffmpeg e sox (serve internet, una volta sola).",
  "First run: downloading ffmpeg and sox (needs internet, only once)."
 ],
 "boot.ready": [
  "Strumenti pronti.",
  "Tools ready."
 ],
 "tools.missing": [
  "Strumenti non pronti: controlla la connessione e riapri l'app.",
  "Tools not ready: check your connection and reopen the app."
 ],
 "home.hint": [
  "↑ ↓ per scegliere · → o Invio per entrare",
  "↑ ↓ to choose · → or Enter to open"
 ],
 "log.copy": [
  "Copio la cartella in “%s”…",
  "Copying the folder to “%s”…"
 ],
 "log.copy.ok": [
  "Copia pronta. Gli originali restano intatti.",
  "Copy ready. The originals stay untouched."
 ],
 "log.copy.err": [
  "Errore nella copia: %s",
  "Copy error: %s"
 ],
 "log.avvio.start": [
  "— Avvio veloce: Suono → Ordine → Salute —",
  "— Quick run: Sound → Order → Health —"
 ],
 "log.avvio.done": [
  "Avvio veloce completato. Cartella: %s",
  "Quick run complete. Folder: %s"
 ],
 "log.avvio.stop": [
  "Avvio veloce interrotto.",
  "Quick run stopped."
 ],
 "log.stopped": [
  "Interrotto.",
  "Stopped."
 ],
 "log.paused": [
  "In pausa.",
  "Paused."
 ],
 "log.resumed": [
  "Ripreso.",
  "Resumed."
 ],
 "log.pairs": [
  "Doppioni trovati: %d coppie.",
  "Duplicates found: %d pairs."
 ],
 "log.broken": [
  "File rotti trovati: %d.",
  "Broken files found: %d."
 ],
 "log.dup": [
  "doppione (%d%%): %s  ↔  %s",
  "duplicate (%d%%): %s  ↔  %s"
 ],
 "log.brokenfile": [
  "rotto: %s",
  "broken: %s"
 ],
 "log.done": [
  "Completato. %d elaborati, %d falliti.",
  "Done. %d processed, %d failed."
 ],
 "log.preview.done": [
  "Anteprima completata.",
  "Preview complete."
 ],
 "log.nosel": [
  "Nessuna operazione selezionata.",
  "No operation selected."
 ],
 "log.notypes": [
  "Nessun tipo selezionato.",
  "No type selected."
 ],
 "folder.none": [
  "Nessuna cartella: usa “Scegli…” e seleziona la cartella che contiene i brani",
  "No folder yet: use “Choose…” and select the folder that contains your tracks"
 ],
 "log.start.norm": [
  "— Normalizzazione —",
  "— Normalization —"
 ],
 "log.start.norm.dry": [
  "— Anteprima normalizzazione —",
  "— Normalization preview —"
 ],
 "log.start.rs": [
  "— Ricampiona e converti → %s —",
  "— Resample and convert → %s —"
 ],
 "log.start.rs.dry": [
  "— Anteprima —",
  "— Preview —"
 ],
 "log.start.cl": [
  "— Pulizia —",
  "— Cleanup —"
 ],
 "log.start.cl.dry": [
  "— Anteprima pulizia —",
  "— Cleanup preview —"
 ],
 "log.start.ren": [
  "— Rinomina —",
  "— Rename —"
 ],
 "log.start.ren.dry": [
  "— Anteprima rinomina —",
  "— Rename preview —"
 ],
 "log.start.dop": [
  "— Ricerca doppioni —",
  "— Looking for duplicates —"
 ],
 "log.start.rot": [
  "— Ricerca file rotti —",
  "— Looking for broken files —"
 ],
 "log.out": [
  "Risultato in “%s”.",
  "Output in “%s”."
 ],
 "log.inplace.done": [
  "Originali aggiornati in “%s”.",
  "Originals updated in “%s”."
 ],
 "log.detail": [
  "Dettaglio: %s",
  "Details: %s"
 ],
 "log.protected": [
  "Protette (non toccate): %s",
  "Protected (untouched): %s"
 ],
 "log.ren.preview": [
  "Anteprima completata. %d rinomine previste.",
  "Preview complete. %d renames planned."
 ],
 "log.cl.preview": [
  "Anteprima completata. %d file interessati.",
  "Preview complete. %d files affected."
 ],
 "log.skip": [
  "saltato: %s",
  "skipped: %s"
 ],
 "log.blocked": [
  "estensione audio protetta: .%s",
  "protected audio extension: .%s"
 ],
 "log.error": [
  "Errore: %s",
  "Error: %s"
 ],
 "fin.ok": [
  "✓ Conteggi uguali: %d file. Tutto a posto.",
  "✓ Counts match: %d files. All good."
 ],
 "fin.ko": [
  "⚠︎ Originale: %d, NORM: %d. Mancano %d file.",
  "⚠︎ Original: %d, NORM: %d. %d files missing."
 ],
 "fin.deleted": [
  "Cartella originale eliminata.",
  "Original folder deleted."
 ],
 "fin.nonorm": [
  "La cartella -NORM non esiste ancora.",
  "The -NORM folder doesn't exist yet."
 ],
 "rs.nosox": [
  "Ricampiona e converti non disponibile: sox non è stato scaricato. Controlla la connessione (o l'antivirus) e riapri l'app.",
  "Resample and convert unavailable: sox wasn't downloaded. Check your connection (or antivirus) and reopen the app."
 ],
 "ctl.ignora.breve": [
  "Ignora",
  "Ignore"
 ],
 "folder.pick.win": [
  "Scegli la cartella che contiene i brani (qui i singoli file non si vedono: è normale)",
  "Choose the folder that contains your tracks (single files aren't shown here: that's normal)"
 ]
}


class L:
    def __init__(self, lang="it"):
        self.set(lang)

    def set(self, lang):
        self.lang = lang if lang in LANGS else "it"
        self.idx = LANGS.index(self.lang)

    def __call__(self, key, *args):
        pair = T.get(key)
        s = pair[self.idx] if pair else key
        if args:
            # i testi del Mac usano %ld / %@ (Swift): li rendo compatibili con Python
            s = s.replace("%ld", "%d").replace("%@", "%s")
            try:
                s = s % args
            except (TypeError, ValueError):
                pass
        return s
