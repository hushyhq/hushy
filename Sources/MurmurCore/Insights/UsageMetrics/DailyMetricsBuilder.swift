import Foundation

/// Turns the day's event records into closed daily batches. Pure: the only inputs are the records,
/// the environment, the injected calendar/time and the injected batch-ID source.
///
/// - A day is closed only once it has fully elapsed in the calendar's time zone.
/// - **One batch per day.** The server counts batches to know how many Macs a total came from, and shows nothing
///   from fewer than five, so a Mac must never send two for one day. When Hushy was updated during the day,
///   the batch has everything from that day and names the newest build. A day with more than
///   `maximumEventsPerBatch` events (no real day has) keeps the first ones; the rest are counted as skipped.
/// - The batch ID is drawn once per batch, at close, so a later retry reuses it (the queue stores
///   the batch, not the records).
public struct DailyMetricsBuilder: Sendable {
    public struct CloseResult: Sendable, Equatable {
        /// One for each day, oldest first.
        public let closedBatches: [DailyMetricsBatch]
        /// Records from today or later; keep them for the next close.
        public let openRecords: [MetricEventRecord]
        /// Records that were not counted (an invalid build number, an unrepresentable date, or over the day's cap).
        public let skippedRecordCount: Int
    }

    private struct Accumulator {
        var dictations: [DictationFeedback.CleanupModelProfile: DictationMetricTotals] = [:]
        var voiceActions = VoiceActionTotals()
        var meetings = MeetingTotals()
        var funnel = MetricsCountTable<FunnelStep>()
        var tones = MetricsCountTable<MetricsTone>()
        var editRate = MetricsEditRateTable()

        mutating func add(_ event: MetricEvent) {
            switch event {
            case .dictation(let value):
                dictations[value.feedback.cleanupModelProfile, default: DictationMetricTotals()].record(value)
                if let tone = value.tone { tones.increment(tone) }
                // Only a pasted dictation with a tone and a kind of app has an edit rate; one recorded by an
                // older build (no kind of app) is left out rather than put under a guess.
                if value.feedback.delivery == .succeeded, let tone = value.tone, let kind = value.appKind {
                    editRate.record(
                        tone: tone, appKind: kind, observation: value.feedback.editObservation,
                        coverage: value.feedback.editCoverage, size: value.editSize)
                }
            case .voiceAction(let value): voiceActions.record(value)
            case .meeting(let value): meetings.record(value)
            case .funnel(let step): funnel.increment(step)
            }
        }
    }

    /// Chooses the ID of a day's batch. The service passes a persisted, stable choice so closing the same day
    /// twice (after a crash) yields the same batch.
    public typealias BatchIdentifier = @Sendable (_ day: MetricsDay) -> UUID

    private let calendar: Calendar
    private let identify: BatchIdentifier

    /// `calendar` supplies the time zone only: days are always Gregorian, so an Islamic or Buddhist
    /// system calendar cannot produce a day the server would reject.
    public init(calendar: Calendar, makeBatchID: @escaping @Sendable () -> UUID = { UUID() }) {
        var gregorian = Calendar(identifier: .gregorian)
        gregorian.timeZone = calendar.timeZone
        self.calendar = gregorian
        identify = { _ in makeBatchID() }
    }

    public init(calendar: Calendar, identify: @escaping BatchIdentifier) {
        var gregorian = Calendar(identifier: .gregorian)
        gregorian.timeZone = calendar.timeZone
        self.calendar = gregorian
        self.identify = identify
    }

    public func close(
        records: [MetricEventRecord], environment: MetricsEnvironment, now: Date,
        retention: MetricsRetentionInput = MetricsRetentionInput()
    ) throws -> CloseResult {
        try close(records: records, environment: environment, today: day(of: now), retention: retention)
    }

    /// Closes every day before `today`. Records carry their own day (stamped when they happened),
    /// so a later time-zone change cannot move them.
    public func close(
        records: [MetricEventRecord], environment: MetricsEnvironment, today: MetricsDay,
        retention: MetricsRetentionInput = MetricsRetentionInput()
    ) throws -> CloseResult {
        var groups: [MetricsDay: [MetricEventRecord]] = [:]
        var open: [MetricEventRecord] = []
        var skipped = 0
        for record in records {
            let recordDay = record.day
            guard (1...Int(Int32.max)).contains(record.appBuild) else {
                skipped += 1
                continue
            }
            if recordDay >= today {
                open.append(record)
            } else {
                groups[recordDay, default: []].append(record)
            }
        }
        let activeDays = retention.activeDays.union(groups.keys)
        let batches = try groups.keys.sorted().map { day in
            let records = groups[day] ?? []
            skipped += max(0, records.count - MetricsLimits.maximumEventsPerBatch)
            let numbers = MetricsRetention.compute(
                on: day, firstRunDay: retention.firstRunDay, activeDays: activeDays, countsMilestone: retention.sharedFirstDay)
            return try batch(
                for: day, records: records.prefix(MetricsLimits.maximumEventsPerBatch), environment: environment, retention: numbers)
        }
        return CloseResult(closedBatches: batches, openRecords: open, skippedRecordCount: skipped)
    }

    private func batch(
        for day: MetricsDay, records: ArraySlice<MetricEventRecord>, environment: MetricsEnvironment, retention: MetricsRetention
    ) throws -> DailyMetricsBatch {
        var accumulator = Accumulator()
        records.forEach { accumulator.add($0.event) }
        return try DailyMetricsBatch(
            batchID: identify(day), day: day, appBuild: records.map(\.appBuild).max() ?? 0, environment: environment,
            dictationsByProfile: accumulator.dictations, voiceActions: accumulator.voiceActions,
            meetings: accumulator.meetings, funnel: accumulator.funnel, retention: retention, tones: accumulator.tones,
            editRate: accumulator.editRate)
    }

    /// The calendar day (in this builder's time zone) an event at `date` belongs to.
    public func day(of date: Date) throws -> MetricsDay {
        let parts = calendar.dateComponents([.year, .month, .day], from: date)
        return try MetricsDay(year: parts.year ?? 0, month: parts.month ?? 0, day: parts.day ?? 0)
    }
}
