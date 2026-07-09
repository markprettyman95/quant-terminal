// Flight-deck design system, inspired by crew flight displays: deep-space
// navy behind hairline ice-blue line work, uppercase tracked micro-labels,
// big light-weight telemetry numerals. Panels are real Liquid Glass on
// macOS 26 (Tahoe) and fall back to material blur on macOS 13–15.
import AppKit
import SwiftUI

enum Theme {
    // Dragon palette: ice-blue accents on deep navy.
    static let accent = Color(red: 0.42, green: 0.78, blue: 1.00)
    static let up = Color(red: 0.33, green: 0.89, blue: 0.63)
    static let down = Color(red: 1.00, green: 0.44, blue: 0.48)
    static let amber = Color(red: 1.00, green: 0.76, blue: 0.32)
    static let violet = Color(red: 0.70, green: 0.63, blue: 1.00)

    /// Primary ice-blue used for line work and structural text.
    static let ice = Color(red: 0.73, green: 0.82, blue: 0.96)
    static let stroke = ice.opacity(0.16)
    static let hairline = ice.opacity(0.10)
    static let textDim = ice.opacity(0.58)

    static let bgTop = Color(red: 0.020, green: 0.045, blue: 0.110)
    static let bgBottom = Color(red: 0.035, green: 0.028, blue: 0.120)

    static let overlayPalette: [Color] = [accent, amber, violet, up, down]

    static func directionColor(_ direction: String) -> Color {
        switch direction {
        case "bullish": return up
        case "bearish": return down
        case "neutral": return amber
        default: return violet
        }
    }

    static func categoryColor(_ category: String) -> Color {
        switch category {
        case "directional": return accent
        case "income": return up
        case "volatility": return violet
        default: return amber
        }
    }
}

// MARK: - Flight typography

extension View {
    /// Uppercase tracked micro-label, the Dragon panel caption style.
    func flightLabel(_ opacity: Double = 1.0) -> some View {
        font(.system(size: 9.5, weight: .semibold))
            .tracking(1.5)
            .textCase(.uppercase)
            .foregroundColor(Theme.textDim.opacity(opacity))
    }

    /// Big light telemetry numeral with tabular digits.
    func telemetryValue(size: CGFloat = 26, weight: Font.Weight = .light) -> some View {
        font(.system(size: size, weight: weight, design: .rounded))
            .monospacedDigit()
    }
}

// MARK: - Window plumbing

/// The vibrancy foundation: desktop content blurs through the window.
struct VisualEffectView: NSViewRepresentable {
    var material: NSVisualEffectView.Material = .underWindowBackground
    var blending: NSVisualEffectView.BlendingMode = .behindWindow

    func makeNSView(context: Context) -> NSVisualEffectView {
        let view = NSVisualEffectView()
        view.material = material
        view.blendingMode = blending
        view.state = .active
        return view
    }

    func updateNSView(_ view: NSVisualEffectView, context: Context) {
        view.material = material
        view.blendingMode = blending
    }
}

/// Makes the hosting NSWindow transparent so the vibrancy layer reads through,
/// and lets the whole glass surface drag the window.
struct WindowConfigurator: NSViewRepresentable {
    func makeNSView(context: Context) -> NSView {
        let view = NSView()
        DispatchQueue.main.async {
            guard let window = view.window else { return }
            window.isOpaque = false
            window.backgroundColor = .clear
            window.titlebarAppearsTransparent = true
            window.isMovableByWindowBackground = true
            window.styleMask.insert(.fullSizeContentView)
        }
        return view
    }

    func updateNSView(_ nsView: NSView, context: Context) {}
}

// MARK: - Glass panels

/// Translucent panel: system Liquid Glass on macOS 26+, material blur before
/// that. Both get the hairline ice border that carries the flight-display look.
struct GlassPanel: ViewModifier {
    var corner: CGFloat = 14

    func body(content: Content) -> some View {
        let shape = RoundedRectangle(cornerRadius: corner, style: .continuous)
        return Group {
            if #available(macOS 26.0, *) {
                content.glassEffect(
                    .regular.tint(Theme.bgTop.opacity(0.42)),
                    in: shape
                )
            } else {
                content.background(.ultraThinMaterial, in: shape)
            }
        }
        .overlay(
            shape.strokeBorder(
                LinearGradient(
                    colors: [Theme.ice.opacity(0.28), Theme.ice.opacity(0.06)],
                    startPoint: .topLeading,
                    endPoint: .bottomTrailing
                ),
                lineWidth: 1
            )
        )
        .shadow(color: .black.opacity(0.32), radius: 16, y: 7)
    }
}

extension View {
    func glassPanel(corner: CGFloat = 14) -> some View {
        modifier(GlassPanel(corner: corner))
    }

    /// Small glass surface for buttons and chips; interactive (specular
    /// response to the pointer) on macOS 26.
    @ViewBuilder
    func glassChip(tint: Color = .clear, corner: CGFloat = 9) -> some View {
        let shape = RoundedRectangle(cornerRadius: corner, style: .continuous)
        if #available(macOS 26.0, *) {
            glassEffect(.regular.tint(tint).interactive(), in: shape)
        } else {
            background(tint.opacity(0.6), in: shape)
                .background(.ultraThinMaterial, in: shape)
        }
    }
}
