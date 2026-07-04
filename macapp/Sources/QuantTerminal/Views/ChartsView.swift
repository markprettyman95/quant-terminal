import Charts
import SwiftUI
#if canImport(TerminalKit)
import TerminalKit
#endif

// Flattened, Charts-friendly series derived from OverlayDTO payloads.
private struct SeriesPoint: Identifiable {
    let id: Int
    let date: Date
    let value: Double
}

private struct ChartSeries: Identifiable {
    let id: String
    let name: String
    let color: Color
    let points: [SeriesPoint]
}

private struct BandPoint: Identifiable {
    let id: Int
    let date: Date
    let low: Double
    let high: Double
}

struct ChartsView: View {
    @EnvironmentObject private var state: AppState

    // Overlay tokens the UI offers; the glossary key is the token's prefix.
    private static let overlayChoices: [(token: String, label: String)] = [
        ("sma-20", "SMA 20"),
        ("ema-50", "EMA 50"),
        ("bb-20-2", "Bollinger"),
        ("vwap", "VWAP"),
    ]
    private static let paneChoices: [(token: String, label: String)] = [
        ("", "No pane"),
        ("rsi-14", "RSI 14"),
        ("macd-12-26-9", "MACD"),
        ("atr-14", "ATR 14"),
    ]

    @State private var activeOverlays: Set<String> = ["sma-20"]
    @State private var paneToken = "rsi-14"
    @State private var days = 180
    @State private var bars: [BarDTO] = []
    @State private var overlayData: [OverlayDTO] = []
    @State private var loading = false
    @State private var error: String?
    @State private var hoverIndex: Int?

    private var fetchKey: String {
        "\(state.symbol)|\(days)|\(activeOverlays.sorted().joined(separator: ","))|\(paneToken)"
    }

    var body: some View {
        VStack(spacing: 12) {
            controls
            if let error { ErrorBanner(text: error) }
            priceChart
            if let pane = paneOverlay {
                PaneChart(overlay: pane, bars: bars, hoverIndex: hoverIndex)
                    .frame(height: 150)
            }
        }
        .task(id: fetchKey) { await load() }
    }

    // MARK: controls

    private var controls: some View {
        HStack(spacing: 10) {
            ForEach(Self.overlayChoices, id: \.token) { choice in
                overlayToggle(choice.token, choice.label)
            }
            Divider().frame(height: 18).overlay(Theme.stroke)
            Picker("", selection: $paneToken) {
                ForEach(Self.paneChoices, id: \.token) { choice in
                    Text(choice.label).tag(choice.token)
                }
            }
            .pickerStyle(.menu)
            .frame(width: 120)
            if paneToken.isEmpty == false, let key = paneToken.split(separator: "-").first {
                TermChip(termKey: String(key), iconOnly: true)
            }
            Spacer()
            Picker("", selection: $days) {
                Text("3M").tag(90)
                Text("6M").tag(180)
                Text("1Y").tag(365)
            }
            .pickerStyle(.segmented)
            .frame(width: 160)
            if loading { ProgressView().controlSize(.small) }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 9)
        .glassPanel(corner: 14)
    }

    private func overlayToggle(_ token: String, _ label: String) -> some View {
        let active = activeOverlays.contains(token)
        let glossaryKey = String(token.split(separator: "-").first ?? "")
        return HStack(spacing: 4) {
            Button {
                if active { activeOverlays.remove(token) } else { activeOverlays.insert(token) }
            } label: {
                Text(label)
                    .font(.caption.weight(.medium))
                    .padding(.horizontal, 9)
                    .padding(.vertical, 5)
                    .background(
                        active ? Theme.accent.opacity(0.18) : Color.white.opacity(0.05),
                        in: Capsule()
                    )
                    .overlay(
                        Capsule().strokeBorder(
                            active ? Theme.accent.opacity(0.5) : Theme.stroke
                        )
                    )
                    .foregroundColor(active ? Theme.accent : Theme.textDim)
            }
            .buttonStyle(.plain)
            TermChip(termKey: glossaryKey, iconOnly: true)
        }
    }

    // MARK: data plumbing

    private func load() async {
        loading = true
        error = nil
        do {
            var tokens = Array(activeOverlays)
            if !paneToken.isEmpty { tokens.append(paneToken) }
            let resp = try await state.api.bars(state.symbol, days: days, overlays: tokens)
            bars = resp.bars
            overlayData = resp.overlays
        } catch {
            self.error = error.localizedDescription
        }
        loading = false
    }

    private var paneOverlay: OverlayDTO? {
        overlayData.first { $0.kind == "pane" }
    }

    private var priceOverlays: [OverlayDTO] {
        overlayData.filter { $0.kind == "overlay" }
    }

