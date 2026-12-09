import Foundation
import SwiftUI
import AppKit
import Combine

/// Stato globale dell'app, osservabile dalla GUI.
@MainActor
final class AppModel: ObservableObject {
    // --- lingua interfaccia (IT/EN, cambio in tempo reale) ---
    enum Lang: String { case it, en }
    @Published var lang: Lang = .it
    /// Tema chiaro o scuro (ricordato tra un avvio e l'altro).
    @Published var temaChiaro: Bool = Tema.chiaro {
        didSet {
            Tema.chiaro = temaChiaro
            UserDefaults.standard.set(temaChiaro, forKey: "tema.chiaro")
        }
    }
    /// Traduzione: L("chiave") restituisce la stringa nella lingua attiva.
    func L(_ key: String) -> String {
        let d = Strings.table[key]
        return (lang == .en ? d?.en : d?.it) ?? d?.it ?? key
    }

    // --- navigazione nuova struttura (home + pannelli) ---
    enum Schermata { case home, suono, ordine, salute, avvioVeloce }
    @Published var schermata: Schermata = .home

    // quale operazione ha prodotto il log attuale: così il progresso/log appare
    // subito sotto il blocco appena usato, non in fondo alla pagina.
    enum OpAttiva { case nessuna, ricampiona, normalizza, pulizia, rinomina, doppioni, rotti, avvio, controllo, salute }
    @Published var opAttiva: OpAttiva = .nessuna

    // blocco selezionato nella home (frecce ↑/↓ da tastiera)
    @Published var homeSel: Int = 0

    // --- scheda attiva (compat. interna, non più mostrata come tab bar) ---
    enum Tab { case normalizza, ricampiona, rinomina, pulizia }
    @Published var tab: Tab = .pulizia   // primo passo del flusso consigliato

    // --- PRESET ---
    @Published var presets: [Preset] = []
    @Published var presetAttivoID: UUID? = nil
    @Published var presetModificato: Bool = false
    let presetStore = PresetStore()

    // --- SALUTE: parametri e risultati ---
    @Published var salDoppioni: Bool = true
    @Published var salRotti: Bool = true
    @Published var salRottiCancella: Bool = false
    @Published var coppieDoppioni: [(a: String, b: String, sim: Int)] = []
    @Published var rottiTrovati: [String] = []

    // --- Avvio veloce: riepilogo, conferma ed esecuzione ---
    @Published var avvioAnteprima: Bool = false   // finestra di conferma aperta
    @Published var avvioCalcolo: Bool = false     // sto preparando il riepilogo
    @Published var avvioSuCopia: Bool = true      // lavora su una copia (consigliato)
    @Published var avvioInCorso: Bool = false     // la sequenza sta girando
    @Published var avvioAnnullato: Bool = false   // l'utente ha premuto Interrompi
    @Published var avvioFileAudio: Int = 0
    @Published var avvioFileServizio: Int = 0
    @Published var avvioRinomine: Int = 0
    @Published var avvioByte: Int64 = 0           // peso della cartella (per la copia)
    @Published var avvioLiberi: Int64 = 0         // spazio libero sul disco
    var avvioSpazioOK: Bool { avvioLiberi == 0 || avvioByte < avvioLiberi }
    let previewRunner = ScriptRunner()

    // --- pulizia ---
    @Published var pulDotUnderscore = true     // file ._*
    @Published var pulDsStore = true           // file .DS_Store
    @Published var pulNonAudio = false         // tutto ciò che non è audio
    @Published var pulCustom = false           // estensioni personalizzate
    @Published var pulExt: String = ""         // es. "mp3 txt jpg"
    @Published var pulCancella = false         // false = quarantena, true = cancella
    @Published var pulBloccate: [String] = []  // estensioni audio bloccate (avviso)

    // --- rinomina: operazioni della catena (spuntabili) ---
    @Published var renSpeciali   = true
    @Published var renBackslash  = true
    @Published var renUnderscore = true
    @Published var renMarcatori  = false   // personale: off di default, spuntabile
    @Published var renVirgola    = false   // personale: off di default, spuntabile
    @Published var renSpazi      = true
    @Published var renCapCartelle = false  // personale: off di default, spuntabile
    @Published var renCapFile     = false  // personale: off di default, spuntabile
    // report / strumenti singoli selezionati (lista di chiavi op)

    // --- ambiente ---
    @Published var ffmpegPath: String = ""
    @Published var ffprobePath: String = ""
    @Published var soxPath: String = ""
    @Published var pyPath: String = ""
    @Published var envReady: Bool = false          // ffmpeg pronto (normalizza)
    @Published var resampleReady: Bool = false     // sox + mutagen pronti (ricampiona)
    @Published var bootstrapRunning: Bool = false
    @Published var bootstrapStatus: String = "Non ancora verificato."

    // --- cartella scelta ---
    @Published var folder: URL? = nil {
        didSet { if folder != oldValue { ctrl = nil } }   // risultati del Controllo non più validi
    }

