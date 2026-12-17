def list_sapi_voices() -> list[dict]:
    """Every installed Windows voice (including OneCore), via the SAPI registry."""
    import winreg

    roots = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Speech_OneCore\Voices\Tokens"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Speech\Voices\Tokens"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Speech\Voices\Tokens"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Speech\Voices\Tokens"),
    ]
    out: list[dict] = []
    seen: set[str] = set()
    for hive, path in roots:
        try:
            key = winreg.OpenKey(hive, path)
        except OSError:
            continue
        i = 0
        while True:
            try:
                sub = winreg.EnumKey(key, i)
            except OSError:
                break
            i += 1
            name = gender = language = ""
            try:
                with winreg.OpenKey(key, sub + r"\Attributes") as attr:
                    try:
                        name = str(winreg.QueryValueEx(attr, "Name")[0])
                    except OSError:
                        name = sub
                    try:
                        gender = str(winreg.QueryValueEx(attr, "Gender")[0])
                    except OSError:
                        gender = ""
                    try:
                        language = str(winreg.QueryValueEx(attr, "Language")[0])
                    except OSError:
                        language = ""
            except OSError:
                continue
            if not name or name in seen:
                continue
            seen.add(name)
            out.append({"name": name, "gender": gender, "language": language})
    out.sort(key=lambda v: (
        0 if (v["language"] or "").lower().startswith("en") else 1,
        v["gender"],
        v["name"],
    ))
    return out


class TtsDialog(QDialog):
    """Text to Speech with every installed Windows voice and use-case presets.

    The voice list comes from the SAPI registry (all installed voices, not just
    the few Qt exposes). Playback and WAV export both run through
    System.Speech + SSML, so the chosen voice and prosody always take effect.
    """

    PRESETS = [
        ("Casual chat", 100, 100, None, "Friendly, everyday delivery."),
        ("Documentary narration", 88, 92, "Male", "Measured, cinematic narration."),
        ("Cinematic trailer", 76, 84, "Male", "Deep, slow, dramatic."),
        ("Audiobook", 92, 98, None, "Steady reading pace."),
        ("News anchor", 104, 100, None, "Crisp and brisk."),
        ("Tutorial / explainer", 95, 100, None, "Clear instructional pace."),
        ("Kids storytime", 92, 116, "Female", "Bright and playful."),
        ("Calm / meditation", 78, 96, None, "Slow and soothing."),
    ]

    def __init__(self, win, initial_text: str = ""):
        super().__init__(win)
        self.setWindowTitle("Text to Speech")
        self.setMinimumWidth(620)
        self.proc: QProcess | None = None
        self.voices = list_sapi_voices()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(12)

        title = QLabel("Text to Speech")
        title.setObjectName("h1")
        lay.addWidget(title)
        sub = QLabel("Read any text aloud with your Windows voices — free and offline. "
                     "Pick a use case, then choose the voice.")
        sub.setObjectName("meta")
        sub.setWordWrap(True)
        lay.addWidget(sub)

        self.input = QPlainTextEdit()
        self.input.setPlaceholderText("Paste or type the text to read aloud…")
        self.input.setFixedHeight(140)
        if initial_text:
            self.input.setPlainText(initial_text)
        lay.addWidget(self.input)

        use_label = QLabel("Use for")
        use_label.setObjectName("h3")
        lay.addWidget(use_label)
        self.use = QComboBox()
        for name, rate, pitch, gender, desc in self.PRESETS:
            self.use.addItem(name, (rate, pitch, gender))
        lay.addWidget(self.use)
        self.use_hint = QLabel(self.PRESETS[0][4])
        self.use_hint.setObjectName("meta")
        lay.addWidget(self.use_hint)
        self.use.currentIndexChanged.connect(self._apply_preset)

        voice_row = QHBoxLayout()
        voice_label = QLabel("Voice")
        voice_label.setObjectName("h3")
        voice_row.addWidget(voice_label)
        voice_row.addStretch(1)
        count = QLabel(f"{len(self.voices)} installed" if self.voices else "no voices found")
        count.setObjectName("meta")
        voice_row.addWidget(count)
        lay.addLayout(voice_row)

        self.voice = QComboBox()
        self.voice.setMaxVisibleItems(18)
        if self.voices:
            for v in self.voices:
                meta = " · ".join(x for x in (v["gender"], v["language"]) if x)
                self.voice.addItem(f"{v['name']}" + (f"  ({meta})" if meta else ""), v)
        else:
            self.voice.addItem("No Windows voices installed", {"name": "", "gender": "", "language": ""})
        lay.addWidget(self.voice)

        self.rate, self.rate_val = self._slider(lay, "Speed", 50, 200, 100)
        self.pitch, self.pitch_val = self._slider(lay, "Pitch", 50, 200, 100)

        self.status = QLabel("")
        self.status.setObjectName("meta")
        lay.addWidget(self.status)

        row = QHBoxLayout()
        self.play = QPushButton("Speak")
        self.play.setObjectName("primary")
        self.play.clicked.connect(self._speak)
        row.addWidget(self.play)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.clicked.connect(self._stop)
        self.stop_btn.setEnabled(False)
        row.addWidget(self.stop_btn)
        save = QPushButton("Save audio…")
        save.clicked.connect(self._save)
        row.addWidget(save)
        row.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        lay.addLayout(row)

        self._apply_preset(0)

    # ------------------------------------------------------------- helpers
    def _slider(self, parent, label, lo, hi, val):
        box = QVBoxLayout()
        box.setSpacing(2)
        head = QHBoxLayout()
        lab = QLabel(label)
        lab.setObjectName("meta")
        head.addWidget(lab)
        head.addStretch(1)
        v = QLabel(f"{val}%")
        v.setObjectName("meta")
        head.addWidget(v)
        box.addLayout(head)
        s = QSlider(Qt.Horizontal)
        s.setRange(lo, hi)
        s.setValue(val)
        s.valueChanged.connect(lambda x: v.setText(f"{x}%"))
        box.addWidget(s)
        parent.addLayout(box)
        return s, v

    def _apply_preset(self, idx: int):
        if idx < 0 or idx >= len(self.PRESETS):
            return
        _, rate, pitch, gender, desc = self.PRESETS[idx]
        self.use_hint.setText(desc)
        self.rate.setValue(rate)
        self.pitch.setValue(pitch)
        if gender:
            self._prefer_gender(gender)
        self.status.setText("")

    def _prefer_gender(self, gender: str):
        for i, v in enumerate(self.voices):
            if (v["gender"] or "").lower() == gender.lower() and \
                    (v["language"] or "").lower().startswith("en"):
                self.voice.setCurrentIndex(i)
                return
        for i, v in enumerate(self.voices):
            if (v["gender"] or "").lower() == gender.lower():
                self.voice.setCurrentIndex(i)
                return

    def _voice_meta(self) -> dict:
        data = self.voice.currentData()
        return data if isinstance(data, dict) else {"name": "", "gender": "", "language": ""}

    def _script(self) -> str:
        # No user values are interpolated into this script; they arrive via env.
        return r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
