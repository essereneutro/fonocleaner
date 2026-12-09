import Foundation

/// Risultato del Controllo libreria. I campi `nil` sono i controlli lenti
/// non eseguiti (l'utente non li ha spuntati).
struct ControlloDati {
    struct Formato { let nome: String; let n: Int; let byte: Int64 }
    struct Risoluzione { let sr: Int; let bit: Int; let n: Int; let byte: Int64 }
    /// Quarantena (tipo "quarantena" / "rotti") o copia creata da FonoCleaner ("copia").
    struct Bin { let tipo: String; let n: Int; let byte: Int64; let path: String }

    var audioN = 0
    var audioByte: Int64 = 0
    var formati: [Formato] = []
    var risoluzioni: [Risoluzione] = []
    var lossyN = 0
    var lossyByte: Int64 = 0
    var servizioN = 0            // ._*, .DS_Store, Thumbs.db, desktop.ini
    var servizioByte: Int64 = 0
    var dawN = 0                 // file di analisi delle DAW (.asd, .reapeaks…)
    var dawByte: Int64 = 0
    var nonAudioN = 0
    var nonAudioByte: Int64 = 0
    var vuote = 0
    var hiresN = 0
    var hiresRisparmio: Int64 = 0
    var pcmN = 0                 // WAV + AIFF
    var flacRisparmio: Int64 = 0
    var rinomine = 0
    var normDaN = 0              // brani senza il marcatore del target attuale
    var normDaByte: Int64 = 0
    var normGiaN = 0             // brani già marcati col target attuale (solo informativo)
    var lunghi: [String] = []    // percorsi oltre 240 caratteri (dalla cartella scelta)
    var lunghiN = 0
    /// Resoconto: i file di ogni voce (servizio, daw, nonaudio, lossy, vuote, danorm, nomi, loud, rotti, doppioni)
    var elenchi: [String: [String]] = [:]
    var bins: [Bin] = []
    var fuoriTarget: Int? = nil
    var rotti: Int? = nil
    var doppioni: Int? = nil
    var mono: [String]? = nil    // falso stereo: file con i due canali identici

    /// Quante voci hanno qualcosa da sistemare, escluse quelle ignorate
    /// (le occasioni di spazio e le voci informative non contano).
    func daSistemare(_ ignorati: Set<String>) -> Int {
        let voci: [(String, Int)] = [("servizio", servizioN), ("daw", dawN), ("vuote", vuote), ("nomi", rinomine),
                                     ("danorm", normDaN), ("loud", fuoriTarget ?? 0),
                                     ("lunghi", lunghiN),
                                     ("rotti", rotti ?? 0), ("doppioni", doppioni ?? 0)]
        return voci.filter { $0.1 > 0 && !ignorati.contains($0.0) }.count
    }
    var spazioLiberabile: Int64 { hiresRisparmio + flacRisparmio }
}

@MainActor
extension AppModel {

    /// Voci del Controllo accese di base: quelle veloci. Le lente e Traktor sono spente.
    static let ctlVociBase: Set<String> = ["vuote", "lunghi", "lossy"]

    func ctlVociAccese() -> [String] {
        let tutte: [(String, Bool)] = [("servizio", ctlServizio), ("daw", ctlDaw), ("vuote", ctlVuote),
            ("nonaudio", ctlNonAudio), ("nomi", ctlNomi), ("lunghi", ctlLunghi), ("danorm", ctlDaNorm),
            ("loud", ctrlLoudness), ("rotti", ctrlRotti), ("doppioni", ctrlDoppioni),
            ("mono", ctrlMono), ("lossy", ctlLossy)]
        return tutte.filter { $0.1 }.map { $0.0 }
    }

