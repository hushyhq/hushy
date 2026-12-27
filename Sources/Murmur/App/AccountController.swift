import Foundation
import MurmurCore
import Observation
import os

/// What the account asks of the app around it.
@MainActor protocol AccountHost: AnyObject {
    func refreshEntitlementSnapshot()
    /// A sign-in was accepted: work that can use an account goes on.
    func accountSignedIn()
}

extension AppModel: AccountHost {}

/// Everything the account touches outside itself, so tests can run it on fakes.
struct AccountDependencies {
    var keeper: AccountSessionKeeper
    /// Nil in a build without the Hushy services (built from source): there is no account to sign in to.
    var client: @MainActor () -> AccountClient?
    var clearEntitlement: @MainActor () -> Void
    var browser: BrowserSignInDependencies

    @MainActor static func live() -> AccountDependencies {
        AccountDependencies(
            keeper: .shared,
            client: { AccountConfiguration().map { AccountClient(configuration: $0) } },
            clearEntitlement: { try? AccountEntitlementStore().clear() },
            browser: .live())
    }
}

/// The optional Hushy account: who is signed in, signing in through the website, and signing out.
///
/// Nothing in the app waits for it (founder, 2026-12-25: Hushy is open source, so sign-in is not
/// required). The app opens, downloads its models and dictates with nobody signed in. An account keeps a
/// founding membership and lets us reply to feedback. A session saved by an earlier build is taken up as
/// it is, so an update signs nobody out.
@MainActor @Observable
final class AccountController {
    /// The account signed in on this Mac, or nil.
    private(set) var currentSession: AccountSession?
    /// Bumped each time a sign-in is accepted, so Settings can pick the new account up.
    private(set) var signedInRevision = 0
    /// Signing in through the website: the one way in. The screens read its state and start it.
    let browser: BrowserSignIn

    @ObservationIgnored private let deps: AccountDependencies
    @ObservationIgnored private weak var host: (any AccountHost)?
    /// The renewal at launch, kept so a test can wait for it.
    @ObservationIgnored private(set) var renewTask: Task<Void, Never>?
    /// The server's half of a sign-out, kept so a test can wait for it.
    @ObservationIgnored private(set) var serverSignOutTask: Task<Void, Never>?
    @ObservationIgnored private let log = Logger(subsystem: "app.hushy", category: "account")

    init(dependencies: AccountDependencies = .live()) {
        deps = dependencies
        browser = BrowserSignIn(client: dependencies.client, dependencies: dependencies.browser)
        browser.onSession = { [weak self] in self?.signedIn($0) }
    }

    /// Takes up the saved session and renews it in the background. Safe with nobody signed in.
    func start(host: any AccountHost) {
        self.host = host
        guard deps.client() != nil else { return }
        do { currentSession = try deps.keeper.store.load() }
        catch { log.error("account: the saved session could not be read") }
        guard let saved = currentSession else { return }
        renewTask = Task { [weak self] in await self?.renew(saved) }
    }

    /// Hands an address the system opened in the app to the browser sign-in. True when the person should
    /// be shown something. A return nobody asked for is ignored.
    @discardableResult
    func handleOpenURL(_ url: URL) -> Bool {
        browser.isActive && browser.handle(url)
    }

    private func signedIn(_ session: AccountSession) {
        // A store that will not save must not undo the sign-in: it then lasts for this run.
        do { try deps.keeper.store.save(session) }
        catch { log.error("account: could not save the session; keeping it in memory") }
        currentSession = session
        signedInRevision += 1
        host?.accountSignedIn()
        host?.refreshEntitlementSnapshot()
    }

    /// Forgets the account on this Mac at once, then ends the session on the server in the background.
    func signOut() {
        // Read before it is forgotten: `keeper` rotates the stored tokens, so the copy held here can be hours old.
        let ending = latestSession()
        deps.keeper.forget()
        deps.clearEntitlement()
        currentSession = nil
        host?.refreshEntitlementSnapshot()
        guard let ending, let client = deps.client() else { return }
        serverSignOutTask = Task { [log] in
            do { try await Self.endOnServer(ending, client: client) }
            catch { log.error("account: signed out on this Mac, but the server did not confirm it (\(Self.word(for: error), privacy: .public))") }
        }
    }

    /// The stored session, or the one held in memory when the store has none, cannot be read, or holds somebody else.
    private func latestSession() -> AccountSession? {
        let stored = (try? deps.keeper.store.load()) ?? nil
        guard let held = currentSession else { return stored }
        return stored?.userID == held.userID ? stored : held
    }

    /// Ends the session with a token the server accepts now: a lapsed one is renewed first, and one the server
    /// refuses is renewed once. The renewal is not saved, because this Mac has already forgotten the account.
    private static func endOnServer(_ session: AccountSession, client: AccountClient) async throws {
        let isLapsed = session.expiresAt.timeIntervalSinceNow < 30
        if !isLapsed {
            do { return try await client.signOut(session.accessToken) }
            catch AccountError.httpStatus(401) {}
        }
        try await client.signOut(try await client.refresh(session.refreshToken).accessToken)
    }

    /// A fixed word or a status for the log. Never an address, an id or a token.
    static func word(for error: Error) -> String {
        if case AccountError.httpStatus(let status) = error { return "status \(status)" }
        return error is URLError ? "network" : "response"
    }

    /// Renews a session that is about to run out. Only the server refusing it signs the person out here;
    /// no network, or a server having a moment, changes nothing.
    private func renew(_ saved: AccountSession) async {
        do {
            guard let usable = try await deps.keeper.usable(fallback: saved), isStillCurrent(saved) else { return }
            currentSession = usable
        } catch AccountSessionError.refused {
            guard isStillCurrent(saved) else { return }
            log.info("account: the saved session was refused; signed out on this Mac")
            deps.keeper.forget()
            currentSession = nil
        } catch {
            log.info("account: the session could not be renewed now; it is kept")
        }
    }

    /// False once the person signed out, or in again, while the renewal ran.
    private func isStillCurrent(_ saved: AccountSession) -> Bool {
        currentSession?.userID == saved.userID && currentSession?.refreshToken == saved.refreshToken
    }
}
