import Foundation

/// The answer to the usage-numbers notice: which wording was answered, on which day, in which build.
///
/// It is versioned like the crash-report consent. The notice up to version 1 belonged to builds that sent
/// nothing ("they stay on this Mac"), so an answer to it is not an answer to sending: only an answer to
/// `currentVersion` opens the gate. The day and the build are what the uploader checks each batch against at
/// the moment of sending, so numbers from before the answer cannot be sent even if deleting them failed.
public struct MetricsConsent: Codable, Sendable, Equatable {
    /// 2: the notice says that the numbers are sent once a day (2026-12-25).
    public static let currentVersion = 2

    public let version: Int
    public let day: MetricsDay
    public let build: Int

    public init(version: Int = MetricsConsent.currentVersion, day: MetricsDay, build: Int) {
        self.version = version
        self.day = day
        self.build = build
    }

    /// An answer given now, in this build.
    public static func now(_ date: Date = Date(), calendar: Calendar = .autoupdatingCurrent, build: Int) -> MetricsConsent? {
        (try? MetricsDay(date: date, calendar: calendar)).map { MetricsConsent(day: $0, build: build) }
    }

    public var isCurrent: Bool { version == Self.currentVersion }

    /// Whether everything in `batch` was recorded after this answer: by the build that asked or a later one, on
    /// the day of the answer or after it, in the format of a build that sends.
    public func covers(_ batch: DailyMetricsBatch) -> Bool {
        batch.schemaVersion >= Self.oldestSentSchema && covers(day: batch.day, build: batch.appBuild)
    }

    func covers(day: MetricsDay, build recordedBy: Int) -> Bool { isCurrent && recordedBy >= build && day >= self.day }

    /// Batches in an older format come from builds that promised to keep them on the Mac.
    static let oldestSentSchema = 5
}
