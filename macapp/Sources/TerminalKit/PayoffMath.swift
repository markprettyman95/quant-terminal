// Schematic payoff-at-expiry curves for strategy preset cards.
//
// These are *sketches*: premiums use a plausibility heuristic (ATM options cost
// more, longer-dated options cost more) so each preset renders its textbook
// shape. The real pricing engine (BSM) will replace the heuristic with model
// values; the drawing code stays the same.
import Foundation

public enum PayoffMath {
    public struct Point {
        public let spot: Double // underlying at expiry
        public let pl: Double // per-share profit/loss

        public init(spot: Double, pl: Double) {
            self.spot = spot
            self.pl = pl
        }
    }

    /// Sample the payoff of a preset's legs at the front expiry, spot anchored
    /// at 100, over ±45%.
    public static func curve(for legs: [LegDTO], samples: Int = 121) -> [Point] {
        guard !legs.isEmpty, samples > 1 else { return [] }
        let s0 = 100.0
        let minDte = legs.compactMap(\.dte).min() ?? 30
        var points: [Point] = []
        points.reserveCapacity(samples)
        for i in 0..<samples {
            let spot = s0 * (0.55 + 0.90 * Double(i) / Double(samples - 1))
            var pl = 0.0
            for leg in legs {
                pl += legPL(leg, spot: spot, s0: s0, frontDte: minDte)
            }
            points.append(Point(spot: spot, pl: pl))
        }
        return points
    }

    private static func legPL(_ leg: LegDTO, spot: Double, s0: Double, frontDte: Int) -> Double {
        let side = leg.action == "buy" ? 1.0 : -1.0
        let qty = Double(leg.quantity)
        if leg.instrument == "stock" {
            return side * qty * (spot - s0)
        }
        let strike = s0 * (1.0 + (leg.strikePct ?? 0))
        let dte = leg.dte ?? frontDte
        let prem = premium(strike: strike, s0: s0, dte: dte)
        var value: Double
        if leg.instrument == "call" {
            value = max(spot - strike, 0)
        } else {
            value = max(strike - spot, 0)
        }
        // Back-month legs still hold extrinsic value at the front expiry:
        // decay it with distance from the strike so calendars draw their tent.
        if dte > frontDte + 5 {
            value += prem * 0.55 * exp(-2.5 * abs(spot - strike) / s0)
        }
        return side * qty * (value - prem)
    }

    /// Toy premium: richest at the money, scales with sqrt(time).
    private static func premium(strike: Double, s0: Double, dte: Int) -> Double {
        let moneyness = abs(strike - s0) / s0
        let timeScale = (Double(max(dte, 7)) / 45.0).squareRoot()
        return 8.0 * exp(-3.0 * moneyness) * timeScale
    }
}