    func applicaCtlVoci(_ v: [String]?) {
        let s = v.map { Set($0) } ?? AppModel.ctlVociBase
        // servizio, DAW, non audio, nomi, da normalizzare e volume: voci tolte da Salute
        // (restano spente anche se un vecchio preset le aveva accese)
        ctlServizio = false; ctlDaw = false; ctlVuote = s.contains("vuote")
        ctlNonAudio = false; ctlNomi = false; ctlLunghi = s.contains("lunghi")
        ctlDaNorm = false; ctrlLoudness = false; ctrlRotti = s.contains("rotti")
        ctrlDoppioni = s.contains("doppioni"); ctrlMono = s.contains("mono")
        ctlLossy = s.contains("lossy")
    }

    static func peso(_ b: Int64) -> String {
        ByteCountFormatter.string(fromByteCount: b, countStyle: .file)
    }

    /// Avvia il Controllo: scansione veloce, nomi da sistemare e, se spuntati,
    /// i controlli lenti (loudness, file rotti, doppioni). Non modifica niente.
    func avviaControllo() {
        guard let base = folder else { addLog(L("ctl.serve.cartella")); return }
        guard let scan = ScriptRunner.bundledResource("scan", ext: "py"), !pyPath.isEmpty else {
            addLog(L("ctl.non.pronto")); return
        }
        ctrlAnnullato = false
        ctrlInCorso = true
        ctrlProgress = 0
        ctrlFase = L("ctl.fase.scan")
        calcolaFasi()
        opAttiva = .controllo
        var dati = ControlloDati()

        let args = [scan, "--dir", base.path, "--ffmpeg", ffmpegPath,
                    "--rate-target", String(resampleTarget > 0 ? resampleTarget : 48000),
                    "--norm-valore", marcatoreNorm]
        controlloRunner.runCommand(executable: pyPath, args: args, onLine: { [weak self] line in
            guard let self else { return }
            let p = line.split(separator: " ").map(String.init)
            guard let k = p.first else { return }
            func i(_ x: Int) -> Int { x < p.count ? (Int(p[x]) ?? 0) : 0 }
            func b(_ x: Int) -> Int64 { x < p.count ? (Int64(p[x]) ?? 0) : 0 }
            switch k {
            case "PROGRESS":
                self.aggiornaFase(line, fase: "scan", etichetta: self.L("ctl.fase.scan"))
            case "AUDIO":    dati.audioN = i(1); dati.audioByte = b(2)
            case "FMT" where p.count >= 4:
                dati.formati.append(.init(nome: p[1], n: i(2), byte: b(3)))
            case "RES" where p.count >= 5:
                dati.risoluzioni.append(.init(sr: i(1), bit: i(2), n: i(3), byte: b(4)))
            case "LOSSY":    dati.lossyN = i(1); dati.lossyByte = b(2)
            case "JUNK" where p.count >= 4:
                if p[1] == "nonaudio" {
                    dati.nonAudioN = i(2); dati.nonAudioByte = b(3)
                } else if p[1] == "daw" {
                    dati.dawN = i(2); dati.dawByte = b(3)
                } else {
                    dati.servizioN += i(2); dati.servizioByte += b(3)
                }
            case "EMPTY":    dati.vuote = i(1)
            case "HIRES":    dati.hiresN = i(1); dati.hiresRisparmio = b(3)
            case "FLACSAVE": dati.pcmN = i(1); dati.flacRisparmio = b(3)
            case "NORMDA":   dati.normDaN = i(1); dati.normDaByte = b(2)
            case "NORMGIA":  dati.normGiaN = i(1)
            case "LUNGHI":   dati.lunghiN = i(1)
            case "LUNGO":    dati.lunghi.append(String(line.dropFirst(6)))
            case "ELENCO" where p.count >= 3:
                // "ELENCO tipo percorso" (il percorso può contenere spazi)
                let q = line.split(separator: " ", maxSplits: 2).map(String.init)
                dati.elenchi[q[1], default: []].append(q[2])
            case "BIN":
                // "BIN tipo n byte percorso" (il percorso può contenere spazi)
                let q = line.split(separator: " ", maxSplits: 4).map(String.init)
                if q.count == 5 {
                    dati.bins.append(.init(tipo: q[1], n: Int(q[2]) ?? 0, byte: Int64(q[3]) ?? 0, path: q[4]))
                }
            case "ERR":      self.addLog("Errore: " + String(line.dropFirst(4)))
            default: break
            }
        }, onEnd: { [weak self] _ in
            guard let self else { return }
            if self.ctrlAnnullato { self.fineControllo(nil); return }
            // le voci spente non compaiono nei risultati e non contano
            if !self.ctlServizio { dati.servizioN = 0; dati.servizioByte = 0 }
            if !self.ctlDaw { dati.dawN = 0; dati.dawByte = 0 }
            if !self.ctlVuote { dati.vuote = 0 }
            if !self.ctlNonAudio { dati.nonAudioN = 0; dati.nonAudioByte = 0 }
            if !self.ctlLunghi { dati.lunghiN = 0; dati.lunghi = [] }
            if !self.ctlDaNorm { dati.normDaN = 0; dati.normDaByte = 0; dati.normGiaN = 0 }
            if !self.ctlLossy { dati.lossyN = 0; dati.lossyByte = 0 }
            self.controlloNomi(base, dati)
        })
    }

