import SwiftUI

struct RootView: View {
    @EnvironmentObject private var state: AppState

    var body: some View {
        ZStack {
            // Liquid-glass stack: behind-window vibrancy, a deep tint for
            // contrast, and drifting aurora accents the panels blur over.
            VisualEffectView().ignoresSafeArea()
            LinearGradient(
                colors: [
                    Color(red: 0.03, green: 0.05, blue: 0.10).opacity(0.90),
                    Color(red: 0.06, green: 0.03, blue: 0.12).opacity(0.86),
                ],
                startPoint: .top,
                endPoint: .bottom
            )
            .ignoresSafeArea()
            AuroraBackground().ignoresSafeArea()

            HStack(spacing: 14) {
                SidebarView()
                VStack(spacing: 14) {
                    TopBar()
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

/// Soft color fields drifting behind the glass.
struct AuroraBackground: View {
    @State private var drift = false

    var body: some View {
        ZStack {
            Circle()
                .fill(Theme.accent.opacity(0.13))
                .frame(width: 560, height: 560)
                .blur(radius: 110)
                .offset(x: drift ? -220 : -140, y: drift ? -180 : -240)
            Circle()
                .fill(Theme.violet.opacity(0.11))
                .frame(width: 640, height: 640)
                .blur(radius: 130)
                .offset(x: drift ? 300 : 380, y: drift ? 240 : 160)
            Circle()
                .fill(Theme.up.opacity(0.07))
                .frame(width: 460, height: 460)
                .blur(radius: 110)
                .offset(x: drift ? 60 : -40, y: drift ? 300 : 340)
        }
        .animation(.easeInOut(duration: 18).repeatForever(autoreverses: true), value: drift)
        .onAppear { drift = true }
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

            Text("QUANT TERMINAL")
                .font(.caption2)
                .tracking(2.2)
                .foregroundColor(Theme.textDim)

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
                Image(systemName: section.icon)
                    .symbolRenderingMode(.hierarchical)
                    .frame(width: 18)
                Text(section.title)
                    .font(.callout.weight(selected ? .semibold : .regular))
                Spacer()
            }
            .padding(.vertical, 8)
            .padding(.horizontal, 10)
            .background(
                RoundedRectangle(cornerRadius: 10)
                    .fill(selected ? Color.white.opacity(0.10) : Color.clear)
            )
            .overlay(
                RoundedRectangle(cornerRadius: 10)
                    .strokeBorder(selected ? Theme.accent.opacity(0.35) : Color.clear)
            )
            .foregroundColor(selected ? .white : Theme.textDim)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
}

struct TopBar: View {
    @EnvironmentObject private var state: AppState
    @State private var input = ""

    var body: some View {
        HStack(spacing: 12) {
            Text(state.section.title)
                .font(.title2.weight(.semibold))
            Spacer()
            HStack(spacing: 6) {
                Image(systemName: "magnifyingglass")
                    .foregroundColor(Theme.textDim)
                TextField("Symbol…", text: $input)
                    .textFieldStyle(.plain)
                    .frame(width: 130)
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
            .background(Color.white.opacity(0.06), in: Capsule())
            .overlay(Capsule().strokeBorder(Theme.stroke))

            Text(state.symbol)
                .font(.headline)
                .foregroundColor(Theme.accent)
                .padding(.horizontal, 12)
                .padding(.vertical, 6)
                .background(Theme.accent.opacity(0.12), in: Capsule())
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 10)
        .glassPanel(corner: 14)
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
