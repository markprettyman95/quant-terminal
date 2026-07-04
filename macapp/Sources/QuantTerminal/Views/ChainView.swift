import SwiftUI
#if canImport(TerminalKit)
import TerminalKit
#endif

struct ChainView: View {
    @EnvironmentObject private var state: AppState

    @State private var expirations: [String] = []
    @State private var selectedExpiration = ""
    @State private var chain: ChainDTO?
    @State private var loading = false
    @State private var error: String?

    var body: some View {
        VStack(spacing: 12) {
            HStack(spacing: 12) {
                Text(state.symbol)
                    .font(.headline)
                    .foregroundColor(Theme.accent)
                Picker("Expiry", selection: $selectedExpiration) {
                    ForEach(expirations, id: \.self) { Text($0).tag($0) }
                }
                .pickerStyle(.menu)
                .frame(width: 200)
                if let spot = chain?.underlyingPrice {
                    Text("spot \(fmt(spot))")
                        .font(.callout)
                        .foregroundColor(Theme.textDim)
                }
                Spacer()
                if loading { ProgressView().controlSize(.small) }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 10)
            .glassPanel(corner: 14)

            if let error {
                ErrorBanner(text: error)
            }

            if let chain, !chain.contracts.isEmpty {
                ChainTable(chain: chain)
            } else if loading {
                Spacer()
                ProgressView("Loading chain…")
                Spacer()
            } else {
                Spacer()
                Text("No contracts.")
                    .foregroundColor(Theme.textDim)
                Spacer()
            }
        }
        .task(id: state.symbol) { await loadExpirations() }
        .onChange(of: selectedExpiration) { newValue in
            guard !newValue.isEmpty else { return }
            Task { await loadChain(expiration: newValue) }
        }
    }

    private func loadExpirations() async {
        loading = true
        error = nil
        chain = nil
        do {
            expirations = try await state.api.expirations(state.symbol)
            if let first = expirations.first {
                if selectedExpiration == first {
                    await loadChain(expiration: first) // onChange won't re-fire
                } else {
                    selectedExpiration = first
                }
            } else {
                loading = false
                error = "No listed expirations for \(state.symbol)."
            }
        } catch {
            loading = false
            self.error = error.localizedDescription
        }
    }

    private func loadChain(expiration: String) async {
        loading = true
        error = nil
        do {
            chain = try await state.api.chain(state.symbol, expiration: expiration)
        } catch {
            self.error = error.localizedDescription
        }
        loading = false
    }
}

// MARK: - Straddle-layout table

private struct ChainRowData: Identifiable {
    let strike: Double
    let call: ContractDTO?
    let put: ContractDTO?

    var id: Double { strike }
}

struct ChainTable: View {
    let chain: ChainDTO

    private var rows: [ChainRowData] {
        var byStrike: [Double: (call: ContractDTO?, put: ContractDTO?)] = [:]
        for c in chain.contracts {
            var entry = byStrike[c.strike] ?? (nil, nil)
            if c.isCall { entry.call = c } else { entry.put = c }
            byStrike[c.strike] = entry
        }
        return byStrike.keys.sorted().map {
            ChainRowData(strike: $0, call: byStrike[$0]?.call, put: byStrike[$0]?.put)
        }
    }

    private var atmStrike: Double? {
        guard let spot = chain.underlyingPrice else { return nil }
        return rows.min { abs($0.strike - spot) < abs($1.strike - spot) }?.strike
    }

    var body: some View {
        VStack(spacing: 0) {
            header
            Divider().overlay(Theme.stroke)
            ScrollView {
                LazyVStack(spacing: 0) {
                    ForEach(rows) { row in
                        ChainRowView(
                            row: row,
                            spot: chain.underlyingPrice,
                            isATM: row.strike == atmStrike
                        )
                    }
                }
            }
            .scrollIndicators(.never)
        }
        .padding(.vertical, 8)
        .glassPanel()
    }

    private var header: some View {
        VStack(spacing: 5) {
            HStack {
                Text("CALLS")
                    .frame(maxWidth: .infinity)
                    .foregroundColor(Theme.up.opacity(0.85))
                Text("STRIKE").frame(width: 84)
                    .foregroundColor(Theme.textDim)
                Text("PUTS")
                    .frame(maxWidth: .infinity)
                    .foregroundColor(Theme.down.opacity(0.85))
            }
            .font(.caption.weight(.bold))
            HStack(spacing: 0) {
                Group {
                    columnLabel("Bid")
                    columnLabel("Ask")
                    columnGloss("IV", key: "implied-volatility")
                    columnGloss("Δ", key: "delta")
                    columnGloss("OI", key: "open-interest")
                }
                Text("").frame(width: 84)
                Group {
                    columnGloss("OI", key: "open-interest")
                    columnGloss("Δ", key: "delta")
                    columnGloss("IV", key: "implied-volatility")
                    columnLabel("Ask")
                    columnLabel("Bid")
                }
            }
            .font(.caption2)
            .foregroundColor(Theme.textDim)
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 6)
    }

    private func columnLabel(_ text: String) -> some View {
        Text(text).frame(maxWidth: .infinity)
    }

    private func columnGloss(_ text: String, key: String) -> some View {
        TermChip(termKey: key, label: text)
            .frame(maxWidth: .infinity)
    }
}

private struct ChainRowView: View {
    let row: ChainRowData
    let spot: Double?
    let isATM: Bool

    var body: some View {
        let callITM = spot.map { row.strike < $0 } ?? false
        let putITM = spot.map { row.strike > $0 } ?? false
        HStack(spacing: 0) {
            Group {
                cell(fmt(row.call?.bid))
                cell(fmt(row.call?.ask))
                cell(fmtPct(row.call?.impliedVolatility))
                cell(fmt(row.call?.greeks?.delta, digits: 2))
                cell(fmtInt(row.call?.openInterest))
            }
            Text(fmt(row.strike, digits: row.strike == row.strike.rounded() ? 0 : 2))
                .font(.callout.weight(isATM ? .bold : .semibold))
                .monospacedDigit()
                .frame(width: 84)
                .foregroundColor(isATM ? Theme.accent : .white.opacity(0.9))
            Group {
                cell(fmtInt(row.put?.openInterest))
                cell(fmt(row.put?.greeks?.delta, digits: 2))
                cell(fmtPct(row.put?.impliedVolatility))
                cell(fmt(row.put?.ask))
                cell(fmt(row.put?.bid))
            }
        }
        .padding(.vertical, 5)
        .padding(.horizontal, 12)
        .background(rowBackground(callITM: callITM, putITM: putITM))
        .overlay(
            RoundedRectangle(cornerRadius: 8)
                .strokeBorder(isATM ? Theme.accent.opacity(0.45) : .clear, lineWidth: 1)
                .padding(.horizontal, 6)
        )
    }

    private func cell(_ text: String) -> some View {
        Text(text)
            .font(.callout)
            .monospacedDigit()
            .frame(maxWidth: .infinity)
            .foregroundColor(.white.opacity(0.82))
    }

    @ViewBuilder
    private func rowBackground(callITM: Bool, putITM: Bool) -> some View {
        HStack(spacing: 0) {
            (callITM ? Theme.up.opacity(0.05) : Color.clear)
                .frame(maxWidth: .infinity)
            Color.clear.frame(width: 84)
            (putITM ? Theme.down.opacity(0.05) : Color.clear)
                .frame(maxWidth: .infinity)
        }
    }
}
