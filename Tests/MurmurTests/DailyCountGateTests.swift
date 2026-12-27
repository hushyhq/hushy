import Foundation
import MurmurCore
import Testing
@testable import Murmur

/// The daily count is part of usage numbers: one switch and one notice for both. Up to build 3005 it had a
/// switch of its own. Throwaway defaults suites and temp folders; no network.
@Suite("Daily count: the usage-numbers switch and the hook", .timeLimit(.minutes(1)))
@MainActor
struct DailyCountGateTests {
    private final class RecordingTransport: MetricsTransport, @unchecked Sendable {
        private let lock = NSLock()
        private var bodies: [String] = []
        var sent: [String] { lock.withLock { bodies } }
        func post(_ body: Data, to endpoint: URL) async -> MetricsTransportOutcome {
            lock.withLock { bodies.append(String(decoding: body, as: UTF8.self)) }
            return .accepted
        }
    }

    private func makeSettings(stored: [String: Bool] = [:]) -> (AppSettings, () -> Void) {
        let name = "hushy-test-dailycount-\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: name)!
        for (key, value) in stored { defaults.set(value, forKey: key) }
        return (AppSettings(defaults: defaults), { defaults.removePersistentDomain(forName: name) })
    }

    private func sender(_ settings: AppSettings, _ transport: MetricsTransport, now: @escaping @Sendable () -> Date = { Date() }) -> DailyCountSender {
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent("hushy-dailycount-\(UUID().uuidString)", isDirectory: true)
        return DailyCountSender(
            store: DailyCountStore(url: folder.appendingPathComponent(DailyCountStore.fileName)),
            endpoint: URL(string: "https://example.test/api/ping"), build: "2622", gate: settings.usageGate,
            transport: transport, now: now)
    }

    /// Whether a delivered dictation sends the count, now.
    private func sends(_ settings: AppSettings) async -> Bool {
        let transport = RecordingTransport()
        let sender = sender(settings, transport)
        sender.noteDeliveredDictation(); await sender.waitUntilIdle()
        return !transport.sent.isEmpty
    }

    @Test("a fresh install sends nothing before the notice is answered, then the count")
    func waitsForTheNotice() async {
        let (settings, cleanup) = makeSettings()
        defer { cleanup() }
        let transport = RecordingTransport()
        let sender = sender(settings, transport)
        #expect(settings.shareUsageNumbers)
        sender.noteDeliveredDictation(); await sender.waitUntilIdle()
        #expect(transport.sent.isEmpty)
        settings.usageNumbersNoticeSeen = true
        sender.noteDeliveredDictation(); await sender.waitUntilIdle()
        #expect(transport.sent == [#"{"v":2,"build":"2622","first":true}"#])
    }

    @Test("off on the welcome screen is off for the count too, also after Get started")
    func offOnTheWelcomeScreen() async {
        let (settings, cleanup) = makeSettings()
        defer { cleanup() }
        settings.shareUsageNumbers = false
        settings.usageNumbersNoticeSeen = true
        #expect(!(await sends(settings)))
    }

    /// Every pair of answers that build 3005 can have stored: usage numbers (nil: never touched), its notice, the count.
    struct Old: Sendable, CustomTestStringConvertible {
        let share: Bool?, seen: Bool, count: Bool?
        let expected: Bool
        var testDescription: String { "share \(share.map(String.init) ?? "none"), seen \(seen), count \(count.map(String.init) ?? "none")" }
        /// A no is any "off" switch, and an answered notice with no stored choice (that build's rule meant off).
        static let all: [Old] = [Bool?.none, true, false].flatMap { share in
            [true, false].flatMap { seen in
                [Bool?.none, true, false].map { count in
                    Old(share: share, seen: seen, count: count, expected: share != false && count != false && !(share == nil && seen))
                }
            }
        }
    }

