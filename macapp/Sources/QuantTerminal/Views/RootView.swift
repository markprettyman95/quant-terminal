import SwiftUI

struct RootView: View {
    @EnvironmentObject private var state: AppState

    var body: some View {
        ZStack {
            // Flight-display stack: behind-window vibrancy, deep-space navy,
            // then hairline orbital line work the glass panels float over.
            VisualEffectView().ignoresSafeArea()
            LinearGradient(
                colors: [Theme.bgTop.opacity(0.92), Theme.bgBottom.opacity(0.90)],
                startPoint: .top,
                endPoint: .bottom
            )
            .ignoresSafeArea()
            FlightBackdrop().ignoresSafeArea()

            HStack(spacing: 14) {
                SidebarView()
                VStack(spacing: 14) {
                    TelemetryBar()
                    DetailView()
                }
            }
            .padding(14)

            if !state.backendOnline {
                BackendOfflineOverlay()
            }
        }
        .task { await state.start() }
    }
}

/// Dragon-style backdrop: a faint starfield, hairline orbital arcs, and a
/// slow-breathing accent glow instead of the old aurora blobs.
struct FlightBackdrop: View {
    @State private var breathe = false

    var body: some View {
        ZStack {
            Canvas { context, size in
                // Deterministic starfield.
                var seed: UInt64 = 0x9E3779B97F4A7C15
                func rand() -> CGFloat {
                    seed = seed &* 6364136223846793005 &+ 1442695040888963407
                    return CGFloat((seed >> 33) & 0xFFFFFF) / CGFloat(0xFFFFFF)
                }
                for _ in 0..<140 {
                    let p = CGPoint(x: rand() * size.width, y: rand() * size.height)
                    let r = 0.4 + rand() * 0.9
                    context.fill(
                        Path(ellipseIn: CGRect(x: p.x, y: p.y, width: r, height: r)),
                        with: .color(Theme.ice.opacity(0.05 + rand() * 0.12))
                    )
                }
                // Orbital arcs sweeping off the lower-right, like a ground track.
                let focus = CGPoint(x: size.width * 1.18, y: size.height * 1.30)
                for (i, radius) in [0.72, 0.94, 1.18].enumerated() {
                    let path = Path(
                        ellipseIn: CGRect(
                            x: focus.x - size.width * radius,
                            y: focus.y - size.width * radius,
                            width: size.width * radius * 2,
                            height: size.width * radius * 2
                        )
                    )
                    context.stroke(
                        path,
                        with: .color(Theme.ice.opacity(i == 1 ? 0.10 : 0.05)),
                        style: StrokeStyle(lineWidth: 1, dash: i == 2 ? [3, 7] : [])
                    )
                }
            }
            Circle()
                .fill(Theme.accent.opacity(breathe ? 0.10 : 0.06))
                .frame(width: 620, height: 620)
                .blur(radius: 130)
                .offset(x: -240, y: -220)
            Circle()
                .fill(Theme.violet.opacity(breathe ? 0.05 : 0.08))
                .frame(width: 560, height: 560)
                .blur(radius: 120)
                .offset(x: 320, y: 260)
        }
        .animation(.easeInOut(duration: 16).repeatForever(autoreverses: true), value: breathe)
        .onAppear { breathe = true }
    }
}

struct SidebarView: View {
    @EnvironmentObject private var state: AppState

    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            HStack(spacing: 8) {
                Image(systemName: "waveform.path.ecg.rectangle")
                    .symbolRenderingMode(.hierarchical)
                    .font(.title3)
                    .foregroundColor(Theme.accent)
                Text("QTT")
                    .font(.title3.weight(.bold))
            }
            .padding(.top, 26) // clear the traffic-light window controls

            Text("Quant Terminal").flightLabel()

            Divider()
                .overlay(Theme.stroke)
                .padding(.vertical, 10)

            ForEach(AppSection.allCases) { section in
                SidebarItem(section: section)
            }

            Spacer()
            ProviderBadge()
        }
        .padding(14)
        .frame(width: 208)
        .frame(maxHeight: .infinity)
        .glassPanel()
    }
}

struct SidebarItem: View {
    let section: AppSection
    @EnvironmentObject private var state: AppState