    // --- parametri Converti (ex Ricampiona) ---
    @Published var convFormato: String = "same"    // same | flac | aiff | wav | alac
    @Published var convBits: Int = 0               // 0 = uguale, 24, 16
    @Published var convFlacLivello: Int = 5        // compressione FLAC 0…8 (5 = equilibrio)
    @Published var resampleTarget: Int = 48000     // 0 = uguale, 48000, 44100
    @Published var resampleInplace: Bool = false
    @Published var resampleJobs: Double = 3         // consigliato 3 (I/O pesante)

    // --- parametri (con valori di default collaudati) ---
    @Published var targetLUFS: Double = -16.0     // consigliato -16
    @Published var ceiling: Double = -1.0         // consigliato -1.0 dBTP
    @Published var lrEnabled: Bool = false        // correzione L/R: spenta di default
    @Published var lrThreshold: Double = 1.5      // consigliato 1.5 dB
    // processi paralleli: default calcolato dai core del Mac (vedi init)
    @Published var jobs: Double = 6
    @Published var ctlJobs: Double = 4               // Salute › file rotti: file ascoltati insieme
    // estensioni audio: costante interna (usata da verify / non-audio), non più in GUI
    let formati: String = "wav aif aiff flac m4a"
    @Published var inplace: Bool = false          // true = sovrascrivi originali (NO -NORM)
    @Published var normSaltaGia: Bool = true      // salta i brani già normalizzati (marcatore)

    // numero di core "attivi" del Mac, per consigliare i processi paralleli
    let coreCount: Int = ProcessInfo.processInfo.activeProcessorCount

    init() {
        // default sensato: ~metà dei core (la normalizzazione è I/O + CPU),
        // tra 2 e 8. Su disco esterno l'utente può abbassarlo.
        let consigliato = max(2, min(8, coreCount / 2))
        jobs = Double(consigliato)
        resampleJobs = Double(max(2, min(6, coreCount / 2)))
        ctlJobs = Double(consigliato)
    }

    // --- stato elaborazione ---
    @Published var running: Bool = false
    @Published var isDryRun: Bool = false
    @Published var progress: Double = 0      // 0..1
    @Published var doneCount: Int = 0
    @Published var totalCount: Int = 0
    @Published var log: [String] = []
    @Published var fails: [String] = []
    @Published var finished: Bool = false
    @Published var doneOK: Int = 0
    @Published var doneFAIL: Int = 0

    // --- conteggi live per categoria ---
    @Published var cAlzati: Int = 0
    @Published var cAbbassati: Int = 0
    @Published var cCopiati: Int = 0
    @Published var cLr: Int = 0
    @Published var cSaltati: Int = 0
    @Published var cGia: Int = 0                  // già normalizzati (marcatore)

    // --- stima tempo ---
    @Published var etaText: String = ""
    private var startTime: Date? = nil
    private var stima = StimaTempo()

    // --- pausa / stop (via file-segnale nella cartella di controllo) ---
    @Published var paused: Bool = false
    private var controlDir: URL? = nil

    // --- verifica / spazio ---
    @Published var spaceWarning: String? = nil
    @Published var nonAudio: [String] = []
    @Published var verifyResult: String? = nil

    // --- Controllo libreria (stile CleanMyMac) ---
    @Published var ctrl: ControlloDati? = nil       // ultimo risultato
    @Published var ctrlInCorso: Bool = false
    @Published var ctrlFase: String = ""
    @Published var ctrlProgress: Double = 0
    /// spazio della barra del Controllo per ogni fase (vedi calcolaFasi)
    var ctrlFasi: [String: (Double, Double)] = [:]
    @Published var ctrlLoudness: Bool = false      // controlli lenti, a scelta
    @Published var ctrlRotti: Bool = false
    @Published var ctrlDoppioni: Bool = false
    @Published var ctrlMono: Bool = false          // falso stereo (canali identici)
    @Published var traktorTrovati: Int? = nil      // Riparazioni: WAV con dati Traktor (nil = non cercati)
    @Published var traktorInCorso: Bool = false
    @Published var ripInCorso: Bool = false            // Riparazioni: ripara file rotti in corso
    @Published var ripEsito: String? = nil             // ultimo esito della riparazione
    // voci veloci del Controllo: di base accese, si possono spegnere (salvate nel preset)
    @Published var ctlServizio: Bool = false
    @Published var ctlDaw: Bool = false
    @Published var ctlVuote: Bool = true
    @Published var ctlNonAudio: Bool = false
    @Published var ctlNomi: Bool = false
    @Published var ctlLunghi: Bool = true
    @Published var ctlDaNorm: Bool = false
    @Published var ctlLossy: Bool = true
    var ctrlAnnullato: Bool = false
    /// Voci del Controllo che l'utente ha scelto di ignorare (restano tra un avvio e l'altro).
    @Published var ctrlIgnorati: Set<String> = Set(UserDefaults.standard.stringArray(forKey: "ctl.ignorati") ?? []) {
        didSet { UserDefaults.standard.set(Array(ctrlIgnorati).sorted(), forKey: "ctl.ignorati") }
    }
    let controlloRunner = ScriptRunner()

