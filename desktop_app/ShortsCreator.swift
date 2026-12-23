import Cocoa
import SwiftUI

struct AppStatus: Codable {
    var gemini_set: Bool
    var youtube_api_set: Bool
    var client_secret_exists: Bool
    var token_exists: Bool
    var instagram_token_set: Bool
    var instagram_user_id_set: Bool
    var instagram_connected: Bool
    var instagram_username: String
    var instagram_graph_host: String
    var instagram_uploads_today: Int
    var instagram_daily_limit: Int
    var publish_mode: String
    var force_private_until_run: Int
    var completed_uploads: Int
    var voice: String
    var github_repo: String
    var app_version: String
    var queued_topics: [String]
}

enum PipelineStage: Int, CaseIterable {
    case idle = 0
    case topic = 1
    case research = 2
    case scriptVerify = 3
    case voiceCaptions = 4
    case render = 5
    case upload = 6
    case instagramUpload = 7
    case done = 8

    var title: String {
        switch self {
        case .idle: return "Idle"
        case .topic: return "Topic"
        case .research: return "Research"
        case .scriptVerify: return "Script & Verify"
        case .voiceCaptions: return "Voice & Captions"
        case .render: return "Render MP4"
        case .upload: return "YouTube Upload"
        case .instagramUpload: return "Instagram Reel"
        case .done: return "Done"
        }
    }
}

enum StudioTab: String, CaseIterable {
    case create = "Create"
    case queue = "Queue"
    case settings = "Settings & Updates"
}

final class StudioViewModel: ObservableObject {
    @Published var activeTab: StudioTab = .create
    @Published var useCustomTopic: Bool = true
    @Published var topicText: String = ""
    @Published var topicValidationError: String = ""
    @Published var continuousAutoPilot: Bool = false
    @Published var saveToDesktop: Bool = true
    @Published var uploadToYouTube: Bool = false
    @Published var uploadToInstagram: Bool = false
    @Published var selectedPrivacy: String = "public"

    @Published var isRunning: Bool = false
    @Published var isPausedQuota: Bool = false
    @Published var stage: PipelineStage = .idle
    @Published var statusMessage: String = "Ready to create a Short"
    @Published var logText: String = ""
    @Published var lastVideoPath: String? = nil
    @Published var lastYouTubeUrl: String? = nil
    @Published var lastInstagramUrl: String? = nil

    // Queue
    @Published var queuedTopics: [String] = []
    @Published var newQueueTopic: String = ""

    // Settings
    @Published var geminiKeyInput: String = ""
    @Published var youtubeApiKeyInput: String = ""
    @Published var selectedClientSecretPath: String = ""
    @Published var geminiSet: Bool = false
    @Published var youtubeApiSet: Bool = false
    @Published var clientSecretExists: Bool = false
    @Published var tokenExists: Bool = false
    // Instagram Settings
    @Published var instagramTokenInput: String = ""
    @Published var instagramUserIdInput: String = ""
    @Published var instagramHost: String = "graph.facebook.com"
    @Published var instagramTokenSet: Bool = false
    @Published var instagramUserIdSet: Bool = false
    @Published var instagramConnected: Bool = false
    @Published var instagramUsername: String = ""
    @Published var instagramUploadsToday: Int = 0
    @Published var instagramDailyLimit: Int = 25
    @Published var publishMode: String = "public"
    @Published var forcePrivateUntil: Int = 0
    @Published var enforcePrivateGuard: Bool = false
    @Published var completedUploads: Int = 0
    @Published var voiceName: String = "am_michael"
    @Published var githubRepo: String = "bibinantony1998/youtuber"
    @Published var appVersion: String = "1.1.0"
    @Published var settingsNotice: String = ""

    // Updates
    @Published var updateStatus: String = "Not checked yet"
    @Published var latestReleaseTag: String = ""
    @Published var latestDmgUrl: String = ""
    @Published var latestReleaseNotes: String = ""
    @Published var isCheckingUpdate: Bool = false
    @Published var isDownloadingUpdate: Bool = false

    @Published var projectDir: String = ""
    private var runningProcess: Process?

    let samplePrompts = [
        "How UPI transformed digital payments in India",
        "History of ISRO Mangalyaan mission",
        "How container shipping reshaped global trade",
        "How NVIDIA grew from gaming chips to AI"
    ]

    let availableVoices = ["am_michael", "am_adam", "af_heart", "af_bella", "bm_george"]
    let publishModes = ["private", "unlisted", "public"]
    let instagramHosts = ["graph.facebook.com", "graph.instagram.com"]

    init() {
        resolveProjectDir()
        if let bundleVer = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String, !bundleVer.isEmpty {
            appVersion = bundleVer
        }
        refreshStatus()
    }

    func resolveProjectDir() {
        let fm = FileManager.default
        if let saved = UserDefaults.standard.string(forKey: "ShortsProjectDir"),
           fm.fileExists(atPath: "\(saved)/run.py") {
            projectDir = saved
            return
        }
        if let baked = Bundle.main.object(forInfoDictionaryKey: "ShortsProjectDir") as? String,
           fm.fileExists(atPath: "\(baked)/run.py") {
            projectDir = baked
            return
        }
        let home = fm.homeDirectoryForCurrentUser.path
        let candidates = [
            "\(home)/Documents/github/youtuber",
            "\(home)/youtuber",
            "\(home)/Projects/youtuber"
        ]
        for c in candidates where fm.fileExists(atPath: "\(c)/run.py") {
            projectDir = c
            return
        }
        projectDir = "\(home)/Documents/github/youtuber"
    }

    var pythonBin: String { "\(projectDir)/.venv/bin/python" }

    func refreshStatus() {
        guard FileManager.default.fileExists(atPath: pythonBin) else {
            statusMessage = "Set project folder in Settings (.venv not found)"
            return
        }
        DispatchQueue.global(qos: .userInitiated).async {
            let res = self.runHelper(args: ["-m", "core.settings_helper", "status"])
            if res.exitCode == 0, let data = res.output.data(using: .utf8),
               let parsed = try? JSONDecoder().decode(AppStatus.self, from: data) {
                DispatchQueue.main.async {
                    self.applyStatus(parsed)
                }
            }
        }
    }