if ($env:KUZMIX_VOICE) {
    try { $s.SelectVoice($env:KUZMIX_VOICE) } catch { }
}
$text = [IO.File]::ReadAllText($env:KUZMIX_TXT, [Text.Encoding]::UTF8)
$escaped = [System.Security.SecurityElement]::Escape($text)
$ssml = "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='en-US'>" +
        "<prosody rate='$($env:KUZMIX_RATE)%' pitch='$($env:KUZMIX_PITCH)%'>" +
        $escaped + "</prosody></speak>"
if ($env:KUZMIX_WAV) { $s.SetOutputToWaveFile($env:KUZMIX_WAV) }
$s.SpeakSsml($ssml)
$s.Dispose()
"""

    def _temp_inputs(self) -> tuple[str, str]:
        fd, txt = tempfile.mkstemp(suffix=".txt")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(self.input.toPlainText().strip()[:MAX_VOICE_TEXT])
        fd2, ps = tempfile.mkstemp(suffix=".ps1")
        with os.fdopen(fd2, "w", encoding="utf-8-sig") as f:
            f.write(self._script())
        return txt, ps

    def _overrides(self, txt: str, wav: str = "") -> dict[str, str]:
        return {
            "KUZMIX_TXT": txt,
            "KUZMIX_WAV": wav,
            "KUZMIX_VOICE": self._voice_meta().get("name", ""),
            "KUZMIX_RATE": str(self.rate.value()),
            "KUZMIX_PITCH": str(self.pitch.value()),
        }

    # ------------------------------------------------------------- actions
    def _speak(self):
        text = self.input.toPlainText().strip()
        if not text:
            self.status.setText("Type or paste some text first.")
            return
        self._stop()
        txt, ps = self._temp_inputs()
        envp = QProcessEnvironment.systemEnvironment()
        for k, v in self._overrides(txt).items():
            envp.insert(k, v)

        self.proc = QProcess(self)
        self.proc.setProcessEnvironment(envp)
        self.proc.finished.connect(lambda *_: self._cleanup(txt, ps))
        self.proc.start("powershell", ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps])
        self.proc.waitForStarted(4000)
        self.status.setText(f"Speaking with {self._voice_meta().get('name') or 'default voice'}…")
        self.play.setEnabled(False)
        self.stop_btn.setEnabled(True)

    def _cleanup(self, txt: str, ps: str):
        for p in (txt, ps):
            try:
                os.unlink(p)
            except OSError:
                pass
        self.play.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.status.setText("Finished.")

    def _stop(self):
        if self.proc and self.proc.state() != QProcess.NotRunning:
            self.proc.kill()
        self.play.setEnabled(True)
        self.stop_btn.setEnabled(False)

    def _save(self):
        text = self.input.toPlainText().strip()
        if not text:
            self.status.setText("Type or paste some text first.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save audio", "kuzmix-speech.wav",
                                              "WAV audio (*.wav)")
        if not path:
            return
        txt, ps = self._temp_inputs()
        env = dict(os.environ, **self._overrides(txt, path))
        try:
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps],
                           env=env, check=False, timeout=300,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.status.setText(f"Saved to {path}")
        except Exception as exc:
            self.status.setText(f"Could not save audio: {exc}")
        finally:
            for p in (txt, ps):
                try:
                    os.unlink(p)
                except OSError:
                    pass
