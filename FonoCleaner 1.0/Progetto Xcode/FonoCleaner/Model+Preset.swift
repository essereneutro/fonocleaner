import Foundation

// Estensione del Model: gestione preset (unica fonte di verità), fase Salute,
// e Avvio veloce (le tre fasi in sequenza con conferma).
@MainActor
extension AppModel {

    // MARK: - Preset <-> parametri

    /// Costruisce un Preset leggendo lo stato attuale dei parametri.
    func presetDaStatoCorrente(nome: String, builtin: Bool = false) -> Preset {
        var p = Preset(nome: nome)
        p.builtin = builtin
        p.targetLUFS = targetLUFS
        p.ceiling = ceiling
        p.lrEnabled = lrEnabled
        p.lrThreshold = lrThreshold
        p.normInplace = inplace
        p.normSaltaGia = normSaltaGia ? nil : false
        p.resampleTarget = resampleTarget
        p.resampleInplace = resampleInplace
        p.convFormato = convFormato == "same" ? nil : convFormato
        p.convBits = convBits == 0 ? nil : convBits
        p.convFlacLivello = convFlacLivello == 5 ? nil : convFlacLivello
        p.renSpeciali = renSpeciali
        p.renBackslash = renBackslash
        p.renUnderscore = renUnderscore
        p.renSpazi = renSpazi
        p.renMarcatori = renMarcatori
        p.renVirgola = renVirgola
        p.renCapCartelle = renCapCartelle
        p.renCapFile = renCapFile
        p.pulDotUnderscore = pulDotUnderscore
        p.pulDsStore = pulDsStore
        p.pulNonAudio = pulNonAudio
        p.pulCustom = pulCustom
        p.pulExt = pulExt
        p.pulCancella = pulCancella
        p.salDoppioni = salDoppioni
        p.salRotti = salRotti
        p.salRottiCancella = salRottiCancella
        p.ctlVoci = ctlVociAccese()
        return p
    }

    /// Applica un preset ai parametri (senza marcare "modificato").
    func applica(_ p: Preset) {
        targetLUFS = p.targetLUFS
        ceiling = p.ceiling
        lrEnabled = p.lrEnabled
        lrThreshold = p.lrThreshold
        inplace = p.normInplace
        normSaltaGia = p.normSaltaGia ?? true
        resampleTarget = p.resampleTarget
        resampleInplace = p.resampleInplace
        convFormato = p.convFormato ?? "same"
        convBits = p.convBits ?? 0
        convFlacLivello = p.convFlacLivello ?? 5
        renSpeciali = p.renSpeciali
        renBackslash = p.renBackslash
        renUnderscore = p.renUnderscore
        renSpazi = p.renSpazi
        renMarcatori = p.renMarcatori
        renVirgola = p.renVirgola
        renCapCartelle = p.renCapCartelle
        renCapFile = p.renCapFile
        pulDotUnderscore = p.pulDotUnderscore
        pulDsStore = p.pulDsStore
        pulNonAudio = p.pulNonAudio
        pulCustom = p.pulCustom
        pulExt = p.pulExt
        pulCancella = p.pulCancella
        salDoppioni = p.salDoppioni
        salRotti = p.salRotti
        salRottiCancella = p.salRottiCancella
        applicaCtlVoci(p.ctlVoci)
        presetAttivoID = p.id
        presetModificato = false
        presetStore.lastUsedID = p.id.uuidString
    }

    var presetAttivo: Preset? {
        presets.first { $0.id == presetAttivoID }
    }

    /// All'avvio: carica Standard + preset utente, applica l'ultimo usato.
    func caricaPresets() {
        var tutti: [Preset] = [Preset.standard]
        tutti.append(contentsOf: presetStore.loadUserPresets())
        presets = tutti
        // ripristina l'ultimo usato, se esiste
        if let last = presetStore.lastUsedID,
           let p = tutti.first(where: { $0.id.uuidString == last }) {
            applica(p)
        } else {
            applica(tutti[0])   // Standard
        }
    }

    /// Chiamare quando l'utente cambia una spunta/valore in un pannello.
    func segnaModificato() {
        if let p = presetAttivo, !statoUgualeA(p) {
            presetModificato = true
        } else {
            presetModificato = false
        }
    }

    private func statoUgualeA(_ p: Preset) -> Bool {
        var corr = presetDaStatoCorrente(nome: p.nome, builtin: p.builtin)
        corr.id = p.id
        return corr == p
    }