    private func applyStatus(_ s: AppStatus) {
        geminiSet = s.gemini_set
        youtubeApiSet = s.youtube_api_set
        clientSecretExists = s.client_secret_exists
        tokenExists = s.token_exists
        instagramTokenSet = s.instagram_token_set
        instagramUserIdSet = s.instagram_user_id_set
        instagramConnected = s.instagram_connected
        instagramUsername = s.instagram_username
        if !s.instagram_graph_host.isEmpty {
            instagramHost = s.instagram_graph_host
        }
        instagramUploadsToday = s.instagram_uploads_today
        instagramDailyLimit = s.instagram_daily_limit
        publishMode = s.publish_mode
        if s.publish_mode == "public" || s.publish_mode == "private" {
            selectedPrivacy = s.publish_mode
        }
        forcePrivateUntil = s.force_private_until_run
        enforcePrivateGuard = s.force_private_until_run > 0
        completedUploads = s.completed_uploads
        voiceName = s.voice
        if !s.github_repo.isEmpty {
            githubRepo = s.github_repo
        }
        queuedTopics = s.queued_topics
    }

    var effectivePrivacyLabel: String {
        if enforcePrivateGuard && (completedUploads + 1) <= max(forcePrivateUntil, 20) {
            return "private"
        }
        return selectedPrivacy
    }

