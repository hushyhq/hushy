import Foundation
import Testing
@testable import Murmur
@testable import MurmurCore

/// The optional account, driven end to end with fakes: an in-memory (or failing) store, a scripted server
/// behind a URLProtocol, and a fake app host. No real Keychain, network or app model.
@MainActor
@Suite("Account controller", .serialized, .timeLimit(.minutes(1)))
struct AccountControllerTests {
    private let person = AccountSession(userID: "person", accessToken: "access", refreshToken: "refresh", expiresAt: .distantFuture, email: "person@example.com")
    private let lapsed = AccountSession(userID: "person", accessToken: "a1", refreshToken: "r1", expiresAt: .distantPast, email: "person@example.com")

    @MainActor final class Rig {
        let keys = FlakyKeyStore()
        let host = FakeHost()
        let entitlementClears = Counter()
        let browser = BrowserFakes()
        private(set) var account: AccountController!

        /// `hasServices: false` is a build made from source, which has no account service.
        init(hasServices: Bool = true) {
            AccountStub.reset()
            account = relaunch(hasServices: hasServices)
        }

        /// A new controller over the same store, as after quitting and opening again.
        func relaunch(hasServices: Bool = true) -> AccountController {
            let config = URLSessionConfiguration.ephemeral
            config.protocolClasses = [AccountStub.self]
            let client = AccountClient(
                configuration: AccountConfiguration(url: URL(string: "https://example.supabase.co")!, anonKey: "public"),
                transport: URLSession(configuration: config))
            let clears = entitlementClears
            return AccountController(dependencies: AccountDependencies(
                keeper: AccountSessionKeeper(store: sessions) { try await client.refresh($0) },
                client: { hasServices ? client : nil },
                clearEntitlement: { clears.bump() },
                browser: browser.dependencies))
        }

        var sessions: AccountSessionStore { AccountSessionStore(keys: keys) }

        func signInThroughTheBrowser() async {
            AccountStub.claim = (200, BrowserFakes.sessionBody)
            account.browser.start()
            _ = account.handleOpenURL(BrowserFakes.callback)
            await account.browser.claimTask?.value
        }
    }

    @Test("nobody signed in: nothing is asked of any server")
    func nobody() async {
        let rig = Rig()
        rig.account.start(host: rig.host)
        await rig.account.renewTask?.value
        #expect(rig.account.currentSession == nil)
        #expect(AccountStub.requests == 0)
    }

    @Test("an account signed in by an earlier build is still signed in after the update, and nothing it saved is lost")
    func updateKeepsTheAccount() async throws {
        let rig = Rig()
        try rig.sessions.save(person)
        // What build 3005 kept beside the session: the approval of this account.
        try rig.keys.write(Data("person".utf8), account: "account.betaApproval")
        rig.account.start(host: rig.host)
        await rig.account.renewTask?.value
        #expect(rig.account.currentSession?.email == "person@example.com")
        #expect(try rig.sessions.load()?.refreshToken == "refresh")
        #expect(try rig.keys.read(account: "account.betaApproval") != nil, "going back to 3005 still opens it")
        #expect(AccountStub.requests == 0, "a session that is still good is not renewed")
    }

    @Test("a lapsed session is renewed at launch, and the new one is saved")
    func renews() async throws {
        let rig = Rig()
        try rig.sessions.save(lapsed)
        rig.account.start(host: rig.host)
        await rig.account.renewTask?.value
        #expect(rig.account.currentSession?.accessToken == "access-new")
        #expect(try rig.sessions.load()?.refreshToken == "refresh-new")
    }

    @Test("no answer, or a server having a moment, signs nobody out", arguments: [500, 503, 401])
    func outageKeepsTheAccount(status: Int) async throws {
        let rig = Rig()
        try rig.sessions.save(lapsed)
        AccountStub.refresh = (status, "")
        rig.account.start(host: rig.host)
        await rig.account.renewTask?.value
        #expect(rig.account.currentSession?.userID == "person")
        #expect(try rig.sessions.load()?.refreshToken == "r1")
    }

    @Test("a session the server refuses is forgotten, and after a relaunch nobody is signed in", arguments: [400, 422])
    func refusedSession(status: Int) async throws {
        let rig = Rig()
        try rig.sessions.save(lapsed)
        AccountStub.refresh = (status, "")
        rig.account.start(host: rig.host)
        await rig.account.renewTask?.value
        #expect(rig.account.currentSession == nil)
        #expect(try rig.sessions.load() == nil)
        let again = rig.relaunch()
        again.start(host: rig.host)
        #expect(again.currentSession == nil)
    }