    /// Nomi da sistemare: anteprima della rinomina con le spunte attuali.
    private func controlloNomi(_ base: URL, _ dati: ControlloDati) {
        var d = dati
        let ops = renameOps()
        guard ctlNomi, !ops.isEmpty, let eng = renameEngine() else {
            controlloLenti(base, d); return
        }
        ctrlFase = L("ctl.fase.nomi")
        var n = 0
        var nomi: [String] = []
        controlloRunner.runCommand(executable: eng.exe,
                            args: eng.pre + ["--dir", base.path, "--ops", ops.joined(separator: " "), "--dry-run"],
                            onLine: { line in
                                if line.hasPrefix("REN ") {
                                    n += 1
                                    if nomi.count < 500 { nomi.append(String(line.dropFirst(4))) }
                                }
                            },
                            onEnd: { [weak self] _ in
            guard let self else { return }
            d.rinomine = n
            d.elenchi["nomi"] = nomi
            if self.ctrlAnnullato { self.fineControllo(nil); return }
            self.controlloLenti(base, d)
        })
    }

    /// Controlli lenti, uno dopo l'altro, solo quelli spuntati.
    private func controlloLenti(_ base: URL, _ dati: ControlloDati) {
        var d = dati
        ctrlProgress = ctrlFasi["loud"]?.0 ?? ctrlProgress

        let passoRotti: () -> Void = { [weak self] in
            guard let self else { return }
            guard self.ctrlRotti, !self.ctrlAnnullato,
                  let h = ScriptRunner.bundledResource("health", ext: "py") else {
                self.passoDoppioni(base, d); return
            }
            self.ctrlFase = self.L("ctl.fase.rotti")
            self.ctrlProgress = self.ctrlFasi["rotti"]?.0 ?? self.ctrlProgress
            var n = 0
            self.rottiTrovati.removeAll()
            self.controlloRunner.runCommand(executable: self.pyPath,
                args: [h, "--mode", "rotti", "--dir", base.path, "--ffmpeg", self.ffmpegPath,
                       "--ffprobe", self.ffprobePath, "--mode-azione", "nessuna",
                       "--jobs", String(Int(self.ctlJobs))],
                onLine: { [weak self] line in
                    if line.hasPrefix("BROKEN ") { n += 1; self?.rottiTrovati.append(String(line.dropFirst(7))) }
                    // file lungo o disco lento: dico quale file sto leggendo
                    if line.hasPrefix("LENTO "), let s = self {
                        s.ctrlFase = String(format: s.L("log.lento"), String(line.dropFirst(6)))
                    }
                    if line.hasPrefix("PROGRESS "), let s = self {
                        s.aggiornaFase(line, fase: "rotti", etichetta: s.L("ctl.fase.rotti"))
                    }
                },
                onEnd: { [weak self] _ in
                    guard let self else { return }
                    d.rotti = n
                    d.elenchi["rotti"] = self.rottiTrovati
                    self.passoDoppioni(base, d)
                })
        }

        guard ctrlLoudness, !ctrlAnnullato, let eng = ScriptRunner.bundledScript("engine"),
              envReady else { passoRotti(); return }
        ctrlFase = L("ctl.fase.loud")
        var n = 0
        let extra: [String] = pyPath.isEmpty ? [] : ["--salta-gia", "1", "--python", pyPath]
        let args: [String] = ["--dir", base.path,
                    "--target", String(format: "%.1f", targetLUFS),
                    "--ceiling", String(format: "%.1f", ceiling),
                    "--lr-mode", lrEnabled ? "correggi" : "off",
                    "--lr-soglia", String(format: "%.1f", lrThreshold),
                    "--jobs", String(Int(jobs)),
                    "--formati", formati,
                    "--ffmpeg", ffmpegPath, "--ffprobe", ffprobePath, "--dry-run"]
                    + extra      // i brani già normalizzati (marcatore) non si rimisurano: più veloce
        var lontani: [String] = []
        controlloRunner.run(script: eng, args: args, onLine: { [weak self] line in
            if line.hasPrefix("DRY [norm]") && AppModel.fuoriTarget(line) {
                n += 1
                // "DRY [norm] -9.3 LUFS, gain -6.70dB … : file"
                if lontani.count < 500, let r = line.range(of: " : ") {
                    lontani.append(line[line.startIndex..<r.lowerBound].replacingOccurrences(of: "DRY [norm] ", with: "")
                                   + "  ·  " + line[r.upperBound...])
                }
            }
            if line.hasPrefix("PROGRESS "), let s = self { s.aggiornaFase(line, fase: "loud") }
        }, onEnd: { _ in
            d.fuoriTarget = n
            d.elenchi["loud"] = lontani
            passoRotti()
        })
    }

