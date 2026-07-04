import SwiftUI
#if canImport(TerminalKit)
import TerminalKit
#endif

// MARK: - Formatting

func fmt(_ value: Double?, digits: Int = 2) -> String {
    guard let value else { return "—" }
    return String(format: "%.\(digits)f", value)
}

func fmtPct(_ fraction: Double?, digits: Int = 1) -> String {
    guard let fraction else { return "—" }
    return String(format: "%.\(digits)f%%", fraction * 100.0)
}

func fmtInt(_ value: Int?) -> String {
    guard let value else { return "—" }
    return "\(value)"
}

// MARK: - Glossary popovers (clickable esoterica)

/// A tappable term that opens a glass popover with the glossary definition.
/// Related terms inside the popover are clickable and swap the content in place.
struct TermChip: View {
    let termKey: String
    var label: String?
    var iconOnly = false

    @EnvironmentObject private var state: AppState
    @State private var showing = false

    var body: some View {
        Button {
            showing.toggle()
        } label: {
            HStack(spacing: 3) {
                if !iconOnly {
                    Text(label ?? state.glossary[termKey]?.term ?? termKey)
                        .font(.caption)
                }
                Image(systemName: "info.circle")
                    .symbolRenderingMode(.hierarchical)
                    .font(.caption2)
                    .opacity(0.75)
            }
        }
        .buttonStyle(.plain)
        .foregroundColor(Theme.accent.opacity(0.92))
        .popover(isPresented: $showing, arrowEdge: .bottom) {
            GlossaryPopoverContent(startKey: termKey)
                .environmentObject(state)
        }
        .help(state.glossary[termKey]?.short ?? termKey)
    }
}

struct GlossaryPopoverContent: View {
    @EnvironmentObject private var state: AppState
    @State private var currentKey: String

    init(startKey: String) {
        _currentKey = State(initialValue: startKey)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 9) {
            if let entry = state.glossary[currentKey] {
                Text(entry.term).font(.headline)
                Text(entry.short)
                    .font(.subheadline)
                    .foregroundColor(Theme.accent)
                Text(entry.detail)
                    .font(.callout)
                    .foregroundColor(.primary.opacity(0.85))
                    .fixedSize(horizontal: false, vertical: true)
                if let formula = entry.formula {
                    Text(formula)
                        .font(.system(.callout, design: .monospaced))
                        .padding(8)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .background(
                            Color.white.opacity(0.07),
                            in: RoundedRectangle(cornerRadius: 8)
                        )
                }
                if !entry.related.isEmpty {
                    FlowChips(keys: entry.related) { key in
                        currentKey = key
                    }
                }
            } else {
                Text(currentKey).font(.headline)
                Text("No glossary entry.").foregroundColor(Theme.textDim)
            }
        }
        .padding(14)
        .frame(width: 340, alignment: .leading)
    }
}

/// Small wrap of related-term buttons used inside the popover.
struct FlowChips: View {
    @EnvironmentObject private var state: AppState
    let keys: [String]
    let onTap: (String) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("Related")
                .font(.caption2)
                .foregroundColor(Theme.textDim)
            HStack(spacing: 6) {
                ForEach(keys, id: \.self) { key in
                    Button(state.glossary[key]?.term ?? key) { onTap(key) }
                        .buttonStyle(.plain)
                        .font(.caption)
                        .foregroundColor(Theme.accent)
                        .padding(.horizontal, 8)
                        .padding(.vertical, 4)
                        .background(Color.white.opacity(0.08), in: Capsule())
                }
            }
        }
    }
}

// MARK: - Small widgets

struct DirectionChip: View {
    let direction: String

    var body: some View {
        Text(direction.capitalized)
            .font(.caption2.weight(.semibold))
            .foregroundColor(Theme.directionColor(direction))
            .padding(.horizontal, 8)
            .padding(.vertical, 3)
            .background(Theme.directionColor(direction).opacity(0.15), in: Capsule())
    }
}

struct CategoryChip: View {
    let category: String

    var body: some View {
        Text(category.capitalized)
            .font(.caption2.weight(.semibold))
            .foregroundColor(Theme.categoryColor(category))
            .padding(.horizontal, 8)
            .padding(.vertical, 3)
            .background(Theme.categoryColor(category).opacity(0.15), in: Capsule())
    }
}

struct StatBox: View {
    let title: String
    let value: String
    let color: Color

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title.uppercased())
                .font(.caption2)
                .tracking(0.8)
                .foregroundColor(Theme.textDim)
            Text(value)
                .font(.callout.weight(.medium))
                .foregroundColor(color)
                .fixedSize(horizontal: false, vertical: true)
        }
        .padding(10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.white.opacity(0.05), in: RoundedRectangle(cornerRadius: 10))
    }
}

struct ErrorBanner: View {
    let text: String

    var body: some View {
        HStack(spacing: 8) {
            Image(systemName: "exclamationmark.triangle.fill")
                .symbolRenderingMode(.hierarchical)
            Text(text).font(.callout)
            Spacer()
        }
        .foregroundColor(Theme.down)
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
        .background(Theme.down.opacity(0.10), in: RoundedRectangle(cornerRadius: 12))
    }
}

struct ProviderBadge: View {
    @EnvironmentObject private var state: AppState

    var body: some View {
        HStack(spacing: 7) {
            Circle()
                .fill(state.streamConnected ? Theme.up : Theme.amber)
                .frame(width: 7, height: 7)
                .shadow(
                    color: (state.streamConnected ? Theme.up : Theme.amber).opacity(0.8),
                    radius: 3
                )
            VStack(alignment: .leading, spacing: 1) {
                Text(state.meta?.provider ?? "offline")
                    .font(.caption.weight(.semibold))
                Text(state.streamConnected ? "ticks live" : "ticks idle")
                    .font(.caption2)
                    .foregroundColor(Theme.textDim)
            }
            Spacer()
        }
        .padding(10)
        .background(Color.white.opacity(0.05), in: RoundedRectangle(cornerRadius: 10))
    }
}

struct BackendOfflineOverlay: View {
    var body: some View {
        ZStack {
            Color.black.opacity(0.45).ignoresSafeArea()
            VStack(spacing: 14) {
                ProgressView()
                Text("Waiting for the engine backend…")
                    .font(.headline)
                Text("make backend")
                    .font(.system(.callout, design: .monospaced))
                    .padding(.horizontal, 12)
                    .padding(.vertical, 6)
                    .background(Color.white.opacity(0.08), in: RoundedRectangle(cornerRadius: 8))
                Text("Runs the local Python API on 127.0.0.1:8756")
                    .font(.caption)
                    .foregroundColor(Theme.textDim)
            }
            .padding(28)
            .glassPanel()
        }
    }
}

struct SparklineView: View {
    let values: [Double]

    var body: some View {
        Canvas { context, size in
            guard values.count > 1,
                  let minV = values.min(),
                  let maxV = values.max(),
                  maxV > minV
            else { return }
            var path = Path()
            for (i, v) in values.enumerated() {
                let x = size.width * CGFloat(i) / CGFloat(values.count - 1)
                let y = size.height * (1 - CGFloat((v - minV) / (maxV - minV)))
                if i == 0 {
                    path.move(to: CGPoint(x: x, y: y))
                } else {
                    path.addLine(to: CGPoint(x: x, y: y))
                }
            }
            let rising = (values.last ?? 0) >= (values.first ?? 0)
            let color = rising ? Theme.up : Theme.down
            context.stroke(path, with: .color(color.opacity(0.9)), lineWidth: 1.5)
        }
    }
}
