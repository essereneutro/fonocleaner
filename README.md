# FonoCleaner

**Free, open-source app for Mac and Windows to care for lossless music libraries.**
App gratuita e open source per Mac e Windows per curare librerie musicali lossless. *(Italiano più sotto.)*

---

## What it does

**Sound**
- **Normalize** – brings every track to the same perceived loudness (LUFS) without compression, with a true-peak ceiling. Tracks already normalized are skipped. Optional L/R balance fix.
- **Resample and convert** – from 96/192 kHz down to 48 or 44.1 kHz with SoX at very high quality, and between WAV, AIFF, FLAC and ALAC. Tags and cover art are kept. It never converts upwards.

**Order**
- **Cleanup** – removes system junk (`.DS_Store`, `._` files, Thumbs.db…). Audio files are never touched.
- **Rename** – tidy, consistent file and folder names, with a preview first.

**Health**
- **Check** – what needs fixing in your library and how much space you can free.
- **Duplicates and broken files** – finds them and can move them to a quarantine folder.

**Quick start** runs all three with your preset. Presets can be saved, the app is in Italian and English, with a dark and a light theme.

**Your originals are safe:** by default results go into a new folder next to the original. Changing files in place always asks first.

## Download

Get the latest version from **[Releases](../../releases)**.

| | Requirements |
|---|---|
| **Mac** | macOS 13.5 or later, Intel or Apple Silicon |
| **Windows** | Windows 10 or 11 |

### First launch
- On first launch the app downloads its tools (ffmpeg, SoX, mutagen). An internet connection is needed once.
- **Mac:** if Homebrew is not installed, the app installs it and macOS asks for your password (admin user). It can take 10–20 minutes. The password is not stored.
- **Mac:** the app is not signed. The first time, open it with right-click → **Open**, or go to System Settings → Privacy & Security → **Open Anyway**.
- **Windows:** if SmartScreen appears, click **More info → Run anyway**.
- **Antivirus:** a few engines may flag the app with generic or AI-based detections (common for apps built with PyInstaller or that download tools on first launch). These are false positives: the source code is public. See the VirusTotal links in [Releases](../../releases).

## Support

FonoCleaner is free and always will be. If it saves you time, you can buy me a coffee:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/essereneutro)

## Privacy

Everything happens on your computer. FonoCleaner collects no data and goes online only to download its tools on first launch.

## Build from source

- **Mac:** open `FonoCleaner 1.0/Progetto Xcode/FonoCleaner.xcodeproj` in Xcode, then Product → Archive. See `FonoCleaner 1.0/COME COMPILARE.txt`.
- **Windows:** run `FonoCleaner 1.0 Windows/compila.bat` (needs Python 3). See `LEGGIMI_PRIMA.txt`.

## License

FonoCleaner is free software under the **GNU GPL v3.0** – see [LICENSE](LICENSE).
It uses [FFmpeg](https://ffmpeg.org) (LGPL/GPL), [SoX](https://sourceforge.net/projects/sox/) (GPL) and [mutagen](https://github.com/quodlibet/mutagen) (GPL), each under its own license.

Provided as is, without warranty. Back up your files before changing the originals.

---

## In italiano

**Suono**: normalizzazione del loudness (LUFS) senza compressione, con tetto true peak; ricampionamento da 96/192 kHz a 48 o 44.1 kHz con SoX e conversione tra WAV, AIFF, FLAC e ALAC, tag e copertine compresi.
**Ordine**: pulizia dei file di sistema inutili e rinomina ordinata, con anteprima.
**Salute**: controllo della libreria, doppioni e file rotti.
**Avvio veloce**: fa tutto col tuo preset. Italiano e inglese, tema scuro e chiaro.

Gli originali restano intatti: i risultati vanno in una nuova cartella accanto, e prima di modificare i file sul posto l'app chiede sempre conferma.

**Scarica** l'ultima versione da **[Releases](../../releases)**.
Al primo avvio l'app scarica i suoi strumenti (serve internet una volta). Su Mac, se manca Homebrew, lo installa e macOS chiede la password. L'app non è firmata: la prima volta aprila con clic destro → **Apri** (Mac) o **Ulteriori informazioni → Esegui comunque** (Windows).
Alcuni antivirus possono segnalare l'app con rilevamenti generici: sono falsi positivi, il codice è pubblico (link VirusTotal nelle [Releases](../../releases)).

Tutto avviene sul tuo computer: FonoCleaner non raccoglie dati.

FonoCleaner è gratis e lo resterà. Se ti è utile, puoi offrirmi un caffè su [Ko-fi](https://ko-fi.com/essereneutro).
