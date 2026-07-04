// Glass design system: real NSVisualEffectView vibrancy behind the window,
// translucent material panels above it, hierarchical (semi-transparent) icons.
import AppKit
import SwiftUI

enum Theme {
    static let accent = Color(red: 0.45, green: 0.80, blue: 1.00)
    static let up = Color(red: 0.30, green: 0.87, blue: 0.60)
    static let down = Color(red: 1.00, green: 0.42, blue: 0.47)
    static let amber = Color(red: 1.00, green: 0.78, blue: 0.35)
    static let violet = Color(red: 0.72, green: 0.62, blue: 1.00)
    static let stroke = Color.white.opacity(0.14)
    static let textDim = Color.white.opacity(0.55)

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

/// The liquid-glass foundation: desktop content blurs through the window.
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

/// Translucent panel: material blur + specular border + soft shadow.
struct GlassPanel: ViewModifier {
    var corner: CGFloat = 18

    func body(content: Content) -> some View {
        content
            .background(
                .ultraThinMaterial,
                in: RoundedRectangle(cornerRadius: corner, style: .continuous)
            )
            .overlay(
                RoundedRectangle(cornerRadius: corner, style: .continuous)
                    .strokeBorder(
                        LinearGradient(
                            colors: [.white.opacity(0.26), .white.opacity(0.05)],
                            startPoint: .topLeading,
                            endPoint: .bottomTrailing
                        ),
                        lineWidth: 1
                    )
            )
            .shadow(color: .black.opacity(0.30), radius: 16, y: 7)
    }
}

extension View {
    func glassPanel(corner: CGFloat = 18) -> some View {
        modifier(GlassPanel(corner: corner))
    }
}
