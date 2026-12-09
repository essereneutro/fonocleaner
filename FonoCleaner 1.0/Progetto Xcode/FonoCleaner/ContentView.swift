import SwiftUI
import UniformTypeIdentifiers

struct ContentView: View {
    @StateObject private var model = AppModel()
    @State private var showDeleteConfirm = false
    @State private var deleteTypedText = ""
    @State private var dropTargeted = false
    @State private var showInplaceConfirm = false
    @State private var binDaEliminare: ControlloDati.Bin? = nil
    @State private var mostraMono = false
    @State private var mostraLunghi = false
    @State private var sezioniAperte: Set<String> = []     // Salute › Resoconto
    @State private var showResampleInplaceConfirm = false
    @State private var showFlowHelp = false
    @State private var soloErrori = false
    @State private var keyMonitor: Any? = nil   // lettore tasti della finestra

    // identificatore della scheda attiva (per animare il cambio)
    var tabID: Int {
        switch model.tab {
        case .normalizza: return 0; case .ricampiona: return 1
        case .rinomina: return 2; case .pulizia: return 3
        }
    }

    // righe di log da mostrare: tutte, o solo quelle di errore
    var logMostrato: [String] {
        guard soloErrori else { return model.log }
        let errori = model.log.filter { $0.hasPrefix("FAIL") || $0.lowercased().contains("errore") }
        return errori.isEmpty ? [model.L("log.noerr")] : errori
    }

    // palette
    // fondo: blu tenue molto scuro (dark mode), poco saturo, con una punta di ciano
    var bg: Color { Tema.bg }
    var bg2: Color { Tema.bg2 }
    var card: Color { Tema.card }
    var cardTop: Color { Tema.cardTop }
    var accent: Color { Tema.accent }       // salvia (primario)
    var accent2: Color { Tema.accent2 }     // albicocca (attenzione)
    var blu: Color { Tema.blu }             // pervinca (navigazione/info)
    var bluSoft: Color { Tema.bluSoft }
    var rosso: Color { Tema.rosso }         // rosa antico: stop / interrompi

    var body: some View {
        ZStack {
            LinearGradient(colors: [bg, bg2], startPoint: .top, endPoint: .bottom)
                .ignoresSafeArea()
            VStack(spacing: 0) {
                header
                // separatore sfumato (più elegante di un Divider netto)
                LinearGradient(colors: [.clear, Tema.ink(0.08), .clear],
                               startPoint: .leading, endPoint: .trailing)
                    .frame(height: 1)
                    .padding(.horizontal, 22)
                ScrollView(.vertical, showsIndicators: true) {
                    VStack(spacing: 18) {
                        if model.schermata == .home {
                            homeView
                        } else {
                            // pannello di dettaglio: pulsante indietro + contenuto
                            backRow
                            if !envReadyForTab || model.bootstrapRunning { envCard }
                            folderCard
                            VStack(spacing: 18) {
                                switch model.schermata {
                                case .suono:
                                    sezioneTitolo(model.L("sez.suono"), "speaker.wave.2.fill")
                                    resampleParamsCard
                                    resampleActionCard
                                    progressoSe(.ricampiona)      // log sotto Ricampiona
                                    paramsCard
                                    actionCard
                                    progressoSe(.normalizza)      // log sotto Normalizza
                                case .ordine:
                                    sezioneTitolo(model.L("sez.ordine"), "textformat")
                                    cleanupParamsCard
                                    cleanupActionCard
                                    progressoSe(.pulizia)         // log sotto Pulizia
                                    renameParamsCard
                                    renameActionCard
                                    progressoSe(.rinomina)        // log sotto Rinomina
                                case .salute:
                                    // Salute = controllo della libreria (stile CleanMyMac):
                                    // una scansione, poi si sistema voce per voce
                                    sezioneTitolo(model.L("sez.salute"), "cross.case.fill")
                                    controlloCard
                                    controlloRisultati
                                    riparazioniCard
                                    progressoSe(.salute)          // log sotto Salute, come nelle altre schede
                                case .avvioVeloce:
                                    avvioVeloceCard
                                    // l'avvio veloce passa per varie fasi: mostro il log
                                    // qualunque sia l'operazione in corso
                                    if model.running || model.finished { progressCard }
                                case .home: EmptyView()
                                }
                            }
                            .transition(.opacity)
                        }
                    }
                    .padding(22)
                }
                .modifier(ScrollFluido())
                .animation(.easeInOut(duration: 0.28), value: model.schermata)
                if envReadyForTab && !model.bootstrapRunning {
                    statusBar
                }
            }
            .id(model.temaChiaro)      // cambiando tema ridisegno tutto con i nuovi colori
        }
        .preferredColorScheme(model.temaChiaro ? .light : .dark)
        .onAppear {
            model.caricaPresets()
            model.checkEnvironment()
            installaTastiera()
        }
        .onDisappear {
            if let m = keyMonitor { NSEvent.removeMonitor(m); keyMonitor = nil }
        }
        .sheet(isPresented: $model.avvioAnteprima) { avvioConfermaSheet }
    }

    // MARK: - HOME (righe verticali)
    // destinazione di ciascuna riga home, in ordine (per le frecce tastiera)
    var homeDestinazioni: [AppModel.Schermata] { [.suono, .ordine, .salute, .avvioVeloce] }

    var homeView: some View {
        VStack(spacing: 14) {
            homeRow(model.L("sez.suono"), model.L("sez.suono.sub"),
                    "speaker.wave.2.fill", accent, 0) { go(.suono) }
            homeRow(model.L("sez.ordine"), model.L("sez.ordine.sub"),
                    "textformat", blu, 1) { go(.ordine) }
            homeRow(model.L("sez.salute"), model.L("sez.salute.sub"),
                    "cross.case.fill", accent2, 2) { go(.salute) }
            homeRowAvvio(3)
        }
        // la tastiera è gestita da installaTastiera(): niente focus qui,
        // così non compare l'anello grigio di macOS.
    }

    /// Legge i tasti direttamente dalla finestra (funziona da macOS 13, senza
    /// bisogno che un elemento abbia il focus).
    /// Home: ↑/↓ scelgono il blocco, → o Invio entrano. Pannelli: ← torna alla home.
    /// Se si sta scrivendo in un campo di testo, i tasti non vengono intercettati.
    func installaTastiera() {
        guard keyMonitor == nil else { return }
        keyMonitor = NSEvent.addLocalMonitorForEvents(matching: .keyDown) { ev in
            // non rubo i tasti mentre l'utente scrive (nome preset, estensioni…)
            if NSApp.keyWindow?.firstResponder is NSText { return ev }
            // con la finestra di conferma aperta i tasti sono suoi (Invio = Vai, Esc = Annulla)
            if model.avvioAnteprima { return ev }
            // ignoro combinazioni con ⌘/⌃/⌥
            if !ev.modifierFlags.intersection([.command, .control, .option]).isEmpty { return ev }

            let n = homeDestinazioni.count
            switch (model.schermata, ev.keyCode) {
            case (.home, 126):                       // ↑
                model.homeSel = (model.homeSel - 1 + n) % n; return nil
            case (.home, 125):                       // ↓
                model.homeSel = (model.homeSel + 1) % n; return nil
            case (.home, 124), (.home, 36), (.home, 76):   // → , Invio, Invio tastierino
                go(homeDestinazioni[model.homeSel]); return nil
            case (let s, 123) where s != .home:      // ←
                go(.home); return nil
            default:
                return ev
            }
        }
    }

    func go(_ s: AppModel.Schermata) {
        // mantengo model.tab coerente: envCard/envReadyForTab lo usano per sapere
        // se la schermata ha bisogno di ffmpeg (suono/salute) o sox (ricampiona).
        switch s {
        case .suono, .avvioVeloce: model.tab = .normalizza
        case .ordine:              model.tab = .pulizia
        case .salute:              model.tab = .ricampiona   // controllo: python + mutagen + ffmpeg
        case .home:                break
        }
        withAnimation(.easeInOut(duration: 0.22)) { model.schermata = s }
    }

    func homeRow(_ titolo: String, _ sub: String, _ icon: String,
                 _ colore: Color, _ idx: Int, _ action: @escaping () -> Void) -> some View {
        Button(action: { model.homeSel = idx; action() }) {
            HStack(spacing: 14) {
                ZStack {
                    RoundedRectangle(cornerRadius: 10)
                        .fill(colore.opacity(0.18))
                        .frame(width: 42, height: 42)
                    Image(systemName: icon).foregroundColor(colore).font(.system(size: 18))
                }
                VStack(alignment: .leading, spacing: 2) {
                    Text(titolo).font(.system(size: 16, weight: .semibold)).foregroundColor(Tema.ink(1))
                    Text(sub).font(.system(size: 12)).foregroundColor(Tema.ink(0.55))
                }
                Spacer()
                Image(systemName: "chevron.right").foregroundColor(Tema.ink(0.3))
            }
            .padding(16)
            .background(cardView { })
            // evidenziazione quando selezionata da tastiera
            .overlay(
                RoundedRectangle(cornerRadius: 16)
                    .stroke(colore.opacity(model.homeSel == idx ? 0.9 : 0), lineWidth: 2)
            )
        }
        .buttonStyle(.plain)
        .onHover { if $0 { model.homeSel = idx } }
    }

    func homeRowAvvio(_ idx: Int) -> some View {
        Button { model.homeSel = idx; go(.avvioVeloce) } label: {
            HStack(spacing: 14) {
                ZStack {
                    RoundedRectangle(cornerRadius: 10)
                        .fill(Tema.ink(0.22))
                        .frame(width: 42, height: 42)
                    Image(systemName: "bolt.fill").foregroundColor(Tema.suAccento)
                        .font(.system(size: 18))
                }
                VStack(alignment: .leading, spacing: 2) {
                    Text(model.L("sez.avvio")).font(.system(size: 16, weight: .bold))
                        .foregroundColor(Tema.suAccento)
                    Text(model.L("sez.avvio.sub")).font(.system(size: 12))
                        .foregroundColor(Tema.suAccento.opacity(0.7))
                }
                Spacer()
                Image(systemName: "chevron.right")
                    .foregroundColor(Tema.suAccento.opacity(0.5))
            }
            .padding(16)
            .background(
                RoundedRectangle(cornerRadius: 16)
                    .fill(LinearGradient(colors: [blu, accent], startPoint: .leading, endPoint: .trailing))
            )
            .overlay(
                RoundedRectangle(cornerRadius: 16)
                    .stroke(Tema.ink(1).opacity(model.homeSel == idx ? 0.9 : 0), lineWidth: 2)
            )
        }
        .buttonStyle(.plain)
        .onHover { if $0 { model.homeSel = idx } }
    }