    private let bootRunner = ScriptRunner()
    private let engineRunner = ScriptRunner()
    private let toolRunner = ScriptRunner()
    let healthRunner = ScriptRunner()
    /// Operazioni di Salute (Togli, Elimina, Correggi, Riparazioni…)
    let saluteRunner = ScriptRunner()
    @Published var cRiparati: Int = 0
    @Published var cQuar: Int = 0

    var outputFolderURL: URL? {
        guard let f = folder else { return nil }
        return URL(fileURLWithPath: f.path + "-NORM")
    }

    func addLog(_ s: String) {
        log.append(s)
        if log.count > 5000 { log.removeFirst(log.count - 5000) }
    }

    // MARK: - Bootstrap ambiente (Homebrew + ffmpeg)
    func checkEnvironment() {
        guard let script = ScriptRunner.bundledScript("bootstrap") else {
            bootstrapStatus = "Script bootstrap non trovato nel bundle."
            return
        }
        bootstrapRunning = true
        bootstrapStatus = "Verifica in corso..."
        bootRunner.run(script: script, args: [], onLine: { [weak self] line in
            guard let self else { return }
            if line.hasPrefix("STATUS ") {
                self.bootstrapStatus = String(line.dropFirst(7))
            } else if line.hasPrefix("FFMPEG ") {
                self.ffmpegPath = String(line.dropFirst(7))
            } else if line.hasPrefix("FFPROBE ") {
                self.ffprobePath = String(line.dropFirst(8))
            } else if line.hasPrefix("SOX ") {
                self.soxPath = String(line.dropFirst(4))
            } else if line.hasPrefix("PY ") {
                self.pyPath = String(line.dropFirst(3))
            } else if line == "NEED_NET" {
                self.bootstrapStatus = "Serve una connessione a internet per installare i componenti."
            } else if line == "OK" {
                self.envReady = !self.ffmpegPath.isEmpty && !self.ffprobePath.isEmpty
                self.resampleReady = !self.soxPath.isEmpty && !self.pyPath.isEmpty
                self.bootstrapStatus = "Pronto."
            } else if line.hasPrefix("ERR ") {
                self.bootstrapStatus = String(line.dropFirst(4))
            }
        }, onEnd: { [weak self] _ in
            self?.bootstrapRunning = false
        })
    }

    // MARK: - Controllo spazio prima di partire
    func checkSpace(completion: @escaping () -> Void) {
        guard let f = folder, let script = ScriptRunner.bundledScript("tools") else { completion(); return }
        spaceWarning = nil
        var availKB: Double = 0
        var srcKB: Double = 0
        toolRunner.run(script: script, args: ["space", f.path], onLine: { line in
            if line.hasPrefix("AVAIL_KB ") { availKB = Double(line.dropFirst(9)) ?? 0 }
            if line.hasPrefix("SRC_KB ")  { srcKB  = Double(line.dropFirst(7)) ?? 0 }
        }, onEnd: { [weak self] _ in
            guard let self else { return }
            // serve spazio almeno pari alla sorgente (i duplicati -NORM)
            if availKB < srcKB {
                let gbAvail = availKB/1024/1024
                let gbSrc = srcKB/1024/1024
                self.spaceWarning = String(format: "Spazio insufficiente: servono ~%.1f GB ma ce ne sono %.1f GB liberi.", gbSrc, gbAvail)
            }
            completion()
        })
    }

