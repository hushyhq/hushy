import Foundation

/// How long, and how regularly, this Mac has used Hushy, in a few coarse facts computed on the
/// Mac from the calendar days it was used. There is no identifier of any kind here: the same
/// facts describe many Macs, and nothing links a batch to the one before it.
///
/// Added in schema version 2. Version 1 batches have none. `milestone` came in version 5.
public struct MetricsRetention: Codable, Sendable, Equatable {
    /// Days from the first run to the batch's day, in bands too coarse to single out an install.
    public enum FirstRunBand: String, MetricsKey {
        case day0
        case days1to6
        case days7to29
        case days30to89
        case days90plus

        public init(daysSinceFirstRun days: Int) {
            switch days {
            case ...0: self = .day0
            case 1...6: self = .days1to6
            case 7...29: self = .days7to29
            case 30...89: self = .days30to89
            default: self = .days90plus
            }
        }
    }

    /// A day that counts once in a Mac's life with Hushy: its first day, and the first day it came back in
    /// each of three windows. The Mac works it out, so the server can add up "how many started" and "how many
    /// came back" without being able to follow any Mac from one day to the next.
    ///
    /// The windows are at most a week long because the Mac only remembers the days of the last two weeks.
    public enum Milestone: String, MetricsKey {
        case none
        case firstDay
        case backInDays1to6
        case backInDays7to13
        case backInDays30to36

        var window: ClosedRange<Int>? {
            switch self {
            case .none: nil
            case .firstDay: 0...0
            case .backInDays1to6: 1...6
            case .backInDays7to13: 7...13
            case .backInDays30to36: 30...36
            }
        }

        /// The milestone reached on `day`: the window it falls in, if no earlier day in that window was active.
        static func reached(on day: MetricsDay, firstRunDay: MetricsDay, activeDays: Set<MetricsDay>) -> Milestone {
            let age = day.days(since: firstRunDay)
            guard let milestone = allCases.first(where: { $0.window?.contains(age) ?? false }), let window = milestone.window else { return .none }
            let cameEarlier = activeDays.contains { $0 < day && window.contains($0.days(since: firstRunDay)) }
            return cameEarlier ? .none : milestone
        }
    }

    /// The window `activeDaysLast7` counts over: the batch's day and the six before it.
    public static let activeDayWindow = 7

    public let daysSinceFirstRun: FirstRunBand
    /// Distinct calendar days with at least one recorded event, in the seven days ending on the
    /// batch's day. Always 1 or more for a real batch (the batch's own day counts).
    public let activeDaysLast7: Int
    /// Nil only for a batch of version 2 to 4 decoded from an older queue file.
    public let milestone: Milestone?

    public init(daysSinceFirstRun: FirstRunBand, activeDaysLast7: Int, milestone: Milestone? = Milestone.none) throws {
        guard (0...Self.activeDayWindow).contains(activeDaysLast7) else { throw MetricsValidationError.countOutOfRange }
        self.daysSinceFirstRun = daysSinceFirstRun
        self.activeDaysLast7 = activeDaysLast7
        self.milestone = milestone
    }

    /// Computes the facts for a batch on `day`. A missing first-run day, or one after `day`,
    /// counts as `day` itself; days after `day` never count as active.
    /// - Parameter countsMilestone: false for a Mac that did not share its first day (it is in no "how many
    ///   started", so it must not be in "how many came back"), and for the second batch of the same day.
    public static func compute(
        on day: MetricsDay, firstRunDay: MetricsDay?, activeDays: Set<MetricsDay>, countsMilestone: Bool = false
    ) -> MetricsRetention {
        let first = min(firstRunDay ?? day, day)
        let active = activeDays.union([day]).filter { (0..<activeDayWindow).contains(day.days(since: $0)) }
        return MetricsRetention(
            band: FirstRunBand(daysSinceFirstRun: day.days(since: first)), active: min(active.count, activeDayWindow),
            milestone: countsMilestone ? .reached(on: day, firstRunDay: first, activeDays: activeDays) : .none)
    }

    private init(band: FirstRunBand, active: Int, milestone: Milestone) {
        daysSinceFirstRun = band
        activeDaysLast7 = active
        self.milestone = milestone
    }

    private enum CodingKeys: String, CodingKey { case daysSinceFirstRun, activeDaysLast7, milestone }

    public init(from decoder: Decoder) throws {
        try decoder.requireOnlyKeys(["daysSinceFirstRun", "activeDaysLast7", "milestone"])
        let values = try decoder.container(keyedBy: CodingKeys.self)
        do {
            try self.init(
                daysSinceFirstRun: values.decode(FirstRunBand.self, forKey: .daysSinceFirstRun),
                activeDaysLast7: values.decode(Int.self, forKey: .activeDaysLast7),
                milestone: values.decodeIfPresent(Milestone.self, forKey: .milestone))
        } catch let error as MetricsValidationError { throw metricsDecodingFailure(decoder, error) }
    }
}

/// What the builder needs to compute retention for each batch it closes.
public struct MetricsRetentionInput: Sendable, Equatable {
    public let firstRunDay: MetricsDay?
    /// Days with at least one recorded event, kept locally (pruned to what the window needs).
    public let activeDays: Set<MetricsDay>
    /// This Mac's first day was recorded, so its milestones count (`MetricsRetention.Milestone`).
    public let sharedFirstDay: Bool

    public init(firstRunDay: MetricsDay? = nil, activeDays: Set<MetricsDay> = [], sharedFirstDay: Bool = false) {
        self.firstRunDay = firstRunDay
        self.activeDays = activeDays
        self.sharedFirstDay = sharedFirstDay
    }
}
