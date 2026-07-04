// Live-tick WebSocket client with auto-reconnect.
import Foundation

public final class TickStreamClient {
    public var onMessage: ((TickMessage) -> Void)?
    public var onStateChange: ((Bool) -> Void)? // connected / disconnected

    private let wsBase: URL
    private var task: URLSessionWebSocketTask?
    private var symbols: [String] = []
    private var closed = true
    private let decoder: JSONDecoder
    private let session = URLSession(configuration: .default)

    public init(wsBase: URL) {
        self.wsBase = wsBase
        let d = JSONDecoder()
        d.keyDecodingStrategy = .convertFromSnakeCase
        self.decoder = d
    }

    public func connect(symbols: [String]) {
        disconnect()
        guard !symbols.isEmpty else { return }
        self.symbols = symbols
        closed = false
        open()
    }

    public func disconnect() {
        closed = true
        task?.cancel(with: .goingAway, reason: nil)
        task = nil
        notify(connected: false)
    }

    private func open() {
        guard !closed else { return }
        var comps = URLComponents(url: wsBase, resolvingAgainstBaseURL: false)!
        comps.path = "/ws/ticks"
        comps.queryItems = [URLQueryItem(name: "symbols", value: symbols.joined(separator: ","))]
        guard let url = comps.url else { return }
        let t = session.webSocketTask(with: url)
        task = t
        t.resume()
        notify(connected: true)
        receiveLoop()
    }

    private func receiveLoop() {
        task?.receive { [weak self] result in
            guard let self, !self.closed else { return }
            switch result {
            case let .success(message):
                self.handle(message)
                self.receiveLoop()
            case .failure:
                self.notify(connected: false)
                self.scheduleReconnect()
            }
        }
    }

    private func handle(_ message: URLSessionWebSocketTask.Message) {
        let data: Data?
        switch message {
        case let .data(d): data = d
        case let .string(s): data = s.data(using: .utf8)
        @unknown default: data = nil
        }
        guard let data, let tick = try? decoder.decode(TickMessage.self, from: data) else { return }
        DispatchQueue.main.async { self.onMessage?(tick) }
    }

    private func scheduleReconnect() {
        guard !closed else { return }
        DispatchQueue.main.asyncAfter(deadline: .now() + 2.0) { [weak self] in
            self?.open()
        }
    }

    private func notify(connected: Bool) {
        DispatchQueue.main.async { self.onStateChange?(connected) }
    }
}
