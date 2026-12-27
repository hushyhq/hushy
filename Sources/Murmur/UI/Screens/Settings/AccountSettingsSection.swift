import AppKit
import MurmurCore
import SwiftUI

/// Accounts are optional, and signing out changes nothing else in the app. Nothing is shown unless the
/// feature is enabled and this build carries a Supabase URL.
struct AccountSettingsSection: View {
    @Environment(AccountController.self) private var account
    @Environment(\.snapshotProAccount) private var snapshotAccount
    let configuration: AccountConfiguration
    let onChanged: () -> Void
    @State private var session: AccountSession?

    private var client: AccountClient { AccountClient(configuration: configuration) }
    private let store = AccountSessionStore()
    private var displaySession: AccountSession? {
        guard let snapshotAccount else { return session }
        return snapshotAccount.signedIn ? snapshotAccount.session : nil
    }

    var body: some View {
        SettingsGroup {
            VStack(alignment: .leading, spacing: Theme.Space.s) {
                if let session = displaySession {
                    Text(session.email ?? "Signed in").font(Theme.Font.body)
                    HStack {
                        Button("Open your account on the web") { NSWorkspace.shared.open(configuration.accountURL) }
                            .buttonStyle(SecondaryButtonStyle())
                        Button("Sign out") { signOut() }
                            .buttonStyle(SecondaryButtonStyle())
                    }
                } else {
                    Text(AccountCopy.optional)
                        .font(Theme.Font.caption).foregroundStyle(Theme.textSecondary)
                    if account.browser.isActive {
                        Text("Waiting for your browser").font(Theme.Font.body)
                        if account.browser.failure == .expired {
                            Text("That sign-in expired. Start again.").font(Theme.Font.caption).foregroundStyle(Theme.error)
                        }
                        HStack {
                            Button("Start again") { account.browser.start() }
                                .buttonStyle(SecondaryButtonStyle()).disabled(account.browser.phase == .claiming)
                            Button("Cancel") { account.browser.cancel() }
                                .buttonStyle(SecondaryButtonStyle())
                        }
                    } else {
                        Button("Sign in") { account.browser.start() }
                            .buttonStyle(SecondaryButtonStyle())
                        switch account.browser.failure {
                        case .unavailable: Text("Sign-in is unavailable.").font(Theme.Font.caption).foregroundStyle(Theme.error)
                        case .failed: Text("Sign-in failed.").font(Theme.Font.caption).foregroundStyle(Theme.error)
                        case .expired: Text("That sign-in expired. Start again.").font(Theme.Font.caption).foregroundStyle(Theme.error)
                        case nil: EmptyView()
                        }
                    }
                }
            }
            .padding(Theme.Space.l)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .task { if snapshotAccount == nil { await restore() } }
        .onChange(of: account.signedInRevision) { Task { await adopt() } }

    }

    private func restore() async {
        guard let saved = try? store.load() else { return }
        session = saved
        if saved.expiresAt < Date(), let renewed = try? await AccountSessionKeeper.shared.usable() {
            if renewed.userID != saved.userID { try? AccountEntitlementStore().clear(); onChanged() }
            session = renewed
        }
        await refreshEntitlement()
    }
    private func refreshEntitlement() async {
        guard let session = (try? await AccountSessionKeeper.shared.usable(fallback: session)) ?? session else { return }
        self.session = session
        let cached = try? AccountEntitlementStore().load(for: session.userID)
        if let cached, Date().timeIntervalSince(cached.verifiedAt) < 24 * 3600 { return }
        if let value = try? await client.entitlement(session.accessToken, userID: session.userID),
           self.session?.userID == session.userID {
            try? AccountEntitlementStore().save(value)
            onChanged()
        }
    }
    /// A sign-in that was just accepted: take up the new account and what it is entitled to.
    private func adopt() async {
        let previous = session
        session = account.currentSession ?? (try? store.load())
        if previous?.userID != session?.userID { try? AccountEntitlementStore().clear(); onChanged() }
        await refreshEntitlement()
    }
    private func signOut() {
        account.signOut()
        session = nil
        onChanged()
    }
}