    /// Salva le modifiche sul preset attivo (se non è lo Standard).
    func salvaPresetAttivo() {
        guard let idx = presets.firstIndex(where: { $0.id == presetAttivoID }),
              !presets[idx].builtin else { return }
        let nome = presets[idx].nome
        var nuovo = presetDaStatoCorrente(nome: nome)
        nuovo.id = presets[idx].id
        presets[idx] = nuovo
        presetStore.saveUserPresets(presets)
        presetModificato = false
    }

    /// Crea un nuovo preset dallo stato corrente e lo rende attivo.
    func creaPreset(nome: String) {
        let nuovo = presetDaStatoCorrente(nome: nome.isEmpty ? "Senza nome" : nome)
        presets.append(nuovo)
        presetStore.saveUserPresets(presets)
        applica(nuovo)
    }

    /// Elimina un preset utente.
    func eliminaPreset(_ p: Preset) {
        guard !p.builtin else { return }
        presets.removeAll { $0.id == p.id }
        presetStore.saveUserPresets(presets)
        if presetAttivoID == p.id, let primo = presets.first {
            applica(primo)
        }
    }

    // MARK: - SALUTE (doppioni + file rotti)

    func startDoppioni() {
        guard let f = folder,
              let script = ScriptRunner.bundledResource("health", ext: "py") else {
            addLog("Script Salute non trovato."); return
        }
        guard envReady, !ffmpegPath.isEmpty else {
            addLog("Ambiente non pronto: serve ffmpeg."); return
        }
        running = true; finished = false; progress = 0
        doneCount = 0; totalCount = 0
        coppieDoppioni.removeAll()
        if !avvioInCorso { log.removeAll(); fails.removeAll() }
        opAttiva = .doppioni
        addLog("— Ricerca doppioni —")

        let args = [script, "--mode", "doppioni", "--dir", f.path,
                    "--ffmpeg", ffmpegPath, "--ffprobe", ffprobePath]
        healthRun(args: args, onEnd: { [weak self] in
            self?.addLog("Doppioni trovati: \(self?.coppieDoppioni.count ?? 0) coppie.")
        })
    }

    /// Ferma la scansione Salute in corso (doppioni o rotti) in modo pulito:
    /// termina il processo Python. Le operazioni già completate restano valide
    /// (i file rotti già spostati restano in quarantena; nessuna corruzione).
    func stopHealth() {
        guard running else { return }
        healthRunner.cancel()
        addLog("Scansione interrotta.")
        running = false
        finished = true
    }

    func startRotti() {
        guard let f = folder,
              let script = ScriptRunner.bundledResource("health", ext: "py") else {
            addLog("Script Salute non trovato."); return
        }
        guard envReady, !ffmpegPath.isEmpty else {
            addLog("Ambiente non pronto: serve ffmpeg."); return
        }
        running = true; finished = false; progress = 0
        doneCount = 0; totalCount = 0
        rottiTrovati.removeAll()
        if !avvioInCorso { log.removeAll(); fails.removeAll() }
        opAttiva = .rotti
        addLog("— Ricerca file rotti —")

        let args = [script, "--mode", "rotti", "--dir", f.path,
                    "--ffmpeg", ffmpegPath, "--ffprobe", ffprobePath,
                    "--mode-azione", "sistema", "--jobs", String(Int(ctlJobs))]     // come Salute › Correggi
        cRiparati = 0; cQuar = 0
        healthRun(args: args, onEnd: { [weak self] in
            guard let self else { return }
            self.addLog(String(format: self.L("rip.fatto"), self.cRiparati, self.cQuar))
        })
    }

    /// Runner condiviso per gli script Salute (python).
    private func healthRun(args: [String], onEnd: @escaping () -> Void) {
        healthRunner.runCommand(executable: pyPath.isEmpty ? "/usr/bin/python3" : pyPath,
                                args: args, onLine: { [weak self] line in
            guard let self else { return }
            if line.hasPrefix("TOTAL ") {
                self.totalCount = Int(line.dropFirst(6)) ?? 0
            } else if line.hasPrefix("PROGRESS ") {
                let parts = line.dropFirst(9).split(separator: " ")
                if parts.count >= 2, let n = Int(parts[0]), let t = Int(parts[1]), t > 0 {
                    self.doneCount = n; self.progress = Double(n)/Double(t)
                }
            } else if line.hasPrefix("PAIR ") {
                // "PAIR a | b | sim"
                let body = String(line.dropFirst(5))
                let parts = body.components(separatedBy: " | ")
                if parts.count >= 3 {
                    let sim = Int(parts[2]) ?? 0
                    self.coppieDoppioni.append((a: parts[0], b: parts[1], sim: sim))
                    self.addLog("doppione (\(sim)%): \(parts[0])  ⇆  \(parts[1])")
                }
            } else if line.hasPrefix("BROKEN ") {
                let p = String(line.dropFirst(7))
                self.rottiTrovati.append(p)
                self.addLog("rotto: " + p)
            } else if line.hasPrefix("RIPARATO ") || line.hasPrefix("QUARANTENA ") || line.hasPrefix("NONRIPARATO ")
                        || line.hasPrefix("LENTO ") {
                self.rigaRipara(line)
            } else if line.hasPrefix("MOVED ") {
                // già loggato come BROKEN
            } else if line.hasPrefix("ERR ") {
                self.addLog("Errore: " + String(line.dropFirst(4)))
            }
        }, onEnd: { [weak self] _ in
            guard let self else { return }
            self.running = false; self.finished = true; self.progress = 1
            onEnd()
        })
    }