    private func runHelper(args: [String]) -> (exitCode: Int32, output: String) {
        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: pythonBin)
        proc.arguments = args
        proc.currentDirectoryURL = URL(fileURLWithPath: projectDir)
        var env = ProcessInfo.processInfo.environment
        env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + (env["PATH"] ?? "")
        proc.environment = env
        let pipe = Pipe()
        proc.standardOutput = pipe
        proc.standardError = pipe
        do {
            try proc.run()
            proc.waitUntilExit()
            let data = pipe.fileHandleForReading.readDataToEndOfFile()
            return (proc.terminationStatus, String(data: data, encoding: .utf8) ?? "")
        } catch {
            return (1, "Error: \(error.localizedDescription)")
        }
    }

    func startCreate() {
        guard !isRunning else { return }
        guard FileManager.default.fileExists(atPath: pythonBin) else {
            statusMessage = "Python .venv missing — check project folder in Settings."
            return
        }

        topicValidationError = ""
        let trimmed = topicText.trimmingCharacters(in: .whitespacesAndNewlines)

        if useCustomTopic {
            if trimmed.isEmpty {
                topicValidationError = "Topic is required in Custom Topic mode."
                return
            }
        }

        lastVideoPath = nil
        lastYouTubeUrl = nil
        lastInstagramUrl = nil
        isPausedQuota = false
        logText = ""
        stage = .topic
        isRunning = true

        var args = ["\(projectDir)/run.py"]
        if !uploadToYouTube {
            args.append("--dry-run")
        } else {
            args.append(contentsOf: ["--privacy", effectivePrivacyLabel])
        }
        if uploadToInstagram {
            args.append("--instagram")
        }
        if saveToDesktop {
            let desktop = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Desktop").path
            args.append(contentsOf: ["--copy-to", desktop])
        }
        if useCustomTopic {
            args.append(contentsOf: ["--topic", trimmed])
            statusMessage = "Creating Short: \(trimmed)"
        } else if continuousAutoPilot {
            args.append("--auto-loop")
            statusMessage = "Auto-Pilot running continuously (Wildcard)..."
        } else {
            statusMessage = queuedTopics.isEmpty ? "Picking a random trending wildcard topic..." : "Running next topic from queue..."
        }

        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: pythonBin)
        proc.arguments = args
        proc.currentDirectoryURL = URL(fileURLWithPath: projectDir)

        var env = ProcessInfo.processInfo.environment
        env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + (env["PATH"] ?? "")
        env["PYTHONUNBUFFERED"] = "1"
        proc.environment = env

        let pipe = Pipe()
        proc.standardOutput = pipe
        proc.standardError = pipe

        pipe.fileHandleForReading.readabilityHandler = { [weak self] fh in
            let data = fh.availableData
            if data.isEmpty { return }
            if let chunk = String(data: data, encoding: .utf8) {
                DispatchQueue.main.async {
                    self?.logText.append(chunk)
                    if let count = self?.logText.count, count > 24000 {
                        self?.logText = String(self?.logText.suffix(18000) ?? "")
                    }
                    self?.parseProgress(chunk)
                }
            }
        }

        proc.terminationHandler = { [weak self] p in
            pipe.fileHandleForReading.readabilityHandler = nil
            DispatchQueue.main.async {
                guard let self = self else { return }
                self.isRunning = false
                self.isPausedQuota = false
                if p.terminationStatus == 0 {
                    self.stage = .done
                    if let yt = self.lastYouTubeUrl, let ig = self.lastInstagramUrl {
                        self.statusMessage = "Uploaded to YouTube & Instagram! (\(yt) | \(ig))"
                    } else if let yt = self.lastYouTubeUrl {
                        self.statusMessage = "Uploaded to YouTube (\(self.effectivePrivacyLabel)): \(yt)"
                    } else if let ig = self.lastInstagramUrl {
                        self.statusMessage = "Uploaded to Instagram Reels: \(ig)"
                    } else {
                        self.statusMessage = "Video ready!"
                    }
                    self.refreshStatus()
                } else {
                    self.statusMessage = "Stopped or failed (exit \(p.terminationStatus))"
                }
            }
        }

        do {
            logText = "$ \(pythonBin) \(args.joined(separator: " "))\n\n"
            try proc.run()
            runningProcess = proc
        } catch {
            isRunning = false
            stage = .idle
            statusMessage = "Launch error: \(error.localizedDescription)"
        }
    }

    func stopRun() {
        if let proc = runningProcess, proc.isRunning {
            proc.terminate()
            logText.append("\n[Stopped by user]\n")
        }
    }

    private func parseProgress(_ chunk: String) {
        for line in chunk.components(separatedBy: .newlines) {
            if line.contains("[AUTO-LOOP] Starting Wildcard Short") {
                isPausedQuota = false
                stage = .topic
                statusMessage = line.replacingOccurrences(of: "[AUTO-LOOP] ", with: "")
            } else if line.contains("[AUTO-LOOP PAUSED]") {
                isPausedQuota = true
                statusMessage = line.replacingOccurrences(of: "[AUTO-LOOP PAUSED] ", with: "Paused: ")
            } else if line.contains("Selected topic:") {
                isPausedQuota = false
                stage = .research
                statusMessage = "Researching reputable sources..."
            } else if line.contains("Research saved:") {
                stage = .scriptVerify
                statusMessage = "Writing & verifying script..."
            } else if line.contains("Verification PASSED") {
                stage = .voiceCaptions
                statusMessage = "Generating narration & Whisper captions..."
            } else if line.contains("Rendering ") {
                stage = .render
                statusMessage = "Rendering 1080x1920 cartoon MP4..."
            } else if line.contains("Uploading '") {
                stage = .upload
                statusMessage = "Uploading Short to YouTube (\(effectivePrivacyLabel))..."
            } else if let range = line.range(of: "Upload complete: ") {
                let rest = String(line[range.upperBound...]).trimmingCharacters(in: .whitespacesAndNewlines)
                let urlPart = rest.components(separatedBy: " ").first ?? rest
                lastYouTubeUrl = urlPart
                if !uploadToInstagram {
                    stage = .done
                }
                statusMessage = "YouTube uploaded (\(effectivePrivacyLabel)): \(urlPart)"
            } else if line.contains("Uploading Reel to Instagram") {
                stage = .instagramUpload
                statusMessage = "Uploading Reel to Instagram..."
            } else if let range = line.range(of: "Instagram upload complete: ") {
                let rest = String(line[range.upperBound...]).trimmingCharacters(in: .whitespacesAndNewlines)
                let urlPart = rest.components(separatedBy: " ").first ?? rest
                if urlPart.hasPrefix("http") {
                    lastInstagramUrl = urlPart
                }
                stage = .done
                statusMessage = "Instagram Reel uploaded: \(urlPart)"
            } else if let range = line.range(of: "Copied rendered Short to ") {
                lastVideoPath = String(line[range.upperBound...]).trimmingCharacters(in: .whitespacesAndNewlines)
            } else if let range = line.range(of: "Output ready at ") {
                let p = String(line[range.upperBound...]).trimmingCharacters(in: .whitespacesAndNewlines)
                if lastVideoPath == nil { lastVideoPath = p }
            }
        }
    }

    func revealLastVideo() {
        guard let p = lastVideoPath else { return }
        NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: p)])
    }

    func playLastVideo() {
        guard let p = lastVideoPath else { return }
        NSWorkspace.shared.open(URL(fileURLWithPath: p))
    }

    func openLastYouTube() {
        guard let u = lastYouTubeUrl, let url = URL(string: u) else { return }
        NSWorkspace.shared.open(url)
    }

    func openLastInstagram() {
        guard let u = lastInstagramUrl, let url = URL(string: u) else { return }
        NSWorkspace.shared.open(url)
    }

    func addQueueTopic() {
        let t = newQueueTopic.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !t.isEmpty else { return }
        DispatchQueue.global(qos: .userInitiated).async {
            let res = self.runHelper(args: ["\(self.projectDir)/topic.py", "--add", t])
            DispatchQueue.main.async {
                if res.exitCode == 0 {
                    self.newQueueTopic = ""
                    self.refreshStatus()
                } else {
                    self.settingsNotice = res.output
                }
            }
        }
    }

    func removeQueueItem(at index: Int) {
        DispatchQueue.global(qos: .userInitiated).async {
            let res = self.runHelper(args: ["-m", "core.settings_helper", "queue-remove", "--index", "\(index)"])
            if res.exitCode == 0, let data = res.output.data(using: .utf8),
               let parsed = try? JSONDecoder().decode(AppStatus.self, from: data) {
                DispatchQueue.main.async { self.applyStatus(parsed) }
            }
        }
    }

    func chooseClientSecretFile() {
        let panel = NSOpenPanel()
        panel.title = "Select Google OAuth client_secret.json"
        panel.allowedContentTypes = [.json]
        panel.allowsMultipleSelection = false
        if panel.runModal() == .OK, let url = panel.url {
            selectedClientSecretPath = url.path
        }
    }

    func chooseProjectFolder() {
        let panel = NSOpenPanel()
        panel.title = "Select youtuber project folder"
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        if panel.runModal() == .OK, let url = panel.url {
            UserDefaults.standard.set(url.path, forKey: "ShortsProjectDir")
            projectDir = url.path
            refreshStatus()
        }
    }

    func saveCredentials() {
        settingsNotice = "Saving credentials..."
        let gKey = geminiKeyInput
        let yKey = youtubeApiKeyInput
        let csPath = selectedClientSecretPath

        DispatchQueue.global(qos: .userInitiated).async {
            var args = ["-m", "core.settings_helper", "save-creds"]
            if !gKey.isEmpty { args.append(contentsOf: ["--gemini-key", gKey]) }
            if !yKey.isEmpty { args.append(contentsOf: ["--youtube-key", yKey]) }
            if !csPath.isEmpty { args.append(contentsOf: ["--client-secret", csPath]) }

            let res = self.runHelper(args: args)
            DispatchQueue.main.async {
                if res.exitCode == 0, let data = res.output.data(using: .utf8),
                   let parsed = try? JSONDecoder().decode(AppStatus.self, from: data) {
                    self.applyStatus(parsed)
                    self.geminiKeyInput = ""
                    self.youtubeApiKeyInput = ""
                    self.selectedClientSecretPath = ""
                    self.settingsNotice = "Credentials saved safely."
                } else {
                    self.settingsNotice = "Error: \(res.output)"
                }
            }
        }
    }

    func connectYouTubeOAuth() {
        settingsNotice = "Opening browser for YouTube OAuth sign-in..."
        DispatchQueue.global(qos: .userInitiated).async {
            let res = self.runHelper(args: ["\(self.projectDir)/upload.py", "--auth-only"])
            DispatchQueue.main.async {
                if res.exitCode == 0 {
                    self.settingsNotice = "YouTube OAuth connected!"
                    self.refreshStatus()
                } else {
                    self.settingsNotice = "OAuth failed: \(res.output)"
                }
            }
        }
    }

    func saveAndConnectInstagram() {
        settingsNotice = "Saving & verifying Instagram connection..."
        let tok = instagramTokenInput.trimmingCharacters(in: .whitespacesAndNewlines)
        let uid = instagramUserIdInput.trimmingCharacters(in: .whitespacesAndNewlines)
        let host = instagramHost

        DispatchQueue.global(qos: .userInitiated).async {
            var saveArgs = ["-m", "core.settings_helper", "save-creds", "--instagram-host", host]
            if !tok.isEmpty { saveArgs.append(contentsOf: ["--instagram-token", tok]) }
            if !uid.isEmpty { saveArgs.append(contentsOf: ["--instagram-user-id", uid]) }
            let saveRes = self.runHelper(args: saveArgs)
            if saveRes.exitCode != 0 {
                DispatchQueue.main.async {
                    self.settingsNotice = "Error saving Instagram credentials: \(saveRes.output)"
                }
                return
            }

            let verifyRes = self.runHelper(args: ["\(self.projectDir)/upload_instagram.py", "--auth-only"])
            DispatchQueue.main.async {
                if verifyRes.exitCode == 0 {
                    self.instagramTokenInput = ""
                    self.instagramUserIdInput = ""
                    self.settingsNotice = verifyRes.output.trimmingCharacters(in: .whitespacesAndNewlines)
                    self.refreshStatus()
                } else {
                    self.settingsNotice = "Instagram verification failed: \(verifyRes.output)"
                    self.refreshStatus()
                }
            }
        }
    }

    func disconnectInstagram() {
        settingsNotice = "Disconnecting Instagram..."
        DispatchQueue.global(qos: .userInitiated).async {
            let res = self.runHelper(args: ["-m", "core.settings_helper", "disconnect-instagram"])
            DispatchQueue.main.async {
                if res.exitCode == 0, let data = res.output.data(using: .utf8),
                   let parsed = try? JSONDecoder().decode(AppStatus.self, from: data) {
                    self.applyStatus(parsed)
                    self.uploadToInstagram = false
                    self.settingsNotice = "Instagram account disconnected."
                } else {
                    self.settingsNotice = "Error disconnecting Instagram: \(res.output)"
                }
            }
        }
    }

    func savePreferences() {
        settingsNotice = "Saving preferences..."
        let pm = publishMode
        let vc = voiceName
        let repo = githubRepo
        let guardCount = enforcePrivateGuard ? 20 : 0
        DispatchQueue.global(qos: .userInitiated).async {
            let res = self.runHelper(args: [
                "-m", "core.settings_helper", "save-prefs",
                "--publish-mode", pm,
                "--voice", vc,
                "--github-repo", repo,
                "--force-private-until", "\(guardCount)"
            ])
            DispatchQueue.main.async {
                if res.exitCode == 0, let data = res.output.data(using: .utf8),
                   let parsed = try? JSONDecoder().decode(AppStatus.self, from: data) {
                    self.applyStatus(parsed)
                    self.settingsNotice = "Preferences saved to config.yaml."
                } else {
                    self.settingsNotice = "Error saving prefs: \(res.output)"
                }
            }
        }
    }

    func checkForUpdates() {
        let repo = githubRepo.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !repo.isEmpty, let url = URL(string: "https://api.github.com/repos/\(repo)/releases/latest") else {
            updateStatus = "Set GitHub repo (owner/repo) first."
            return
        }
        isCheckingUpdate = true
        updateStatus = "Checking GitHub Releases..."
        latestDmgUrl = ""

        var req = URLRequest(url: url)
        req.setValue("application/vnd.github+json", forHTTPHeaderField: "Accept")
        req.setValue("ShortsCreator/\(appVersion)", forHTTPHeaderField: "User-Agent")

        URLSession.shared.dataTask(with: req) { data, resp, err in
            DispatchQueue.main.async {
                self.isCheckingUpdate = false
                if let err = err {
                    self.updateStatus = "Check failed: \(err.localizedDescription)"
                    return
                }
                if let http = resp as? HTTPURLResponse, http.statusCode == 404 {
                    self.updateStatus = "No GitHub releases published yet for \(repo)."
                    return
                }
                guard let data = data,
                      let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                      let tag = json["tag_name"] as? String else {
                    self.updateStatus = "Could not parse GitHub release response."
                    return
                }
                self.latestReleaseTag = tag
                self.latestReleaseNotes = (json["body"] as? String) ?? ""
                if let assets = json["assets"] as? [[String: Any]] {
                    for a in assets {
                        if let name = a["name"] as? String, name.lowercased().hasSuffix(".dmg"),
                           let dl = a["browser_download_url"] as? String {
                            self.latestDmgUrl = dl
                            break
                        }
                    }
                }
                let cleanTag = tag.trimmingCharacters(in: CharacterSet(charactersIn: "vV"))
                if self.isVersionNewer(cleanTag, than: self.appVersion) {
                    self.updateStatus = "New version available: \(tag) (current: v\(self.appVersion))"
                } else {
                    self.updateStatus = "You're up to date (latest: \(tag))"
                }
            }
        }.resume()
    }

    func downloadAndOpenDmg() {
        guard let url = URL(string: latestDmgUrl) else { return }
        isDownloadingUpdate = true
        updateStatus = "Downloading \(latestReleaseTag) DMG..."

        URLSession.shared.downloadTask(with: url) { tempUrl, _, err in
            DispatchQueue.main.async {
                self.isDownloadingUpdate = false
                if let err = err {
                    self.updateStatus = "Download failed: \(err.localizedDescription)"
                    return
                }
                guard let tempUrl = tempUrl else { return }
                let downloads = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Downloads")
                let dest = downloads.appendingPathComponent("ShortsCreator-\(self.latestReleaseTag).dmg")
                try? FileManager.default.removeItem(at: dest)
                do {
                    try FileManager.default.moveItem(at: tempUrl, to: dest)
                    self.updateStatus = "Downloaded to \(dest.lastPathComponent) — opening installer..."
                    NSWorkspace.shared.open(dest)
                } catch {
                    self.updateStatus = "Save error: \(error.localizedDescription)"
                }
            }
        }.resume()
    }

    private func isVersionNewer(_ remote: String, than local: String) -> Bool {
        let r = remote.split(separator: ".").compactMap { Int($0) }
        let l = local.split(separator: ".").compactMap { Int($0) }
        for i in 0..<max(r.count, l.count) {
            let rv = i < r.count ? r[i] : 0
            let lv = i < l.count ? l[i] : 0
            if rv != lv { return rv > lv }
        }
        return false
    }
}