    /// Bollinger band fill, if active.
    private var band: [BandPoint]? {
        guard let bb = priceOverlays.first(where: { $0.key == "bb" }),
              let upper = bb.series["upper"], let lower = bb.series["lower"]
        else { return nil }
        var out: [BandPoint] = []
        for (i, bar) in bars.enumerated() {
            if i < upper.count, i < lower.count, let u = upper[i], let l = lower[i] {
                out.append(BandPoint(id: i, date: bar.date, low: l, high: u))
            }
        }
        return out
    }

    private var lineSeries: [ChartSeries] {
        var out: [ChartSeries] = []
        var colorIndex = 0
        for overlay in priceOverlays {
            for (name, values) in overlay.series.sorted(by: { $0.key < $1.key }) {
                if overlay.key == "bb", name != "mid" { continue } // band drawn as area
                let color = Theme.overlayPalette[colorIndex % Theme.overlayPalette.count]
                colorIndex += 1
                var points: [SeriesPoint] = []
                for (i, bar) in bars.enumerated() where i < values.count {
                    if let v = values[i] {
                        points.append(SeriesPoint(id: i, date: bar.date, value: v))
                    }
                }
                out.append(
                    ChartSeries(
                        id: "\(overlay.token)-\(name)",
                        name: overlay.label,
                        color: color,
                        points: points
                    )
                )
            }
        }
        return out
    }

    private var yDomain: ClosedRange<Double> {
        var lows = bars.map(\.low)
        var highs = bars.map(\.high)
        for series in lineSeries {
            lows.append(contentsOf: series.points.map(\.value))
            highs.append(contentsOf: series.points.map(\.value))
        }
        if let bandPoints = band {
            lows.append(contentsOf: bandPoints.map(\.low))
            highs.append(contentsOf: bandPoints.map(\.high))
        }
        guard let lo = lows.min(), let hi = highs.max(), hi > lo else { return 0...1 }
        let pad = (hi - lo) * 0.04
        return (lo - pad)...(hi + pad)
    }

    // MARK: price chart

    private var priceChart: some View {
        ZStack(alignment: .topLeading) {
            Chart {
                if let bandPoints = band {
                    ForEach(bandPoints) { p in
                        AreaMark(
                            x: .value("Date", p.date),
                            yStart: .value("Lower", p.low),
                            yEnd: .value("Upper", p.high)
                        )
                        .foregroundStyle(Theme.accent.opacity(0.07))
                    }
                }
                ForEach(bars) { bar in
                    RuleMark(
                        x: .value("Date", bar.date),
                        yStart: .value("Low", bar.low),
                        yEnd: .value("High", bar.high)
                    )
                    .lineStyle(StrokeStyle(lineWidth: 1))
                    .foregroundStyle(candleColor(bar).opacity(0.6))
                    RectangleMark(
                        x: .value("Date", bar.date),
                        yStart: .value("Open", min(bar.open, bar.close)),
                        yEnd: .value("Close", max(bar.open, bar.close)),
                        width: .ratio(0.62)
                    )
                    .foregroundStyle(candleColor(bar).opacity(0.85))
                }
                ForEach(lineSeries) { series in
                    ForEach(series.points) { p in
                        LineMark(
                            x: .value("Date", p.date),
                            y: .value(series.name, p.value),
                            series: .value("Series", series.id)
                        )
                        .lineStyle(StrokeStyle(lineWidth: 1.4))
                        .foregroundStyle(series.color)
                    }
                }
                if let i = hoverIndex, i < bars.count {
                    RuleMark(x: .value("Date", bars[i].date))
                        .lineStyle(StrokeStyle(lineWidth: 1))
                        .foregroundStyle(.white.opacity(0.22))
                }
            }
            .chartYScale(domain: yDomain)
            .chartXAxis {
                AxisMarks(values: .automatic(desiredCount: 6)) {
                    AxisGridLine().foregroundStyle(.white.opacity(0.06))
                    AxisValueLabel(format: .dateTime.month(.abbreviated).day())
                        .foregroundStyle(Theme.textDim)
                }
            }
            .chartYAxis {
                AxisMarks(position: .trailing, values: .automatic(desiredCount: 6)) {
                    AxisGridLine().foregroundStyle(.white.opacity(0.06))
                    AxisValueLabel().foregroundStyle(Theme.textDim)
                }
            }
            .chartLegend(.hidden)
            .chartOverlay { proxy in
                GeometryReader { geo in
                    Rectangle()
                        .fill(Color.clear)
                        .contentShape(Rectangle())
                        .onContinuousHover { phase in
                            switch phase {
                            case let .active(location):
                                let frame = geo[proxy.plotAreaFrame]
                                let x = location.x - frame.origin.x
                                if let date: Date = proxy.value(atX: x) {
                                    hoverIndex = nearestIndex(to: date)
                                }
                            case .ended:
                                hoverIndex = nil
                            }
                        }
                }
            }
            .padding(14)

            hoverReadout
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .glassPanel()
    }

    private func candleColor(_ bar: BarDTO) -> Color {
        bar.close >= bar.open ? Theme.up : Theme.down
    }

    private func nearestIndex(to date: Date) -> Int? {
        guard !bars.isEmpty else { return nil }
        let target = date.timeIntervalSince1970
        var best = 0
        var bestDist = Double.greatestFiniteMagnitude
        for (i, bar) in bars.enumerated() {
            let d = abs((bar.t ?? 0) - target)
            if d < bestDist {
                bestDist = d
                best = i
            }
        }
        return best
    }

    @ViewBuilder
    private var hoverReadout: some View {
        if let i = hoverIndex, i < bars.count {
            let bar = bars[i]
            HStack(spacing: 10) {
                Text(bar.date, format: .dateTime.year().month(.abbreviated).day())
                    .foregroundColor(Theme.textDim)
                Text("O \(fmt(bar.open))")
                Text("H \(fmt(bar.high))")
                Text("L \(fmt(bar.low))")
                Text("C \(fmt(bar.close))")
                    .foregroundColor(candleColor(bar))
                ForEach(lineSeries) { series in
                    if let p = series.points.first(where: { $0.id == i }) {
                        Text("\(series.name) \(fmt(p.value))")
                            .foregroundColor(series.color)
                    }
                }
            }
            .font(.caption)
            .monospacedDigit()
            .padding(.horizontal, 12)
            .padding(.vertical, 7)
            .background(.ultraThinMaterial, in: RoundedRectangle(cornerRadius: 9))
            .overlay(RoundedRectangle(cornerRadius: 9).strokeBorder(Theme.stroke))
            .padding(10)
        }
    }
}

// MARK: - Indicator pane (RSI / MACD / ATR)

private struct PaneChart: View {
    let overlay: OverlayDTO
    let bars: [BarDTO]
    let hoverIndex: Int?

