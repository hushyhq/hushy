import MurmurCore
import SwiftUI

/// "Share usage numbers" for Settings → Privacy & security: one switch, one plain sentence, and
/// "See what's sent". On by default for a new install; turning it off stops recording at
/// once and deletes whatever is waiting on this Mac (`UsageMetricsRecorder.switchChanged`).
struct UsageNumbersSettingsSection: View {
    @Binding var isOn: Bool
    /// The setting could not be saved, so usage numbers are paused until it can be (fail closed).
    var isPausedByStorageFault = false
    @State private var showDisclosure = false

    var body: some View {
        SettingsRow(
            title: "Share usage numbers",
            detail: isPausedByStorageFault
                ? "Paused: this Mac could not save the setting. Nothing is recorded or sent."
                : "Counts and timings once a day, never your words.",
            detailLink: SettingsRowLink(title: "See what's sent") { showDisclosure = true }) {
            SwitchToggle(isOn: $isOn)
        }
        .sheet(isPresented: $showDisclosure) { UsageNumbersSheet() }
    }
}

/// The same switch on the welcome screen, one line: on by default, and nothing is recorded until "Get started".
struct UsageNumbersOnboardingRow: View {
    @Binding var isOn: Bool
    @Binding var showDisclosure: Bool

    var body: some View {
        HStack(spacing: Theme.Space.m) {
            VStack(alignment: .leading, spacing: 2) {
                Text("Share usage numbers").font(.system(size: 14, weight: .medium)).foregroundStyle(Theme.textPrimary)
                Text("Helps us improve Hushy: counts and timings once a day, never your words. Turn it off here or any time in Settings.")
                    .font(Theme.Font.caption).foregroundStyle(Theme.textSecondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Spacer(minLength: Theme.Space.m)
            LinkLikeButton(title: "See what's sent") { showDisclosure = true }
            SwitchToggle(isOn: $isOn)
        }
        .padding(Theme.Space.m)
        .background(RoundedRectangle(cornerRadius: Theme.Radius.control).fill(Theme.bgRaised))
        .overlay(RoundedRectangle(cornerRadius: Theme.Radius.control).strokeBorder(Theme.hairline, lineWidth: 0.5))
        .frame(maxWidth: 520)
    }
}

/// Home's one-time notice for an install that finished setup before usage numbers existed: one small
/// row with the switch, on by default (founder 2026-10-27), and OK. Nothing is recorded until OK.
struct UsageNumbersNotice: View {
    /// The same setting the Settings switch edits, so the two can never disagree.
    @Binding var isOn: Bool
    var onSeeWhatsSent: () -> Void = {}
    var onOK: () -> Void = {}

    var body: some View {
        HStack(spacing: Theme.Space.m) {
            VStack(alignment: .leading, spacing: 2) {
                Text("Share usage numbers").font(.system(size: 13, weight: .medium)).foregroundStyle(Theme.textPrimary)
                Text("Counts and timings once a day, never your words. Off here or any time in Settings.").font(Theme.Font.caption).foregroundStyle(Theme.textSecondary)
            }
            Spacer(minLength: Theme.Space.m)
            LinkLikeButton(title: "See what's sent", action: onSeeWhatsSent)
            SwitchToggle(isOn: $isOn).accessibilityLabel("Share usage numbers")
            Button("OK", action: onOK).buttonStyle(SecondaryButtonStyle()).keyboardShortcut(.defaultAction)
        }
        .padding(.horizontal, Theme.Space.m)
        .padding(.vertical, Theme.Space.s)
        .background(RoundedRectangle(cornerRadius: Theme.Radius.control).fill(Theme.bgRaised))
        .overlay(RoundedRectangle(cornerRadius: Theme.Radius.control).strokeBorder(Theme.hairline, lineWidth: 0.5))
        .frame(maxWidth: 520, alignment: .leading)
    }
}