    var backRow: some View {
        HStack {
            Spacer()
            Button { go(.home) } label: {
                HStack(spacing: 6) {
                    Image(systemName: "house.fill").font(.system(size: 12))
                    Text(model.L("home.back"))
                }
                .font(.system(size: 13, weight: .medium))
                .foregroundColor(blu)
                // area cliccabile ampia: tutto il riquadro, non solo il testo
                .padding(.horizontal, 12).padding(.vertical, 7)
                .background(RoundedRectangle(cornerRadius: 9).fill(blu.opacity(0.10)))
                .overlay(RoundedRectangle(cornerRadius: 9).stroke(blu.opacity(0.22), lineWidth: 1))
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
        }
    }

    func sezioneTitolo(_ t: String, _ icon: String) -> some View {
        HStack(spacing: 9) {
            Image(systemName: icon).foregroundColor(accent)
            Text(t).font(.system(size: 17, weight: .semibold)).foregroundColor(Tema.ink(1))
            Spacer()
        }
    }

    /// Mostra il progresso/log SOLO quando l'operazione attiva è una di quelle
    /// elencate: così il log appare subito sotto il blocco appena usato.
    @ViewBuilder
    func progressoSe(_ ops: AppModel.OpAttiva...) -> some View {
        if (model.running || model.finished) && ops.contains(model.opAttiva) {
            progressCard
        }
    }

    /// Interrompe l'operazione in corso scegliendo il metodo giusto:
    /// normalizza/ricampiona hanno stop "morbido" (finiscono il file in corso),
    /// rinomina/pulizia e le scansioni Salute si fermano subito.
    func interrompiOperazioneCorrente() {
        // durante l'Avvio veloce fermo tutta la sequenza, non solo la fase in corso
        if model.avvioInCorso { model.avvioAnnullato = true }
        switch model.opAttiva {
        case .normalizza, .ricampiona: model.cancel()
        case .rinomina, .pulizia:      model.stopNow()
        case .doppioni, .rotti:        model.stopHealth()
        case .avvio:                   model.cancel()
        case .controllo:               model.stopControllo()
        case .salute:                  model.stopSalute()
        case .nessuna:                 break
        }
    }

    // MARK: Barra di stato (in basso, piccola)
    var statusBar: some View {
        HStack(spacing: 7) {
            Circle().fill(accent).frame(width: 7, height: 7)
            Text(model.lang == .it ? "Pronto" : "Ready")
                .font(.system(size: 10, weight: .medium)).foregroundColor(Tema.ink(0.4))
            if model.running {
                Text(model.lang == .it ? "· in elaborazione…" : "· processing…").font(.system(size: 10)).foregroundColor(accent2)
            }
            Spacer()
            Text(model.tab == .normalizza || model.tab == .ricampiona
                 ? "ffmpeg · sox · mutagen" : "")
                .font(.system(size: 9)).foregroundColor(Tema.ink(0.25))
            // tema: Dark · Light (quello attivo è evidenziato)
            HStack(spacing: 2) {
                temaBottone("Dark", "moon.fill", chiaro: false)
                temaBottone("Light", "sun.max.fill", chiaro: true)
            }
            .padding(2)
            .background(Capsule().fill(Tema.ink(0.05)))
            .padding(.leading, 10)
        }
        .padding(.horizontal, 22).padding(.vertical, 7)
        .background(Tema.incavo(0.2))
        .overlay(Divider().overlay(Tema.ink(0.05)), alignment: .top)
    }

    func temaBottone(_ nome: String, _ icona: String, chiaro: Bool) -> some View {
        let attivo = model.temaChiaro == chiaro
        return Button { if !attivo { model.temaChiaro = chiaro } } label: {
            HStack(spacing: 4) {
                Image(systemName: icona).font(.system(size: 8))
                Text(nome).font(.system(size: 10, weight: attivo ? .semibold : .regular))
            }
            .foregroundColor(attivo ? Tema.ink(0.85) : Tema.ink(0.35))
            .padding(.horizontal, 8).padding(.vertical, 3)
            .background(Capsule().fill(attivo ? Tema.ink(0.10) : Color.clear))
            .contentShape(Capsule())
        }
        .buttonStyle(.plain)
    }

    // MARK: Barra schede
    // ordine logico del flusso: 1 Pulizia → 2 Ricampiona → 3 Normalizza → 4 Rinomina
    var tabBar: some View {
        VStack(spacing: 8) {
            HStack(spacing: 8) {
                tabButton(model.L("tab.pulizia"), "trash", .pulizia)
                tabButton(model.L("tab.ricampiona"), "arrow.down.right.and.arrow.up.left", .ricampiona)
                tabButton(model.L("tab.normalizza"), "waveform", .normalizza)
                tabButton(model.L("tab.rinomina"), "textformat", .rinomina)
                Spacer()
                Button { withAnimation { showFlowHelp.toggle() } } label: {
                    Image(systemName: "questionmark.circle")
                        .foregroundColor(Tema.ink(1).opacity(showFlowHelp ? 0.8 : 0.35))
                        .font(.system(size: 15))
                }.buttonStyle(.plain)
                // selettore lingua IT/EN (menu a tendina), tutto a destra
                Menu {
                    Button("Italiano") { model.lang = .it }
                    Button("English") { model.lang = .en }
                } label: {
                    HStack(spacing: 4) {
                        Image(systemName: "globe").font(.system(size: 11))
                        Text(model.lang == .it ? "IT" : "EN").font(.system(size: 11, weight: .semibold))
                    }
                    .foregroundColor(Tema.ink(0.7))
                    .padding(.horizontal, 9).padding(.vertical, 6)
                    .background(RoundedRectangle(cornerRadius: 8).fill(Tema.ink(0.05)))
                    .overlay(RoundedRectangle(cornerRadius: 8).stroke(Tema.ink(0.08), lineWidth: 1))
                }
                .menuStyle(.borderlessButton)
                .fixedSize()
            }
            if showFlowHelp {
                HStack(spacing: 7) {
                    Image(systemName: "lightbulb").foregroundColor(blu).font(.system(size: 11))
                    Text(.init(model.L("flow.help")))
                        .font(.system(size: 11)).foregroundColor(Tema.ink(0.6))
                    Spacer()
                }
                .padding(10)
                .background(RoundedRectangle(cornerRadius: 9).fill(blu.opacity(0.08)))
                .overlay(RoundedRectangle(cornerRadius: 9).stroke(blu.opacity(0.2), lineWidth: 1))
                .transition(.opacity)
            }
        }
        .padding(.horizontal, 22).padding(.vertical, 10)
    }

    func tabButton(_ title: String, _ icon: String, _ which: AppModel.Tab) -> some View {
        let active = model.tab == which
        return Button {
            if !model.running {
                withAnimation(.easeInOut(duration: 0.22)) { model.tab = which }
                model.finished = false
            }
        } label: {
            HStack(spacing: 7) {
                Image(systemName: icon).font(.system(size: 12, weight: .semibold))
                Text(title).font(.system(size: 13, weight: .semibold))
            }
            .foregroundColor(active ? Tema.ink(1) : Tema.ink(0.55))
            .padding(.horizontal, 15).padding(.vertical, 9)
            .background(
                RoundedRectangle(cornerRadius: 10)
                    .fill(active
                          ? AnyShapeStyle(LinearGradient(colors: [blu, bluSoft],
                                                         startPoint: .top, endPoint: .bottom))
                          : AnyShapeStyle(Tema.ink(0.04)))
            )
            .overlay(
                RoundedRectangle(cornerRadius: 10)
                    .stroke(active ? Tema.ink(0.18) : Tema.ink(0.06), lineWidth: 1)
            )
            .shadow(color: active ? blu.opacity(0.35) : .clear, radius: 7, x: 0, y: 3)
        }
        .buttonStyle(.plain)
        .disabled(model.running)
    }

    // sottotitolo che segue la scheda attiva
    var headerSub: String {
        switch model.tab {
        case .normalizza: return model.L("sub.normalizza")
        case .ricampiona: return model.L("sub.ricampiona")
        case .rinomina:   return model.L("sub.rinomina")
        case .pulizia:    return model.L("sub.pulizia")
        }
    }

    // MARK: Header (rifinito: logo, titolo serif, chip preset + lingua a destra)
    var header: some View {
        HStack(spacing: 15) {
            // logo: è l'icona dell'app stessa, così coincidono sempre
            Image(nsImage: NSApplication.shared.applicationIconImage)
                .resizable()
                .interpolation(.high)
                .frame(width: 52, height: 52)
                .shadow(color: accent.opacity(0.25), radius: 8, x: 0, y: 3)
            VStack(alignment: .leading, spacing: 2) {
                HStack(alignment: .firstTextBaseline, spacing: 9) {
                    Text("FonoCleaner")
                        .font(.system(size: 25, weight: .regular, design: .serif))
                        .foregroundColor(Tema.ink(1))
                        .tracking(0.2)
                    Text("1.0")
                        .font(.system(size: 11, weight: .regular))
                        .foregroundColor(Tema.ink(0.42))
                        .tracking(1.0)
                }
                Text(model.L("app.sub"))
                    .font(.system(size: 12))
                    .foregroundColor(Tema.ink(0.42))
            }
            Spacer()

            // chip PRESET
            Menu {
                ForEach(model.presets) { p in
                    Button {
                        model.applica(p)
                    } label: {
                        HStack {
                            Text(p.nome)
                            if p.id == model.presetAttivoID { Image(systemName: "checkmark") }
                        }
                    }
                }
                Divider()
                Button(model.L("preset.nuovo")) { nomeNuovoPreset = ""; showNuovoPreset = true }
                if model.presetModificato, let p = model.presetAttivo, !p.builtin {
                    Button(model.L("preset.salva")) { model.salvaPresetAttivo() }
                }
                if model.presetModificato {
                    Button(model.L("preset.salvaNuovo")) { nomeNuovoPreset = ""; showNuovoPreset = true }
                }
                if let p = model.presetAttivo, !p.builtin {
                    Button(role: .destructive) { model.eliminaPreset(p) } label: {
                        Text(model.L("preset.elimina") + " “\(p.nome)”")
                    }
                }
            } label: {
                HStack(spacing: 8) {
                    VStack(alignment: .leading, spacing: 0) {
                        Text(model.L("preset.label"))
                            .font(.system(size: 9, weight: .semibold))
                            .foregroundColor(Tema.ink(0.4))
                            .tracking(0.8)
                        HStack(spacing: 4) {
                            Text(model.presetAttivo?.nome ?? "Standard")
                                .font(.system(size: 13, weight: .semibold))
                                .foregroundColor(Tema.ink(1))
                            if model.presetModificato {
                                Circle().fill(accent2).frame(width: 5, height: 5)
                            }
                        }
                    }
                    Image(systemName: "chevron.down").font(.system(size: 8)).foregroundColor(Tema.ink(0.4))
                }
                .padding(.horizontal, 13).padding(.vertical, 7)
                .background(RoundedRectangle(cornerRadius: 10).fill(Tema.ink(0.045)))
                .overlay(RoundedRectangle(cornerRadius: 10).stroke(Tema.ink(0.08), lineWidth: 1))
            }
            .menuStyle(.borderlessButton)
            .fixedSize()

            // chip LINGUA
            Menu {
                Button("Italiano") { model.lang = .it }
                Button("English") { model.lang = .en }
            } label: {
                HStack(spacing: 5) {
                    Image(systemName: "globe").font(.system(size: 11))
                    Text(model.lang == .it ? "IT" : "EN").font(.system(size: 12, weight: .semibold))
                    Image(systemName: "chevron.down").font(.system(size: 8)).foregroundColor(Tema.ink(0.4))
                }
                .foregroundColor(Tema.ink(0.75))
                .padding(.horizontal, 11).padding(.vertical, 9)
                .background(RoundedRectangle(cornerRadius: 10).fill(Tema.ink(0.045)))
                .overlay(RoundedRectangle(cornerRadius: 10).stroke(Tema.ink(0.08), lineWidth: 1))
            }
            .menuStyle(.borderlessButton)
            .fixedSize()
        }
        .padding(.horizontal, 22).padding(.top, 18).padding(.bottom, 14)
        .alert(model.L("preset.nuovo"), isPresented: $showNuovoPreset) {
            TextField(model.L("preset.nome"), text: $nomeNuovoPreset)
            Button(model.L("preset.crea")) { model.creaPreset(nome: nomeNuovoPreset) }
            Button(model.L("annulla"), role: .cancel) { }
        }
    }

    // MARK: Ambiente
    // rinomina e pulizia non usano strumenti esterni: sempre "pronto"
    var envReadyForTab: Bool {
        switch model.tab {
        case .normalizza: return model.envReady
        case .ricampiona: return model.resampleReady && model.envReady
        case .rinomina, .pulizia: return true
        }
    }

    @ViewBuilder
    var envCard: some View {
        let ready = envReadyForTab
        let needTxt = model.tab == .normalizza ? "ffmpeg" : "ffmpeg + sox + mutagen"
        if ready && !model.bootstrapRunning {
            // STATO PRONTO: riga sottile e discreta
            HStack(spacing: 9) {
                ZStack {
                    Circle().fill(accent.opacity(0.18)).frame(width: 18, height: 18)
                    Image(systemName: "checkmark").font(.system(size: 9, weight: .bold)).foregroundColor(accent)
                }
                Text(model.L("env.ready")).font(.system(size: 11, weight: .medium)).foregroundColor(Tema.ink(0.55))
                Spacer()
            }
            .padding(.horizontal, 6)
            .transition(.opacity)
        } else {
            // IN PREPARAZIONE o PROBLEMA: card piena
            cardView {
                HStack(spacing: 13) {
                    if model.bootstrapRunning {
                        ProgressView().scaleEffect(0.7).frame(width: 20)
                    } else {
                        Circle().fill(accent2).frame(width: 10, height: 10).frame(width: 20)
                    }
                    VStack(alignment: .leading, spacing: 3) {
                        Text(model.bootstrapRunning ? model.L("env.preparing") : "\(model.L("env.notready")) (\(needTxt))")
                            .font(.system(size: 14, weight: .semibold))
                            .foregroundColor(Tema.ink(1))
                        Text(model.bootstrapStatus)
                            .font(.system(size: 11))
                            .foregroundColor(Tema.ink(0.55))
                            .lineLimit(2)
                    }
                    Spacer()
                    if !model.bootstrapRunning {
                        Button("Riprova") { model.checkEnvironment() }
                            .buttonStyle(SoftButton(color: accent2))
                    }
                }
            }
        }
    }

    // MARK: Cartella
    var folderCard: some View {
        cardView {
            VStack(alignment: .leading, spacing: 10) {
                HStack {
                    label(model.L("folder.label"))
                    Spacer()
                    if dropTargeted {
                        Text(model.L("folder.drop")).font(.system(size: 10, weight: .semibold)).foregroundColor(accent)
                    }
                }
                HStack(spacing: 12) {
                    ZStack {
                        RoundedRectangle(cornerRadius: 8).fill(blu.opacity(0.15)).frame(width: 30, height: 30)
                        Image(systemName: "folder.fill").foregroundColor(blu).font(.system(size: 13))
                    }
                    Text(model.folder?.path ?? model.L("folder.empty"))
                        .font(.system(size: 13))
                        .foregroundColor(model.folder == nil ? Tema.ink(0.4) : Tema.ink(1))
                        .lineLimit(1).truncationMode(.middle)
                    Spacer()
                    Button(model.L("folder.choose")) { pickFolder() }
                        .buttonStyle(SoftButton(color: blu))
                }
                if let w = model.spaceWarning {
                    warnRow(w)
                }
                // pulsante per aprire la cartella -NORM nel Finder (a lavoro finito)
                if model.finished && !model.isDryRun {
                    Button {
                        model.openOutputInFinder()
                    } label: {
                        HStack(spacing: 7) {
                            Image(systemName: "folder.badge.gearshape")
                            Text(model.inplace ? model.L("folder.open")
                                               : model.L("folder.openNorm"))
                                .font(.system(size: 12, weight: .semibold))
                        }.foregroundColor(accent)
                    }.buttonStyle(.plain)
                }
            }
        }
        .overlay(
            RoundedRectangle(cornerRadius: 14)
                .stroke(accent, lineWidth: dropTargeted ? 2 : 0)
        )
        .onDrop(of: ["public.file-url"], isTargeted: $dropTargeted) { providers in
            handleDrop(providers)
        }
    }

    // MARK: Parametri
    var paramsCard: some View {
        cardView {
            VStack(alignment: .leading, spacing: 16) {
                label(model.L("norm.params"))
                sliderRow(model.L("norm.target"), value: $model.targetLUFS, range: -24...(-9), step: 0.5,
                          fmt: "%.1f", hint: "LUFS = quanto forte suona il brano all'orecchio. Il livello a cui portarli tutti · consigliato: -16")
                sliderRow(model.L("norm.ceiling"), value: $model.ceiling, range: -3...0, step: 0.1,
                          fmt: "%.1f", hint: "dBTP = quanto vicino al “traboccare” (distorsione). Nessun brano lo supera · consigliato: -1.0")

                Divider().overlay(Tema.ink(0.06))

                // --- stereofonia L/R ---
                toggleRow(model.L("norm.lr"),
                          isOn: $model.lrEnabled,
                          hint: model.lrEnabled
                            ? model.L("norm.lr.on")
                            : model.L("norm.lr.off"))
                sliderRow(model.L("norm.lrthr"), value: $model.lrThreshold, range: 0...3, step: 0.1,
                          fmt: "%.1f", hint: model.L("norm.lrthr.hint"))
                    .opacity(model.lrEnabled ? 1 : 0.35)
                    .disabled(!model.lrEnabled)

                Divider().overlay(Tema.ink(0.06))

                sliderRow(model.L("norm.jobs"), value: $model.jobs, range: 1...Double(max(4, model.coreCount)), step: 1,
                          fmt: "%.0f", hint: (model.lang == .it ? "Quanti file insieme. Il tuo Mac ha \(model.coreCount) core: default impostato di conseguenza. Più alti = più veloce ma più carico; su disco esterno tienilo basso (3–4)." : "How many files at once. Your Mac has \(model.coreCount) cores: default set accordingly. Higher = faster but heavier; on an external drive keep it low (3–4)."))

                // --- salta i brani già normalizzati (marcatore FONOCLEANER_NORM) ---
                VStack(alignment: .leading, spacing: 4) {
                    Toggle(isOn: Binding(get: { model.normSaltaGia },
                                         set: { model.normSaltaGia = $0; model.segnaModificato() })) {
                        Text(model.L("norm.gia")).font(.system(size: 13, weight: .medium)).foregroundColor(Tema.ink(1))
                    }
                    .toggleStyle(SwitchToggleStyle(tint: accent))
                    Text(model.L("norm.gia.h")).font(.system(size: 10)).foregroundColor(Tema.ink(0.4))
                        .fixedSize(horizontal: false, vertical: true)
                }

                Divider().overlay(Tema.ink(0.06))

                // --- sovrascrivi originali (rischioso) ---
                VStack(alignment: .leading, spacing: 4) {
                    Toggle(isOn: Binding(
                        get: { model.inplace },
                        set: { newVal in
                            if newVal {
                                // non attivo subito: chiedo conferma col pop-up
                                showInplaceConfirm = true
                            } else {
                                model.inplace = false
                            }
                        })) {
                        HStack(spacing: 6) {
                            Image(systemName: "exclamationmark.triangle.fill")
                                .foregroundColor(model.inplace ? Tema.rosso : accent2)
                                .font(.system(size: 11))
                            Text(model.L("norm.inplace"))
                                .font(.system(size: 13, weight: .medium)).foregroundColor(Tema.ink(1))
                        }
                    }
                    .toggleStyle(SwitchToggleStyle(tint: Tema.rosso))
                    Text(model.inplace
                         ? "⚠︎ I file verranno modificati sul posto. Assicurati di avere un backup."
                         : model.L("norm.inplace.off"))
                        .font(.system(size: 10))
                        .foregroundColor(model.inplace ? Tema.rossoTenue : Tema.ink(0.4))
                }
            }
        }
        .alert(model.L("confirm.overwrite.title"), isPresented: $showInplaceConfirm) {
            Button(model.L("confirm.no"), role: .cancel) { model.inplace = false }
            Button(model.L("confirm.yes"), role: .destructive) { model.inplace = true }
        } message: {
            Text(model.L("confirm.norm.body"))
        }
    }

    // MARK: Azioni
    var actionCard: some View {
        cardView {
            HStack(spacing: 12) {
                Button {
                    model.checkSpace { model.start(dryRun: true) }
                } label: {
                    actionLabel(model.L("act.preview"), "eye", accent2)
                }
                .buttonStyle(.plain)
                .disabled(model.folder == nil || model.running || !model.envReady)

                Button {
                    model.checkSpace { model.start(dryRun: false) }
                } label: {
                    actionLabel(model.L("norm.normalize"), "bolt.fill", accent)
                }
                .buttonStyle(.plain)
                .disabled(model.folder == nil || model.running || !model.envReady)

                if model.running {
                    if !model.isDryRun {
                        Button {
                            model.togglePause()
                        } label: {
                            actionLabel(model.paused ? "Riprendi" : "Pausa",
                                        model.paused ? "play.fill" : "pause.fill", accent2)
                        }
                        .buttonStyle(.plain)
                    }
                    Button {
                        model.cancel()
                    } label: {
                        actionLabel(model.L("act.stop"), "stop.fill", Tema.rosso)
                    }
                    .buttonStyle(.plain)
                }
            }
        }
    }

    // MARK: Ricampiona e converti — parametri
    var resampleParamsCard: some View {
        cardView {
            VStack(alignment: .leading, spacing: 16) {
                label(model.L("rs.label"))
                Text(model.L("rs.desc"))
                    .font(.system(size: 11)).foregroundColor(Tema.ink(0.5))
                    .fixedSize(horizontal: false, vertical: true)

                // frequenza (lo scopo principale: 192/96 → 48 o 44.1)
                VStack(alignment: .leading, spacing: 6) {
                    Text(model.L("rs.freq")).font(.system(size: 13, weight: .medium)).foregroundColor(Tema.ink(1))
                    Picker("", selection: $model.resampleTarget) {
                        Text("48 kHz").tag(48000)
                        Text("44.1 kHz").tag(44100)
                        Text(model.L("cv.uguale")).tag(0)
                    }
                    .pickerStyle(.segmented)
                    .labelsHidden()
                    .frame(maxWidth: 320)
                    .onChange(of: model.resampleTarget) { _ in model.segnaModificato() }
                    Text(model.resampleTarget == 0 ? model.L("cv.freq.0")
                         : model.resampleTarget == 48000 ? model.L("rs.freq.48") : model.L("rs.freq.441"))
                        .font(.system(size: 10)).foregroundColor(Tema.ink(0.4))
                }

                // formato
                VStack(alignment: .leading, spacing: 6) {
                    Text(model.L("cv.formato")).font(.system(size: 13, weight: .medium)).foregroundColor(Tema.ink(1))
                    Picker("", selection: $model.convFormato) {
                        Text(model.L("cv.uguale")).tag("same")
                        Text("FLAC").tag("flac")
                        Text("AIFF").tag("aiff")
                        Text("WAV").tag("wav")
                    }
                    .pickerStyle(.segmented)
                    .labelsHidden()
                    .frame(maxWidth: 360)
                    .onChange(of: model.convFormato) { _ in model.segnaModificato() }
                    Text(model.L("cv.formato.h")).font(.system(size: 10)).foregroundColor(Tema.ink(0.4))
                }

                // compressione FLAC (solo se si converte in FLAC)
                if model.convFormato == "flac" {
                    sliderRow(model.L("cv.flac"), value: Binding(
                        get: { Double(model.convFlacLivello) },
                        set: { model.convFlacLivello = Int($0); model.segnaModificato() }),
                              range: 0...8, step: 1, fmt: "%.0f", hint: model.L("cv.flac.h"))
                }

                // profondità in bit
                VStack(alignment: .leading, spacing: 6) {
                    Text(model.L("cv.bit")).font(.system(size: 13, weight: .medium)).foregroundColor(Tema.ink(1))
                    Picker("", selection: $model.convBits) {
                        Text(model.L("cv.uguale")).tag(0)
                        Text("24 bit").tag(24)
                        Text("16 bit").tag(16)
                    }
                    .pickerStyle(.segmented)
                    .labelsHidden()
                    .frame(maxWidth: 320)
                    .onChange(of: model.convBits) { _ in model.segnaModificato() }
                    Text(model.convBits == 16 ? model.L("cv.bit.16") : model.L("cv.bit.h"))
                        .font(.system(size: 10)).foregroundColor(Tema.ink(0.4))
                }

                if !model.convHaQualcosa {
                    warnRow(model.L("cv.niente"))
                }

                sliderRow(model.L("norm.jobs"), value: $model.resampleJobs, range: 1...8, step: 1,
                          fmt: "%.0f", hint: model.L("cv.jobs.h"))

                Divider().overlay(Tema.ink(0.06))

                // sovrascrivi originali
                VStack(alignment: .leading, spacing: 4) {
                    Toggle(isOn: Binding(
                        get: { model.resampleInplace },
                        set: { newVal in
                            if newVal { showResampleInplaceConfirm = true }
                            else { model.resampleInplace = false; model.segnaModificato() }
                        })) {
                        HStack(spacing: 6) {
                            Image(systemName: "exclamationmark.triangle.fill")
                                .foregroundColor(model.resampleInplace ? Tema.rosso : accent2)
                                .font(.system(size: 11))
                            Text(model.L("rs.inplace"))
                                .font(.system(size: 13, weight: .medium)).foregroundColor(Tema.ink(1))
                        }
                    }
                    .toggleStyle(SwitchToggleStyle(tint: Tema.rosso))
                    Text(model.resampleInplace ? model.L("rs.inplace.on") : model.L("rs.inplace.off"))
                        .font(.system(size: 10))
                        .foregroundColor(model.resampleInplace ? Tema.rossoTenue : Tema.ink(0.4))
                }
            }
        }
        .alert(model.L("confirm.overwrite.title"), isPresented: $showResampleInplaceConfirm) {
            Button(model.L("confirm.no"), role: .cancel) { model.resampleInplace = false }
            Button(model.L("confirm.yes"), role: .destructive) { model.resampleInplace = true; model.segnaModificato() }
        } message: {
            Text(model.L("confirm.rs.body"))
        }
    }

    // MARK: Ricampiona — azioni
    var resampleActionCard: some View {
        cardView {
            HStack(spacing: 12) {
                Button {
                    model.startResample(dryRun: true)
                } label: {
                    actionLabelRS(model.L("act.preview"), "eye", accent2)
                }
                .buttonStyle(.plain)
                .disabled(model.folder == nil || model.running || !model.resampleReady || !model.convHaQualcosa)

                Button {
                    // verifica spazio prima di partire (come la normalizzazione):
                    // in cartella parallela serve spazio; in-place no
                    if model.resampleInplace { model.startResample(dryRun: false) }
                    else { model.checkSpace { model.startResample(dryRun: false) } }
                } label: {
                    actionLabelRS(model.L("rs.resample"), "arrow.triangle.2.circlepath", accent)
                }
                .buttonStyle(.plain)
                .disabled(model.folder == nil || model.running || !model.resampleReady)

                if model.running {
                    if !model.isDryRun {
                        Button { model.togglePause() } label: {
                            actionLabelRS(model.paused ? "Riprendi" : "Pausa",
                                          model.paused ? "play.fill" : "pause.fill", accent2)
                        }.buttonStyle(.plain)
                    }
                    Button { model.cancel() } label: {
                        actionLabelRS(model.L("act.stop"), "stop.fill", Tema.rosso)
                    }.buttonStyle(.plain)
                }
            }
        }
    }

    // etichetta azione per il ricampiona (abilitazione legata a resampleReady)
    func actionLabelRS(_ t: String, _ icon: String, _ c: Color) -> some View {
        BottoneGrande(testo: t, icona: icon, colore: c, spento: (model.folder == nil || !model.resampleReady))
    }

    // MARK: Rinomina — parametri
    var renameParamsCard: some View {
        VStack(spacing: 18) {
            cardView {
                VStack(alignment: .leading, spacing: 14) {
                    label(model.L("ren.chain"))
                    Text(model.L("ren.chain.desc"))
                        .font(.system(size: 11)).foregroundColor(Tema.ink(0.5))

                    checkRow(model.L("ren.special"), $model.renSpeciali,
                             model.L("ren.special.h"))
                    checkRow(model.L("ren.backslash"), $model.renBackslash,
                             model.L("ren.backslash.h"))
                    checkRow(model.L("ren.underscore"), $model.renUnderscore,
                             model.L("ren.underscore.h"))
                    checkRow(model.L("ren.markers"), $model.renMarcatori,
                             model.L("ren.markers.h"))
                    checkRow(model.L("ren.comma"), $model.renVirgola,
                             model.L("ren.comma.h"))
                    checkRow(model.L("ren.spaces"), $model.renSpazi,
                             model.L("ren.spaces.h"))
                    checkRow(model.L("ren.capfold"), $model.renCapCartelle,
                             model.L("ren.capfold.h"))
                    checkRow(model.L("ren.capfile"), $model.renCapFile,
                             model.L("ren.capfile.h"))
                }
            }

        }
    }

    // MARK: Rinomina — azioni
    var renameActionCard: some View {
        cardView {
            HStack(spacing: 12) {
                Button { model.startRename(dryRun: false) } label: {
                    actionLabelRen(model.L("act.apply"), "checkmark", accent)
                }
                .buttonStyle(.plain)
                .disabled(model.folder == nil || model.running || model.renameOps().isEmpty)

                if model.running {
                    Button { model.stopNow() } label: {
                        actionLabelRen(model.L("act.stop"), "stop.fill", danger)
                    }.buttonStyle(.plain)
                }
            }
        }
    }

    func actionLabelRen(_ t: String, _ icon: String, _ c: Color) -> some View {
        BottoneGrande(testo: t, icona: icon, colore: c, spento: model.folder == nil)
    }

    // MARK: Pulizia — parametri
    var danger: Color { Tema.rosso }
    var cleanupParamsCard: some View {
        cardView {
            VStack(alignment: .leading, spacing: 14) {
                label(model.L("cl.what"))
                Text(model.L("cl.desc"))
                    .font(.system(size: 11)).foregroundColor(Tema.ink(0.5))

                checkRow("File ._* (AppleDouble)", $model.pulDotUnderscore,
                         model.L("cl.dotunder.h"))
                checkRow("File .DS_Store", $model.pulDsStore,
                         model.L("cl.dsstore.h"))
                checkRow("File non-audio", $model.pulNonAudio,
                         (model.lang == .it ? "Tutto ciò che non è wav, flac, aif, aiff, m4a (immagini, pdf, testi…). Con Quarantena li puoi ancora controllare dopo." : "Anything that isn't wav, flac, aif, aiff, m4a (images, pdf, text…). With Quarantine you can still check them afterwards."))

                // estensioni personalizzate
                checkRow(model.L("cl.custom"), $model.pulCustom,
                         model.L("cl.custom.h"))
                if model.pulCustom {
                    TextField("es. mp3 txt jpg", text: $model.pulExt)
                        .textFieldStyle(.roundedBorder)
                        .font(.system(size: 12, design: .monospaced))
                        .padding(.leading, 25)
                    Text(model.L("cl.custom.note"))
                        .font(.system(size: 10)).foregroundColor(Tema.ink(0.4))
                        .padding(.leading, 25)
                }

                Divider().overlay(Tema.ink(0.06))

                // modalità globale
                VStack(alignment: .leading, spacing: 6) {
                    Text(model.L("cl.mode")).font(.system(size: 13, weight: .medium)).foregroundColor(Tema.ink(1))
                    Picker("", selection: $model.pulCancella) {
                        Text(model.L("cl.mode.quar")).tag(false)
                        Text(model.L("cl.mode.del")).tag(true)
                    }
                    .pickerStyle(.segmented)
                    .frame(maxWidth: 240)
                    Text(model.pulCancella ? model.L("cl.mode.del.h") : model.L("cl.mode.quar.h"))
                        .font(.system(size: 10))
                        .foregroundColor(model.pulCancella ? Tema.rossoTenue : Tema.ink(0.4))
                }
            }
        }
    }

    // MARK: Pulizia — azioni
    var cleanupActionCard: some View {
        cardView {
            HStack(spacing: 12) {
                Button { model.startCleanup(dryRun: false) } label: {
                    actionLabelRen(model.pulCancella ? model.L("cl.delete") : model.L("cl.quar"),
                                   model.pulCancella ? "trash.fill" : "tray.and.arrow.down",
                                   model.pulCancella ? danger : accent)
                }
                .buttonStyle(.plain)
                .disabled(model.folder == nil || model.running
                           || !(model.pulDotUnderscore || model.pulDsStore || model.pulNonAudio || model.pulCustom))

                if model.running {
                    Button { model.stopNow() } label: {
                        actionLabelRen(model.L("act.stop"), "stop.fill", danger)
                    }.buttonStyle(.plain)
                }
            }
        }
    }

    // riga con checkbox per la catena
    func checkRow(_ title: String, _ isOn: Binding<Bool>, _ hint: String) -> some View {
        Button { isOn.wrappedValue.toggle(); model.segnaModificato() } label: {
            HStack(alignment: .top, spacing: 10) {
                Image(systemName: isOn.wrappedValue ? "checkmark.square.fill" : "square")
                    .foregroundColor(isOn.wrappedValue ? accent : Tema.ink(0.3))
                    .font(.system(size: 15))
                VStack(alignment: .leading, spacing: 1) {
                    Text(title).font(.system(size: 13, weight: .medium)).foregroundColor(Tema.ink(1))
                    Text(hint).font(.system(size: 10)).foregroundColor(Tema.ink(0.4))
                }
                Spacer()
            }
        }.buttonStyle(.plain)
    }

    // MARK: Progresso
    var progressCard: some View {
        cardView {
            VStack(alignment: .leading, spacing: 12) {
                HStack {
                    label(model.isDryRun ? model.L("prog.preview") : model.L("prog.progress"))
                    Spacer()
                    // controlli di interruzione, visibili mentre l'operazione gira
                    if model.running {
                        // Pausa/Riprendi solo per le operazioni che la supportano
                        // (normalizza, ricampiona: usano la cartella di controllo)
                        if model.opAttiva == .normalizza || model.opAttiva == .ricampiona {
                            Button { model.togglePause() } label: {
                                HStack(spacing: 4) {
                                    Image(systemName: model.paused ? "play.fill" : "pause.fill").font(.system(size: 10))
                                    Text(model.paused ? model.L("ctrl.riprendi") : model.L("ctrl.pausa")).font(.system(size: 11, weight: .semibold))
                                }
                                .foregroundColor(accent2)
                                .padding(.horizontal, 10).padding(.vertical, 5)
                                .background(RoundedRectangle(cornerRadius: 7).fill(accent2.opacity(0.12)))
                            }.buttonStyle(.plain)
                        }
                        Button { interrompiOperazioneCorrente() } label: {
                            HStack(spacing: 4) {
                                Image(systemName: "stop.fill").font(.system(size: 10))
                                Text(model.L("ctrl.interrompi")).font(.system(size: 11, weight: .semibold))
                            }
                            .foregroundColor(rosso)
                            .padding(.horizontal, 10).padding(.vertical, 5)
                            .background(RoundedRectangle(cornerRadius: 7).fill(rosso.opacity(0.12)))
                        }.buttonStyle(.plain)
                    }
                    if !model.etaText.isEmpty && model.running {
                        Text(model.etaText)
                            .font(.system(size: 11, weight: .medium))
                            .foregroundColor(accent2)
                    }
                    // Pulizia e Rinomina avanzano per cartelle: mostro la percentuale
                    if model.opAttiva == .salute && model.totalCount == 0 {
                        EmptyView()               // operazioni istantanee (Togli, Elimina…)
                    } else if model.opAttiva == .rinomina || model.opAttiva == .pulizia {
                        Text("\(Int((model.progress * 100).rounded()))%")
                            .font(.system(size: 12, weight: .medium, design: .monospaced))
                            .foregroundColor(Tema.ink(0.7))
                    } else {
                        Text("\(model.doneCount) / \(model.totalCount)")
                            .font(.system(size: 12, weight: .medium, design: .monospaced))
                            .foregroundColor(Tema.ink(0.7))
                    }
                }
                GeometryReader { geo in
                    ZStack(alignment: .leading) {
                        Capsule().fill(Tema.ink(0.08))
                        Capsule().fill(accent)
                            .frame(width: geo.size.width * CGFloat(model.progress))
                            .animation(.easeOut(duration: 0.25), value: model.progress)
                    }
                }.frame(height: 8)

                // contatori live per categoria (solo nel run reale)
                if !model.isDryRun && (model.doneCount > 0 || model.finished) {
                    HStack(spacing: 14) {
                        switch model.opAttiva {
                        case .normalizza:
                            countChip(model.L("cnt.raised"), model.cAlzati, accent)
                            countChip(model.L("cnt.lowered"), model.cAbbassati, accent)
                            countChip(model.L("cnt.unchanged"), model.cCopiati, Tema.ink(0.5))
                            if model.cLr > 0 { countChip(model.L("cnt.lronly"), model.cLr, accent2) }
                        case .ricampiona:
                            countChip(model.L("cnt.resampled"), model.cAlzati, accent)
                            if model.cCopiati > 0 { countChip(model.L("cnt.unchanged"), model.cCopiati, Tema.ink(0.5)) }
                        case .rinomina:
                            countChip(model.L("cnt.renamed"), model.cAlzati, accent)
                        case .pulizia:
                            countChip(model.pulCancella ? model.L("cnt.deleted") : model.L("cnt.quarantined"), model.doneOK, accent)
                        case .doppioni:
                            countChip(model.L("cnt.pairs"), model.coppieDoppioni.count, accent)
                        case .rotti, .salute:
                            if model.cRiparati > 0 { countChip(model.L("cnt.repaired"), model.cRiparati, accent) }
                            if model.cQuar > 0 { countChip(model.L("cnt.quarantined"), model.cQuar, accent2) }
                        case .avvio, .nessuna, .controllo:
                            EmptyView()
                        }
                        if model.cGia > 0 { countChip(model.L("cnt.gia"), model.cGia, accent) }
                        if model.cSaltati > 0 { countChip(model.L("cnt.skipped"), model.cSaltati, Tema.ink(0.5)) }
                    }
                }

                // barra sopra il log: filtro model.L("log.onlyerr")
                HStack(spacing: 8) {
                    Text("LOG").font(.system(size: 10, weight: .bold)).tracking(1.0).foregroundColor(Tema.ink(0.35))
                    if !model.fails.isEmpty {
                        Text("\(model.fails.count) \(model.L("log.errors"))").font(.system(size: 10, weight: .semibold)).foregroundColor(accent2)
                    }
                    Spacer()
                    Button { soloErrori.toggle() } label: {
                        HStack(spacing: 5) {
                            Image(systemName: soloErrori ? "checkmark.square.fill" : "square")
                                .font(.system(size: 11)).foregroundColor(soloErrori ? accent2 : Tema.ink(0.3))
                            Text(model.L("log.onlyerr")).font(.system(size: 10)).foregroundColor(Tema.ink(0.5))
                        }
                    }.buttonStyle(.plain)
                }

                ScrollViewReader { sp in
                    ScrollView {
                        VStack(alignment: .leading, spacing: 2) {
                            ForEach(Array(logMostrato.enumerated()), id: \.offset) { i, line in
                                Text(line)
                                    .font(.system(size: 11, design: .monospaced))
                                    .foregroundColor(line.hasPrefix("FAIL") ? accent2 : Tema.ink(0.6))
                                    .id(i)
                            }
                        }.frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .frame(height: 150)
                    .onChange(of: model.log.count) { _ in
                        if let last = logMostrato.indices.last { withAnimation { sp.scrollTo(last, anchor: .bottom) } }
                    }
                }
                .padding(10)
                .background(RoundedRectangle(cornerRadius: 8).fill(Tema.incavo(0.3)))

                if !model.fails.isEmpty {
                    warnRow("\(model.fails.count) file non elaborati. Gli originali sono intatti.")
                }
            }
        }
    }

    // MARK: Strumenti
    // Passo finale della normalizzazione: verifica che la -NORM sia completa,
    // e (solo quando sei sicuro) cancella gli originali per liberare spazio.
    // Compare solo a lavoro finito e solo se NON si è sovrascritto in-place.
    var toolsCard: some View {
        Group {
            if model.finished && !model.isDryRun && !model.inplace {
                cardView {
                    VStack(alignment: .leading, spacing: 14) {
                        label(model.L("fin.label"))
                        Text(model.L("fin.desc"))
                            .font(.system(size: 11)).foregroundColor(Tema.ink(0.5))

                        toolRow(model.L("fin.verify"), model.L("fin.verify.sub"),
                                "checkmark.seal") { model.runVerify() }
                        if let v = model.verifyResult {
                            Text(v).font(.system(size: 12)).foregroundColor(v.hasPrefix("✓") ? accent : accent2)
                        }
                        Divider().overlay(Tema.ink(0.06))
                        Button {
                            deleteTypedText = ""
                            showDeleteConfirm = true
                        } label: {
                            HStack {
                                Image(systemName: "trash.fill").foregroundColor(danger)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(model.L("fin.delete")).font(.system(size:13,weight:.semibold)).foregroundColor(Tema.ink(1))
                                    Text(model.L("fin.delete.sub"))
                                        .font(.system(size:10)).foregroundColor(Tema.ink(0.45))
                                }
                                Spacer()
                            }
                        }.buttonStyle(.plain)
                        .disabled(model.folder == nil)
                    }
                }
            }
        }
        .sheet(isPresented: $showDeleteConfirm) { deleteSheet }
    }

    // MARK: Sheet cancellazione
    var deleteSheet: some View {
        VStack(spacing: 18) {
            Image(systemName: "exclamationmark.triangle.fill")
                .font(.system(size: 40)).foregroundColor(accent2)
            Text(model.L("del.title"))
                .font(.system(size: 18, weight: .bold)).foregroundColor(Tema.ink(1))
            Text(model.L("del.body"))
                .font(.system(size: 12)).foregroundColor(Tema.ink(0.6))
                .multilineTextAlignment(.center)
            Text(model.L("del.type"))
                .font(.system(size: 12)).foregroundColor(Tema.ink(0.7))
            TextField("", text: $deleteTypedText)
                .textFieldStyle(.roundedBorder).frame(width: 200)
            HStack(spacing: 12) {
                Button(model.L("del.cancel")) { showDeleteConfirm = false }
                    .buttonStyle(SoftButton(color: Tema.ink(0.2)))
                Button(model.L("del.confirm")) {
                    model.deleteSource(confirmed: deleteTypedText == "ELIMINA")
                    showDeleteConfirm = false
                }
                .buttonStyle(SoftButton(color: Tema.rosso))
                .disabled(deleteTypedText != "ELIMINA")
            }
        }
        .padding(30).frame(width: 420)
        .background(card)
    }

    // MARK: componenti
    func cardView<C: View>(@ViewBuilder _ content: () -> C) -> some View {
        content()
            .padding(18)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(
                RoundedRectangle(cornerRadius: 16)
                    .fill(LinearGradient(colors: [cardTop, card], startPoint: .top, endPoint: .bottom))
            )
            .overlay(
                RoundedRectangle(cornerRadius: 16)
                    .stroke(LinearGradient(colors: [Tema.ink(0.08), Tema.ink(0.02)],
                                           startPoint: .top, endPoint: .bottom), lineWidth: 1)
            )
            .shadow(color: Color.black.opacity(0.25), radius: 10, x: 0, y: 4)
    }

    func label(_ t: String) -> some View {
        HStack(spacing: 7) {
            RoundedRectangle(cornerRadius: 1.5)
                .fill(LinearGradient(colors: [accent, blu], startPoint: .top, endPoint: .bottom))
                .frame(width: 3, height: 12)
            Text(t).font(.system(size: 11, weight: .bold)).tracking(1.2)
                .foregroundColor(Tema.ink(0.45))
        }
    }

    func sliderRow(_ name: String, value: Binding<Double>, range: ClosedRange<Double>,
                   step: Double, fmt: String, hint: String) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(name).font(.system(size: 13, weight: .medium)).foregroundColor(Tema.ink(1))
                Spacer()
                Text(String(format: fmt, value.wrappedValue))
                    .font(.system(size: 13, weight: .semibold, design: .monospaced))
                    .foregroundColor(accent)
            }
            Slider(value: value, in: range, step: step).tint(accent)
                .onChange(of: value.wrappedValue) { _ in model.segnaModificato() }
            Text(hint).font(.system(size: 10)).foregroundColor(Tema.ink(0.4))
        }
    }

    func toggleRow(_ name: String, isOn: Binding<Bool>, hint: String) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Toggle(isOn: isOn) {
                Text(name).font(.system(size: 13, weight: .medium)).foregroundColor(Tema.ink(1))
            }
            .toggleStyle(SwitchToggleStyle(tint: accent))
            .onChange(of: isOn.wrappedValue) { _ in model.segnaModificato() }
            Text(hint).font(.system(size: 10)).foregroundColor(Tema.ink(0.4))
        }
    }

    // sfondo curato per i pulsanti grandi: gradiente verticale + ombra colorata
    func bigButtonBG(_ c: Color) -> some View {
        RoundedRectangle(cornerRadius: 11)
            .fill(LinearGradient(colors: [c, c.opacity(0.82)], startPoint: .top, endPoint: .bottom))
            .shadow(color: c.opacity(0.35), radius: 7, x: 0, y: 3)
    }

    func actionLabel(_ t: String, _ icon: String, _ c: Color) -> some View {
        BottoneGrande(testo: t, icona: icon, colore: c, spento: (model.folder == nil || !model.envReady))
    }

    func toolRow(_ title: String, _ sub: String, _ icon: String, _ action: @escaping () -> Void) -> some View {
        Button(action: action) {
            HStack {
                Image(systemName: icon).foregroundColor(accent).frame(width: 22)
                VStack(alignment: .leading, spacing: 2) {
                    Text(title).font(.system(size: 13, weight: .semibold)).foregroundColor(Tema.ink(1))
                    Text(sub).font(.system(size: 10)).foregroundColor(Tema.ink(0.45))
                }
                Spacer()
                Image(systemName: "play.circle").foregroundColor(Tema.ink(0.3))
            }
        }.buttonStyle(.plain).disabled(model.folder == nil)
    }

    func countChip(_ name: String, _ n: Int, _ c: Color) -> some View {
        VStack(spacing: 1) {
            Text("\(n)").font(.system(size: 15, weight: .bold, design: .monospaced)).foregroundColor(c)
            Text(name).font(.system(size: 9)).foregroundColor(Tema.ink(0.4))
        }
    }

    func warnRow(_ t: String) -> some View {
        HStack(spacing: 8) {
            Image(systemName: "exclamationmark.triangle.fill").foregroundColor(accent2).font(.system(size:11))
            Text(t).font(.system(size: 11)).foregroundColor(accent2)
        }
    }

    // MARK: - Barra preset (sempre visibile sotto l'header)
    @State private var showNuovoPreset = false
    @State private var nomeNuovoPreset = ""

    // risultati doppioni: coppie con scelta
    var doppioniResultCard: some View {
        Group {
            if !model.coppieDoppioni.isEmpty {
                cardView {
                    VStack(alignment: .leading, spacing: 10) {
                        Text(model.L("sal.coppie") + " (\(model.coppieDoppioni.count))")
                            .font(.system(size: 14, weight: .semibold)).foregroundColor(Tema.ink(1))
                        ForEach(Array(model.coppieDoppioni.enumerated()), id: \.offset) { _, c in
                            VStack(alignment: .leading, spacing: 3) {
                                Text("\(c.sim)% — \(c.a)").font(.system(size: 12)).foregroundColor(Tema.ink(0.9))
                                Text("⇆ \(c.b)").font(.system(size: 12)).foregroundColor(Tema.ink(0.6))
                            }
                            .padding(.vertical, 4)
                            Divider().overlay(Tema.ink(0.05))
                        }
                        Text(model.L("sal.coppie.nota")).font(.system(size: 11)).foregroundColor(Tema.ink(0.45))
                    }
                }
            }
        }
    }

    // MARK: - AVVIO VELOCE card
    var avvioVeloceCard: some View {
        cardView {
            VStack(alignment: .leading, spacing: 14) {
                Text(model.L("sez.avvio")).font(.system(size: 17, weight: .bold)).foregroundColor(Tema.ink(1))
                // la cartella si sceglie nella scheda in alto, comune a tutti i pannelli
                // riepilogo essenziale col preset attivo
                VStack(alignment: .leading, spacing: 8) {
                    Text(model.L("avvio.usa") + " “\(model.presetAttivo?.nome ?? "Standard")”")
                        .font(.system(size: 13, weight: .semibold)).foregroundColor(accent)
                    riepilogoRiga("speaker.wave.2.fill", model.L("sez.suono"), accent)
                    riepilogoRiga("textformat", model.L("sez.ordine"), blu)
                    riepilogoRiga("cross.case.fill", model.L("sez.salute"), accent2)
                }
                if model.avvioCalcolo {
                    HStack(spacing: 8) {
                        ProgressView().controlSize(.small)
                        Text(model.L("avv.preparo")).font(.system(size: 13)).foregroundColor(Tema.ink(0.7))
                    }
                    .padding(.vertical, 6)
                } else {
                    Button {
                        model.preparaAvvioVeloce()
                    } label: {
                        actionLabel(model.L("avvio.vai"), "bolt.fill", accent)
                    }
                    .buttonStyle(.plain)
                    .disabled(model.folder == nil || model.running || !model.envReady)
                }
                Text(model.L("avvio.conferma")).font(.system(size: 11)).foregroundColor(Tema.ink(0.45))
            }
        }
    }

    // MARK: - Finestra di conferma dell'Avvio veloce
    var avvioConfermaSheet: some View {
        let gb: (Int64) -> String = { ByteCountFormatter.string(fromByteCount: $0, countStyle: .file) }
        let kHz = model.convHaQualcosa ? model.convSuffisso.replacingOccurrences(of: "-", with: " · ")
                                       : model.L("cv.nessuna")
        let lufs = String(format: "%.0f", model.targetLUFS)
        var salute: [String] = []
        if model.salRotti { salute.append(model.L("avv.salute.rot")) }
        if model.salDoppioni { salute.append(model.L("avv.salute.dop")) }
        let nomeCopia = model.folder.map { model.nomeCopia(per: $0).lastPathComponent } ?? ""

        return VStack(alignment: .leading, spacing: 16) {
            // titolo
            HStack(spacing: 10) {
                Image(systemName: "bolt.fill").foregroundColor(accent).font(.system(size: 18))
                Text(model.L("avv.titolo")).font(.system(size: 18, weight: .semibold)).foregroundColor(Tema.ink(1))
            }
            VStack(alignment: .leading, spacing: 3) {
                Text(model.folder?.lastPathComponent ?? "").font(.system(size: 13, weight: .medium)).foregroundColor(Tema.ink(1))
                Text(model.L("avvio.usa") + " “\(model.presetAttivo?.nome ?? "Standard")”")
                    .font(.system(size: 12)).foregroundColor(Tema.ink(0.5))
            }

            // cosa succederà, fase per fase
            VStack(alignment: .leading, spacing: 10) {
                confermaRiga("speaker.wave.2.fill", accent, model.L("sez.suono"),
                             String(format: model.L("avv.suono"), model.avvioFileAudio, kHz, lufs))
                confermaRiga("textformat", blu, model.L("sez.ordine"),
                             String(format: model.L("avv.ordine"), model.avvioFileServizio, model.avvioRinomine))
                confermaRiga("cross.case.fill", accent2, model.L("sez.salute"),
                             salute.isEmpty ? model.L("avv.salute.off")
                                            : String(format: model.L("avv.salute"), model.avvioFileAudio, salute.joined(separator: " + ")))
            }
            .padding(14)
            .background(RoundedRectangle(cornerRadius: 12).fill(Tema.ink(0.04)))

            // dove lavorare
            VStack(alignment: .leading, spacing: 8) {
                Text(model.L("avv.dove")).font(.system(size: 12, weight: .semibold)).foregroundColor(Tema.ink(0.6))
                Picker("", selection: $model.avvioSuCopia) {
                    Text(model.L("avv.copia")).tag(true)
                    Text(model.L("avv.originali")).tag(false)
                }
                .pickerStyle(.radioGroup)
                .labelsHidden()
                if model.avvioSuCopia {
                    Text(String(format: model.L("avv.copia.desc"), nomeCopia))
                        .font(.system(size: 11)).foregroundColor(Tema.ink(0.55))
                    if model.avvioLiberi > 0 {
                        Text(String(format: model.L("avv.spazio"), gb(model.avvioByte), gb(model.avvioLiberi)))
                            .font(.system(size: 11))
                            .foregroundColor(model.avvioSpazioOK ? Tema.ink(0.45) : rosso)
                    }
                    if !model.avvioSpazioOK {
                        Text(model.L("avv.spazio.no")).font(.system(size: 11, weight: .semibold)).foregroundColor(rosso)
                    }
                } else {
                    Text(model.L("avv.originali.desc"))
                        .font(.system(size: 11)).foregroundColor(accent2)
                }
            }

            // pulsanti
            HStack {
                Spacer()
                Button(model.L("annulla")) { model.avvioAnteprima = false }
                    .keyboardShortcut(.cancelAction)
                Button(model.L("avvio.vai")) { model.avvioVeloceEsegui() }
                    .keyboardShortcut(.defaultAction)
                    .disabled(model.avvioSuCopia && !model.avvioSpazioOK)
            }
        }
        .padding(24)
        .frame(width: 460)
        .background(bg)
        .preferredColorScheme(Tema.chiaro ? .light : .dark)
    }

    func confermaRiga(_ icon: String, _ c: Color, _ titolo: String, _ testo: String) -> some View {
        HStack(alignment: .top, spacing: 10) {
            Image(systemName: icon).foregroundColor(c).font(.system(size: 13)).frame(width: 18)
            VStack(alignment: .leading, spacing: 2) {
                Text(titolo).font(.system(size: 13, weight: .semibold)).foregroundColor(Tema.ink(1))
                Text(testo).font(.system(size: 12)).foregroundColor(Tema.ink(0.65))
                    .fixedSize(horizontal: false, vertical: true)
            }
            Spacer(minLength: 0)
        }
    }

    func riepilogoRiga(_ icon: String, _ t: String, _ c: Color) -> some View {
        HStack(spacing: 9) {
            Image(systemName: icon).foregroundColor(c).font(.system(size: 13)).frame(width: 18)
            Text(t).font(.system(size: 13)).foregroundColor(Tema.ink(0.85))
            Spacer()
        }
    }

    // MARK: - CONTROLLO LIBRERIA (stile CleanMyMac)
    var controlloCard: some View {
        cardView {
            VStack(alignment: .leading, spacing: 14) {
                label(model.L("ctl.label"))
                Text(model.L("ctl.desc"))
                    .font(.system(size: 11)).foregroundColor(Tema.ink(0.5))
                    .fixedSize(horizontal: false, vertical: true)
                HStack(alignment: .top, spacing: 22) {
                    // colonna 1: controllo rapido (nomi e intestazioni, pochi secondi)
                    VStack(alignment: .leading, spacing: 10) {
                        ctlGruppo(model.L("ctl.rapido"))
                        ctlVoce(model.L("ctl.vuote"), model.L("ctl.vuote.d"), $model.ctlVuote, lento: false)
                        ctlVoce(model.L("ctl.lunghi"), model.L("ctl.lunghi.d"), $model.ctlLunghi, lento: false)
                        ctlVoce(model.L("ctl.lossy"), model.L("ctl.lossy.d"), $model.ctlLossy, lento: false)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    // colonna 2: controllo approfondito (ascolta ogni file, lento)
                    VStack(alignment: .leading, spacing: 10) {
                        ctlGruppo(model.L("ctl.appro"))
                        ctlVoce(model.L("ctl.chk.rotti"), model.L("ctl.chk.rotti.h"), $model.ctrlRotti)
                        ctlVoce(model.L("ctl.chk.dop"), model.L("ctl.chk.dop.h"), $model.ctrlDoppioni)
                        ctlVoce(model.L("ctl.chk.mono"), model.L("ctl.chk.mono.h"), $model.ctrlMono)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }

                // file ascoltati insieme (file rotti): default sul computer, come in Normalizza
                sliderRow(model.L("norm.jobs"), value: $model.ctlJobs, range: 1...Double(max(4, model.coreCount)),
                          step: 1, fmt: "%.0f",
                          hint: String(format: model.L("ctl.jobs.h"), max(2, min(8, model.coreCount / 2)), model.coreCount))
                    .disabled(model.ctrlInCorso)
                Button { model.avviaControllo() } label: {
                    actionLabel(model.L("ctl.avvia"), "stethoscope", accent)
                }
                .buttonStyle(.plain)
                .disabled(model.folder == nil || model.running || model.ctrlInCorso || !model.resampleReady)
            }
        }
    }

    // ── 3. Riparazioni: interventi sui file (separati dai controlli, che non toccano niente)
    @State private var confermaTraktor = false
    var riparazioniCard: some View {
        let n = model.traktorTrovati
        return cardView {
            VStack(alignment: .leading, spacing: 12) {
                label(model.L("rip.label"))
                Text(model.L("rip.desc"))
                    .font(.system(size: 11)).foregroundColor(Tema.ink(0.5))
                    .fixedSize(horizontal: false, vertical: true)
                ripVoce(model.L("ctl.traktor"), model.L("ctl.traktor.d"),
                        esito: n.map { $0 == 0 ? model.L("rip.traktor.nessuno")
                                               : String(format: model.L("rip.traktor.trovati"), $0) },
                        coloreEsito: (n ?? 0) == 0 ? accent : accent2)
                Button {
                    if (n ?? 0) > 0 { confermaTraktor = true } else { model.cercaTraktor() }
                } label: {
                    BottoneGrande(testo: (n ?? 0) > 0 ? model.L("ctl.correggi") : model.L("rip.cerca"),
                                  icona: (n ?? 0) > 0 ? "wrench.and.screwdriver.fill" : "magnifyingglass",
                                  colore: (n ?? 0) > 0 ? accent2 : accent)
                }.buttonStyle(.plain)
            }
        }
        .disabled(model.folder == nil || model.running || model.ctrlInCorso)
        .alert(model.L("rip.conferma.titolo"), isPresented: $confermaTraktor) {
            Button(model.L("confirm.no"), role: .cancel) { }
            Button(model.L("ctl.correggi"), role: .destructive) { model.correggiTraktor() }
        } message: {
            Text(String(format: model.L("rip.conferma.testo"), model.traktorTrovati ?? 0))
        }
    }

    func ripVoce(_ titolo: String, _ desc: String, esito: String?, coloreEsito: Color) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(titolo).font(.system(size: 13, weight: .medium)).foregroundColor(Tema.ink(1))
            Text(desc).font(.system(size: 10)).foregroundColor(Tema.ink(0.45))
                .fixedSize(horizontal: false, vertical: true)
            if let e = esito {
                Text(e).font(.system(size: 11, weight: .semibold)).foregroundColor(coloreEsito).padding(.top, 4)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }

    /// Voce del controllo: con `isOn` è un controllo lento da spuntare,
    /// senza è uno di quelli che si fanno sempre.
    func ctlVoce(_ titolo: String, _ desc: String, _ isOn: Binding<Bool>? = nil, lento: Bool = true,
                 traktor: Bool = false) -> some View {
        // etichetta: "lento" per i controlli che ascoltano ogni file, "a scelta" per Traktor,
        // nessuna per le voci veloci (accese di base)
        let tag: String? = lento ? "ctl.tag.lento" : (traktor ? "ctl.tag.scelta" : nil)
        let tc: Color = lento ? accent2 : blu
        return Button { isOn?.wrappedValue.toggle(); model.segnaModificato() } label: {
            HStack(alignment: .top, spacing: 10) {
                if let b = isOn {
                    Image(systemName: b.wrappedValue ? "checkmark.square.fill" : "square")
                        .foregroundColor(b.wrappedValue ? accent : Tema.ink(0.3))
                        .font(.system(size: 15))
                } else {
                    Image(systemName: "checkmark").foregroundColor(accent.opacity(0.6))
                        .font(.system(size: 12, weight: .semibold)).frame(width: 15)
                }
                VStack(alignment: .leading, spacing: 1) {
                    HStack(spacing: 6) {
                        Text(titolo).font(.system(size: 13, weight: .medium)).foregroundColor(Tema.ink(1))
                        if let tg = tag {
                            Text(model.L(tg))
                                .font(.system(size: 8, weight: .bold))
                                .foregroundColor(tc)
                                .padding(.horizontal, 5).padding(.vertical, 1)
                                .background(RoundedRectangle(cornerRadius: 4).fill(tc.opacity(0.12)))
                        }
                    }
                    Text(desc).font(.system(size: 10)).foregroundColor(Tema.ink(0.4))
                        .fixedSize(horizontal: false, vertical: true)
                }
                Spacer()
            }
        }
        .buttonStyle(.plain)
        .disabled(model.ctrlInCorso)      // le voci "sempre" non fanno niente al clic
    }

    func ctlCheck(_ t: String, _ isOn: Binding<Bool>) -> some View {
        Button { isOn.wrappedValue.toggle() } label: {
            HStack(spacing: 10) {
                Image(systemName: isOn.wrappedValue ? "checkmark.square.fill" : "square")
                    .foregroundColor(isOn.wrappedValue ? accent : Tema.ink(0.3))
                    .font(.system(size: 15))
                Text(t).font(.system(size: 13)).foregroundColor(Tema.ink(1))
                Spacer()
            }
        }
        .buttonStyle(.plain)
        .disabled(model.ctrlInCorso)
    }

    /// Una sola scheda, come in Ordine e Suono: avanzamento in alto (con la fase
    /// e il conteggio dei file), poi il risultato del controllo.
    @ViewBuilder
    var controlloRisultati: some View {
        if model.ctrlInCorso || model.ctrl != nil {
            cardView {
                VStack(alignment: .leading, spacing: 12) {
                    HStack {
                        label(model.L("prog.progress"))
                        Spacer()
                        Text("\(Int(((model.ctrlInCorso ? model.ctrlProgress : 1) * 100).rounded()))%")
                            .font(.system(size: 12, weight: .medium, design: .monospaced))
                            .foregroundColor(Tema.ink(0.7))
                        if model.ctrlInCorso {
                            Button { model.stopControllo() } label: {
                                HStack(spacing: 4) {
                                    Image(systemName: "stop.fill").font(.system(size: 10))
                                    Text(model.L("ctrl.interrompi")).font(.system(size: 11, weight: .semibold))
                                }
                                .foregroundColor(rosso)
                                .padding(.horizontal, 10).padding(.vertical, 5)
                                .background(RoundedRectangle(cornerRadius: 7).fill(rosso.opacity(0.12)))
                            }.buttonStyle(.plain)
                        }
                    }
                    GeometryReader { geo in
                        ZStack(alignment: .leading) {
                            Capsule().fill(Tema.ink(0.08))
                            Capsule().fill(accent)
                                .frame(width: geo.size.width * CGFloat(model.ctrlInCorso ? model.ctrlProgress : 1))
                                .animation(.easeOut(duration: 0.25), value: model.ctrlProgress)
                        }
                    }.frame(height: 8)
                    if model.ctrlInCorso {
                        // a che punto è: una riga che cambia a ogni fase
                        Text(model.ctrlFase)
                            .font(.system(size: 11, design: .monospaced))
                            .foregroundColor(Tema.ink(0.7))
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .padding(12)
                            .background(RoundedRectangle(cornerRadius: 10).fill(Tema.incavo(0.25)))
                    } else if let d = model.ctrl {
                        controlloEsito(d)
                    }
                }
            }
        }
    }

    @ViewBuilder
    func controlloEsito(_ d: ControlloDati) -> some View {
        let ign = model.ctrlIgnorati
        let n = d.daSistemare(ign)
        let tl = String(format: "%.1f", model.targetLUFS)
                VStack(alignment: .leading, spacing: 10) {
                    HStack(spacing: 12) {
                        Image(systemName: n == 0 ? "checkmark.seal.fill" : "exclamationmark.circle.fill")
                            .foregroundColor(n == 0 ? accent : accent2)
                            .font(.system(size: 24))
                        VStack(alignment: .leading, spacing: 2) {
                            Text(n == 0 ? model.L("ctl.ok") : String(format: model.L("ctl.dasistemare"), n))
                                .font(.system(size: 16, weight: .semibold)).foregroundColor(Tema.ink(1))
                            Text(String(format: model.L("ctl.riassunto"), d.audioN, AppModel.peso(d.audioByte)))
                                .font(.system(size: 11)).foregroundColor(Tema.ink(0.55))
                        }
                        Spacer()
                    }
                    if d.vuote > 0 && !ign.contains("vuote") {
                        ctlRiga("folder", accent2, model.L("ctl.vuote"), "\(d.vuote)",
                                model.L("ctl.elimina"), id: "vuote") { model.eliminaCartelleVuote() }
                    }
                    if d.lunghiN > 0 && !ign.contains("lunghi") {
                        ctlRiga("ruler", accent2, model.L("ctl.lunghi"), "\(d.lunghiN)", nil, id: "lunghi") { }
                    }
                    if let x = d.rotti, x > 0, !ign.contains("rotti") {
                        ctlRiga("bandage", rosso, model.L("ctl.rotti"), "\(x)",
                                model.L("ctl.correggi"), id: "rotti") { model.riparaRotti() }
                    }
                    if let x = d.doppioni, x > 0, !ign.contains("doppioni") {
                        ctlRiga("doc.on.doc", accent2, model.L("ctl.doppioni"), "\(x)", nil, id: "doppioni") { }
                    }
                    if let m = d.mono, !m.isEmpty, !ign.contains("mono") {
                        ctlRiga("circle.lefthalf.filled", Tema.ink(0.5), model.L("ctl.mono"), "\(m.count)", nil, id: "mono") { }
                    }
                    if d.lossyN > 0 && !ign.contains("lossy") {
                        ctlRiga("waveform.path.ecg", Tema.ink(0.5), model.L("ctl.lossy"),
                                "\(d.lossyN) · \(AppModel.peso(d.lossyByte))", nil, id: "lossy") { }
                    }
                    let nonFatti = [d.rotti == nil ? model.L("ctl.chk.rotti") : nil,
                                    d.doppioni == nil ? model.L("ctl.chk.dop") : nil,
                                    d.mono == nil ? model.L("ctl.chk.mono") : nil,
                                    model.ctlVuote ? nil : model.L("ctl.vuote"),
                                    model.ctlLunghi ? nil : model.L("ctl.lunghi"),
                                    model.ctlLossy ? nil : model.L("ctl.lossy")].compactMap { $0 }
                    if !nonFatti.isEmpty {
                        Text(model.L("ctl.nonfatti") + " " + nonFatti.joined(separator: ", ").lowercased())
                            .font(.system(size: 10)).foregroundColor(Tema.ink(0.4))
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    if !ign.isEmpty {
                        HStack(spacing: 6) {
                            Image(systemName: "eye.slash").font(.system(size: 10))
                            Text(String(format: model.L("ctl.ignorate"), ign.count)).font(.system(size: 10))
                            Button(model.L("ctl.mostra")) { model.ctrlIgnorati = [] }
                                .buttonStyle(.plain).font(.system(size: 10, weight: .semibold)).foregroundColor(blu)
                        }
                        .foregroundColor(Tema.ink(0.45))
                    }
                }
        if n > 0 { resocontoContenuto(d, ign) }
    }

    /// Resoconto testuale (come il registro delle altre schede): i file di ogni voce,
    /// in sezioni che si aprono e si chiudono.
    func resocontoContenuto(_ d: ControlloDati, _ ign: Set<String>) -> some View {
        let tl = String(format: "%.1f", model.targetLUFS)
        let tutte: [SezioneResoconto] = [
            .init(id: "vuote", titolo: model.L("ctl.vuote"), n: d.vuote, righe: d.elenchi["vuote"] ?? []),
            .init(id: "lunghi", titolo: model.L("ctl.lunghi"), n: d.lunghiN, righe: d.lunghi),
            .init(id: "rotti", titolo: model.L("ctl.rotti"), n: d.rotti ?? 0, righe: d.elenchi["rotti"] ?? []),
            .init(id: "doppioni", titolo: model.L("ctl.doppioni"), n: d.doppioni ?? 0, righe: d.elenchi["doppioni"] ?? []),
            .init(id: "mono", titolo: model.L("ctl.mono"), n: d.mono?.count ?? 0, righe: d.mono ?? []),
            .init(id: "lossy", titolo: model.L("ctl.lossy"), n: d.lossyN, righe: d.elenchi["lossy"] ?? []),
        ]
        let sezioni = tutte.filter { $0.n > 0 && !ign.contains($0.id) }
        return VStack(alignment: .leading, spacing: 10) {
                label(model.L("ctl.resoconto"))
                ScrollView {
                    VStack(alignment: .leading, spacing: 4) {
                        ForEach(sezioni) { s in
                            let aperta = sezioniAperte.contains(s.id)
                            Button {
                                if aperta { sezioniAperte.remove(s.id) } else { sezioniAperte.insert(s.id) }
                            } label: {
                                HStack(spacing: 6) {
                                    Image(systemName: aperta ? "chevron.down" : "chevron.right")
                                        .font(.system(size: 9, weight: .bold)).frame(width: 10)
                                    Text("\(s.titolo)  (\(s.n))").font(.system(size: 12, weight: .semibold, design: .monospaced))
                                    Spacer()
                                }
                                .foregroundColor(Tema.ink(0.85))
                                .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            if aperta {
                                VStack(alignment: .leading, spacing: 1) {
                                    ForEach(Array(s.righe.enumerated()), id: \.offset) { _, r in
                                        Text(r).font(.system(size: 11, design: .monospaced))
                                            .foregroundColor(Tema.ink(0.6)).lineLimit(1).truncationMode(.middle)
                                            .textSelection(.enabled)
                                    }
                                    if s.n > s.righe.count {
                                        Text(String(format: model.L("ctl.altri"), s.n - s.righe.count))
                                            .font(.system(size: 11, design: .monospaced)).foregroundColor(Tema.ink(0.4))
                                    }
                                }
                                .padding(.leading, 16).padding(.bottom, 6)
                            }
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(12)
                }
                .frame(maxHeight: 340)
                .background(RoundedRectangle(cornerRadius: 10).fill(Tema.incavo(0.25)))
            }
    }

    /// Intestazione di una scheda che si apre e si chiude.
    func apribile(_ titolo: String, _ aperto: Binding<Bool>) -> some View {
        Button { aperto.wrappedValue.toggle() } label: {
            HStack {
                label(titolo)
                Spacer()
                Image(systemName: aperto.wrappedValue ? "chevron.up" : "chevron.down")
                    .font(.system(size: 11, weight: .semibold)).foregroundColor(Tema.ink(0.45))
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }

    func binBottone(_ t: String, _ c: Color, _ action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(t).font(.system(size: 11, weight: .semibold)).foregroundColor(c)
                .padding(.horizontal, 9).padding(.vertical, 5)
                .background(RoundedRectangle(cornerRadius: 7).fill(c.opacity(0.12)))
                .fixedSize()
        }
        .buttonStyle(.plain)
        .disabled(model.running || model.ctrlInCorso)
    }

    /// Titoletto di un gruppo di voci in Salute.
    func ctlGruppo(_ t: String) -> some View {
        Text(t.uppercased()).font(.system(size: 9, weight: .bold)).tracking(1.2)
            .foregroundColor(Tema.ink(0.35)).padding(.top, 6)
    }

    /// Elenco a scomparsa sotto una voce (falso stereo, percorsi lunghi).
    func ctlElenco(_ righe: [String], nota: String?) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            ForEach(righe, id: \.self) { f in
                Text(f).font(.system(size: 11)).foregroundColor(Tema.ink(0.6)).lineLimit(1)
                    .truncationMode(.middle).textSelection(.enabled)
            }
            if let n = nota {
                Text(n).font(.system(size: 10)).foregroundColor(Tema.ink(0.4)).padding(.top, 4)
            }
        }
        .padding(.leading, 42)
    }

    func ctlRiga(_ icon: String, _ c: Color, _ titolo: String, _ valore: String,
                 _ azione: String?, id: String? = nil, desc: String? = nil,
                 azione2: String? = nil, action2: (() -> Void)? = nil,
                 _ action: @escaping () -> Void) -> some View {
        HStack(spacing: 12) {
            ZStack {
                RoundedRectangle(cornerRadius: 8).fill(c.opacity(0.15)).frame(width: 30, height: 30)
                Image(systemName: icon).foregroundColor(c).font(.system(size: 13))
            }
            VStack(alignment: .leading, spacing: 1) {
                Text(titolo).font(.system(size: 13, weight: .medium)).foregroundColor(Tema.ink(1))
                if let d = desc {
                    Text(d).font(.system(size: 10)).foregroundColor(Tema.ink(0.45))
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            Spacer()
            Text(valore).font(.system(size: 12, weight: .semibold, design: .monospaced))
                .foregroundColor(Tema.ink(0.75))
            // stessi pulsanti del resto dell'app, nella misura compatta
            if let a2 = azione2, let f2 = action2 {
                Button(action: f2) {
                    BottoneGrande(testo: a2, icona: "", colore: accent, compatto: true).fixedSize()
                }
                .buttonStyle(.plain)
                .disabled(model.running)
            }
            if let a = azione {
                Button(action: action) {
                    BottoneGrande(testo: a, icona: "", colore: accent, compatto: true).fixedSize()
                }
                .buttonStyle(.plain)
                .disabled(model.running)
            }
            if let id = id {
                // ignora questa voce (si ripristina da "Mostra di nuovo")
                Button { model.ctrlIgnorati.insert(id) } label: {
                    Image(systemName: "eye.slash").font(.system(size: 11)).foregroundColor(Tema.ink(0.35))
                }
                .buttonStyle(.plain)
                .help(model.L("ctl.ignora"))
            }
        }
    }

    // MARK: picker cartella
    func pickFolder() {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = true          // i brani non restano grigi: se ne scegli uno uso la sua cartella
        panel.allowsMultipleSelection = false
        panel.prompt = model.L("folder.choose").replacingOccurrences(of: "…", with: "")
        panel.message = model.L("folder.pick")
        if panel.runModal() == .OK, let url = panel.url {
            setFolder(url)
        }
    }

    /// Cartella di lavoro. Se arriva un file (scelto o trascinato) uso la sua cartella.
    func setFolder(_ url0: URL) {
        var isDir: ObjCBool = false
        var url = url0
        if FileManager.default.fileExists(atPath: url0.path, isDirectory: &isDir), !isDir.boolValue {
            url = url0.deletingLastPathComponent()
            model.addLog(model.L("folder.fromfile"))
        }
        model.folder = url
        model.spaceWarning = nil
        model.verifyResult = nil
        model.nonAudio.removeAll()
        model.finished = false
    }

    // MARK: drag & drop di una cartella
    func handleDrop(_ providers: [NSItemProvider]) -> Bool {
        guard !model.running, let provider = providers.first else { return false }
        provider.loadItem(forTypeIdentifier: "public.file-url", options: nil) { item, _ in
            var url: URL? = nil
            if let data = item as? Data {
                url = URL(dataRepresentation: data, relativeTo: nil)
            } else if let u = item as? URL {
                url = u
            }
            guard let u = url else { return }
            // cartella, oppure un brano (uso la sua cartella)
            DispatchQueue.main.async { setFolder(u) }
        }
        return true
    }
}

// bottone morbido riutilizzabile
/// Piccola forma d'onda (il "segnale" del vecchio logo) disegnata a mano,
/// più caratteristica di un'icona di sistema.
struct WaveMark: Shape {
    func path(in r: CGRect) -> Path {
        var p = Path()
        let w = r.width, h = r.height
        let pts: [(CGFloat, CGFloat)] = [
            (0.00, 0.50), (0.14, 0.50), (0.26, 0.14),
            (0.42, 0.90), (0.58, 0.28), (0.72, 0.64),
            (0.86, 0.50), (1.00, 0.50)
        ]
        for (i, pt) in pts.enumerated() {
            let cp = CGPoint(x: r.minX + pt.0 * w, y: r.minY + pt.1 * h)
            if i == 0 { p.move(to: cp) } else { p.addLine(to: cp) }
        }
        return p
    }
}

/// Rende lo scroll più morbido dove il sistema lo supporta (macOS 14+),
/// senza rompere la compatibilità con macOS 13.
struct ScrollFluido: ViewModifier {
    func body(content: Content) -> some View {
        if #available(macOS 14.0, *) {
            content.scrollBounceBehavior(.basedOnSize)
        } else {
            content
        }
    }
}

struct SoftButton: ButtonStyle {
    var color: Color
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.system(size: 12, weight: .semibold))
            .foregroundColor(Color.white)
            .padding(.horizontal, 14).padding(.vertical, 7)
            .background(RoundedRectangle(cornerRadius: 8).fill(color.opacity(configuration.isPressed ? 0.6 : 0.85)))
    }
}

/// Una sezione del resoconto di Salute (voce, quanti file, quali).
struct SezioneResoconto: Identifiable {
    let id: String
    let titolo: String
    let n: Int
    let righe: [String]
}

/// Pulsante grande. Quando è spento (niente cartella, niente da fare, operazione
/// in corso) diventa grigio con testo chiaro: si legge sempre, anche sul fondo scuro.
struct BottoneGrande: View {
    @Environment(\.isEnabled) private var attivo
    let testo: String
    let icona: String
    let colore: Color
    var spento: Bool = false
    /// pulsante della stessa famiglia ma della misura del testo (righe del riepilogo)
    var compatto: Bool = false

    var body: some View {
        let on = attivo && !spento
        HStack(spacing: 8) {
            if !icona.isEmpty { Image(systemName: icona) }
            Text(testo).font(.system(size: compatto ? 12 : 14, weight: .semibold))
        }
        .foregroundColor(on ? Tema.suAccento : Tema.ink(0.55))
        .padding(.vertical, compatto ? 7 : 13).padding(.horizontal, compatto ? 14 : 0)
        .frame(maxWidth: compatto ? nil : .infinity)
        .background(
            RoundedRectangle(cornerRadius: 11)
                .fill(on ? AnyShapeStyle(LinearGradient(colors: [colore, colore.opacity(0.82)],
                                                        startPoint: .top, endPoint: .bottom))
                         : AnyShapeStyle(Tema.ink(0.07)))
                .overlay(RoundedRectangle(cornerRadius: 11).stroke(Tema.ink(1).opacity(on ? 0 : 0.10), lineWidth: 1))
                .shadow(color: colore.opacity(on ? 0.35 : 0), radius: 7, x: 0, y: 3)
        )
    }
}

/// Colori dell'app, scuri o chiari.
/// Il tema chiaro non è il negativo di quello scuro: fondi avorio caldi, testo prugna
/// quasi nero, e gli stessi colori (salvia, albicocca, pervinca, rosa antico) più
/// profondi, perché i pastello su fondo chiaro non si leggerebbero.
enum Tema {
    static var chiaro: Bool = UserDefaults.standard.bool(forKey: "tema.chiaro")

    private static func c(_ hex: UInt32) -> Color {
        Color(red: Double((hex >> 16) & 0xFF) / 255, green: Double((hex >> 8) & 0xFF) / 255,
              blue: Double(hex & 0xFF) / 255)
    }

    static var bg: Color       { chiaro ? c(0xF4EEE6) : c(0x15120F) }
    static var bg2: Color      { chiaro ? c(0xEAE2D7) : c(0x0E0C0A) }
    static var card: Color     { chiaro ? c(0xFCF9F4) : c(0x1E1A17) }
    static var cardTop: Color  { chiaro ? c(0xFFFFFF) : c(0x241F1B) }
    static var accent: Color   { chiaro ? c(0x946639) : c(0xCFA679) }   // legno (caramello)
    static var accent2: Color  { chiaro ? c(0xB85C3C) : c(0xE0906F) }   // terracotta (attenzione)
    static var blu: Color      { chiaro ? c(0x5866B0) : c(0x9FA7DC) }   // pervinca
    static var bluSoft: Color  { chiaro ? c(0x7C87C6) : c(0x7A82BE) }
    static var rosso: Color    { chiaro ? c(0xB4536A) : c(0xDC7F8A) }   // rosa antico
    static var rossoTenue: Color { chiaro ? c(0xA6485E) : c(0xE6A0A8) }
    /// testo e icone sopra un pulsante pieno di colore
    static var suAccento: Color { chiaro ? c(0xFDFAF5) : c(0x1C1510) }

    /// Inchiostro: bianco sul tema scuro, prugna quasi nero sul chiaro.
    /// Sul chiaro i testi secondari (opacità medie) sono un po' più pieni,
    /// così restano leggibili quanto sul fondo scuro.
    static func ink(_ a: Double) -> Color {
        if !chiaro { return Color.white.opacity(a) }
        let alfa = a >= 0.3 ? min(1, a + 0.15) : a
        return c(0x2A211B).opacity(alfa)
    }

    /// Fondo "incavato" (riquadri del log): più scuro sul tema scuro, appena velato sul chiaro.
    static func incavo(_ a: Double) -> Color {
        chiaro ? c(0x2A211B).opacity(a * 0.18) : Color.black.opacity(a)
    }
}