    // MARK: - Normalizzazione (o dry-run)
    func start(dryRun: Bool) {
        guard let f = folder, let script = ScriptRunner.bundledScript("engine") else { return }
        guard envReady, !ffmpegPath.isEmpty else {
            addLog("Ambiente non pronto: verifica ffmpeg.")
            return
        }
        running = true
        isDryRun = dryRun
        finished = false
        paused = false
        progress = 0; doneCount = 0; totalCount = 0
        cAlzati = 0; cAbbassati = 0; cCopiati = 0; cLr = 0; cSaltati = 0; cGia = 0
        doneOK = 0; doneFAIL = 0
        etaText = ""
        startTime = Date()
        stima = StimaTempo()
        if !avvioInCorso { log.removeAll(); fails.removeAll() }
        opAttiva = .normalizza
        addLog(dryRun ? "— Anteprima (dry-run) —" : "— Normalizzazione —")

        // cartella di controllo per pausa/stop (pulita a ogni avvio)
        let ctrl = FileManager.default.temporaryDirectory
            .appendingPathComponent("fonocleaner_ctrl_\(UUID().uuidString)")
        try? FileManager.default.createDirectory(at: ctrl, withIntermediateDirectories: true)
        controlDir = ctrl

        var args = ["--dir", f.path,
                    "--target", String(format: "%.1f", targetLUFS),
                    "--ceiling", String(format: "%.1f", ceiling),
                    "--lr-mode", lrEnabled ? "correggi" : "off",
                    "--lr-soglia", String(format: "%.1f", lrThreshold),
                    "--jobs", String(Int(jobs)),
                    "--formati", formati,
                    "--control", ctrl.path,
                    "--inplace", inplace ? "1" : "0",
                    "--salta-gia", normSaltaGia ? "1" : "0",
                    "--ffmpeg", ffmpegPath,
                    "--ffprobe", ffprobePath]
        // python con mutagen: il motore lo usa per ricopiare tag e copertine
        if !pyPath.isEmpty { args += ["--python", pyPath] }
        if dryRun { args.append("--dry-run") }

        engineRunner.run(script: script, args: args, onLine: { [weak self] line in
            guard let self else { return }
            if line.hasPrefix("TOTAL ") {
                self.totalCount = Int(line.dropFirst(6)) ?? 0
            } else if line.hasPrefix("GIA ") {
                if let n = Int(line.dropFirst(4)), n > 0 {
                    self.addLog(String(format: self.L("log.gia"), n, String(format: "%.1f", self.targetLUFS)))
                }
            } else if line.hasPrefix("PROGRESS ") {
                // "PROGRESS <fatti> <totali> <categoria>"
                let parts = line.dropFirst(9).split(separator: " ")
                if parts.count >= 2, let n = Int(parts[0]), let t = Int(parts[1]), t > 0 {
                    self.doneCount = n
                    self.progress = Double(n)/Double(t)
                    // contatore live per categoria
                    if parts.count >= 3 {
                        switch parts[2] {
                        case "alzato":    self.cAlzati += 1
                        case "abbassato": self.cAbbassati += 1
                        case "copiato":   self.cCopiati += 1
                        case "lr":        self.cLr += 1
                        case "saltato":   self.cSaltati += 1
                        case "gia":       self.cGia += 1
                        default: break
                        }
                    }
                    // stima del tempo rimanente sul ritmo dei file elaborati davvero
                    self.stima.passo(parts.count >= 3 ? String(parts[2]) : nil)
                    let resto = self.stima.secondi(fatti: n, totali: t)
                    self.etaText = resto > 0 ? AppModel.formatETA(resto) : ""
                }
            } else if line.hasPrefix("DRY ") {
                self.addLog(String(line.dropFirst(4)))
            } else if line.hasPrefix("FAIL ") {
                let msg = String(line.dropFirst(5))
                self.fails.append(msg)
                self.addLog("FAIL: " + msg)
            } else if line.hasPrefix("SUMMARY ") {
                // "SUMMARY alzati=.. abbassati=.. copiati=.. lr=.. saltati=.."
                for tok in line.dropFirst(8).split(separator: " ") {
                    let kv = tok.split(separator: "=")
                    guard kv.count == 2, let v = Int(kv[1]) else { continue }
                    switch kv[0] {
                    case "alzati":    self.cAlzati = v
                    case "abbassati": self.cAbbassati = v
                    case "copiati":   self.cCopiati = v
                    case "lr":        self.cLr = v
                    case "saltati":   self.cSaltati = v
                    case "gia":       self.cGia = v
                    default: break
                    }
                }
            } else if line.hasPrefix("DONE") {
                // "DONE <ok> <fail>" — conteggi finali affidabili
                let parts = line.split(separator: " ")
                if parts.count >= 3, let fc = Int(parts[2]) {
                    self.doneOK = Int(parts[1]) ?? 0
                    self.doneFAIL = fc
                }
            } else if line.hasPrefix("ERR ") {
                self.addLog("Errore: " + String(line.dropFirst(4)))
            }
            // righe OK/SKIP del run reale: ignorate (sarebbero migliaia nel log)
        }, onEnd: { [weak self] _ in
            guard let self else { return }
            self.running = false
            self.paused = false
            self.finished = true
            self.progress = 1
            self.etaText = ""
            // pulizia cartella di controllo
            if let c = self.controlDir { try? FileManager.default.removeItem(at: c) }
            self.controlDir = nil
            if dryRun {
                self.addLog("Anteprima completata.")
            } else {
                let dove = self.inplace ? "originali sovrascritti in \(f.lastPathComponent)"
                                        : "Output in \(f.lastPathComponent)-NORM"
                self.addLog("Completato. \(self.doneOK) elaborati, \(self.doneFAIL) falliti. \(dove)")
                var dett: [String] = []
                if self.cAlzati > 0    { dett.append("\(self.cAlzati) alzati") }
                if self.cAbbassati > 0 { dett.append("\(self.cAbbassati) abbassati") }
                if self.cCopiati > 0   { dett.append("\(self.cCopiati) invariati") }
                if self.cLr > 0        { dett.append("\(self.cLr) solo L/R") }
                if self.cSaltati > 0   { dett.append("\(self.cSaltati) saltati (già fatti)") }
                if self.cGia > 0       { dett.append("\(self.cGia) \(self.L("cnt.gia"))") }
                if !dett.isEmpty { self.addLog("Dettaglio: " + dett.joined(separator: ", ")) }
            }
        })
    }

    // MARK: - Converti (formato / frequenza / bit) — assorbe il vecchio Ricampiona
    /// Suffisso della cartella di uscita, uguale a quello del motore (convert.py).
    var convSuffisso: String {
        var parti: [String] = []
        switch convFormato {
        case "flac": parti.append("FLAC")
        case "aiff": parti.append("AIFF")
        case "wav":  parti.append("WAV")
        case "alac": parti.append("ALAC")
        default: break
        }
        if resampleTarget == 48000 { parti.append("48k") }
        if resampleTarget == 44100 { parti.append("441k") }
        if convBits > 0 { parti.append("\(convBits)bit") }
        return parti.joined(separator: "-")
    }