    @Test("a store that cannot be read signs nobody out: the session is there at the next launch")
    func unreadableStore() async throws {
        let rig = Rig()
        try rig.sessions.save(person)
        rig.keys.failReads = true
        rig.account.start(host: rig.host)
        #expect(rig.account.currentSession == nil)
        rig.keys.failReads = false
        let again = rig.relaunch()
        again.start(host: rig.host)
        #expect(again.currentSession?.userID == "person")
    }

    @Test("a build made from source has no account: a session on disk is left alone and nothing is asked")
    func builtFromSource() async throws {
        let rig = Rig(hasServices: false)
        try rig.sessions.save(lapsed)
        rig.account.start(host: rig.host)
        #expect(rig.account.renewTask == nil)
        #expect(rig.account.currentSession == nil)
        #expect(try rig.sessions.load() != nil)
        #expect(AccountStub.requests == 0)
    }

    @Test("signing in through the browser: the account is saved and work waiting for one goes on")
    func browserSignIn() async throws {
        let rig = Rig()
        AccountStub.claimAccepts = (BrowserFakes.id, rig.browser.secrets[0].verifier)
        rig.account.start(host: rig.host)
        await rig.signInThroughTheBrowser()
        #expect(rig.browser.opened.count == 1)
        #expect(rig.account.browser.phase == .idle)
        #expect(AccountStub.lastClaimBody == ["id": BrowserFakes.id, "secret": rig.browser.secrets[0].verifier])
        #expect(rig.account.currentSession?.email == "person@example.com")
        #expect(try rig.sessions.load()?.userID == "person")
        #expect(rig.account.signedInRevision == 1)
        #expect(rig.host.signIns == 1)
        #expect(rig.host.refreshed == 1)
    }

    @Test("a store that will not save keeps the account for this run")
    func unsavedSession() async {
        let rig = Rig()
        rig.keys.failWrites = true
        rig.account.start(host: rig.host)
        await rig.signInThroughTheBrowser()
        #expect(rig.account.currentSession?.userID == "person")
        #expect(rig.host.signIns == 1)
    }

    @Test("a refused claim signs nobody in and stores nothing; the attempt still waits")
    func refusedClaim() async throws {
        let rig = Rig()
        rig.account.start(host: rig.host)
        rig.account.browser.start()
        #expect(rig.account.handleOpenURL(BrowserFakes.callback))
        await rig.account.browser.claimTask?.value
        #expect(rig.account.browser.phase == .waiting)
        #expect(rig.account.browser.failure == .expired)
        #expect(rig.account.currentSession == nil)
        #expect(try rig.sessions.load() == nil)
        #expect(rig.account.signedInRevision == 0)
    }

    @Test("a return to the app that nobody asked for is ignored")
    func strayReturn() {
        let rig = Rig()
        rig.account.start(host: rig.host)
        #expect(!rig.account.handleOpenURL(BrowserFakes.callback))
        #expect(rig.account.browser.failure == nil)
        #expect(AccountStub.claimRequests == 0)
    }

    @Test("signing out forgets everything the account kept on this Mac, the old approval mark included")
    func signOut() async throws {
        let rig = Rig()
        try rig.sessions.save(person)
        try rig.keys.write(Data("person".utf8), account: "account.betaApproval")
        rig.account.start(host: rig.host)
        rig.account.signOut()
        await rig.account.serverSignOutTask?.value
        #expect(rig.account.currentSession == nil)
        #expect(try rig.sessions.load() == nil)
        #expect(try rig.keys.read(account: "account.betaApproval") == nil)
        #expect(rig.entitlementClears.count == 1)
        #expect(rig.host.refreshed == 1)
    }

    @Test("the server is told with the token the keeper rotated to, not the older one held in memory")
    func signOutUsesTheStoredToken() async throws {
        let rig = Rig()
        try rig.sessions.save(person)
        rig.account.start(host: rig.host)
        // Another part of the app renewed the session since launch.
        try rig.sessions.save(AccountSession(userID: "person", accessToken: "rotated", refreshToken: "r2", expiresAt: .distantFuture, email: nil))
        rig.account.signOut()
        await rig.account.serverSignOutTask?.value
        #expect(AccountStub.logouts == ["Bearer rotated"])
        #expect(AccountStub.refreshRequests == 0)
        #expect(try rig.sessions.load() == nil)
    }

    @Test("a lapsed token is renewed before the server is told, and the renewal is not saved on this Mac")
    func signOutRenewsALapsedToken() async throws {
        let rig = Rig()
        AccountStub.refresh = (503, "")
        try rig.sessions.save(lapsed)
        rig.account.start(host: rig.host)
        await rig.account.renewTask?.value
        AccountStub.refresh = AccountStub.goodRefresh
        rig.account.signOut()
        await rig.account.serverSignOutTask?.value
        #expect(AccountStub.logouts == ["Bearer access-new"])
        #expect(try rig.sessions.load() == nil)
        #expect(rig.account.currentSession == nil)
    }

