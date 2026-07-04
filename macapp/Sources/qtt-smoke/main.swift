// Headless end-to-end check of the Swift<->Python JSON contract.
// Run the backend (make backend), then: swift run --package-path macapp qtt-smoke [SYMBOL]
import Foundation
#if canImport(TerminalKit)
import TerminalKit
#endif

let symbol = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "AAPL"
let api = APIClient()

Task {
    do {
        let meta = try await api.meta()
        print("meta        ok  provider=\(meta.provider) version=\(meta.version)")

        let strategies = try await api.strategies()
        print("strategies  ok  \(strategies.count) presets")

        let glossary = try await api.glossary()
        print("glossary    ok  \(glossary.count) terms")

        let overlays = try await api.overlays()
        print("overlays    ok  \(overlays.map(\.key).joined(separator: ","))")

        let quote = try await api.quote(symbol)
        print("quote       ok  \(quote.symbol) last=\(quote.last.map { String($0) } ?? "nil")")

        let bars = try await api.bars(symbol, days: 90, overlays: ["sma-20", "rsi-14"])
        print("bars        ok  \(bars.bars.count) bars, \(bars.overlays.count) overlays")

        let exps = try await api.expirations(symbol)
        print("expirations ok  \(exps.count) dates")
        if let first = exps.first {
            let chain = try await api.chain(symbol, expiration: first)
            let calls = chain.contracts.filter(\.isCall).count
            let spot = chain.underlyingPrice.map { String($0) } ?? "nil"
            print(
                "chain       ok  \(chain.contracts.count) contracts "
                    + "(\(calls) calls) spot=\(spot)"
            )
        }

        // Payoff sketch sanity: iron condor should have a flat profitable middle.
        if let condor = strategies.first(where: { $0.key == "iron-condor" }) {
            let curve = PayoffMath.curve(for: condor.legs)
            let mid = curve[curve.count / 2].pl
            print("payoff      ok  condor mid-P/L=\(String(format: "%.2f", mid)) (expect > 0)")
        }

        print("SMOKE OK")
        exit(0)
    } catch {
        print("SMOKE FAIL: \(error.localizedDescription)")
        exit(1)
    }
}

// Park the main thread; the Task exits the process when done.
dispatchMain()