    /// true se le impostazioni di Converti chiedono almeno un cambiamento.
    var convHaQualcosa: Bool { !convSuffisso.isEmpty }

    func startResample(dryRun: Bool) {
        guard let f = folder,
              let script = ScriptRunner.bundledResource("convert", ext: "py") else {
            addLog("Script Converti non trovato.")
            return
        }
        guard resampleReady, envReady, !soxPath.isEmpty, !pyPath.isEmpty else {
            addLog("Ambiente non pronto: servono ffmpeg, sox e mutagen.")
            return
        }
        // niente da cambiare: non parto (l'Avvio veloce passa alla fase dopo)
        guard convHaQualcosa else {
            addLog(L("cv.niente"))
            return
        }
        running = true
        isDryRun = dryRun
        finished = false
        paused = false
        progress = 0; doneCount = 0; totalCount = 0
        cAlzati = 0; cAbbassati = 0; cCopiati = 0; cLr = 0; cSaltati = 0; cGia = 0
        doneOK = 0; doneFAIL = 0
        etaText = ""
        startTime = Date()
        stima = StimaTempo()
        if !avvioInCorso { log.removeAll(); fails.removeAll() }
        opAttiva = .ricampiona
        addLog(dryRun ? "— \(L("cv.anteprima")) —" : "— \(L("rs.resample")) → \(convSuffisso) —")

        let ctrl = FileManager.default.temporaryDirectory
            .appendingPathComponent("fonocleaner_ctrl_\(UUID().uuidString)")
        try? FileManager.default.createDirectory(at: ctrl, withIntermediateDirectories: true)
        controlDir = ctrl

        var args = [script,
                    "--dir", f.path,
                    "--format", convFormato,
                    "--rate", String(resampleTarget),
                    "--bits", String(convBits),
                    "--inplace", resampleInplace ? "1" : "0",
                    // cambiando formato la cartella di uscita deve essere completa;
                    // se cambia solo la frequenza scrivo solo i file convertiti (come prima)
                    "--copy-unchanged", convFormato == "same" ? "0" : "1",
                    "--flac-level", String(convFlacLivello),
                    "--jobs", String(Int(resampleJobs)),
                    "--control", ctrl.path,
                    "--sox", soxPath,
                    "--ffmpeg", ffmpegPath]
        if dryRun { args.append("--dry-run") }

        engineRunner.runCommand(executable: pyPath, args: args, onLine: { [weak self] line in
            guard let self else { return }
            if line.hasPrefix("TOTAL ") {
                self.totalCount = Int(line.dropFirst(6)) ?? 0
            } else if line.hasPrefix("PROGRESS ") {
                let parts = line.dropFirst(9).split(separator: " ")
                if parts.count >= 2, let n = Int(parts[0]), let t = Int(parts[1]), t > 0 {
                    self.doneCount = n
                    self.progress = Double(n)/Double(t)
                    if parts.count >= 3 {
                        switch parts[2] {
                        case "convertito": self.cAlzati += 1   // contatore principale
                        case "copiato":    self.cCopiati += 1
                        case "saltato":    self.cSaltati += 1
                        default: break
                        }
                    }
                    // stima del tempo rimanente sul ritmo dei file elaborati davvero
                    self.stima.passo(parts.count >= 3 ? String(parts[2]) : nil)
                    let resto = self.stima.secondi(fatti: n, totali: t)
                    self.etaText = resto > 0 ? AppModel.formatETA(resto) : ""
                }
            } else if line.hasPrefix("DRY ") {
                self.addLog(String(line.dropFirst(4)))
            } else if line.hasPrefix("SKIP lossy ") {
                self.addLog(self.L("cv.lossy") + " " + String(line.dropFirst(11)))
            } else if line.hasPrefix("FAIL ") {
                let msg = String(line.dropFirst(5))
                self.fails.append(msg)
                self.addLog("FAIL: " + msg)
            } else if line.hasPrefix("SUMMARY ") {
                for tok in line.dropFirst(8).split(separator: " ") {
                    let kv = tok.split(separator: "=")
                    guard kv.count == 2, let v = Int(kv[1]) else { continue }
                    switch kv[0] {
                    case "conv":    self.cAlzati = v
                    case "copiati": self.cCopiati = v
                    case "saltati": self.cSaltati = v
                    default: break
                    }
                }
            } else if line.hasPrefix("DONE") {
                let parts = line.split(separator: " ")
                if parts.count >= 3, let fc = Int(parts[2]) {
                    self.doneOK = Int(parts[1]) ?? 0
                    self.doneFAIL = fc
                }
            } else if line.hasPrefix("ERR ") {
                self.addLog("Errore: " + String(line.dropFirst(4)))
            }
        }, onEnd: { [weak self] _ in
            guard let self else { return }
            self.running = false
            self.paused = false
            self.finished = true
            self.progress = 1
            self.etaText = ""
            if let c = self.controlDir { try? FileManager.default.removeItem(at: c) }
            self.controlDir = nil
            if dryRun {
                self.addLog(self.L("cv.anteprima.ok") + " \(self.cAlzati)")
            } else {
                let dove = self.resampleInplace ? "\(self.L("cv.dove.orig")) \(f.lastPathComponent)"
                                                : "\(self.L("cv.dove.out")) \(f.lastPathComponent)-\(self.convSuffisso)"
                self.addLog("\(self.L("cv.fatto")) \(self.cAlzati) · \(self.L("log.errors")): \(self.doneFAIL). \(dove)")
                if self.cCopiati > 0 { self.addLog("\(self.L("cnt.unchanged")): \(self.cCopiati)") }
                if self.cSaltati > 0 { self.addLog("\(self.L("cnt.skipped")): \(self.cSaltati)") }
            }
        })
    }

