#!/usr/bin/env bash
# Build the SwiftUI app and assemble dist/QuantTerminal.app.
#
# Compiles with swiftc directly (SwiftPM needs full Xcode for its platform-path
# lookup; CommandLineTools alone can't provide it — and a hand-rolled build
# suits this repo anyway). macapp/Package.swift still works from a full Xcode
# install; the sources guard `import TerminalKit` with canImport for both modes.
set -euo pipefail
cd "$(dirname "$0")/.."

SDK="$(xcrun --show-sdk-path)"
ARCH="$(uname -m)"
TARGET="${ARCH}-apple-macos13.0"
BUILD=macapp/.build
mkdir -p "$BUILD"

echo "==> swiftc (app)  target=${TARGET}"
swiftc -O -target "$TARGET" -sdk "$SDK" -parse-as-library \
    macapp/Sources/TerminalKit/*.swift \
    macapp/Sources/QuantTerminal/*.swift \
    macapp/Sources/QuantTerminal/Views/*.swift \
    -o "$BUILD/QuantTerminal"

echo "==> swiftc (qtt-smoke)"
swiftc -O -target "$TARGET" -sdk "$SDK" \
    macapp/Sources/TerminalKit/*.swift \
    macapp/Sources/qtt-smoke/main.swift \
    -o "$BUILD/qtt-smoke"

APP=dist/QuantTerminal.app
echo "==> assembling ${APP}"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$BUILD/QuantTerminal" "$APP/Contents/MacOS/QuantTerminal"
cp macapp/Resources/Info.plist "$APP/Contents/Info.plist"
printf 'APPL????' > "$APP/Contents/PkgInfo"

echo "==> ad-hoc codesign"
codesign --force --sign - "$APP"

echo "Built $APP  (backend: make backend, then: open $APP)"
