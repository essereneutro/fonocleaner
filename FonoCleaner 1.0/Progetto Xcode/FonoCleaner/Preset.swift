import Foundation

/// Un preset racchiude TUTTI i parametri delle tre fasi (Suono, Ordine, Salute).
/// È l'unica fonte di verità: le spunte nei pannelli leggono/scrivono qui, e
/// l'Avvio veloce esegue con questi stessi valori.
struct Preset: Codable, Identifiable, Equatable {
    var id: UUID = UUID()
    var nome: String
    var builtin: Bool = false      // "Standard": non modificabile, non eliminabile

    // --- SUONO · Normalizza ---
    var targetLUFS: Double = -16.0
    var ceiling: Double = -1.0
    var lrEnabled: Bool = false
    var lrThreshold: Double = 1.5
    var normInplace: Bool = false

    // --- SUONO · Ricampiona ---
    var resampleTarget: Int = 48000      // 0 = uguale
    var resampleInplace: Bool = false
    // --- SUONO · Converti ---
    // Opzionali: i preset salvati con le versioni di prova non li hanno e devono restare leggibili.
    // nil = valore di default ("same" / 0).
    var convFormato: String? = nil
    var convBits: Int? = nil
    var normSaltaGia: Bool? = nil        // nil = true (default)
    var convFlacLivello: Int? = nil      // nil = 5 (default)

    // --- ORDINE · Rinomina ---
    var renSpeciali: Bool = true
    var renBackslash: Bool = true
    var renUnderscore: Bool = true
    var renSpazi: Bool = true
    var renMarcatori: Bool = false
    var renVirgola: Bool = false
    var renCapCartelle: Bool = false
    var renCapFile: Bool = false

    // --- ORDINE · Pulizia ---
    var pulDotUnderscore: Bool = true
    var pulDsStore: Bool = true
    var pulNonAudio: Bool = false
    var pulCustom: Bool = false
    var pulExt: String = ""
    var pulCancella: Bool = false      // false = quarantena

    // --- SALUTE ---
    var salDoppioni: Bool = true
    var salRotti: Bool = true
    var salRottiCancella: Bool = false // false = quarantena
    /// Voci del Controllo accese (nil = quelle di base). Opzionale: i preset vecchi restano leggibili.
    var ctlVoci: [String]? = nil

    /// Il preset "Standard" di fabbrica (bloccato).
    static var standard: Preset {
        var p = Preset(nome: "Standard")
        p.builtin = true
        return p
    }
}

/// Gestisce la collezione di preset su disco (JSON in Application Support)
/// e ricorda l'ultimo usato.
final class PresetStore {
    private let fileURL: URL
    private let lastKey = "fonocleaner.ultimoPreset"

    init() {
        let fm = FileManager.default
        let supporto = try? fm.url(for: .applicationSupportDirectory, in: .userDomainMask,
                                   appropriateFor: nil, create: true)
        let dir = supporto?.appendingPathComponent("FonoCleaner", isDirectory: true)
            ?? fm.temporaryDirectory
        // nome precedente dell'app: porto con me i preset salvati con Diapason
        if let vecchia = supporto?.appendingPathComponent("Diapason", isDirectory: true),
           !fm.fileExists(atPath: dir.path), fm.fileExists(atPath: vecchia.path) {
            try? fm.moveItem(at: vecchia, to: dir)
        }
        try? fm.createDirectory(at: dir, withIntermediateDirectories: true)
        fileURL = dir.appendingPathComponent("presets.json")
    }

    /// Carica i preset salvati dall'utente (lo Standard è sempre aggiunto a parte).
    func loadUserPresets() -> [Preset] {
        guard let data = try? Data(contentsOf: fileURL),
              let arr = try? JSONDecoder().decode([Preset].self, from: data) else {
            return []
        }
        return arr.filter { !$0.builtin }
    }

    func saveUserPresets(_ presets: [Preset]) {
        let user = presets.filter { !$0.builtin }
        if let data = try? JSONEncoder().encode(user) {
            try? data.write(to: fileURL)
        }
    }

    /// id dell'ultimo preset usato (per ricaricarlo all'avvio).
    var lastUsedID: String? {
        get { UserDefaults.standard.string(forKey: lastKey) }
        set { UserDefaults.standard.set(newValue, forKey: lastKey) }
    }
}