    @Test("a token the server refuses is renewed once and tried again; a store that cannot be read falls back to memory")
    func signOutRetriesARefusedToken() async throws {
        let rig = Rig()
        try rig.sessions.save(person)
        rig.account.start(host: rig.host)
        rig.keys.failReads = true
        AccountStub.logoutAnswers = [401, 204]
        rig.account.signOut()
        await rig.account.serverSignOutTask?.value
        #expect(AccountStub.logouts == ["Bearer access", "Bearer access-new"])
        #expect(AccountStub.refreshRequests == 1)
    }

    @Test("a sign-out the server does not confirm still signs out here, and the log line carries no token or address")
    func signOutFailureIsLoggedInFixedWords() async throws {
        let rig = Rig()
        try rig.sessions.save(person)
        rig.account.start(host: rig.host)
        AccountStub.logoutAnswers = [500]
        rig.account.signOut()
        await rig.account.serverSignOutTask?.value
        #expect(rig.account.currentSession == nil)
        #expect(AccountController.word(for: AccountError.httpStatus(500)) == "status 500")
        #expect(AccountController.word(for: URLError(.timedOut)) == "network")
        #expect(AccountController.word(for: AccountError.requestFailed) == "response")
    }

    @Test("signing out while a renewal is running does not bring the session back")
    func signOutDuringRenewal() async throws {
        let rig = Rig()
        try rig.sessions.save(lapsed)
        AccountStub.refreshPaused = true
        async let started = AccountStub.waitForRefreshStart()
        rig.account.start(host: rig.host)
        await started
        AccountStub.refreshPaused = false
        rig.account.signOut()
        AccountStub.resumeRefresh()
        await rig.account.renewTask?.value
        await rig.account.serverSignOutTask?.value
        #expect(rig.account.currentSession == nil)
        #expect(try rig.sessions.load() == nil)
    }
}

@MainActor final class FakeHost: AccountHost {
    private(set) var refreshed = 0, signIns = 0
    func refreshEntitlementSnapshot() { refreshed += 1 }
    func accountSignedIn() { signIns += 1 }
}

final class Counter: @unchecked Sendable {
    private let lock = NSLock()
    private var value = 0
    func bump() { lock.lock(); value += 1; lock.unlock() }
    var count: Int { lock.lock(); defer { lock.unlock() }; return value }
}

/// A Keychain that can be told to fail, to prove errors are not mistaken for "signed out".
final class FlakyKeyStore: KeyStoreProtocol, @unchecked Sendable {
    struct Failure: Error {}
    private let inner = InMemoryKeyStore()
    private let lock = NSLock()
    private var reads = false, writes = false
    var failReads: Bool { get { lock.withLock { reads } } set { lock.withLock { reads = newValue } } }
    var failWrites: Bool { get { lock.withLock { writes } } set { lock.withLock { writes = newValue } } }
    func read(account: String) throws -> Data? { if failReads { throw Failure() }; return try inner.read(account: account) }
    func write(_ data: Data, account: String) throws { if failWrites { throw Failure() }; try inner.write(data, account: account) }
    func delete(account: String) throws { try inner.delete(account: account) }
}

private extension NSLock {
    func withLock<T>(_ body: () -> T) -> T { lock(); defer { unlock() }; return body() }
}