    // MARK: - AVVIO VELOCE (Suono -> Ordine -> Salute, in sequenza, col preset attivo)

    /// Nome della copia accanto all'originale: "Album - FonoCleaner" (poi " 2", " 3"…).
    func nomeCopia(per orig: URL) -> URL {
        let padre = orig.deletingLastPathComponent()
        let base = orig.lastPathComponent + " - FonoCleaner"
        var dest = padre.appendingPathComponent(base)
        var i = 2
        while FileManager.default.fileExists(atPath: dest.path) {
            dest = padre.appendingPathComponent("\(base) \(i)"); i += 1
        }
        return dest
    }

    /// 1° passo dell'Avvio veloce: conta cosa verrà fatto (senza toccare nulla)
    /// e poi apre la finestra di conferma.
    func preparaAvvioVeloce() {
        guard let base = folder else { addLog("Scegli prima una cartella."); return }
        avvioCalcolo = true
        // leggo le impostazioni ora (sul main thread) e le passo al conteggio
        let audioExt: Set<String> = ["wav", "aif", "aiff", "flac", "m4a"]
        let pDot = pulDotUnderscore, pDs = pulDsStore, pNon = pulNonAudio
        let pCus = pulCustom
        let cusExt = Set(pulExt.lowercased().split(separator: " ").map { String($0).trimmingCharacters(in: CharacterSet(charactersIn: ".")) })
        let servizio: Set<String> = ["_QUARANTENA_pulizia", "_ROTTI_quarantena"]

        DispatchQueue.global(qos: .userInitiated).async {
            var audio = 0, serv = 0
            var byte: Int64 = 0
            let fm = FileManager.default
            let keys: [URLResourceKey] = [.isRegularFileKey, .fileSizeKey]
            if let en = fm.enumerator(at: base, includingPropertiesForKeys: keys) {
                for case let u as URL in en {
                    let nome = u.lastPathComponent
                    if servizio.contains(nome) || nome.hasSuffix("-NORM") { en.skipDescendants(); continue }
                    let v = try? u.resourceValues(forKeys: Set(keys))
                    guard v?.isRegularFile == true else { continue }
                    byte += Int64(v?.fileSize ?? 0)
                    let ext = u.pathExtension.lowercased()
                    let eAudio = audioExt.contains(ext) && !nome.hasPrefix("._")
                    if eAudio { audio += 1 }
                    if (pDot && nome.hasPrefix("._"))
                        || (pDs && nome == ".DS_Store")
                        || (pNon && !eAudio && !nome.hasPrefix("."))
                        || (pCus && !eAudio && cusExt.contains(ext)) {
                        serv += 1
                    }
                }
            }
            let liberi = (try? base.resourceValues(forKeys: [.volumeAvailableCapacityForImportantUsageKey]))?
                .volumeAvailableCapacityForImportantUsage ?? 0

            DispatchQueue.main.async { [weak self] in
                guard let self else { return }
                self.avvioFileAudio = audio
                self.avvioFileServizio = serv
                self.avvioByte = byte
                self.avvioLiberi = liberi
                self.contaRinomine(in: base)
            }
        }
    }

    /// Anteprima della rinomina (dry-run, non tocca nulla) per contare i nomi da sistemare.
    private func contaRinomine(in base: URL) {
        let ops = renameOps()
        guard !ops.isEmpty, let eng = renameEngine() else {
            avvioRinomine = 0; avvioCalcolo = false; avvioAnteprima = true; return
        }
        var n = 0
        previewRunner.runCommand(executable: eng.exe,
                          args: eng.pre + ["--dir", base.path, "--ops", ops.joined(separator: " "), "--dry-run"],
                          onLine: { line in if line.hasPrefix("REN ") { n += 1 } },
                          onEnd: { [weak self] _ in
            guard let self else { return }
            self.avvioRinomine = n
            self.avvioCalcolo = false
            self.avvioAnteprima = true
        })
    }