    private func passoDoppioni(_ base: URL, _ dati: ControlloDati) {
        var d = dati
        guard ctrlDoppioni, !ctrlAnnullato,
              let h = ScriptRunner.bundledResource("health", ext: "py") else {
            fineControllo(d); return
        }
        ctrlFase = L("ctl.fase.dop")
        ctrlProgress = ctrlFasi["dop"]?.0 ?? ctrlProgress
        var n = 0
        coppieDoppioni.removeAll()
        controlloRunner.runCommand(executable: pyPath,
            args: [h, "--mode", "doppioni", "--dir", base.path,
                   "--ffmpeg", ffmpegPath, "--ffprobe", ffprobePath],
            onLine: { [weak self] line in
                if line.hasPrefix("PAIR ") {
                    n += 1
                    let parts = String(line.dropFirst(5)).components(separatedBy: " | ")
                    if parts.count >= 3 {
                        self?.coppieDoppioni.append((a: parts[0], b: parts[1], sim: Int(parts[2]) ?? 0))
                    }
                }
                if line.hasPrefix("PROGRESS "), let s = self { s.aggiornaFase(line, fase: "dop", etichetta: s.L("ctl.fase.dop")) }
            },
            onEnd: { [weak self] _ in
                d.doppioni = n
                d.elenchi["doppioni"] = (self?.coppieDoppioni ?? []).map { "\($0.sim)%  \($0.a)  ⇆  \($0.b)" }
                self?.passoMono(base, d)
            })
    }