    @Test("an upgrade from build 3005: any no is a no to both until the person turns it on; a yes is asked again first", arguments: Old.all)
    func upgrade(from old: Old) async throws {
        let name = "hushy-test-dailycount-3005-\(UUID().uuidString)"
        let defaults = try #require(UserDefaults(suiteName: name))
        defer { defaults.removePersistentDomain(forName: name) }
        if let share = old.share { defaults.set(share, forKey: "shareUsageNumbers") }
        if let count = old.count { defaults.set(count, forKey: "sendDailyCount") }
        if old.seen { defaults.set(true, forKey: "usageNumbersNoticeSeen") }
        defaults.set(true, forKey: "hasCompletedOnboarding")

        for launch in 1...2 {
            let settings = AppSettings(defaults: defaults)
            #expect(settings.shareUsageNumbers == old.expected, "launch \(launch)")
            #expect(!settings.usageGate.isOn, "launch \(launch): nobody has answered this notice")
            #expect(!(await sends(settings)), "launch \(launch)")
        }

        // The person turns it on, or presses OK with it on. That holds, whatever the old switches said.
        let settings = AppSettings(defaults: defaults)
        if old.expected { settings.usageNumbersNoticeSeen = true } else { settings.shareUsageNumbers = true }
        #expect(await sends(settings))
        let next = AppSettings(defaults: defaults)
        #expect(next.shareUsageNumbers && next.usageGate.isOn)
        #expect(await sends(next))
    }

    @Test("a no here is a no for build 3005's own switches, if somebody goes back to it")
    func downgradeKeepsTheNo() throws {
        let name = "hushy-test-dailycount-back-\(UUID().uuidString)"
        let defaults = try #require(UserDefaults(suiteName: name))
        defer { defaults.removePersistentDomain(forName: name) }
        AppSettings(defaults: defaults).shareUsageNumbers = false
        #expect(defaults.object(forKey: "shareUsageNumbers") as? Bool == false)
        #expect(defaults.object(forKey: "sendDailyCount") as? Bool == false)
    }

    @Test("turning the switch off stops it, a later day stays quiet, and turning it on again sends")
    func settingOffStops() async {
        let (settings, cleanup) = makeSettings()
        defer { cleanup() }
        settings.usageNumbersNoticeSeen = true
        let transport = RecordingTransport()
        let clock = DailyCountClockBox()
        let sender = sender(settings, transport) { clock.now }
        sender.noteDeliveredDictation(); await sender.waitUntilIdle()
        settings.shareUsageNumbers = false
        clock.advanceDays(1)
        sender.noteDeliveredDictation(); await sender.waitUntilIdle()
        #expect(transport.sent.count == 1)
        settings.shareUsageNumbers = true
        sender.noteDeliveredDictation(); await sender.waitUntilIdle()
        #expect(transport.sent.last == #"{"v":2,"build":"2622","first":false}"#)
        #expect(transport.sent.count == 2)
    }

    // MARK: the dictation hook

    private final class Counter: @unchecked Sendable { var delivered = 0 }

    @Test("a pasted or copied dictation with words is reported to the count, whose own gate decides; nothing else is")
    func hookFiresOnlyForDelivery() {
        let counter = Counter()
        let hooks = DictationMetricsHooks(isCollecting: { false }, dictationDelivered: { counter.delivered += 1 })
        let mode = Mode.builtIns(userName: "")[0]
        for result: DictationMetricInput.Result in [.pasted, .copied] {
            hooks.report(result, nil, 12, mode, 3, LatencyBreakdown(releasedAt: Date()), Date())
        }
        #expect(counter.delivered == 2)
        for result: DictationMetricInput.Result in [.heldSecure, .noField, .failed, .cancelled] {
            hooks.report(result, nil, 12, mode, 3, LatencyBreakdown(releasedAt: Date()), Date())
        }
        hooks.report(.pasted, nil, 0, mode, 3, LatencyBreakdown(releasedAt: Date()), Date())
        #expect(counter.delivered == 2)
    }
}

/// A clock moved by hand, for the test above.
private final class DailyCountClockBox: @unchecked Sendable {
    private let lock = NSLock()
    private var current = Date(timeIntervalSince1970: 1_793_527_200)   // 2026-11-01T10:00:00Z
    var now: Date { lock.withLock { current } }
    func advanceDays(_ days: Int) { lock.withLock { current = current.addingTimeInterval(Double(days) * 86_400) } }
}