    // costruisce la lista di operazioni (ordine consigliato) per rename.sh
    func renameOps() -> [String] {
        var ops: [String] = []
        if renSpeciali    { ops.append("speciali") }
        if renBackslash   { ops.append("backslash") }
        if renUnderscore  { ops.append("underscore") }
        if renMarcatori   { ops.append("marcatori") }
        if renVirgola     { ops.append("virgola") }
        if renSpazi       { ops.append("spazi") }
        if renCapCartelle { ops.append("capcartelle") }
        if renCapFile     { ops.append("capfile") }
        return ops
    }

    /// Motore di rinomina: rename.py (veloce, con avanzamento) se c'è Python,
    /// altrimenti rename.sh. Restituisce eseguibile + argomenti iniziali.
    func renameEngine() -> (exe: String, pre: [String])? {
        if !pyPath.isEmpty, let py = ScriptRunner.bundledResource("rename", ext: "py") {
            return (pyPath, [py])
        }
        if let sh = ScriptRunner.bundledScript("rename") { return ("/bin/bash", [sh]) }
        return nil
    }

    // MARK: - Rinomina
    func startRename(dryRun: Bool, onlyOps: [String]? = nil) {
        guard let f = folder, let eng = renameEngine() else {
            addLog("Script di rinomina non trovato.")
            return
        }
        let ops = onlyOps ?? renameOps()
        guard !ops.isEmpty else {
            addLog("Nessuna operazione selezionata.")
            return
        }
        running = true
        isDryRun = dryRun
        finished = false
        paused = false
        progress = 0; doneCount = 0; totalCount = 0
        cAlzati = 0; cAbbassati = 0; cCopiati = 0; cLr = 0; cSaltati = 0; cGia = 0
        doneOK = 0; doneFAIL = 0
        etaText = ""
        startTime = Date()
        if !avvioInCorso { log.removeAll(); fails.removeAll() }
        opAttiva = .rinomina
        addLog(dryRun ? "— Anteprima rinomina —" : "— Rinomina —")

        var args = ["--dir", f.path, "--ops", ops.joined(separator: " ")]
        if dryRun { args.append("--dry-run") }

        engineRunner.runCommand(executable: eng.exe, args: eng.pre + args, onLine: { [weak self] line in
            guard let self else { return }
            if line.hasPrefix("REN ") {
                self.addLog(String(line.dropFirst(4)))
                self.cAlzati += 1
            } else if line.hasPrefix("TOTAL ") {
                self.totalCount = Int(line.dropFirst(6)) ?? 0
            } else if line.hasPrefix("PROGRESS ") {
                let parts = line.dropFirst(9).split(separator: " ")
                if parts.count >= 2, let n = Int(parts[0]), let t = Int(parts[1]), t > 0 {
                    self.doneCount = n
                    self.progress = Double(n)/Double(t)
                }
            } else if line.hasPrefix("REPORT ") {
                self.addLog(String(line.dropFirst(7)))
            } else if line.hasPrefix("SKIP ") {
                self.addLog("saltato: " + String(line.dropFirst(5)))
            } else if line.hasPrefix("FAIL ") {
                let msg = String(line.dropFirst(5))
                self.fails.append(msg)
                self.addLog("FAIL: " + msg)
            } else if line.hasPrefix("DONE") {
                let parts = line.split(separator: " ")
                if parts.count >= 3, let fc = Int(parts[2]) {
                    self.doneOK = Int(parts[1]) ?? 0
                    self.doneFAIL = fc
                }
            } else if line.hasPrefix("ERR ") {
                self.addLog("Errore: " + String(line.dropFirst(4)))
            }
        }, onEnd: { [weak self] _ in
            guard let self else { return }
            self.running = false
            self.paused = false
            self.finished = true
            self.progress = 1
            self.etaText = ""
            if dryRun {
                self.addLog("Anteprima completata. \(self.cAlzati) rinomine previste.")
            } else {
                self.addLog("Completato. \(self.doneOK) rinominati, \(self.doneFAIL) falliti.")
            }
        })
    }

    // MARK: - Pulizia (o anteprima)
    /// Motore di pulizia: cleanup.py (avanzamento per cartelle, come Windows);
    /// cleanup.sh solo se Python non c'è.
    func cleanupEngine() -> (exe: String, pre: [String])? {
        if !pyPath.isEmpty, let py = ScriptRunner.bundledResource("cleanup", ext: "py") {
            return (pyPath, [py])
        }
        if let sh = ScriptRunner.bundledScript("cleanup") { return ("/bin/bash", [sh]) }
        return nil
    }