    var body: some View {
        let selected = state.section == section
        Button {
            state.section = section
        } label: {
            HStack(spacing: 10) {
                // Phase-marker bar, lit for the active section.
                RoundedRectangle(cornerRadius: 1.5)
                    .fill(selected ? Theme.accent : Theme.ice.opacity(0.14))
                    .frame(width: 3, height: 16)
                    .shadow(color: selected ? Theme.accent.opacity(0.8) : .clear, radius: 4)
                Image(systemName: section.icon)
                    .symbolRenderingMode(.hierarchical)
                    .frame(width: 18)
                Text(section.title)
                    .font(.callout.weight(selected ? .semibold : .regular))
                Spacer()
            }
            .padding(.vertical, 8)
            .padding(.horizontal, 10)
            .foregroundColor(selected ? .white : Theme.textDim)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .glassChip(tint: selected ? Theme.accent.opacity(0.16) : .clear, corner: 10)
        .overlay(
            RoundedRectangle(cornerRadius: 10)
                .strokeBorder(selected ? Theme.accent.opacity(0.35) : Color.clear)
        )
    }
}

/// Dragon-style header strip: active phase on the left, live telemetry
/// readouts for the focused symbol, stream state, and the New York clock.
struct TelemetryBar: View {
    @EnvironmentObject private var state: AppState
    @State private var input = ""

    private static let nycClock: DateFormatter = {
        let f = DateFormatter()
        f.dateFormat = "HH:mm:ss"
        f.timeZone = TimeZone(identifier: "America/New_York")
        return f
    }()

    var body: some View {
        let item = state.overview[state.symbol]
        HStack(spacing: 18) {
            VStack(alignment: .leading, spacing: 2) {
                Text("Active Phase").flightLabel()
                Text(state.section.title)
                    .font(.system(size: 17, weight: .semibold))
            }
            .frame(minWidth: 128, alignment: .leading)

            TelemetryDivider()

            TelemetryReadout(
                label: state.symbol,
                value: item?.last.map { String(format: "%.2f", $0) } ?? "—",
                unit: "USD"
            )
            TelemetryReadout(
                label: "Δ 45d",
                value: item?.changePct.map { String(format: "%+.2f", $0) } ?? "—",
                unit: "%",
                color: (item?.changePct ?? 0) >= 0 ? Theme.up : Theme.down
            )

            TelemetryDivider()

            VStack(alignment: .leading, spacing: 2) {
                Text("Downlink").flightLabel()
                HStack(spacing: 5) {
                    Circle()
                        .fill(state.streamConnected ? Theme.up : Theme.amber)
                        .frame(width: 6, height: 6)
                        .shadow(
                            color: (state.streamConnected ? Theme.up : Theme.amber)
                                .opacity(0.9),
                            radius: 3
                        )
                    Text(state.streamConnected ? "Ticks Live" : "Bars Only")
                        .font(.system(size: 12, weight: .medium))
                        .foregroundColor(Theme.ice)
                }
            }

            Spacer()

            TimelineView(.periodic(from: .now, by: 1)) { context in
                VStack(alignment: .trailing, spacing: 2) {
                    Text("New York").flightLabel()
                    Text(Self.nycClock.string(from: context.date))
                        .font(.system(size: 15, weight: .medium, design: .rounded))
                        .monospacedDigit()
                        .foregroundColor(Theme.ice)
                }
            }

            TelemetryDivider()

            HStack(spacing: 6) {
                Image(systemName: "magnifyingglass")
                    .foregroundColor(Theme.textDim)
                TextField("Symbol…", text: $input)
                    .textFieldStyle(.plain)
                    .frame(width: 110)
                    .onSubmit {
                        let sym = input.trimmingCharacters(in: .whitespaces).uppercased()
                        guard !sym.isEmpty else { return }
                        state.symbol = sym
                        state.addToWatchlist(sym)
                        input = ""
                    }
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 7)
            .glassChip(corner: 15)
            .overlay(Capsule().strokeBorder(Theme.stroke))
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 9)
        .glassPanel()
    }
}

struct TelemetryDivider: View {
    var body: some View {
        Rectangle()
            .fill(Theme.hairline)
            .frame(width: 1, height: 30)
    }
}

struct DetailView: View {
    @EnvironmentObject private var state: AppState

    var body: some View {
        Group {
            switch state.section {
            case .overview: OverviewView()
            case .chain: ChainView()
            case .strategies: StrategiesView()
            case .charts: ChartsView()
            case .glossary: GlossaryView()
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
    }
}