    /// Falso stereo: file stereo con i due canali identici (solo segnalazione).
    private func passoMono(_ base: URL, _ dati: ControlloDati) {
        var d = dati
        guard ctrlMono, !ctrlAnnullato,
              let h = ScriptRunner.bundledResource("health", ext: "py") else {
            fineControllo(d); return
        }
        ctrlFase = L("ctl.fase.mono")
        ctrlProgress = ctrlFasi["mono"]?.0 ?? ctrlProgress
        var lista: [String] = []
        controlloRunner.runCommand(executable: pyPath,
            args: [h, "--mode", "mono", "--dir", base.path, "--ffmpeg", ffmpegPath],
            onLine: { [weak self] line in
                if line.hasPrefix("MONO ") { lista.append(String(line.dropFirst(5))) }
                if line.hasPrefix("PROGRESS "), let s = self { s.aggiornaFase(line, fase: "mono", etichetta: s.L("ctl.fase.mono")) }
            },
            onEnd: { [weak self] _ in
                d.mono = lista
                self?.fineControllo(d)
            })
    }

    /// Le operazioni di Salute usano lo stesso riquadro di avanzamento delle altre
    /// schede (barra, contatore, log, Interrompi), sotto le Riparazioni.
    /// `onEnd` restituisce il messaggio finale da mettere nel log.
    func opSalute(_ titolo: String, args: [String],
                  onLine: @escaping (String) -> Void, onEnd: @escaping () -> String) {
        guard !running, !ctrlInCorso, !pyPath.isEmpty else { return }
        running = true; finished = false; isDryRun = false; progress = 0
        doneCount = 0; totalCount = 0; cRiparati = 0; cQuar = 0
        log.removeAll(); fails.removeAll()
        opAttiva = .salute
        addLog("— \(titolo) —")
        saluteRunner.runCommand(executable: pyPath, args: args, onLine: { [weak self] line in
            guard let self else { return }
            if line.hasPrefix("TOTAL ") {
                self.totalCount = Int(line.dropFirst(6)) ?? 0
            } else if line.hasPrefix("PROGRESS ") {
                let q = line.dropFirst(9).split(separator: " ")
                if q.count >= 2, let n = Int(q[0]), let tt = Int(q[1]), tt > 0 {
                    self.doneCount = n; self.totalCount = tt; self.progress = Double(n) / Double(tt)
                }
            } else if line.hasPrefix("ERR ") {
                self.addLog("Errore: " + String(line.dropFirst(4)))
            } else {
                onLine(line)
            }
        }, onEnd: { [weak self] _ in
            guard let self else { return }
            let msg = onEnd()
            if !msg.isEmpty { self.addLog(msg) }
            self.running = false; self.finished = true; self.progress = 1
        })
    }

    func stopSalute() {
        guard running, opAttiva == .salute else { return }
        saluteRunner.cancel()
        addLog(lang == .it ? "Interrotto." : "Stopped.")
    }

    /// Riparazioni: conta i WAV con dati Traktor salvati nel file (blocco NITR).
    func cercaTraktor() {
        guard let base = folder, let scan = ScriptRunner.bundledResource("scan", ext: "py") else { return }
        traktorTrovati = nil
        var n = 0
        opSalute(L("ctl.traktor"), args: [scan, "--dir", base.path, "--solo-traktor"], onLine: { line in
            if line.hasPrefix("TRAKTOR "), let x = Int(line.dropFirst(8)) { n = x }
        }, onEnd: { [weak self] in
            guard let self else { return "" }
            self.traktorTrovati = n
            return n == 0 ? self.L("rip.traktor.nessuno") : String(format: self.L("rip.traktor.trovati"), n)
        })
    }

    /// Toglie dai WAV i dati che Traktor salva nel file (blocco NITR). Traktor li
    /// ricrea alla prossima analisi; cue e griglie restano nella sua collection.
    func correggiTraktor() {
        guard let base = folder, let scan = ScriptRunner.bundledResource("scan", ext: "py") else { return }
        var ok = 0, ko = 0
        opSalute(L("ctl.traktor"), args: [scan, "--dir", base.path, "--fix-traktor"], onLine: { line in
            let p = line.split(separator: " ")
            if p.first == "TRAKFIX", p.count >= 3 { ok = Int(p[1]) ?? 0; ko = Int(p[2]) ?? 0 }
        }, onEnd: { [weak self] in
            guard let self else { return "" }
            self.traktorTrovati = ko
            return String(format: self.L("ctl.traktor.fatto"), ok, ko)
        })
    }