    func startCleanup(dryRun: Bool) {
        guard let f = folder, let eng = cleanupEngine() else {
            addLog("Script di pulizia non trovato.")
            return
        }
        var tipi: [String] = []
        if pulDotUnderscore { tipi.append("dotunderscore") }
        if pulDsStore       { tipi.append("dsstore") }
        if pulNonAudio      { tipi.append("nonaudio") }
        if pulCustom        { tipi.append("custom") }
        guard !tipi.isEmpty else { addLog("Nessun tipo selezionato."); return }

        running = true
        isDryRun = dryRun
        finished = false
        paused = false
        progress = 0; doneCount = 0; totalCount = 0
        cAlzati = 0; cAbbassati = 0; cCopiati = 0; cLr = 0; cSaltati = 0; cGia = 0
        doneOK = 0; doneFAIL = 0
        pulBloccate = []
        etaText = ""
        if !avvioInCorso { log.removeAll(); fails.removeAll() }
        let modo = pulCancella ? "cancellazione" : "quarantena"
        opAttiva = .pulizia
        addLog(dryRun ? "— Anteprima pulizia —" : "— Pulizia (\(modo)) —")

        var args = ["--dir", f.path,
                    "--mode", pulCancella ? "cancella" : "quarantena",
                    "--tipi", tipi.joined(separator: " ")]
        if pulCustom { args.append("--ext"); args.append(pulExt) }
        if dryRun { args.append("--dry-run") }

        engineRunner.runCommand(executable: eng.exe, args: eng.pre + args, onLine: { [weak self] line in
            guard let self else { return }
            if line.hasPrefix("TOTAL ") {
                self.totalCount = Int(line.dropFirst(6)) ?? 0
            } else if line.hasPrefix("BLOCK ") {
                let e = String(line.dropFirst(6))
                self.pulBloccate.append(e)
                self.addLog("estensione audio bloccata: ." + e)
            } else if line.hasPrefix("HIT ") {
                // "HIT <tipo> <percorso>"
                let resto = String(line.dropFirst(4))
                self.addLog(resto)
            } else if line.hasPrefix("PROGRESS ") {
                let parts = line.dropFirst(9).split(separator: " ")
                if parts.count >= 2, let n = Int(parts[0]), let t = Int(parts[1]), t > 0 {
                    self.doneCount = n
                    self.progress = Double(n)/Double(t)
                }
            } else if line.hasPrefix("FAIL ") {
                let msg = String(line.dropFirst(5))
                self.fails.append(msg)
                self.addLog("FAIL: " + msg)
            } else if line.hasPrefix("DONE") {
                let parts = line.split(separator: " ")
                if parts.count >= 3, let fc = Int(parts[2]) {
                    self.doneOK = Int(parts[1]) ?? 0
                    self.doneFAIL = fc
                }
            } else if line.hasPrefix("ERR ") {
                self.addLog("Errore: " + String(line.dropFirst(4)))
            }
        }, onEnd: { [weak self] _ in
            guard let self else { return }
            self.running = false
            self.finished = true
            self.progress = 1
            if dryRun {
                self.addLog("Anteprima completata. \(self.totalCount) file interessati.")
            } else {
                let verbo = self.pulCancella ? "cancellati" : "spostati in quarantena"
                self.addLog("Completato. \(self.doneOK) file \(verbo), \(self.doneFAIL) falliti.")
            }
            if !self.pulBloccate.isEmpty {
                self.addLog("Protette (non toccate): " + self.pulBloccate.map { "." + $0 }.joined(separator: " "))
            }
        })
    }

    func cancel() {
        // segnale STOP: i worker già avviati finiscono il file in corso, poi si fermano
        if let c = controlDir {
            FileManager.default.createFile(atPath: c.appendingPathComponent("STOP").path, contents: nil)
        }
        // dopo un attimo forzo comunque la chiusura del processo padre
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { [weak self] in
            self?.engineRunner.cancel()
        }
        addLog("Interruzione in corso… (i file già iniziati vengono completati)")
    }

    // stop diretto per rinomina e pulizia (non usano la control dir):
    // termina il processo. Le operazioni già completate restano fatte.
    func stopNow() {
        engineRunner.cancel()
        addLog("Interrotto dall'utente.")
    }

    func togglePause() {
        guard running, let c = controlDir else { return }
        let pausePath = c.appendingPathComponent("PAUSE").path
        if paused {
            try? FileManager.default.removeItem(atPath: pausePath)
            paused = false
            addLog("Ripreso.")
        } else {
            FileManager.default.createFile(atPath: pausePath, contents: nil)
            paused = true
            addLog("In pausa.")
        }
    }

    func openOutputInFinder() {
        // in modalità sovrascrivi apro la cartella originale; altrimenti la -NORM
        let target: URL? = inplace ? folder : outputFolderURL
        guard let t = target, FileManager.default.fileExists(atPath: t.path) else {
            addLog(inplace ? "Cartella non trovata." : "La cartella -NORM non esiste ancora.")
            return
        }
        NSWorkspace.shared.open(t)
    }

