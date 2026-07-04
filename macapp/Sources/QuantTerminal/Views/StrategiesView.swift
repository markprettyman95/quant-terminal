import SwiftUI
#if canImport(TerminalKit)
import TerminalKit
#endif

struct StrategiesView: View {
    @EnvironmentObject private var state: AppState
    @State private var selected: StrategyDTO?

    private let columns = [GridItem(.adaptive(minimum: 290), spacing: 14)]
    private let order = ["directional", "income", "volatility", "hedging"]

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                ForEach(order, id: \.self) { category in
                    let presets = state.strategies.filter { $0.category == category }
                    if !presets.isEmpty {
                        VStack(alignment: .leading, spacing: 10) {
                            HStack(spacing: 8) {
                                Circle()
                                    .fill(Theme.categoryColor(category))
                                    .frame(width: 8, height: 8)
                                Text(category.capitalized)
                                    .font(.title3.weight(.semibold))
                                Text("\(presets.count)")
                                    .font(.caption)
                                    .foregroundColor(Theme.textDim)
                            }
                            LazyVGrid(columns: columns, spacing: 14) {
                                ForEach(presets) { preset in
                                    StrategyCard(strategy: preset)
                                        .onTapGesture { selected = preset }
                                }
                            }
                        }
                    }
                }
            }
            .padding(2)
        }
        .scrollIndicators(.never)
        .sheet(item: $selected) { preset in
            StrategyDetailSheet(strategy: preset)
                .environmentObject(state)
        }
    }
}

struct StrategyCard: View {
    let strategy: StrategyDTO
    @State private var hovering = false

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text(strategy.name).font(.headline)
                Spacer()
                DirectionChip(direction: strategy.direction)
            }
            PayoffCanvas(legs: strategy.legs)
                .frame(height: 62)
            Text(strategy.summary)
                .font(.caption)
                .foregroundColor(Theme.textDim)
                .lineLimit(2, reservesSpace: true)
            HStack(spacing: 4) {
                Text("Details")
                Image(systemName: "chevron.right")
            }
            .font(.caption2.weight(.semibold))
            .foregroundColor(Theme.accent.opacity(hovering ? 1.0 : 0.7))
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .glassPanel(corner: 16)
        .scaleEffect(hovering ? 1.015 : 1.0)
        .animation(.easeOut(duration: 0.15), value: hovering)
        .onHover { hovering = $0 }
        .contentShape(Rectangle())
    }
}

/// Schematic payoff-at-expiry sketch (green above zero, red below).
struct PayoffCanvas: View {
    let legs: [LegDTO]

    var body: some View {
        Canvas { context, size in
            let points = PayoffMath.curve(for: legs)
            guard points.count > 1 else { return }
            let maxAbs = max(points.map { abs($0.pl) }.max() ?? 1.0, 0.001)
            let zeroY = size.height * 0.5

            func position(_ index: Int) -> CGPoint {
                let x = size.width * CGFloat(index) / CGFloat(points.count - 1)
                let y = zeroY - CGFloat(points[index].pl / maxAbs) * zeroY * 0.85
                return CGPoint(x: x, y: y)
            }

            var zeroLine = Path()
            zeroLine.move(to: CGPoint(x: 0, y: zeroY))
            zeroLine.addLine(to: CGPoint(x: size.width, y: zeroY))
            context.stroke(
                zeroLine,
                with: .color(.white.opacity(0.16)),
                style: StrokeStyle(lineWidth: 1, dash: [3, 3])
            )

            var positive = Path()
            var negative = Path()
            positive.move(to: CGPoint(x: 0, y: zeroY))
            negative.move(to: CGPoint(x: 0, y: zeroY))
            for i in 0..<points.count {
                let p = position(i)
                positive.addLine(to: CGPoint(x: p.x, y: min(p.y, zeroY)))
                negative.addLine(to: CGPoint(x: p.x, y: max(p.y, zeroY)))
            }
            positive.addLine(to: CGPoint(x: size.width, y: zeroY))
            negative.addLine(to: CGPoint(x: size.width, y: zeroY))
            positive.closeSubpath()
            negative.closeSubpath()
            context.fill(positive, with: .color(Theme.up.opacity(0.18)))
            context.fill(negative, with: .color(Theme.down.opacity(0.15)))

            var curve = Path()
            curve.move(to: position(0))
            for i in 1..<points.count { curve.addLine(to: position(i)) }
            context.stroke(curve, with: .color(.white.opacity(0.85)), lineWidth: 1.6)
        }
    }
}

