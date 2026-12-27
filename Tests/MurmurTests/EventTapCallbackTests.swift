import AppKit
import Testing
@testable import Murmur

/// The function that macOS calls for every key and click, run on the thread that macOS calls it on. This cannot catch
/// the crash of builds 3358 and 3360 (Swift adds its main-thread check only where the closure is handed to macOS, and
/// a test cannot install a real tap); `scripts/smoke-app.sh` does, on the built app. This holds what the callback does.
@Suite("Event tap — the callback itself, on its own thread", .serialized)
@MainActor
struct EventTapCallbackTests {
    private final class Passed: @unchecked Sendable {
        var events: [Bool] = []
        let done = DispatchSemaphore(value: 0)
    }

    @Test("a key, a modifier and a click pass through the callback on the tap thread")
    func callbackRunsOffTheMainThread() throws {
        let callback = HotkeyMonitor.tapCallback
        let monitor = HotkeyMonitor()
        let context = UInt(bitPattern: Unmanaged.passRetained(monitor).toOpaque())
        let passed = Passed()
        let thread = EventTapThread()
        thread.start()
        thread.perform {
            defer { passed.done.signal() }
            let proxy = OpaquePointer(bitPattern: 1)!  // the callback never reads it
            let events: [(CGEventType, CGEvent?)] = [
                (.flagsChanged, CGEvent(source: nil)),
                (.keyDown, CGEvent(keyboardEventSource: nil, virtualKey: 0, keyDown: true)),
                (.keyUp, CGEvent(keyboardEventSource: nil, virtualKey: 0, keyDown: false)),
                (.leftMouseDown, CGEvent(mouseEventSource: nil, mouseType: .leftMouseDown, mouseCursorPosition: .zero, mouseButton: .left)),
            ]
            for (type, event) in events {
                guard let event else { continue }
                passed.events.append(callback(proxy, type, event, UnsafeMutableRawPointer(bitPattern: context)) != nil)
            }
        }
        // The main run loop keeps turning: the callback may ask the main thread which keys the pill wants.
        let end = Date().addingTimeInterval(10)
        var finished = false
        while !finished && Date() < end {
            RunLoop.main.run(until: Date().addingTimeInterval(0.02))
            finished = passed.done.wait(timeout: .now()) == .success
        }
        #expect(finished)
        #expect(passed.events == [true, true, true, true], "ordinary input is never held back")
        thread.stop()
        Unmanaged<HotkeyMonitor>.fromOpaque(UnsafeRawPointer(bitPattern: context)!).release()
    }
}