struct StatusPill: View {
    let title: String
    let ok: Bool
    let accent: Color

    var body: some View {
        HStack(spacing: 6) {
            Circle()
                .fill(ok ? Color.green : accent)
                .frame(width: 8, height: 8)
            Text(title)
                .font(.system(size: 11, weight: .semibold))
                .foregroundColor(.white.opacity(0.92))
        }
        .padding(.horizontal, 10)
        .padding(.vertical, 5)
        .background(Color.white.opacity(0.12))
        .clipShape(Capsule())
    }
}

struct ContentView: View {
    @ObservedObject var vm: StudioViewModel

    private var visibleStages: [PipelineStage] {
        var list: [PipelineStage] = [.topic, .research, .scriptVerify, .voiceCaptions, .render]
        if vm.uploadToYouTube {
            list.append(.upload)
        }
        if vm.uploadToInstagram {
            list.append(.instagramUpload)
        }
        return list
    }

    private var primaryActionTitle: String {
        if vm.useCustomTopic {
            return "Create Short"
        }
        return vm.continuousAutoPilot ? "Start Auto-Pilot Loop" : "Run Wildcard"
    }

    private var primaryActionIcon: String {
        if vm.useCustomTopic {
            return "play.fill"
        }
        return vm.continuousAutoPilot ? "infinity" : "wand.and.stars"
    }

