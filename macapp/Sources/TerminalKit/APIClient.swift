// REST client for the local qtt engine server.
import Foundation

public enum APIError: LocalizedError {
    case badStatus(Int, String)
    case badURL

    public var errorDescription: String? {
        switch self {
        case let .badStatus(code, detail): return "API \(code): \(detail)"
        case .badURL: return "Malformed API URL"
        }
    }
}

public struct APIClient {
    public let baseURL: URL

    private let decoder: JSONDecoder
    private let session: URLSession

    public init(baseURL: URL? = nil) {
        let env = ProcessInfo.processInfo.environment["QTT_SERVER_URL"]
        self.baseURL = baseURL
            ?? env.flatMap(URL.init(string:))
            ?? URL(string: "http://127.0.0.1:8756")!
        let d = JSONDecoder()
        d.keyDecodingStrategy = .convertFromSnakeCase
        self.decoder = d
        let config = URLSessionConfiguration.default
        config.timeoutIntervalForRequest = 30
        self.session = URLSession(configuration: config)
    }

    /// ws:// twin of baseURL, for the tick stream.
    public var wsBaseURL: URL {
        var comps = URLComponents(url: baseURL, resolvingAgainstBaseURL: false)!
        comps.scheme = (comps.scheme == "https") ? "wss" : "ws"
        return comps.url!
    }

    private func get<T: Decodable>(_ path: String, query: [URLQueryItem] = []) async throws -> T {
        guard var comps = URLComponents(url: baseURL, resolvingAgainstBaseURL: false) else {
            throw APIError.badURL
        }
        comps.path = path
        if !query.isEmpty { comps.queryItems = query }
        guard let url = comps.url else { throw APIError.badURL }
        let (data, response) = try await session.data(from: url)
        let status = (response as? HTTPURLResponse)?.statusCode ?? 0
        guard status == 200 else {
            let detail = String(data: data, encoding: .utf8) ?? ""
            throw APIError.badStatus(status, String(detail.prefix(200)))
        }
        return try decoder.decode(T.self, from: data)
    }

    public func meta() async throws -> Meta {
        try await get("/api/meta")
    }

    public func quote(_ symbol: String) async throws -> QuoteDTO {
        try await get("/api/quote/\(symbol)")
    }

    public func expirations(_ symbol: String) async throws -> [String] {
        let resp: ExpirationsDTO = try await get("/api/expirations/\(symbol)")
        return resp.expirations
    }

    public func chain(_ symbol: String, expiration: String?) async throws -> ChainDTO {
        var query: [URLQueryItem] = []
        if let expiration { query.append(URLQueryItem(name: "expiration", value: expiration)) }
        return try await get("/api/chain/\(symbol)", query: query)
    }

    public func bars(
        _ symbol: String, days: Int = 180, timespan: String = "day", overlays: [String] = []
    ) async throws -> BarsResponse {
        try await get(
            "/api/bars/\(symbol)",
            query: [
                URLQueryItem(name: "days", value: String(days)),
                URLQueryItem(name: "timespan", value: timespan),
                URLQueryItem(name: "overlays", value: overlays.joined(separator: ",")),
            ]
        )
    }

    public func strategies() async throws -> [StrategyDTO] {
        let resp: StrategiesResponse = try await get("/api/strategies")
        return resp.strategies
    }

    public func glossary() async throws -> [GlossaryEntryDTO] {
        let resp: GlossaryResponse = try await get("/api/glossary")
        return resp.entries
    }

    public func overlays() async throws -> [OverlayInfoDTO] {
        let resp: OverlayListResponse = try await get("/api/overlays")
        return resp.overlays
    }
}