/// A scripted Supabase and site: one answer for the token refresh, one for the claim of a browser sign-in.
final class AccountStub: URLProtocol, @unchecked Sendable {
    private static let lock = NSLock()
    static let goodRefresh: (Int, String) = (200, #"{"access_token":"access-new","refresh_token":"refresh-new","expires_in":3600,"user":{"id":"person"}}"#)
    nonisolated(unsafe) static var refresh = goodRefresh
    /// The status of each sign-out in turn; 204 once they run out.
    nonisolated(unsafe) static var logoutAnswers: [Int] = []
    nonisolated(unsafe) private static var logoutTokens: [String] = []
    /// The `Authorization` header of every sign-out the server was sent.
    static var logouts: [String] { lock.lock(); defer { lock.unlock() }; return logoutTokens }
    nonisolated(unsafe) static var refreshDelay: TimeInterval = 0
    /// When true, the token refresh waits until `resumeRefresh()` before answering.
    nonisolated(unsafe) static var refreshPaused = false
    nonisolated(unsafe) private static var refreshStartWaiters: [CheckedContinuation<Void, Never>] = []
    nonisolated(unsafe) private static var refreshProceedHandlers: [() -> Void] = []
    /// The site's answer to the app collecting a browser sign-in.
    nonisolated(unsafe) static var claim: (Int, String) = (404, #"{"error":"Not available"}"#)
    nonisolated(unsafe) static var claimDelay: TimeInterval = 0
    /// When set, the claim succeeds only for exactly this id and secret, as the real site does.
    nonisolated(unsafe) static var claimAccepts: (id: String, secret: String)?
    nonisolated(unsafe) private static var requestCount = 0, refreshCount = 0, claimCount = 0
    nonisolated(unsafe) private static var lastClaim: [String: String]?

    static func reset() {
        lock.lock(); defer { lock.unlock() }
        refresh = goodRefresh; logoutAnswers = []; logoutTokens = []
        claim = (404, #"{"error":"Not available"}"#); claimAccepts = nil
        refreshDelay = 0; refreshPaused = false
        refreshStartWaiters = []; refreshProceedHandlers = []
        claimDelay = 0; requestCount = 0; refreshCount = 0; claimCount = 0; lastClaim = nil
    }

    static func waitForRefreshStart() async {
        await withCheckedContinuation { continuation in
            lock.lock()
            refreshStartWaiters.append(continuation)
            lock.unlock()
        }
    }

    static func resumeRefresh() {
        lock.lock()
        let handlers = refreshProceedHandlers
        refreshProceedHandlers = []
        lock.unlock()
        handlers.forEach { $0() }
    }
    static var claimRequests: Int { lock.lock(); defer { lock.unlock() }; return claimCount }
    /// The id and secret the app posted, as the site would read them.
    static var lastClaimBody: [String: String]? { lock.lock(); defer { lock.unlock() }; return lastClaim }
    /// Every request of any kind.
    static var requests: Int { lock.lock(); defer { lock.unlock() }; return requestCount }
    static var refreshRequests: Int { lock.lock(); defer { lock.unlock() }; return refreshCount }

    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        let path = request.url?.path ?? ""
        var answer = (204, "")
        var delay: TimeInterval = 0
        Self.lock.lock()
        Self.requestCount += 1
        if path == "/auth/v1/token" {
            Self.refreshCount += 1
            answer = Self.refresh
            delay = Self.refreshDelay
            let paused = Self.refreshPaused
            Self.lock.unlock()
            if paused {
                Self.lock.lock()
                let starters = Self.refreshStartWaiters
                Self.refreshStartWaiters = []
                Self.lock.unlock()
                starters.forEach { $0.resume() }
                let response = answer
                DispatchQueue.global().async { [self] in
                    let gate = DispatchSemaphore(value: 0)
                    Self.lock.lock()
                    Self.refreshProceedHandlers.append { gate.signal() }
                    Self.lock.unlock()
                    gate.wait()
                    deliver(response)
                }
                return
            }
            Self.lock.lock()
        }
        else if path == "/auth/v1/logout" {
            Self.logoutTokens.append(request.value(forHTTPHeaderField: "Authorization") ?? "none")
            if !Self.logoutAnswers.isEmpty { answer = (Self.logoutAnswers.removeFirst(), "") }
        } else if path == "/api/app-signin/claim" {
            Self.claimCount += 1
            Self.lastClaim = Self.bodyOf(request)
            let matches = Self.claimAccepts.map { $0.id == Self.lastClaim?["id"] && $0.secret == Self.lastClaim?["secret"] } ?? true
            answer = matches ? Self.claim : (404, #"{"error":"Not available"}"#); delay = Self.claimDelay
        }
        Self.lock.unlock()
        let response = answer
        if delay > 0 { DispatchQueue.global().asyncAfter(deadline: .now() + delay) { [self] in deliver(response) } }
        else { deliver(response) }
    }

    private func deliver(_ answer: (Int, String)) {
        client?.urlProtocol(self, didReceive: HTTPURLResponse(url: request.url!, statusCode: answer.0, httpVersion: nil, headerFields: nil)!, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(answer.1.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}

    static func bodyOf(_ request: URLRequest) -> [String: String]? {
        var data = request.httpBody
        if data == nil, let stream = request.httpBodyStream {
            stream.open(); defer { stream.close() }
            var collected = Data()
            var buffer = [UInt8](repeating: 0, count: 1024)
            while stream.hasBytesAvailable {
                let count = stream.read(&buffer, maxLength: buffer.count)
                if count <= 0 { break }
                collected.append(buffer, count: count)
            }
            data = collected
        }
        return data.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: String] }
    }
}