    // MARK: - Strumenti
    func runQuarantine() {
        guard let f = folder, let script = ScriptRunner.bundledScript("tools") else { return }
        addLog("Quarantena file ._ ...")
        var moved = 0
        toolRunner.run(script: script, args: ["quarantine", f.path], onLine: { [weak self] line in
            if line.hasPrefix("MOVED ") { moved += 1 }
            if line.hasPrefix("QDONE ") { self?.addLog("Quarantena: \(moved) file spostati.") }
        }, onEnd: { _ in })
    }

    func runNonAudio() {
        guard let f = folder, let script = ScriptRunner.bundledScript("tools") else { return }
        nonAudio.removeAll()
        toolRunner.run(script: script, args: ["nonaudio", f.path, formati], onLine: { [weak self] line in
            if line.hasPrefix("NONAUDIO ") { self?.nonAudio.append(String(line.dropFirst(9))) }
        }, onEnd: { [weak self] _ in
            self?.addLog("File non-audio trovati: \(self?.nonAudio.count ?? 0)")
        })
    }

    func runVerify() {
        guard let f = folder, let out = outputFolderURL,
              let script = ScriptRunner.bundledScript("tools") else { return }
        verifyResult = nil
        var orig = 0, norm = 0, missing: [String] = []
        toolRunner.run(script: script, args: ["verify", f.path, out.path, formati], onLine: { line in
            if line.hasPrefix("ORIG ") { orig = Int(line.dropFirst(5)) ?? 0 }
            if line.hasPrefix("NORM ") { norm = Int(line.dropFirst(5)) ?? 0 }
            if line.hasPrefix("MISSING ") { missing.append(String(line.dropFirst(8))) }
        }, onEnd: { [weak self] _ in
            if orig == norm {
                self?.verifyResult = "✓ Conteggi uguali: \(orig) file. Tutto a posto."
            } else {
                self?.verifyResult = "⚠︎ Originale: \(orig), NORM: \(norm). Mancano \(missing.count) file."
                for m in missing.prefix(50) { self?.addLog("mancante: " + m) }
            }
        })
    }

    func deleteSource(confirmed: Bool) {
        guard confirmed, let f = folder, let script = ScriptRunner.bundledScript("tools") else { return }
        addLog("Cancellazione cartella originale...")
        toolRunner.run(script: script, args: ["delsrc", f.path], onLine: { [weak self] line in
            if line.hasPrefix("DELETED ") { self?.addLog("Cartella originale eliminata.") }
            if line.hasPrefix("ERR ") { self?.addLog("Errore: " + String(line.dropFirst(4))) }
        }, onEnd: { _ in })
    }

    // MARK: - utilità
    /// Formatta i secondi rimanenti in testo leggibile (es. "~3 min", "~1 h 12 min").
    static func formatETA(_ seconds: Double) -> String {
        guard seconds.isFinite, seconds > 0 else { return "" }
        let s = Int(seconds.rounded())
        if s < 60 { return "~\(max(1, s)) sec rimasti" }
        let m = s / 60
        if m < 60 { return "~\(m) min rimasti" }
        let h = m / 60, rm = m % 60
        return rm > 0 ? "~\(h) h \(rm) min rimasti" : "~\(h) h rimasti"
    }
}

/// Stima del tempo rimanente.
/// - I file saltati in un attimo (già fatti, già normalizzati) non contano nel ritmo:
///   altrimenti una raffica di salti all'inizio fa credere che il lavoro sia velocissimo.
/// - Il ritmo è quello degli ultimi file elaborati, così segue i cambi di velocità.
/// - Compare solo dopo qualche file e qualche secondo, quando il numero ha senso.
struct StimaTempo {
    private let inizio = Date()
    private var tempi: [Date] = []          // istanti degli ultimi file elaborati davvero
    private var lavori = 0
    private var recenti: [Bool] = []        // ultimi esiti: true = lavoro, false = salto istantaneo

    mutating func passo(_ categoria: String?) {
        let istantaneo = categoria == "saltato" || categoria == "gia"
        recenti.append(!istantaneo)
        if recenti.count > 60 { recenti.removeFirst() }
        if istantaneo { return }
        lavori += 1
        tempi.append(Date())
        if tempi.count > 25 { tempi.removeFirst() }
    }

    /// Secondi rimanenti (0 = non ancora stimabile).
    func secondi(fatti n: Int, totali t: Int) -> Double {
        let trascorso = Date().timeIntervalSince(inizio)
        guard n < t, lavori >= 3, trascorso >= 10 else { return 0 }
        var ritmo = trascorso / Double(lavori)                 // secondi per file
        if tempi.count >= 6, let a = tempi.first, let b = tempi.last, b > a {
            ritmo = b.timeIntervalSince(a) / Double(tempi.count - 1)
        }
        let quota = Double(recenti.filter { $0 }.count) / Double(max(1, recenti.count))
        return Double(t - n) * max(quota, 0.05) * ritmo
    }
}
