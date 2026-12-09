import Foundation

/// Esegue uno script di shell incluso nel bundle dell'app e inoltra le righe
/// di output a una callback, riga per riga, in tempo reale.
final class ScriptRunner {
    private var process: Process?

    /// Percorso di uno script dentro Resources del bundle.
    static func bundledScript(_ name: String) -> String? {
        Bundle.main.path(forResource: name, ofType: "sh", inDirectory: "Resources")
            ?? Bundle.main.path(forResource: name, ofType: "sh")
    }

    /// Percorso di una risorsa qualsiasi (es. uno script .py) in Resources.
    static func bundledResource(_ name: String, ext: String) -> String? {
        Bundle.main.path(forResource: name, ofType: ext, inDirectory: "Resources")
            ?? Bundle.main.path(forResource: name, ofType: ext)
    }

    /// Esegue /bin/bash <script> con gli argomenti dati.
    func run(script: String, args: [String],
             onLine: @escaping (String) -> Void,
             onEnd: @escaping (Int32) -> Void) {
        runCommand(executable: "/bin/bash", args: [script] + args, onLine: onLine, onEnd: onEnd)
    }

    /// Esegue un eseguibile arbitrario (es. python3 per gli script .py).
    func runCommand(executable: String, args: [String],
                    onLine: @escaping (String) -> Void,
                    onEnd: @escaping (Int32) -> Void) {

        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: executable)
        proc.arguments = args

        // ambiente: assicura che i percorsi Homebrew siano nel PATH
        var env = ProcessInfo.processInfo.environment
        let extra = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
        env["PATH"] = extra + ":" + (env["PATH"] ?? "")
        proc.environment = env

        let pipe = Pipe()
        proc.standardOutput = pipe
        proc.standardError = pipe
        self.process = proc

        let handle = pipe.fileHandleForReading
        var buffer = Data()

        handle.readabilityHandler = { h in
            let chunk = h.availableData
            if chunk.isEmpty { return }
            buffer.append(chunk)
            // spezzo in righe
            while let nl = buffer.firstIndex(of: 0x0A) {
                let lineData = buffer.subdata(in: buffer.startIndex..<nl)
                buffer.removeSubrange(buffer.startIndex...nl)
                if let line = String(data: lineData, encoding: .utf8) {
                    DispatchQueue.main.async { onLine(line) }
                }
            }
        }

        proc.terminationHandler = { p in
            handle.readabilityHandler = nil
            // flush dell'eventuale ultima riga senza newline
            if let line = String(data: buffer, encoding: .utf8), !line.isEmpty {
                DispatchQueue.main.async { onLine(line) }
            }
            DispatchQueue.main.async { onEnd(p.terminationStatus) }
        }

        do {
            try proc.run()
        } catch {
            DispatchQueue.main.async {
                onLine("ERR impossibile avviare: \(error.localizedDescription)")
                onEnd(1)
            }
        }
    }

    func cancel() {
        process?.terminate()
    }
}
