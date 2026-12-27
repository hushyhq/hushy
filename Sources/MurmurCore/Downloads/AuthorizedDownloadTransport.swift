import Foundation

/// Hushy's own model host (the `hushy-models` Worker, `models-gate/`). It serves its files to anyone, within
/// limits by address. A switch on the server can close it to all but signed-in accounts.
public enum ModelDownloadHost {
    public static let host = "models.tryhushy.com"

    public static func isModelHost(_ url: URL) -> Bool {
        url.scheme?.lowercased() == "https" && url.host?.lowercased() == host
    }
}

/// A transport that can send a bearer token with a request.
public protocol BearerDownloadTransport: DownloadTransport {
    func open(_ url: URL, from offset: Int64, ifRange validator: String?, bearer: String?) async throws
        -> (TransportResponse, AsyncThrowingStream<Data, Error>)
}

/// Hands out the account's access token, for a host that asks for one.
public protocol DownloadAuthorizing: Sendable {
    /// A token that can be used now. `rejecting` is a token the server just refused, so a fresh one is
    /// fetched even if the clock says it is still good. Throws `AssetDownloadError.signInRequired` when
    /// nobody is signed in or the account's session was refused, `.accountUnavailable` when the account
    /// service could not be reached.
    func accessToken(rejecting: String?) async throws -> String
}

/// Asks for every file with no token, so a download says nothing about who is downloading. Only when
/// `ModelDownloadHost` answers 401 (its switch is closed) is the account's token used, if somebody is signed
/// in: once, then once more with a fresh one. Nobody signed in, or a token refused twice, is
/// `signInRequired`, which the queue waits out. No other host is ever sent a token. Resume is untouched: the range and validator go through as they came.
public struct AuthorizedDownloadTransport<Base: BearerDownloadTransport>: DownloadTransport {
    public let base: Base
    public let authorizer: any DownloadAuthorizing

    public init(base: Base, authorizer: any DownloadAuthorizing) {
        self.base = base
        self.authorizer = authorizer
    }

    public func open(_ url: URL, from offset: Int64, ifRange validator: String?) async throws
        -> (TransportResponse, AsyncThrowingStream<Data, Error>)
    {
        let open = try await base.open(url, from: offset, ifRange: validator, bearer: nil)
        guard open.0.statusCode == 401, ModelDownloadHost.isModelHost(url) else { return open }
        try await Self.drain(open.1)
        let token = try await authorizer.accessToken(rejecting: nil)
        let first = try await base.open(url, from: offset, ifRange: validator, bearer: token)
        guard first.0.statusCode == 401 else { return first }
        try await Self.drain(first.1)
        let fresh = try await authorizer.accessToken(rejecting: token)
        guard fresh != token else { throw AssetDownloadError.signInRequired }
        let second = try await base.open(url, from: offset, ifRange: validator, bearer: fresh)
        guard second.0.statusCode == 401 else { return second }
        try await Self.drain(second.1)
        throw AssetDownloadError.signInRequired
    }

    /// A refusal's body is a few bytes of JSON; reading it lets its connection finish cleanly.
    private static func drain(_ body: AsyncThrowingStream<Data, Error>) async throws {
        var read = 0
        for try await chunk in body {
            read += chunk.count
            if read > 64 * 1024 { break }
        }
    }
}

/// The signed-in account's token from `AccountSessionKeeper`, which owns every refresh of the rotating
/// refresh token. `fallback` is a session held only in memory by `AccountController` (one that
/// could not be saved). The token is never logged.
public struct AccountDownloadAuthorizer: DownloadAuthorizing {
    public let keeper: AccountSessionKeeper
    public let fallback: @Sendable () async -> AccountSession?

    public init(keeper: AccountSessionKeeper = .shared, fallback: @escaping @Sendable () async -> AccountSession? = { nil }) {
        self.keeper = keeper
        self.fallback = fallback
    }

    public func accessToken(rejecting: String?) async throws -> String {
        let session: AccountSession?
        do {
            session = try await keeper.usable(rejecting: rejecting, fallback: await fallback())
        } catch AccountSessionError.refused, AccountSessionError.signedOut {
            throw AssetDownloadError.signInRequired
        } catch {
            throw AssetDownloadError.accountUnavailable
        }
        guard let session, !session.accessToken.isEmpty else { throw AssetDownloadError.signInRequired }
        return session.accessToken
    }
}