struct StrategyDetailSheet: View {
    let strategy: StrategyDTO
    @Environment(\.dismiss) private var dismiss
    @EnvironmentObject private var state: AppState

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                HStack(alignment: .top) {
                    VStack(alignment: .leading, spacing: 6) {
                        Text(strategy.name).font(.title2.weight(.bold))
                        HStack(spacing: 6) {
                            CategoryChip(category: strategy.category)
                            DirectionChip(direction: strategy.direction)
                        }
                    }
                    Spacer()
                    Button { dismiss() } label: {
                        Image(systemName: "xmark.circle.fill")
                            .symbolRenderingMode(.hierarchical)
                            .font(.title2)
                            .foregroundColor(Theme.textDim)
                    }
                    .buttonStyle(.plain)
                }

                PayoffCanvas(legs: strategy.legs)
                    .frame(height: 130)
                    .padding(10)
                    .background(Color.white.opacity(0.04), in: RoundedRectangle(cornerRadius: 12))
                HStack {
                    Text("Payoff at expiry (schematic)")
                    Spacer()
                    Text("loss").foregroundColor(Theme.down)
                    Text("· profit").foregroundColor(Theme.up)
                }
                .font(.caption2)
                .foregroundColor(Theme.textDim)

                Text(strategy.summary)
                    .font(.headline)
                    .foregroundColor(Theme.accent)
                Text(strategy.detail)
                    .font(.callout)
                    .foregroundColor(.primary.opacity(0.85))
                    .fixedSize(horizontal: false, vertical: true)

                HStack(spacing: 10) {
                    StatBox(title: "Max gain", value: strategy.maxGain, color: Theme.up)
                    StatBox(title: "Max loss", value: strategy.maxLoss, color: Theme.down)
                    StatBox(title: "Breakeven", value: strategy.breakeven, color: Theme.amber)
                }

                Text("Legs").font(.headline)
                VStack(spacing: 6) {
                    ForEach(strategy.legs) { leg in
                        LegRow(leg: leg)
                    }
                }

                if !strategy.glossaryTerms.isEmpty {
                    Text("Jargon decoder").font(.headline)
                    HStack(spacing: 10) {
                        ForEach(strategy.glossaryTerms, id: \.self) { term in
                            TermChip(termKey: term)
                        }
                    }
                }
            }
            .padding(24)
        }
        .frame(width: 580, height: 640)
        .background(VisualEffectView(material: .hudWindow, blending: .withinWindow))
    }
}

struct LegRow: View {
    let leg: LegDTO

    var body: some View {
        HStack(spacing: 10) {
            Text(leg.action.uppercased())
                .font(.caption.weight(.bold))
                .foregroundColor(leg.action == "buy" ? Theme.up : Theme.down)
                .frame(width: 42, alignment: .leading)
            Text("\(leg.quantity)×")
                .font(.caption)
                .monospacedDigit()
                .foregroundColor(Theme.textDim)
                .frame(width: 26, alignment: .leading)
            Text(leg.instrument.capitalized)
                .font(.callout.weight(.medium))
                .frame(width: 56, alignment: .leading)
            Text(leg.hint)
                .font(.caption)
                .foregroundColor(Theme.textDim)
            Spacer()
            if let dte = leg.dte {
                Text("\(dte) DTE")
                    .font(.caption)
                    .monospacedDigit()
                    .foregroundColor(Theme.accent.opacity(0.8))
            }
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 8)
        .background(Color.white.opacity(0.05), in: RoundedRectangle(cornerRadius: 10))
    }
}