    /// Righe di riparazione, uguali per Cerca e correggi, Correggi e Avvio veloce.
    /// Restituisce il percorso del file se è rimasto da sistemare.
    @discardableResult
    func rigaRipara(_ line: String) -> String? {
        if line.hasPrefix("BROKEN ") {
            addLog("rotto: " + String(line.dropFirst(7)))
        } else if line.hasPrefix("LENTO ") {
            addLog(String(format: L("log.lento"), String(line.dropFirst(6))))
        } else if line.hasPrefix("RIPARATO ") {
            let q = line.split(separator: " ", maxSplits: 2).map(String.init)
            if q.count == 3 { cRiparati += 1; addLog(String(format: L("rip.log.ok"), q[1], q[2])) }
        } else if line.hasPrefix("QUARANTENA ") {
            // non riparabile (troncato): spostato in quarantena
            let q = String(line.dropFirst(11)).components(separatedBy: " | ")
            if q.count == 2 { cQuar += 1; addLog(String(format: L("rip.log.quar"), q[0], q[1])) }
        } else if line.hasPrefix("NONRIPARATO ") {
            let q = String(line.dropFirst(12)).components(separatedBy: " | ")
            if q.count == 2 { addLog(String(format: L("rip.log.no"), q[0], q[1])); return q[1] }
        }
        return nil
    }

    private func fineRipara(_ rimasti: [String]) -> String {
        rottiTrovati = rimasti
        ctrl?.rotti = rimasti.count
        ctrl?.elenchi["rotti"] = rimasti
        ripEsito = (cRiparati + cQuar + rimasti.count == 0) ? L("rip.nessuno")
                                                            : String(format: L("rip.fatto"), cRiparati, cQuar)
        avviaControlloSoloScan()
        return ripEsito ?? ""
    }

    /// Corregge i file rotti trovati dal controllo: li riscrive saltando i pezzi
    /// rovinati (stesso formato, tag e copertina); i troncati vanno in quarantena.
    func riparaRotti() {
        guard let base = folder, !rottiTrovati.isEmpty,
              let h = ScriptRunner.bundledResource("health", ext: "py") else { return }
        let lista = FileManager.default.temporaryDirectory
            .appendingPathComponent("fonocleaner_ripara_\(UUID().uuidString).txt")
        try? rottiTrovati.joined(separator: "\n").write(to: lista, atomically: true, encoding: .utf8)
        var rimasti: [String] = []
        opSalute(L("rip.rotti"),
                 args: [h, "--mode", "rotti-azione", "--dir", base.path, "--lista", lista.path,
                        "--ffmpeg", ffmpegPath, "--ffprobe", ffprobePath, "--mode-azione", "sistema"],
                 onLine: { [weak self] line in if let r = self?.rigaRipara(line) { rimasti.append(r) } },
                 onEnd: { [weak self] in
                     try? FileManager.default.removeItem(at: lista)
                     return self?.fineRipara(rimasti) ?? ""
                 })
    }

    /// Dopo un'azione rileggo solo le quarantene e le copie (veloce) per aggiornare la lista.
    func avviaControlloSoloScan() {
        guard let base = folder,
              let scan = ScriptRunner.bundledResource("scan", ext: "py"), !pyPath.isEmpty else { return }
        var bins: [ControlloDati.Bin] = []
        controlloRunner.runCommand(executable: pyPath,
                                   args: [scan, "--dir", base.path, "--ffmpeg", "", "--norm-valore", marcatoreNorm],
                                   onLine: { line in
            if line.hasPrefix("BIN ") {
                let q = line.split(separator: " ", maxSplits: 4).map(String.init)
                if q.count == 5 { bins.append(.init(tipo: q[1], n: Int(q[2]) ?? 0, byte: Int64(q[3]) ?? 0, path: q[4])) }
            }
        }, onEnd: { [weak self] _ in
            self?.ctrl?.bins = bins
        })
    }

