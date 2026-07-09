import SwiftUI

struct OverviewView: View {
    @EnvironmentObject private var state: AppState

    private let columns = [GridItem(.adaptive(minimum: 250), spacing: 14)]

    var body: some View {
        ScrollView {
            LazyVGrid(columns: columns, spacing: 14) {
                ForEach(state.watchlist, id: \.self) { symbol in
                    WatchlistCard(symbol: symbol)
                }
            }
            .padding(2)

            HStack(spacing: 6) {
                Image(systemName: "dot.radiowaves.left.and.right")
                    .symbolRenderingMode(.hierarchical)
                Text(
                    state.streamConnected
                        ? "Live ticks streaming via \(state.meta?.provider ?? "provider")."
                        : "Tick stream idle — prices refresh from bars."
                )
            }
            .font(.caption)
            .foregroundColor(Theme.textDim)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.top, 10)
            .padding(.horizontal, 4)
        }
        .scrollIndicators(.never)
    }
}

struct WatchlistCard: View {
    let symbol: String
    @EnvironmentObject private var state: AppState

    var body: some View {
        let item = state.overview[symbol]
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .firstTextBaseline) {
                Text(symbol).font(.headline)
                Spacer()
                if let pct = item?.changePct {
                    Text(String(format: "%+.1f%%", pct))
                        .font(.caption.weight(.semibold))
                        .monospacedDigit()
                        .foregroundColor(pct >= 0 ? Theme.up : Theme.down)
                    Text("45d").flightLabel()
                }
            }

            HStack(alignment: .firstTextBaseline, spacing: 4) {
                Text(item?.last.map { String(format: "%.2f", $0) } ?? "—")
                    .telemetryValue(size: 30)
                    .foregroundColor(priceColor(item))
                    .animation(.easeOut(duration: 0.25), value: item?.last)
                Text("USD")
                    .font(.system(size: 11, weight: .medium))
                    .foregroundColor(Theme.textDim)
            }

            SparklineView(values: item?.spark ?? [])
                .frame(height: 34)
                .opacity(0.9)

            HStack(spacing: 8) {
                FlightButton(title: "Chain") {
                    state.symbol = symbol
                    state.section = .chain
                }
                FlightButton(title: "Chart") {
                    state.symbol = symbol
                    state.section = .charts
                }
            }
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .glassPanel(corner: 16)
    }

    private func priceColor(_ item: OverviewItem?) -> Color {
        switch item?.flash {
        case 1: return Theme.up
        case -1: return Theme.down
        default: return .white
        }
    }
}
