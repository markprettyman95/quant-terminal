import SwiftUI
#if canImport(TerminalKit)
import TerminalKit
#endif

struct GlossaryView: View {
    @EnvironmentObject private var state: AppState
    @State private var search = ""

    private let columns = [GridItem(.adaptive(minimum: 350), spacing: 14)]

    private var entries: [GlossaryEntryDTO] {
        let all = state.glossary.values.sorted { $0.term < $1.term }
        let query = search.trimmingCharacters(in: .whitespaces).lowercased()
        guard !query.isEmpty else { return all }
        return all.filter {
            $0.term.lowercased().contains(query)
                || $0.short.lowercased().contains(query)
                || $0.detail.lowercased().contains(query)
                || $0.key.contains(query)
        }
    }

    var body: some View {
        VStack(spacing: 12) {
            HStack(spacing: 8) {
                Image(systemName: "magnifyingglass")
                    .foregroundColor(Theme.textDim)
                TextField("Search terms — e.g. gamma, skew, VWAP…", text: $search)
                    .textFieldStyle(.plain)
                Spacer()
                Text("\(entries.count) terms")
                    .font(.caption)
                    .foregroundColor(Theme.textDim)
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 10)
            .glassPanel(corner: 14)

            ScrollView {
                LazyVGrid(columns: columns, spacing: 14) {
                    ForEach(entries) { entry in
                        GlossaryCard(entry: entry) { relatedKey in
                            search = state.glossary[relatedKey]?.term ?? relatedKey
                        }
                    }
                }
                .padding(2)
            }
            .scrollIndicators(.never)
        }
    }
}

struct GlossaryCard: View {
    let entry: GlossaryEntryDTO
    let onRelated: (String) -> Void
    @EnvironmentObject private var state: AppState

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(entry.term).font(.headline)
            Text(entry.short)
                .font(.subheadline)
                .foregroundColor(Theme.accent)
            Text(entry.detail)
                .font(.callout)
                .foregroundColor(.primary.opacity(0.8))
                .fixedSize(horizontal: false, vertical: true)
            if let formula = entry.formula {
                Text(formula)
                    .font(.system(.caption, design: .monospaced))
                    .padding(7)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(Color.white.opacity(0.06), in: RoundedRectangle(cornerRadius: 8))
            }
            if !entry.related.isEmpty {
                HStack(spacing: 6) {
                    ForEach(entry.related, id: \.self) { key in
                        Button(state.glossary[key]?.term ?? key) { onRelated(key) }
                            .buttonStyle(.plain)
                            .font(.caption)
                            .foregroundColor(Theme.accent.opacity(0.9))
                            .padding(.horizontal, 8)
                            .padding(.vertical, 4)
                            .background(Color.white.opacity(0.07), in: Capsule())
                    }
                }
            }
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .topLeading)
        .glassPanel(corner: 16)
    }
}