    /// "DRY [norm] -9.3 LUFS, gain -6.70dB L=… : file" → fuori target se il
    /// guadagno è di almeno 1 dB o serve la correzione L/R.
    static func fuoriTarget(_ line: String) -> Bool {
        if line.contains(" L=") { return true }
        guard let r = line.range(of: "gain ") else { return true }
        let resto = line[r.upperBound...]
        let num = resto.prefix { "-+.0123456789".contains($0) }
        guard let g = Double(num) else { return true }
        return abs(g) >= 1.0
    }

    /// Spazio della barra per ogni fase, in proporzione a quanto pesa davvero:
    /// leggere le intestazioni è veloce, ascoltare ogni file (rotti, doppioni,
    /// falso stereo) è lento. Così la barra non corre e poi si ferma.
    func calcolaFasi() {
        var pesi: [(String, Double)] = [("scan", 1)]
        if ctrlRotti { pesi.append(("rotti", 8)) }
        if ctrlDoppioni { pesi.append(("dop", 4)) }
        if ctrlMono { pesi.append(("mono", 2)) }
        let tot = pesi.reduce(0) { $0 + $1.1 }
        var fasi: [String: (Double, Double)] = [:]
        var da = 0.0
        for (k, w) in pesi { fasi[k] = (da, da + w / tot); da += w / tot }
        let fineScan = fasi["scan"]?.1 ?? 1
        if fasi["nomi"] == nil { fasi["nomi"] = (fineScan, fineScan) }
        if fasi["loud"] == nil { fasi["loud"] = (fineScan, fineScan) }
        ctrlFasi = fasi
    }

    /// Avanza la barra dentro la fase; con un'etichetta scrive anche il
    /// conteggio ("Cerco file rotti (120 / 3400 file)"), così si vede che lavora.
    private func aggiornaFase(_ line: String, fase: String, etichetta: String? = nil) {
        let p = line.split(separator: " ")
        guard p.count >= 3, let n = Int(p[1]), let t = Int(p[2]), t > 0 else { return }
        let (da, a) = ctrlFasi[fase] ?? (0, 1)
        ctrlProgress = da + (a - da) * (Double(n) / Double(t))
        if let e = etichetta {
            let pulita = e.trimmingCharacters(in: CharacterSet(charactersIn: "…. "))
            ctrlFase = "\(pulita) (\(n) / \(t) file)"
        }
    }

    private func fineControllo(_ dati: ControlloDati?) {
        ctrlInCorso = false
        ctrlProgress = 1
        ctrlFase = ""
        if let d = dati { ctrl = d }
        if opAttiva == .controllo { opAttiva = .nessuna }
    }

    func stopControllo() {
        guard ctrlInCorso else { return }
        ctrlAnnullato = true
        controlloRunner.cancel()
    }

    /// Valore del marcatore FONOCLEANER_NORM per il target attuale (come normtag.py).
    var marcatoreNorm: String {
        String(format: "%.1f LUFS %.1f dBTP", locale: Locale(identifier: "en_US_POSIX"), targetLUFS, ceiling)
    }

    /// Elimina le cartelle vuote (anche quelle con solo .DS_Store / Thumbs.db).
    func eliminaCartelleVuote() {
        guard let base = folder, let scan = ScriptRunner.bundledResource("scan", ext: "py") else { return }
        var n = 0
        opSalute(L("ctl.vuote"), args: [scan, "--dir", base.path, "--remove-empty"], onLine: { [weak self] line in
            if line.hasPrefix("EMPTYDIR ") { n += 1; self?.addLog(String(line.dropFirst(9))) }
        }, onEnd: { [weak self] in
            guard let self else { return "" }
            self.ctrl?.vuote = 0
            return "\(self.L("ctl.vuote.fatto")) \(n)"
        })
    }
}