    private var lineNames: [String] {
        overlay.series.keys.filter { $0 != "hist" }.sorted()
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(overlay.label)
                    .font(.caption.weight(.semibold))
                    .foregroundColor(Theme.textDim)
                Spacer()
            }
            Chart {
                if let hist = overlay.series["hist"] {
                    ForEach(points(hist)) { p in
                        BarMark(x: .value("Date", p.date), y: .value("Hist", p.value))
                            .foregroundStyle(
                                (p.value >= 0 ? Theme.up : Theme.down).opacity(0.45)
                            )
                    }
                }
                ForEach(Array(lineNames.enumerated()), id: \.element) { idx, name in
                    if let values = overlay.series[name] {
                        ForEach(points(values)) { p in
                            LineMark(
                                x: .value("Date", p.date),
                                y: .value(name, p.value),
                                series: .value("Series", name)
                            )
                            .lineStyle(StrokeStyle(lineWidth: 1.3))
                            .foregroundStyle(
                                Theme.overlayPalette[idx % Theme.overlayPalette.count]
                            )
                        }
                    }
                }
                if overlay.key == "rsi" {
                    RuleMark(y: .value("OB", 70))
                        .lineStyle(StrokeStyle(lineWidth: 0.8, dash: [4, 4]))
                        .foregroundStyle(Theme.down.opacity(0.45))
                    RuleMark(y: .value("OS", 30))
                        .lineStyle(StrokeStyle(lineWidth: 0.8, dash: [4, 4]))
                        .foregroundStyle(Theme.up.opacity(0.45))
                }
                if let i = hoverIndex, i < bars.count {
                    RuleMark(x: .value("Date", bars[i].date))
                        .lineStyle(StrokeStyle(lineWidth: 1))
                        .foregroundStyle(.white.opacity(0.18))
                }
            }
            .chartXAxis {
                AxisMarks(values: .automatic(desiredCount: 6)) {
                    AxisGridLine().foregroundStyle(.white.opacity(0.05))
                    AxisValueLabel(format: .dateTime.month(.abbreviated).day())
                        .foregroundStyle(Theme.textDim)
                }
            }
            .chartYAxis {
                AxisMarks(position: .trailing, values: .automatic(desiredCount: 3)) {
                    AxisGridLine().foregroundStyle(.white.opacity(0.05))
                    AxisValueLabel().foregroundStyle(Theme.textDim)
                }
            }
            .chartLegend(.hidden)
        }
        .padding(12)
        .glassPanel(corner: 14)
    }

    private func points(_ values: [Double?]) -> [SeriesPoint] {
        var out: [SeriesPoint] = []
        for (i, bar) in bars.enumerated() where i < values.count {
            if let v = values[i] {
                out.append(SeriesPoint(id: i, date: bar.date, value: v))
            }
        }
        return out
    }
}
