// Codable mirrors of the Python API contract (qtt/server/serializers.py).
// Conventions: snake_case JSON handled by .convertFromSnakeCase, datetimes are
// epoch seconds (Double), pure dates are "YYYY-MM-DD" strings.
import Foundation

public struct Meta: Decodable {
    public let version: String
    public let provider: String
    public let hasPolygonKey: Bool
}

public struct QuoteDTO: Decodable {
    public let symbol: String
    public let ts: Double?
    public let bid: Double?
    public let ask: Double?
    public let bidSize: Double?
    public let askSize: Double?
    public let last: Double?
    public let mid: Double?
}

public struct GreeksDTO: Decodable {
    public let delta: Double?
    public let gamma: Double?
    public let theta: Double?
    public let vega: Double?
    public let rho: Double?
}

public struct ContractDTO: Decodable, Identifiable {
    public let symbol: String
    public let underlying: String
    public let expiration: String
    public let strike: Double
    public let optionType: String
    public let bid: Double?
    public let ask: Double?
    public let mid: Double?
    public let last: Double?
    public let volume: Int?
    public let openInterest: Int?
    public let impliedVolatility: Double?
    public let greeks: GreeksDTO?
    public let ts: Double?

    public var id: String { symbol.isEmpty ? "\(expiration)-\(strike)-\(optionType)" : symbol }
    public var isCall: Bool { optionType == "call" }
}

public struct ChainDTO: Decodable {
    public let underlying: String
    public let asOf: Double?
    public let underlyingPrice: Double?
    public let expirations: [String]
    public let contracts: [ContractDTO]
}

public struct ExpirationsDTO: Decodable {
    public let symbol: String
    public let expirations: [String]
}

public struct BarDTO: Decodable, Identifiable {
    public let t: Double?
    public let open: Double
    public let high: Double
    public let low: Double
    public let close: Double
    public let volume: Double
    public let vwap: Double?

    public var id: Double { t ?? 0 }
    public var date: Date { Date(timeIntervalSince1970: t ?? 0) }
}

public struct OverlayDTO: Decodable, Identifiable {
    public let token: String
    public let key: String
    public let label: String
    public let kind: String // "overlay" | "pane"
    public let series: [String: [Double?]]

    public var id: String { token }
}

public struct BarsResponse: Decodable {
    public let symbol: String
    public let timespan: String
    public let bars: [BarDTO]
    public let overlays: [OverlayDTO]
}

public struct OverlayInfoDTO: Decodable, Identifiable {
    public let key: String
    public let name: String
    public let kind: String
    public let paramNames: [String]
    public let defaults: [Double]
    public let summary: String
    public let glossaryTerms: [String]

    public var id: String { key }
}

public struct LegDTO: Decodable, Identifiable, Hashable {
    public let action: String // "buy" | "sell"
    public let instrument: String // "call" | "put" | "stock"
    public let quantity: Int
    public let strikePct: Double?
    public let dte: Int?
    public let hint: String

    public var id: Self { self }
}

public struct StrategyDTO: Decodable, Identifiable {
    public let key: String
    public let name: String
    public let category: String
    public let direction: String
    public let summary: String
    public let detail: String
    public let maxGain: String
    public let maxLoss: String
    public let breakeven: String
    public let legs: [LegDTO]
    public let glossaryTerms: [String]

    public var id: String { key }
}

public struct GlossaryEntryDTO: Decodable, Identifiable {
    public let key: String
    public let term: String
    public let short: String
    public let detail: String
    public let formula: String?
    public let related: [String]

    public var id: String { key }
}

/// A frame from /ws/ticks — either a trade or a top-of-book quote.
public struct TickMessage: Decodable {
    public let type: String
    public let symbol: String
    public let price: Double?
    public let size: Double?
    public let bid: Double?
    public let ask: Double?
    public let last: Double?
    public let ts: Double?
}

// Wrapper envelopes
public struct StrategiesResponse: Decodable { public let strategies: [StrategyDTO] }
public struct GlossaryResponse: Decodable { public let entries: [GlossaryEntryDTO] }
public struct OverlayListResponse: Decodable { public let overlays: [OverlayInfoDTO] }
