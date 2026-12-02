import AppKit
import Foundation
import UserNotifications

final class NotificationDelegate: NSObject, UNUserNotificationCenterDelegate {
    func userNotificationCenter(_ center: UNUserNotificationCenter,
                                willPresent notification: UNNotification,
                                withCompletionHandler completion: @escaping (UNNotificationPresentationOptions) -> Void) {
        completion([.banner, .list, .sound])
    }
}

let application = NSApplication.shared
application.setActivationPolicy(.accessory)
let delegate = NotificationDelegate()
let center = UNUserNotificationCenter.current()
center.delegate = delegate
let args = CommandLine.arguments
let statusOnly = args.contains("--status")
let test = args.contains("--test")
let message: String = {
    if let index = args.firstIndex(of: "--message"), index + 1 < args.count { return args[index + 1] }
    return "Codex: задача завершена"
}()

func finish(_ code: Int32) {
    fflush(stdout)
    fflush(stderr)
    // Let notification callbacks finish before this short-lived helper exits.
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) { exit(code) }
}
func deliver() {
    let state = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".config/ghostty-setup/notifications")
    // Recheck the switch here too, in case it changed while this app was launching.
    if !test, let value = try? String(contentsOf: state, encoding: .utf8), value.trimmingCharacters(in: .whitespacesAndNewlines) != "on" {
        finish(0)
        return
    }
    let content = UNMutableNotificationContent()
    content.title = "Codex"
    content.body = String(message.prefix(1000))
    content.sound = .default
    let request = UNNotificationRequest(identifier: UUID().uuidString, content: content, trigger: nil)
    center.add(request) { error in
        if let error = error {
            fputs("Notification failed: \(error.localizedDescription)\n", stderr)
            finish(2)
        } else {
            print("Notification accepted by macOS")
            finish(0)
        }
    }
}

center.getNotificationSettings { settings in
    if statusOnly {
        print("authorization=\(settings.authorizationStatus.rawValue) alert=\(settings.alertSetting.rawValue)")
        finish(0)
    } else if settings.authorizationStatus == .notDetermined {
        center.requestAuthorization(options: [.alert, .sound]) { granted, error in
            if granted { deliver() }
            else {
                fputs("Allow notifications for Codex Notifications in macOS settings.\n", stderr)
                finish(3)
            }
        }
    } else if settings.authorizationStatus == .authorized || settings.authorizationStatus == .provisional {
        deliver()
    } else {
        fputs("Notifications for Codex Notifications are disabled in macOS settings.\n", stderr)
        finish(3)
    }
}
// Never leave a background helper waiting indefinitely on an OS callback.
DispatchQueue.main.asyncAfter(deadline: .now() + 60) { exit(4) }
application.run()