    var body: some View {
        VStack(spacing: 0) {
            headerView
            Divider()
            Group {
                switch vm.activeTab {
                case .create:
                    createTab
                case .queue:
                    queueTab
                case .settings:
                    settingsTab
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(Color(NSColor.windowBackgroundColor))
        }
        .frame(minWidth: 840, minHeight: 680)
    }

    private var headerView: some View {
        VStack(spacing: 14) {
            HStack {
                HStack(spacing: 12) {
                    ZStack {
                        RoundedRectangle(cornerRadius: 12)
                            .fill(LinearGradient(colors: [Color(red: 0.05, green: 0.58, blue: 0.53), Color(red: 0.14, green: 0.39, blue: 0.92)], startPoint: .topLeading, endPoint: .bottomTrailing))
                            .frame(width: 42, height: 42)
                        Image(systemName: "film.stack.fill")
                            .font(.system(size: 20, weight: .bold))
                            .foregroundColor(.white)
                    }
                    VStack(alignment: .leading, spacing: 2) {
                        HStack(spacing: 8) {
                            Text("Shorts Studio")
                                .font(.system(size: 20, weight: .bold))
                                .foregroundColor(.white)
                            Text("v\(vm.appVersion)")
                                .font(.system(size: 11, weight: .bold))
                                .padding(.horizontal, 7)
                                .padding(.vertical, 2)
                                .background(Color.white.opacity(0.18))
                                .foregroundColor(.white)
                                .clipShape(Capsule())
                        }
                        Text("2D Cartoon Business & History Shorts Generator")
                            .font(.system(size: 12))
                            .foregroundColor(.white.opacity(0.75))
                    }
                }

                Spacer()

                HStack(spacing: 8) {
                    StatusPill(title: vm.geminiSet ? "Gemini Ready" : "Gemini Missing", ok: vm.geminiSet, accent: .orange)
                    StatusPill(
                        title: vm.tokenExists ? "YouTube Connected" : (vm.clientSecretExists ? "YouTube Needs Sign-In" : "Desktop Only"),
                        ok: vm.tokenExists,
                        accent: vm.clientSecretExists ? .yellow : .gray
                    )
                    StatusPill(
                        title: vm.instagramConnected ? (vm.instagramUsername.isEmpty ? "Instagram Connected" : "IG @\(vm.instagramUsername)") : "IG Not Connected",
                        ok: vm.instagramConnected,
                        accent: vm.instagramTokenSet ? .yellow : .gray
                    )
                }
            }

            HStack(spacing: 8) {
                ForEach(StudioTab.allCases, id: \.self) { tab in
                    Button(action: { vm.activeTab = tab }) {
                        HStack(spacing: 6) {
                            Image(systemName: iconForTab(tab))
                            Text(tab.rawValue)
                                .font(.system(size: 12.5, weight: .semibold))
                        }
                        .padding(.horizontal, 14)
                        .padding(.vertical, 7)
                        .background(vm.activeTab == tab ? Color.white : Color.white.opacity(0.10))
                        .foregroundColor(vm.activeTab == tab ? Color(red: 0.06, green: 0.09, blue: 0.16) : .white)
                        .clipShape(RoundedRectangle(cornerRadius: 9))
                    }
                    .buttonStyle(.plain)
                }
                Spacer()
            }
        }
        .padding(18)
        .background(
            LinearGradient(
                colors: [Color(red: 0.06, green: 0.09, blue: 0.16), Color(red: 0.12, green: 0.23, blue: 0.54)],
                startPoint: .topLeading,
                endPoint: .bottomTrailing
            )
        )
    }

    private func iconForTab(_ t: StudioTab) -> String {
        switch t {
        case .create: return "sparkles"
        case .queue: return "tray.full.fill"
        case .settings: return "gearshape.2.fill"
        }
    }

    private var createTab: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                // Mode selection cards
                HStack(spacing: 12) {
                    modeCard(
                        selected: vm.useCustomTopic,
                        icon: "pencil.and.outline",
                        title: "Custom Topic",
                        subtitle: "Topic required — create a Short on your chosen subject",
                        color: .blue
                    ) {
                        vm.useCustomTopic = true
                        vm.topicValidationError = ""
                    }

                    modeCard(
                        selected: !vm.useCustomTopic,
                        icon: "wand.and.stars",
                        title: "Wildcard / Queue",
                        subtitle: vm.queuedTopics.isEmpty ? "Random non-repeating trending topic" : "Next queued topic (\(vm.queuedTopics.count) waiting) or random trending",
                        color: .purple
                    ) {
                        vm.useCustomTopic = false
                        vm.topicValidationError = ""
                    }
                }

                // Mode-specific input panel (clean, no irrelevant controls)
                if vm.useCustomTopic {
                    VStack(alignment: .leading, spacing: 10) {
                        HStack {
                            Text("Topic (required)")
                                .font(.system(size: 13, weight: .semibold))
                            Spacer()
                            if !vm.topicValidationError.isEmpty {
                                Label(vm.topicValidationError, systemImage: "exclamationmark.circle.fill")
                                    .font(.system(size: 11.5, weight: .semibold))
                                    .foregroundColor(.red)
                            }
                        }

                        HStack(spacing: 10) {
                            TextField("e.g. How UPI transformed digital payments in India", text: $vm.topicText)
                                .textFieldStyle(.roundedBorder)
                                .font(.system(size: 13.5))
                                .disabled(vm.isRunning)
                                .overlay(
                                    RoundedRectangle(cornerRadius: 6)
                                        .stroke(vm.topicValidationError.isEmpty ? Color.clear : Color.red, lineWidth: 1.5)
                                )
                                .onChange(of: vm.topicText) { newVal in
                                    if !newVal.trimmingCharacters(in: .whitespaces).isEmpty {
                                        vm.topicValidationError = ""
                                    }
                                }

                            Button("Queue It") {
                                vm.newQueueTopic = vm.topicText
                                vm.addQueueTopic()
                                vm.topicText = ""
                            }
                            .disabled(vm.topicText.trimmingCharacters(in: .whitespaces).isEmpty || vm.isRunning)
                        }

                        ScrollView(.horizontal, showsIndicators: false) {
                            HStack(spacing: 8) {
                                ForEach(vm.samplePrompts, id: \.self) { p in
                                    Button(action: {
                                        vm.topicText = p
                                        vm.topicValidationError = ""
                                    }) {
                                        Text(p)
                                            .font(.system(size: 11, weight: .medium))
                                            .padding(.horizontal, 10)
                                            .padding(.vertical, 5)
                                            .background(Color.accentColor.opacity(0.12))
                                            .clipShape(Capsule())
                                    }
                                    .buttonStyle(.plain)
                                }
                            }
                        }
                    }
                    .padding(14)
                    .background(Color(NSColor.controlBackgroundColor))
                    .clipShape(RoundedRectangle(cornerRadius: 12))
                } else {
                    VStack(alignment: .leading, spacing: 10) {
                        Toggle(isOn: $vm.continuousAutoPilot) {
                            VStack(alignment: .leading, spacing: 2) {
                                Text("Continuous Auto-Pilot Loop")
                                    .font(.system(size: 13, weight: .semibold))
                                Text("Repeatedly picks random non-repeating trending topics, renders & uploads to YouTube. Automatically pauses if LLM/YouTube quota runs out and restarts when quota resets.")
                                    .font(.system(size: 11.5))
                                    .foregroundColor(.secondary)
                            }
                        }
                        .disabled(vm.isRunning)
                    }
                    .padding(14)
                    .background(Color(NSColor.controlBackgroundColor))
                    .clipShape(RoundedRectangle(cornerRadius: 12))
                }

                // Single clean CTA + Destination Toggles
                VStack(alignment: .leading, spacing: 8) {
                    HStack(spacing: 14) {
                        Toggle("Save MP4 to Desktop", isOn: $vm.saveToDesktop)
                            .disabled(vm.isRunning)
                        Toggle("Upload to YouTube", isOn: $vm.uploadToYouTube)
                            .disabled(!vm.tokenExists || vm.isRunning)
                        Toggle("Upload to Instagram Reels", isOn: $vm.uploadToInstagram)
                            .disabled(!vm.instagramConnected || vm.isRunning)
                        Spacer()

                        if vm.isRunning {
                            Button(action: { vm.stopRun() }) {
                                Label("Stop", systemImage: "stop.fill")
                                    .padding(.horizontal, 14)
                                    .padding(.vertical, 7)
                            }
                            .tint(.red)
                            .buttonStyle(.borderedProminent)
                        } else {
                            Button(action: { vm.startCreate() }) {
                                Label(primaryActionTitle, systemImage: primaryActionIcon)
                                    .font(.system(size: 13, weight: .bold))
                                    .padding(.horizontal, 16)
                                    .padding(.vertical, 7)
                            }
                            .buttonStyle(.borderedProminent)
                        }
                    }

                    if vm.uploadToYouTube {
                        HStack(spacing: 10) {
                            Text("YouTube visibility:")
                                .font(.system(size: 11.5))
                                .foregroundColor(.secondary)
                            Picker("", selection: $vm.selectedPrivacy) {
                                Text("Public").tag("public")
                                Text("Private").tag("private")
                            }
                            .labelsHidden()
                            .pickerStyle(.segmented)
                            .frame(width: 140)
                            .disabled(vm.isRunning || (vm.enforcePrivateGuard && (vm.completedUploads + 1) <= max(vm.forcePrivateUntil, 20)))
                        }
                    }
                }

                // Live Stepper
                VStack(alignment: .leading, spacing: 10) {
                    HStack {
                        if vm.isRunning {
                            if vm.isPausedQuota {
                                Image(systemName: "pause.circle.fill")
                                    .foregroundColor(.orange)
                            } else {
                                ProgressView().scaleEffect(0.65)
                            }
                        }
                        Text(vm.statusMessage)
                            .font(.system(size: 13, weight: .semibold))
                            .foregroundColor(vm.isPausedQuota ? .orange : .primary)
                        Spacer()
                        if vm.lastVideoPath != nil {
                            Button("Reveal in Finder") { vm.revealLastVideo() }
                            Button("Play Video") { vm.playLastVideo() }
                        }
                        if vm.lastYouTubeUrl != nil {
                            Button("Open on YouTube") { vm.openLastYouTube() }
                                .buttonStyle(.borderedProminent)
                        }
                        if vm.lastInstagramUrl != nil {
                            Button("Open on Instagram") { vm.openLastInstagram() }
                                .buttonStyle(.borderedProminent)
                                .tint(.pink)
                        }
                    }

                    HStack(spacing: 6) {
                        ForEach(visibleStages, id: \.self) { st in
                            let reached = vm.stage.rawValue > st.rawValue || vm.stage == .done
                            let current = vm.stage == st && vm.isRunning && !vm.isPausedQuota
                            HStack(spacing: 4) {
                                Image(systemName: reached ? "checkmark.circle.fill" : (current ? "arrow.triangle.2.circlepath" : "circle"))
                                    .font(.system(size: 11))
                                Text(st.title)
                                    .font(.system(size: 11, weight: .medium))
                            }
                            .padding(.horizontal, 8)
                            .padding(.vertical, 5)
                            .frame(maxWidth: .infinity)
                            .background(reached ? Color.green.opacity(0.18) : (current ? Color.blue.opacity(0.20) : Color.gray.opacity(0.12)))
                            .foregroundColor(reached ? .green : (current ? .blue : .secondary))
                            .clipShape(RoundedRectangle(cornerRadius: 8))
                        }
                    }
                }
                .padding(14)
                .background(Color(NSColor.controlBackgroundColor))
                .clipShape(RoundedRectangle(cornerRadius: 12))

                // Live Log
                VStack(alignment: .leading, spacing: 6) {
                    Text("Live Pipeline Console")
                        .font(.system(size: 12, weight: .semibold))
                        .foregroundColor(.secondary)
                    ScrollView {
                        Text(vm.logText.isEmpty ? "Logs will appear here when you start a run..." : vm.logText)
                            .font(.system(size: 11.5, design: .monospaced))
                            .foregroundColor(Color(white: 0.90))
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .textSelection(.enabled)
                            .padding(10)
                    }
                    .frame(minHeight: 170, maxHeight: 240)
                    .background(Color(red: 0.06, green: 0.08, blue: 0.12))
                    .clipShape(RoundedRectangle(cornerRadius: 10))
                }
            }
            .padding(20)
        }
    }

    private func modeCard(selected: Bool, icon: String, title: String, subtitle: String, color: Color, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            HStack(spacing: 12) {
                Image(systemName: icon)
                    .font(.system(size: 22, weight: .semibold))
                    .foregroundColor(selected ? color : .secondary)
                    .frame(width: 36)
                VStack(alignment: .leading, spacing: 3) {
                    Text(title)
                        .font(.system(size: 14, weight: .bold))
                    Text(subtitle)
                        .font(.system(size: 11.5))
                        .foregroundColor(.secondary)
                        .lineLimit(2)
                }
                Spacer()
                if selected {
                    Image(systemName: "checkmark.circle.fill")
                        .foregroundColor(color)
                }
            }
            .padding(14)
            .frame(maxWidth: .infinity)
            .background(selected ? color.opacity(0.10) : Color(NSColor.controlBackgroundColor))
            .overlay(
                RoundedRectangle(cornerRadius: 12)
                    .stroke(selected ? color : Color.gray.opacity(0.25), lineWidth: selected ? 2 : 1)
            )
            .clipShape(RoundedRectangle(cornerRadius: 12))
        }
        .buttonStyle(.plain)
        .disabled(vm.isRunning)
    }

    private var queueTab: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Text("Topic Queue (topics.txt)")
                    .font(.system(size: 16, weight: .bold))
                Spacer()
                Button("Refresh") { vm.refreshStatus() }
                Button("Open topics.txt") {
                    NSWorkspace.shared.open(URL(fileURLWithPath: "\(vm.projectDir)/topics.txt"))
                }
            }

            Text("When you run Wildcard / Queue, the top topic here runs first. When empty, random non-repeating trending topics are picked automatically.")
                .font(.system(size: 12))
                .foregroundColor(.secondary)

            HStack {
                TextField("Add a topic to queue...", text: $vm.newQueueTopic)
                    .textFieldStyle(.roundedBorder)
                Button("Add Topic") { vm.addQueueTopic() }
                    .buttonStyle(.borderedProminent)
            }

            if vm.queuedTopics.isEmpty {
                VStack(spacing: 8) {
                    Image(systemName: "tray")
                        .font(.system(size: 30))
                        .foregroundColor(.secondary)
                    Text("Queue is empty — next Wildcard run will pick a random trending topic.")
                        .foregroundColor(.secondary)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                List {
                    ForEach(Array(vm.queuedTopics.enumerated()), id: \.offset) { idx, item in
                        HStack {
                            Text("\(idx + 1).")
                                .font(.system(size: 12, weight: .bold))
                                .foregroundColor(.secondary)
                            Text(item)
                                .font(.system(size: 13))
                            Spacer()
                            Button(action: { vm.removeQueueItem(at: idx) }) {
                                Image(systemName: "trash")
                                    .foregroundColor(.red)
                            }
                            .buttonStyle(.plain)
                        }
                        .padding(.vertical, 4)
                    }
                }
                .clipShape(RoundedRectangle(cornerRadius: 10))
            }
        }
        .padding(20)
    }

    private var settingsTab: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                if !vm.settingsNotice.isEmpty {
                    Text(vm.settingsNotice)
                        .font(.system(size: 12.5, weight: .medium))
                        .padding(10)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .background(Color.blue.opacity(0.12))
                        .clipShape(RoundedRectangle(cornerRadius: 8))
                }

                // Credentials Card
                VStack(alignment: .leading, spacing: 12) {
                    Label("API Keys & YouTube OAuth Credentials", systemImage: "key.fill")
                        .font(.system(size: 15, weight: .bold))

                    HStack {
                        Text("Gemini API Key:")
                            .frame(width: 170, alignment: .leading)
                        SecureField(vm.geminiSet ? "Saved in .env (enter new key to replace)" : "Paste GEMINI_API_KEY", text: $vm.geminiKeyInput)
                            .textFieldStyle(.roundedBorder)
                        Image(systemName: vm.geminiSet ? "checkmark.circle.fill" : "exclamationmark.triangle.fill")
                            .foregroundColor(vm.geminiSet ? .green : .orange)
                    }

                    HStack {
                        Text("YouTube API Key (opt.):")
                            .frame(width: 170, alignment: .leading)
                        SecureField(vm.youtubeApiSet ? "Saved in .env (enter new key to replace)" : "Optional YOUTUBE_API_KEY", text: $vm.youtubeApiKeyInput)
                            .textFieldStyle(.roundedBorder)
                        Image(systemName: vm.youtubeApiSet ? "checkmark.circle.fill" : "circle")
                            .foregroundColor(vm.youtubeApiSet ? .green : .secondary)
                    }

                    HStack {
                        Text("YouTube OAuth JSON:")
                            .frame(width: 170, alignment: .leading)
                        Text(vm.selectedClientSecretPath.isEmpty ? (vm.clientSecretExists ? "client_secret.json installed" : "Not added yet") : URL(fileURLWithPath: vm.selectedClientSecretPath).lastPathComponent)
                            .font(.system(size: 12))
                            .foregroundColor(vm.clientSecretExists || !vm.selectedClientSecretPath.isEmpty ? .primary : .secondary)
                        Spacer()
                        Button("Choose client_secret.json...") { vm.chooseClientSecretFile() }
                    }

                    HStack(spacing: 12) {
                        Button("Save Credentials") { vm.saveCredentials() }
                            .buttonStyle(.borderedProminent)

                        Button(vm.tokenExists ? "Reconnect YouTube OAuth" : "Connect YouTube Account") {
                            vm.connectYouTubeOAuth()
                        }
                        .disabled(!vm.clientSecretExists && vm.selectedClientSecretPath.isEmpty)

                        Spacer()
                        Text(vm.tokenExists ? "OAuth token.json active" : "OAuth not signed in")
                            .font(.system(size: 12, weight: .medium))
                            .foregroundColor(vm.tokenExists ? .green : .secondary)
                    }
                }
                .padding(14)
                .background(Color(NSColor.controlBackgroundColor))
                .clipShape(RoundedRectangle(cornerRadius: 12))

                // Instagram Reels Card
                VStack(alignment: .leading, spacing: 12) {
                    Label("Instagram Reels Connection (Meta Graph API)", systemImage: "camera.circle.fill")
                        .font(.system(size: 15, weight: .bold))

                    Text("Paste a Meta Graph API Access Token with instagram_basic & instagram_content_publish permissions for a Business or Creator account. User ID is auto-detected when blank.")
                        .font(.system(size: 11.5))
                        .foregroundColor(.secondary)

                    HStack {
                        Text("Instagram Access Token:")
                            .frame(width: 170, alignment: .leading)
                        SecureField(vm.instagramTokenSet ? "Saved in .env (enter new token to replace)" : "Paste INSTAGRAM_ACCESS_TOKEN", text: $vm.instagramTokenInput)
                            .textFieldStyle(.roundedBorder)
                        Image(systemName: vm.instagramConnected ? "checkmark.circle.fill" : "circle")
                            .foregroundColor(vm.instagramConnected ? .green : .secondary)
                    }

                    HStack {
                        Text("IG User ID (optional):")
                            .frame(width: 170, alignment: .leading)
                        TextField(vm.instagramUserIdSet ? "Saved in .env (leave blank to keep)" : "Auto-detected if blank", text: $vm.instagramUserIdInput)
                            .textFieldStyle(.roundedBorder)
                    }

                    HStack {
                        Text("Graph API Host:")
                            .frame(width: 170, alignment: .leading)
                        Picker("", selection: $vm.instagramHost) {
                            ForEach(vm.instagramHosts, id: \.self) { Text($0).tag($0) }
                        }
                        .labelsHidden()
                        .frame(width: 220)
                        Spacer()
                        Text("Today: \(vm.instagramUploadsToday)/\(vm.instagramDailyLimit) Reels")
                            .font(.system(size: 11.5))
                            .foregroundColor(.secondary)
                    }

                    HStack(spacing: 12) {
                        Button(vm.instagramConnected ? "Re-verify & Update Instagram" : "Save & Connect Instagram") {
                            vm.saveAndConnectInstagram()
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(.pink)

                        if vm.instagramConnected || vm.instagramTokenSet {
                            Button("Disconnect Instagram") {
                                vm.disconnectInstagram()
                            }
                        }

                        Spacer()
                        Text(vm.instagramConnected ? (vm.instagramUsername.isEmpty ? "Instagram connected" : "Connected as @\(vm.instagramUsername)") : "Not connected")
                            .font(.system(size: 12, weight: .medium))
                            .foregroundColor(vm.instagramConnected ? .green : .secondary)
                    }
                }
                .padding(14)
                .background(Color(NSColor.controlBackgroundColor))
                .clipShape(RoundedRectangle(cornerRadius: 12))

                // Preferences Card
                VStack(alignment: .leading, spacing: 12) {
                    Label("Pipeline Preferences", systemImage: "slider.horizontal.3")
                        .font(.system(size: 15, weight: .bold))

                    HStack {
                        Text("Project Folder:")
                            .frame(width: 170, alignment: .leading)
                        Text(vm.projectDir)
                            .font(.system(size: 11.5, design: .monospaced))
                            .lineLimit(1)
                            .truncationMode(.middle)
                        Spacer()
                        Button("Change...") { vm.chooseProjectFolder() }
                    }

                    HStack {
                        Text("Kokoro Voice:")
                            .frame(width: 170, alignment: .leading)
                        Picker("", selection: $vm.voiceName) {
                            ForEach(vm.availableVoices, id: \.self) { Text($0).tag($0) }
                        }
                        .labelsHidden()
                        .frame(width: 200)
                        Spacer()
                    }

                    HStack {
                        Text("Publish Mode:")
                            .frame(width: 170, alignment: .leading)
                        Picker("", selection: $vm.publishMode) {
                            ForEach(vm.publishModes, id: \.self) { Text($0).tag($0) }
                        }
                        .labelsHidden()
                        .frame(width: 200)
                        Text("(Completed uploads: \(vm.completedUploads))")
                            .font(.system(size: 11))
                            .foregroundColor(.secondary)
                        Spacer()
                    }

                    Toggle("Force first 20 uploads private (safety guard)", isOn: $vm.enforcePrivateGuard)

                    Button("Save Preferences") { vm.savePreferences() }
                        .buttonStyle(.borderedProminent)
                }
                .padding(14)
                .background(Color(NSColor.controlBackgroundColor))
                .clipShape(RoundedRectangle(cornerRadius: 12))

                // GitHub Releases & Updates Card
                VStack(alignment: .leading, spacing: 12) {
                    Label("GitHub Releases & App Updates", systemImage: "arrow.down.circle.fill")
                        .font(.system(size: 15, weight: .bold))

                    HStack {
                        Text("GitHub Repo:")
                            .frame(width: 170, alignment: .leading)
                        TextField("owner/repo", text: $vm.githubRepo)
                            .textFieldStyle(.roundedBorder)
                    }

                    HStack(spacing: 12) {
                        Button(vm.isCheckingUpdate ? "Checking..." : "Check for Updates") {
                            vm.checkForUpdates()
                        }
                        .disabled(vm.isCheckingUpdate)

                        if !vm.latestDmgUrl.isEmpty {
                            Button(vm.isDownloadingUpdate ? "Downloading..." : "Download & Open \(vm.latestReleaseTag) DMG") {
                                vm.downloadAndOpenDmg()
                            }
                            .buttonStyle(.borderedProminent)
                            .disabled(vm.isDownloadingUpdate)
                        }

                        Spacer()
                        Text(vm.updateStatus)
                            .font(.system(size: 12, weight: .medium))
                            .foregroundColor(.secondary)
                    }

                    if !vm.latestReleaseNotes.isEmpty {
                        Text(vm.latestReleaseNotes)
                            .font(.system(size: 11.5))
                            .foregroundColor(.secondary)
                            .padding(8)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .background(Color.black.opacity(0.06))
                            .clipShape(RoundedRectangle(cornerRadius: 8))
                    }
                }
                .padding(14)
                .background(Color(NSColor.controlBackgroundColor))
                .clipShape(RoundedRectangle(cornerRadius: 12))
            }
            .padding(20)
        }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    var window: NSWindow!
    let vm = StudioViewModel()

    func applicationDidFinishLaunching(_ notification: Notification) {
        setupMenu()
        window = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: 900, height: 720),
            styleMask: [.titled, .closable, .miniaturizable, .resizable],
            backing: .buffered,
            defer: false
        )
        window.title = "Shorts Studio"
        window.center()
        window.contentView = NSHostingView(rootView: ContentView(vm: vm))
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        return true
    }

    private func setupMenu() {
        let mainMenu = NSMenu()
        let appItem = NSMenuItem()
        mainMenu.addItem(appItem)
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "Quit Shorts Studio", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu

        let editItem = NSMenuItem()
        mainMenu.addItem(editItem)
        let editMenu = NSMenu(title: "Edit")
        editMenu.addItem(withTitle: "Cut", action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        editMenu.addItem(withTitle: "Copy", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        editMenu.addItem(withTitle: "Paste", action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        editMenu.addItem(withTitle: "Select All", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editItem.submenu = editMenu

        NSApp.mainMenu = mainMenu
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let delegate = AppDelegate()
app.delegate = delegate
app.run()
