import Cocoa

class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate {
    var window: NSWindow!
    var customRadio: NSButton!
    var wildcardRadio: NSButton!
    var topicField: NSTextField!
    var saveDesktopCheck: NSButton!
    var uploadCheck: NSButton!
    var createButton: NSButton!
    var wildcardNowButton: NSButton!
    var addQueueButton: NSButton!
    var listQueueButton: NSButton!
    var stopButton: NSButton!
    var revealButton: NSButton!
    var statusLabel: NSTextField!
    var spinner: NSProgressIndicator!
    var logView: NSTextView!

    var runningProcess: Process?
    var lastVideoPath: String?
    var projectDir: String = ""

    func applicationDidFinishLaunching(_ notification: Notification) {
        if let dir = Bundle.main.object(forInfoDictionaryKey: "ShortsProjectDir") as? String, !dir.isEmpty {
            projectDir = dir
        } else {
            projectDir = "/Users/bibinantony/Documents/github/youtuber"
        }

        setupMenu()
        setupUI()
        refreshQueueHint()
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        return true
    }

    func windowWillClose(_ notification: Notification) {
        if let proc = runningProcess, proc.isRunning {
            proc.terminate()
        }
    }

    private func setupMenu() {
        let mainMenu = NSMenu()
        let appMenuItem = NSMenuItem()
        mainMenu.addItem(appMenuItem)
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "Quit Shorts Creator", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appMenuItem.submenu = appMenu

        let editMenuItem = NSMenuItem()
        mainMenu.addItem(editMenuItem)
        let editMenu = NSMenu(title: "Edit")
        editMenu.addItem(withTitle: "Cut", action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        editMenu.addItem(withTitle: "Copy", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        editMenu.addItem(withTitle: "Paste", action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        editMenu.addItem(withTitle: "Select All", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editMenuItem.submenu = editMenu

        NSApp.mainMenu = mainMenu
    }

    private func setupUI() {
        window = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: 740, height: 600),
            styleMask: [.titled, .closable, .miniaturizable, .resizable],
            backing: .buffered,
            defer: false
        )
        window.title = "Shorts Creator"
        window.minSize = NSSize(width: 640, height: 500)
        window.center()
        window.delegate = self

        let content = NSView(frame: window.contentRect(forFrameRect: window.frame))
        window.contentView = content

        let root = NSStackView()
        root.orientation = .vertical
        root.alignment = .leading
        root.spacing = 12
        root.edgeInsets = NSEdgeInsets(top: 18, left: 20, bottom: 18, right: 20)
        root.translatesAutoresizingMaskIntoConstraints = false
        content.addSubview(root)

        NSLayoutConstraint.activate([
            root.topAnchor.constraint(equalTo: content.topAnchor),
            root.bottomAnchor.constraint(equalTo: content.bottomAnchor),
            root.leadingAnchor.constraint(equalTo: content.leadingAnchor),
            root.trailingAnchor.constraint(equalTo: content.trailingAnchor),
        ])

        // Header
        let titleLabel = NSTextField(labelWithString: "Shorts Creator")
        titleLabel.font = NSFont.systemFont(ofSize: 22, weight: .bold)
        let subLabel = NSTextField(labelWithString: "Create 9:16 cartoon explainer Shorts from a custom topic or trending wildcard.")
        subLabel.font = NSFont.systemFont(ofSize: 12)
        subLabel.textColor = .secondaryLabelColor
        root.addArrangedSubview(titleLabel)
        root.addArrangedSubview(subLabel)

        // Mode radios
        let modeRow = NSStackView()
        modeRow.orientation = .horizontal
        modeRow.spacing = 18
        customRadio = NSButton(radioButtonWithTitle: "Custom Topic", target: self, action: #selector(modeChanged))
        wildcardRadio = NSButton(radioButtonWithTitle: "Wildcard (Queue or Trending)", target: self, action: #selector(modeChanged))
        customRadio.state = .on
        modeRow.addArrangedSubview(customRadio)
        modeRow.addArrangedSubview(wildcardRadio)
        root.addArrangedSubview(modeRow)

        // Topic input + Queue buttons
        let topicRow = NSStackView()
        topicRow.orientation = .horizontal
        topicRow.spacing = 8
        topicRow.translatesAutoresizingMaskIntoConstraints = false

        topicField = NSTextField()
        topicField.placeholderString = "Enter a topic (e.g., How UPI transformed digital payments in India)"
        topicField.font = NSFont.systemFont(ofSize: 13)
        topicField.setContentHuggingPriority(.defaultLow, for: .horizontal)

        addQueueButton = NSButton(title: "Add to Queue", target: self, action: #selector(addToQueue))
        listQueueButton = NSButton(title: "Show Queue", target: self, action: #selector(showQueue))

        topicRow.addArrangedSubview(topicField)
        topicRow.addArrangedSubview(addQueueButton)
        topicRow.addArrangedSubview(listQueueButton)
        root.addArrangedSubview(topicRow)
        topicRow.widthAnchor.constraint(equalTo: root.widthAnchor, constant: -40).isActive = true

        // Options row
        let optsRow = NSStackView()
        optsRow.orientation = .horizontal
        optsRow.spacing = 20
        saveDesktopCheck = NSButton(checkboxWithTitle: "Save video to Desktop", target: nil, action: nil)
        saveDesktopCheck.state = .on
        uploadCheck = NSButton(checkboxWithTitle: "Upload to YouTube (private; requires client_secret.json)", target: nil, action: nil)
        uploadCheck.state = .off
        optsRow.addArrangedSubview(saveDesktopCheck)
        optsRow.addArrangedSubview(uploadCheck)
        root.addArrangedSubview(optsRow)

        // Action buttons
        let btnRow = NSStackView()
        btnRow.orientation = .horizontal
        btnRow.spacing = 10

        createButton = NSButton(title: "Create Video", target: self, action: #selector(startCustomOrSelected))
        createButton.bezelStyle = .rounded
        createButton.keyEquivalent = "\r"

        wildcardNowButton = NSButton(title: "Run Trending Wildcard Now", target: self, action: #selector(startWildcardNow))
        wildcardNowButton.bezelStyle = .rounded

        stopButton = NSButton(title: "Stop", target: self, action: #selector(stopRun))
        stopButton.isEnabled = false

        revealButton = NSButton(title: "Reveal Video in Finder", target: self, action: #selector(revealVideo))
        revealButton.isEnabled = false

        let openFolderBtn = NSButton(title: "Open Project Folder", target: self, action: #selector(openProjectFolder))

        btnRow.addArrangedSubview(createButton)
        btnRow.addArrangedSubview(wildcardNowButton)
        btnRow.addArrangedSubview(stopButton)
        btnRow.addArrangedSubview(revealButton)
        btnRow.addArrangedSubview(openFolderBtn)
        root.addArrangedSubview(btnRow)

        // Status row
        let statusRow = NSStackView()
        statusRow.orientation = .horizontal
        statusRow.spacing = 8
        spinner = NSProgressIndicator()
        spinner.style = .spinning
        spinner.controlSize = .small
        spinner.isDisplayedWhenStopped = false
        statusLabel = NSTextField(labelWithString: "Ready")
        statusLabel.font = NSFont.systemFont(ofSize: 12, weight: .medium)
        statusRow.addArrangedSubview(spinner)
        statusRow.addArrangedSubview(statusLabel)
        root.addArrangedSubview(statusRow)

        // Scrollable log output
        let scroll = NSScrollView()
        scroll.hasVerticalScroller = true
        scroll.borderType = .bezelBorder
        scroll.translatesAutoresizingMaskIntoConstraints = false

        logView = NSTextView()
        logView.isEditable = false
        logView.isRichText = false
        logView.font = NSFont.monospacedSystemFont(ofSize: 11.5, weight: .regular)
        logView.backgroundColor = NSColor(calibratedWhite: 0.08, alpha: 1.0)
        logView.textColor = NSColor(calibratedWhite: 0.92, alpha: 1.0)
        logView.isVerticallyResizable = true
        logView.isHorizontallyResizable = false
        logView.autoresizingMask = [.width]
        scroll.documentView = logView

        root.addArrangedSubview(scroll)
        scroll.widthAnchor.constraint(equalTo: root.widthAnchor, constant: -40).isActive = true
        scroll.heightAnchor.constraint(greaterThanOrEqualToConstant: 260).isActive = true

        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    @objc private func modeChanged() {
        let isCustom = (customRadio.state == .on)
        topicField.isEnabled = isCustom
        if isCustom {
            window.makeFirstResponder(topicField)
        }
    }

    private func pythonBinary() -> String {
        return "\(projectDir)/.venv/bin/python"
    }

    private func runScriptPath() -> String {
        return "\(projectDir)/run.py"
    }

    private func topicScriptPath() -> String {
        return "\(projectDir)/topic.py"
    }

    private func appendLog(_ text: String) {
        DispatchQueue.main.async {
            let attr = NSAttributedString(
                string: text,
                attributes: [
                    .font: NSFont.monospacedSystemFont(ofSize: 11.5, weight: .regular),
                    .foregroundColor: NSColor(calibratedWhite: 0.92, alpha: 1.0),
                ]
            )
            self.logView.textStorage?.append(attr)
            self.logView.scrollToEndOfDocument(nil)
        }
    }

    private func refreshQueueHint() {
        let qPath = "\(projectDir)/topics.txt"
        if let raw = try? String(contentsOfFile: qPath, encoding: .utf8) {
            let items = raw.split(separator: "\n")
                .map { $0.trimmingCharacters(in: .whitespaces) }
                .filter { !$0.isEmpty && !$0.hasPrefix("#") }
            if items.isEmpty {
                appendLog("Ready. Project: \(projectDir)\nTopic queue (topics.txt) is empty -> Wildcard uses trending topics.\n")
            } else {
                appendLog("Ready. Project: \(projectDir)\nQueued topics in topics.txt (\(items.count)): \(items.joined(separator: " | "))\n")
            }
        } else {
            appendLog("Ready. Project: \(projectDir)\n")
        }
    }

    @objc private func addToQueue() {
        let topic = topicField.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !topic.isEmpty else {
            statusLabel.stringValue = "Enter a topic first to add it to the queue."
            return
        }
        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: pythonBinary())
        proc.arguments = [topicScriptPath(), "--add", topic]
        proc.currentDirectoryURL = URL(fileURLWithPath: projectDir)
        let pipe = Pipe()
        proc.standardOutput = pipe
        proc.standardError = pipe
        do {
            try proc.run()
            proc.waitUntilExit()
            let data = pipe.fileHandleForReading.readDataToEndOfFile()
            let out = String(data: data, encoding: .utf8) ?? ""
            appendLog(out)
            if proc.terminationStatus == 0 {
                topicField.stringValue = ""
                statusLabel.stringValue = "Added topic to topics.txt queue."
            } else {
                statusLabel.stringValue = "Could not add topic (check log)."
            }
        } catch {
            appendLog("Error adding topic: \(error)\n")
        }
    }

    @objc private func showQueue() {
        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: pythonBinary())
        proc.arguments = [topicScriptPath(), "--list"]
        proc.currentDirectoryURL = URL(fileURLWithPath: projectDir)
        let pipe = Pipe()
        proc.standardOutput = pipe
        proc.standardError = pipe
        do {
            try proc.run()
            proc.waitUntilExit()
            let data = pipe.fileHandleForReading.readDataToEndOfFile()
            let out = String(data: data, encoding: .utf8) ?? ""
            appendLog("--- Queued Topics (topics.txt) ---\n\(out)----------------------------------\n")
        } catch {
            appendLog("Error listing queue: \(error)\n")
        }
    }

    @objc private func startCustomOrSelected() {
        let topic = topicField.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
        if customRadio.state == .on && !topic.isEmpty {
            launchPipeline(topic: topic)
        } else {
            // If Custom radio was selected with blank input, treat gracefully as Wildcard
            launchPipeline(topic: nil)
        }
    }

    @objc private func startWildcardNow() {
        launchPipeline(topic: nil)
    }

    private func launchPipeline(topic: String?) {
        if let proc = runningProcess, proc.isRunning {
            return
        }

        guard FileManager.default.fileExists(atPath: pythonBinary()) else {
            appendLog("ERROR: Python venv not found at \(pythonBinary())\n")
            statusLabel.stringValue = "Missing project .venv"
            return
        }

        lastVideoPath = nil
        revealButton.isEnabled = false
        logView.string = ""

        var args = [runScriptPath()]
        if uploadCheck.state != .on {
            args.append("--dry-run")
        }
        if saveDesktopCheck.state == .on {
            let desktop = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Desktop").path
            args.append(contentsOf: ["--copy-to", desktop])
        }
        if let t = topic, !t.isEmpty {
            args.append(contentsOf: ["--topic", t])
            statusLabel.stringValue = "Creating video for: \(t)"
        } else {
            statusLabel.stringValue = "Creating Wildcard video (queue / trending)..."
        }

        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: pythonBinary())
        proc.arguments = args
        proc.currentDirectoryURL = URL(fileURLWithPath: projectDir)

        var env = ProcessInfo.processInfo.environment
        let extraPath = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
        env["PATH"] = extraPath + ":" + (env["PATH"] ?? "")
        env["PYTHONUNBUFFERED"] = "1"
        proc.environment = env

        let pipe = Pipe()
        proc.standardOutput = pipe
        proc.standardError = pipe

        pipe.fileHandleForReading.readabilityHandler = { [weak self] fh in
            let data = fh.availableData
            if data.isEmpty { return }
            if let chunk = String(data: data, encoding: .utf8) {
                self?.appendLog(chunk)
                self?.parseOutputPaths(chunk)
            }
        }

        proc.terminationHandler = { [weak self] p in
            pipe.fileHandleForReading.readabilityHandler = nil
            DispatchQueue.main.async {
                guard let self = self else { return }
                self.spinner.stopAnimation(nil)
                self.createButton.isEnabled = true
                self.wildcardNowButton.isEnabled = true
                self.stopButton.isEnabled = false
                if p.terminationStatus == 0 {
                    self.statusLabel.stringValue = "Done! Video created successfully."
                    if self.lastVideoPath != nil {
                        self.revealButton.isEnabled = true
                    }
                } else {
                    self.statusLabel.stringValue = "Stopped or failed (exit \(p.terminationStatus)). Check log."
                }
            }
        }

        do {
            createButton.isEnabled = false
            wildcardNowButton.isEnabled = false
            stopButton.isEnabled = true
            spinner.startAnimation(nil)
            appendLog("Starting: \(pythonBinary()) \(args.joined(separator: " "))\n\n")
            try proc.run()
            runningProcess = proc
        } catch {
            spinner.stopAnimation(nil)
            createButton.isEnabled = true
            wildcardNowButton.isEnabled = true
            stopButton.isEnabled = false
            statusLabel.stringValue = "Failed to launch pipeline."
            appendLog("Launch error: \(error)\n")
        }
    }

    private func parseOutputPaths(_ chunk: String) {
        for line in chunk.components(separatedBy: .newlines) {
            if let range = line.range(of: "Copied rendered Short to ") {
                let path = String(line[range.upperBound...]).trimmingCharacters(in: .whitespacesAndNewlines)
                DispatchQueue.main.async { self.lastVideoPath = path }
            } else if let range = line.range(of: "Output ready at ") {
                let path = String(line[range.upperBound...]).trimmingCharacters(in: .whitespacesAndNewlines)
                DispatchQueue.main.async {
                    if self.lastVideoPath == nil { self.lastVideoPath = path }
                }
            }
        }
    }

    @objc private func stopRun() {
        if let proc = runningProcess, proc.isRunning {
            proc.terminate()
            appendLog("\n[Stopped by user]\n")
        }
    }

    @objc private func revealVideo() {
        if let path = lastVideoPath {
            let url = URL(fileURLWithPath: path)
            NSWorkspace.shared.activateFileViewerSelecting([url])
        }
    }

    @objc private func openProjectFolder() {
        NSWorkspace.shared.open(URL(fileURLWithPath: projectDir))
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let delegate = AppDelegate()
app.delegate = delegate
app.run()