    /// 2° passo: dopo il "Vai" nella finestra di conferma.
    /// Tutte le fasi lavorano sulla STESSA cartella (la copia o gli originali),
    /// così il risultato è coerente: niente -48k / -NORM separati.
    func avvioVeloceEsegui() {
        guard let orig = folder else { addLog("Scegli prima una cartella."); return }
        avvioAnteprima = false
        log = []; fails = []
        avvioAnnullato = false
        avvioInCorso = true
        addLog("— Avvio veloce: Suono → Ordine → Salute —")

        // le fasi girano "sul posto"; i valori del preset vengono ripristinati alla fine
        let salvaNorm = inplace, salvaRs = resampleInplace

        let fine: () -> Void = { [weak self] in
            guard let self else { return }
            self.inplace = salvaNorm
            self.resampleInplace = salvaRs
            self.avvioInCorso = false
            if self.avvioAnnullato {
                self.addLog("Avvio veloce interrotto.")
            } else {
                self.addLog("Avvio veloce completato. Cartella: \(self.folder?.lastPathComponent ?? "")")
            }
        }

        let parti: () -> Void = { [weak self] in
            guard let self else { return }
            if self.avvioAnnullato { fine(); return }
            self.inplace = true
            self.resampleInplace = true
            self.eseguiFaseSuono { [weak self] in
                guard let self, !self.avvioAnnullato else { fine(); return }
                self.eseguiFaseOrdine { [weak self] in
                    guard let self, !self.avvioAnnullato else { fine(); return }
                    self.eseguiFaseSalute { fine() }
                }
            }
        }

        guard avvioSuCopia else { parti(); return }

        // copia della cartella accanto all'originale, poi tutto lavora sulla copia
        let dest = nomeCopia(per: orig)
        addLog("Copio la cartella in “\(dest.lastPathComponent)”…")
        opAttiva = .avvio
        running = true; finished = false; progress = 0
        DispatchQueue.global(qos: .userInitiated).async {
            var errore: String? = nil
            do { try FileManager.default.copyItem(at: orig, to: dest) }
            catch { errore = error.localizedDescription }
            DispatchQueue.main.async { [weak self] in
                guard let self else { return }
                self.running = false
                if let e = errore {
                    self.addLog("Errore nella copia: \(e)")
                    self.avvioAnnullato = true
                    fine()
                } else {
                    self.folder = dest
                    self.addLog("Copia pronta. Gli originali restano intatti.")
                    parti()
                }
            }
        }
    }

    private func eseguiFaseSuono(done: @escaping () -> Void) {
        // converti (se sox è pronto e c'è qualcosa da cambiare) poi normalizza
        if resampleReady && convHaQualcosa {
            startResample(dryRun: false)
            attendiFine { [weak self] in
                guard let self, !self.avvioAnnullato else { done(); return }
                self.start(dryRun: false)
                self.attendiFine(done)
            }
        } else {
            start(dryRun: false)
            attendiFine(done)
        }
    }

    private func eseguiFaseOrdine(done: @escaping () -> Void) {
        startCleanup(dryRun: false)
        attendiFine { [weak self] in
            guard let self, !self.avvioAnnullato else { done(); return }
            self.startRename(dryRun: false)
            self.attendiFine(done)
        }
    }

    private func eseguiFaseSalute(done: @escaping () -> Void) {
        if salRotti {
            startRotti()
            attendiFine { [weak self] in
                guard let self, !self.avvioAnnullato else { done(); return }
                if self.salDoppioni {
                    self.startDoppioni(); self.attendiFine(done)
                } else { done() }
            }
        } else if salDoppioni {
            startDoppioni(); attendiFine(done)
        } else { done() }
    }

    /// Attende la fine della fase in corso, poi chiama la closure.
    /// Aspetta prima che `running` diventi true (la fase è partita), e solo
    /// dopo che torni false (è finita): evita di "saltare" una fase appena avviata.
    private func attendiFine(_ done: @escaping () -> Void) {
        var vistoRunning = false
        func check() {
            if running { vistoRunning = true }
            if vistoRunning && !running { done(); return }
            // timeout di sicurezza: se dopo 2s non è mai partita, procedo comunque
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) { check() }
        }
        // do tempo alla fase di impostare running=true
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) {
            if !self.running && !vistoRunning {
                // la fase non è partita (es. nessuna operazione): non blocco la catena
                done()
            } else {
                check()
            }
        }
    }
}
