// swift-tools-version:5.7
// Quant Terminal — native macOS front end for the qtt Python engines.
// Built with SwiftPM only (no Xcode project); `scripts/build_app.sh` assembles
// the .app bundle from the release binary.
import PackageDescription

let package = Package(
    name: "QuantTerminal",
    platforms: [.macOS(.v13)],
    targets: [
        // Shared models + networking (no UI), reused by the app and the smoke CLI.
        .target(name: "TerminalKit", path: "Sources/TerminalKit"),
        .executableTarget(
            name: "QuantTerminal",
            dependencies: ["TerminalKit"],
            path: "Sources/QuantTerminal"
        ),
        // Headless end-to-end check of the JSON contract against a running server.
        .executableTarget(
            name: "qtt-smoke",
            dependencies: ["TerminalKit"],
            path: "Sources/qtt-smoke"
        ),
    ]
)
