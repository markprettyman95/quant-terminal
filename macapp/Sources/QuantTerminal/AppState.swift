import SwiftUI
#if canImport(TerminalKit)
import TerminalKit
#endif

enum AppSection: String, CaseIterable, Identifiable {
    case overview, chain, strategies, charts, glossary

    var id: String { rawValue }

    var title: String {
        switch self {
        case .overview: return "Overview"
        case .chain: return "Options Chain"
        case .strategies: return "Strategies"
        case .charts: return "Charts"
        case .glossary: return "Glossary"
        }
    }

    var icon: String {
        switch self {
        case .overview: return "square.grid.2x2"
        case .chain: return "tablecells"
        case .strategies: return "square.stack.3d.up"
        case .charts: return "chart.xyaxis.line"
        case .glossary: return "book.closed"
        }
    }
}

struct OverviewItem {
    var last: Double?
    var changePct: Double? // over the sparkline window
    var spark: [Double]
    var flash: Int // +1 uptick, -1 downtick, 0 none
}

@MainActor
final class AppState: ObservableObject {
    let api = APIClient()
    private var stream: TickStreamClient?

    @Published var section: AppSection = .overview
    @Published var symbol: String = "AAPL"
    @Published var watchlist: [String] = ["AAPL", "MSFT", "NVDA", "SPY"]
    @Published var meta: Meta?
    @Published var backendOnline = false
    @Published var streamConnected = false
    @Published var glossary: [String: GlossaryEntryDTO] = [:]
    @Published var strategies: [StrategyDTO] = []
    @Published var overlayInfo: [OverlayInfoDTO] = []
    @Published var overview: [String: OverviewItem] = [:]

    /// Connect to the backend (retrying until it's up), load the registries,
    /// hydrate the watchlist, and open the tick stream.
    func start() async {
        while meta == nil {
            do {
                meta = try await api.meta()
                backendOnline = true
            } catch {
                backendOnline = false
                try? await Task.sleep(nanoseconds: 1_500_000_000)
            }
        }
        async let glossaryTask = api.glossary()
        async let strategiesTask = api.strategies()
        async let overlaysTask = api.overlays()
        if let entries = try? await glossaryTask {
            glossary = Dictionary(uniqueKeysWithValues: entries.map { ($0.key, $0) })
        }
        if let list = try? await strategiesTask { strategies = list }
        if let overlays = try? await overlaysTask { overlayInfo = overlays }
        await refreshOverview()
        startStream()
    }

    func refreshOverview() async {
        let api = self.api
        let symbols = watchlist
        let fetched: [String: OverviewItem] = await withTaskGroup(
            of: (String, OverviewItem?).self
        ) { group in
            for sym in symbols {
                group.addTask {
                    guard let resp = try? await api.bars(sym, days: 45, overlays: []) else {
                        return (sym, nil)
                    }
                    let closes = resp.bars.map(\.close)
                    guard let last = closes.last, let first = closes.first, first != 0 else {
                        return (sym, nil)
                    }
                    let item = OverviewItem(
                        last: last,
                        changePct: (last / first - 1.0) * 100.0,
                        spark: closes,
                        flash: 0
                    )
                    return (sym, item)
                }
            }
            var results: [String: OverviewItem] = [:]
            for await (sym, item) in group {
                if let item { results[sym] = item }
            }
            return results
        }
        overview.merge(fetched) { _, new in new }
    }

    func addToWatchlist(_ raw: String) {
        let sym = raw.trimmingCharacters(in: .whitespaces).uppercased()
        guard !sym.isEmpty, !watchlist.contains(sym) else { return }
        watchlist.append(sym)
        Task { await refreshOverview() }
        startStream() // resubscribe with the expanded list
    }

    func startStream() {
        let client = stream ?? TickStreamClient(wsBase: api.wsBaseURL)
        stream = client
        client.onMessage = { [weak self] tick in
            Task { @MainActor in self?.apply(tick) }
        }
        client.onStateChange = { [weak self] connected in
            Task { @MainActor in self?.streamConnected = connected }
        }
        client.connect(symbols: watchlist)
    }

    private func apply(_ tick: TickMessage) {
        guard tick.type == "trade", let price = tick.price else { return }
        var item = overview[tick.symbol]
            ?? OverviewItem(last: nil, changePct: nil, spark: [], flash: 0)
        item.flash = (item.last ?? price) <= price ? 1 : -1
        item.last = price
        overview[tick.symbol] = item
    }
}
