![dgkn Code Local – Local coding agent for Ollama](docs/readme/cover.png?v=b2c116895b05)

<p align="center">
  <img src="docs/readme/version.svg?v=414ba5095ffa" height="24" alt="Version 3.0.0">
  <a href="dgkn_code/ollama_client.py"><img src="docs/readme/ollama.svg?v=e9afde8e0eee" height="24" alt="Ollama"></a>
  <a href="#installation"><img src="docs/readme/windows.svg?v=dcd3c9c219a0" height="24" alt="Windows 10 / 11"></a>
  <a href="#installation"><img src="docs/readme/python.svg?v=4d79ba1288dd" height="24" alt="Python 3.10+"></a>
  <a href="LICENSE"><img src="docs/readme/license.svg?v=845739449b1e" height="24" alt="DGKN Name Preservation License 1.0"></a>
</p>

<p align="center">
  <a href="#agentenarbeit-mit-drei-modellplätzen"><img src="docs/readme/agenten.svg?v=70c325a4d701" height="24" alt="Agenten"></a>
  <a href="#skills-und-plugins"><img src="docs/readme/skills.svg?v=f1759577574d" height="24" alt="Skills"></a>
  <a href="#eigene-mcp-server"><img src="docs/readme/mcp.svg?v=010464990148" height="24" alt="MCP"></a>
  <a href="#automatische-modellwahl"><img src="docs/readme/modellwahl.svg?v=eba02ed4d16e" height="24" alt="Modellwahl"></a>
  <a href="#lokales-projektwissen"><img src="docs/readme/wissen.svg?v=aad6690f01b9" height="24" alt="Wissen"></a>
  <a href="#modellkontext-f3"><img src="docs/readme/kontext.svg?v=52a9a3d0ed62" height="24" alt="Kontext"></a>
  <a href="#sitzungen-fortsetzen"><img src="docs/readme/sitzungen.svg?v=7efa4fcf0962" height="24" alt="Sitzungen"></a>
  <a href="#verschlüsselte-verbindungsprofile"><img src="docs/readme/tresor.svg?v=93bdd07b46bf" height="24" alt="Tresor"></a>
  <br>
  <a href="#bildschirm-kamera-und-desktop"><img src="docs/readme/vision.svg?v=166273ddeec4" height="24" alt="Vision"></a>
  <a href="#bildschirm-kamera-und-desktop"><img src="docs/readme/kamera.svg?v=cc88de930255" height="24" alt="Kamera"></a>
  <a href="#bildschirm-kamera-und-desktop"><img src="docs/readme/desktop.svg?v=d49a6c0f36bd" height="24" alt="DGKNuse"></a>
  <a href="#dashboard-im-vergleich"><img src="docs/readme/gpu-ram.svg?v=cfee12daac67" height="24" alt="GPU + RAM"></a>
  <a href="#wlan-bluetooth-und-android"><img src="docs/readme/hardware.svg?v=46a3fd4447e0" height="24" alt="Hardware"></a>
  <a href="#programme-installieren-und-dateien-entfernen"><img src="docs/readme/winget.svg?v=c0500b555064" height="24" alt="WinGet"></a>
  <a href="#tools-des-agenten"><img src="docs/readme/powershell.svg?v=876115651c3c" height="24" alt="PowerShell"></a>
  <br>
  <a href="#github-und-gitlab-verbinden"><img src="docs/readme/github.svg?v=d1ae11061707" height="24" alt="GitHub"></a>
  <a href="#github-und-gitlab-verbinden"><img src="docs/readme/gitlab.svg?v=be58139e12a8" height="24" alt="GitLab"></a>
  <a href="#docker-ssh-datenbanken-browser-und-projektgeräte"><img src="docs/readme/docker.svg?v=66acc5083c02" height="24" alt="Docker"></a>
  <a href="#eigenen-server-oder-raspberry-pi-per-ssh-verbinden"><img src="docs/readme/ssh.svg?v=73143ed59f7d" height="24" alt="SSH"></a>
  <a href="#docker-ssh-datenbanken-browser-und-projektgeräte"><img src="docs/readme/browser.svg?v=dbb69de6355e" height="24" alt="Browser"></a>
  <a href="#tools-des-agenten"><img src="docs/readme/web.svg?v=a534ed2c75ce" height="24" alt="Web"></a>
  <a href="#slack-discord-und-jira"><img src="docs/readme/slack.svg?v=f4356d3317ef" height="24" alt="Slack"></a>
  <a href="#slack-discord-und-jira"><img src="docs/readme/discord.svg?v=1d83ae5c6fbb" height="24" alt="Discord"></a>
  <a href="#slack-discord-und-jira"><img src="docs/readme/jira.svg?v=da662958314d" height="24" alt="Jira"></a>
  <br>
  <a href="#konnektoren-und-mcp"><img src="docs/readme/sqlite.svg?v=25657373ff04" height="24" alt="SQLite"></a>
  <a href="#docker-ssh-datenbanken-browser-und-projektgeräte"><img src="docs/readme/postgresql.svg?v=7a9e58eeb1aa" height="24" alt="PostgreSQL"></a>
  <a href="#docker-ssh-datenbanken-browser-und-projektgeräte"><img src="docs/readme/mysql.svg?v=abf2c3360089" height="24" alt="MySQL"></a>
  <a href="#git-vor-dem-commit-prüfen"><img src="docs/readme/git.svg?v=bdbac8b4fa69" height="24" alt="Git"></a>
  <a href="#branch-commit-push-und-pull-request"><img src="docs/readme/pull-requests.svg?v=78531afab606" height="24" alt="Pull Requests"></a>
  <a href="#git-vor-dem-commit-prüfen"><img src="docs/readme/code-review.svg?v=f149b92ad765" height="24" alt="Code-Review"></a>
  <a href="#aufgabenergebnis-f4"><img src="docs/readme/diffs.svg?v=e480fcb25467" height="24" alt="Diffs"></a>
  <br>
  <a href="#aufgabenergebnis-f4"><img src="docs/readme/tests.svg?v=25d1947f59cb" height="24" alt="Tests"></a>
  <a href="#änderungen-rückgängig-machen"><img src="docs/readme/undo.svg?v=21dbc09a28c9" height="24" alt="Undo"></a>
  <a href="#agententeam-jobs-und-checkpoints"><img src="docs/readme/jobs.svg?v=1b8d0167df12" height="24" alt="Jobs"></a>
  <a href="#live-logs-und-übergabe-an-den-hauptagenten"><img src="docs/readme/logs.svg?v=368c10e54fa9" height="24" alt="Logs"></a>
  <a href="#entwürfe-testen-und-übernehmen"><img src="docs/readme/entwuerfe.svg?v=f95a78917a62" height="24" alt="Entwürfe"></a>
  <a href="#terminal-und-pipelines"><img src="docs/readme/pipelines.svg?v=7c2dbb00c01f" height="24" alt="Pipelines"></a>
  <a href="#einen-fehler-untersuchen"><img src="docs/readme/fehleranalyse.svg?v=64efe33da82e" height="24" alt="Fehleranalyse"></a>
  <a href="#geräte-plugins"><img src="docs/readme/plugins.svg?v=2a5d3e3b073f" height="24" alt="Plugins"></a>
  <br>
  <a href="#android-per-usb-oder-wlan"><img src="docs/readme/adb.svg?v=44e71dd9d0fe" height="24" alt="ADB"></a>
  <a href="#android-sdk-installieren"><img src="docs/readme/sdk.svg?v=fa7fe99dde39" height="24" alt="SDK"></a>
  <a href="#fastboot-und-bootloader"><img src="docs/readme/fastboot.svg?v=2424bd9ced49" height="24" alt="Fastboot"></a>
  <a href="#wlan-wechseln"><img src="docs/readme/wlan.svg?v=c39c7a35eafe" height="24" alt="WLAN"></a>
  <a href="#bluetooth-low-energy"><img src="docs/readme/bluetooth.svg?v=0b5f25f7d98a" height="24" alt="Bluetooth"></a>
  <a href="#usb-und-esp-live-erkennen"><img src="docs/readme/usb.svg?v=8dcf5398d9f8" height="24" alt="USB"></a>
  <a href="#usb-und-esp-live-erkennen"><img src="docs/readme/esp.svg?v=91c6ff22f7a5" height="24" alt="ESP"></a>
  <a href="#docker-ssh-datenbanken-browser-und-projektgeräte"><img src="docs/readme/arduino.svg?v=dc01262686ad" height="24" alt="Arduino"></a>
  <a href="#docker-ssh-datenbanken-browser-und-projektgeräte"><img src="docs/readme/platformio.svg?v=25d3dbf03457" height="24" alt="PlatformIO"></a>
  <a href="#eigenen-server-oder-raspberry-pi-per-ssh-verbinden"><img src="docs/readme/raspberry-pi.svg?v=91ad11038bab" height="24" alt="Raspberry Pi"></a>
  <br>
  <a href="#fernseher-und-elektronik"><img src="docs/readme/tv.svg?v=b46250ac0b8b" height="24" alt="TV"></a>
  <a href="#fernseher-und-elektronik"><img src="docs/readme/home-assistant.svg?v=748124dd462d" height="24" alt="Home Assistant"></a>
  <a href="#fernseher-und-elektronik"><img src="docs/readme/sensoren.svg?v=1fd6c2548796" height="24" alt="Sensoren"></a>
  <a href="#android-update-per-adb-sideload"><img src="docs/readme/ota.svg?v=0a43b75eb018" height="24" alt="OTA"></a>
  <a href="#ios-forensik"><img src="docs/readme/ios.svg?v=0efe9b13581c" height="24" alt="iOS"></a>
  <a href="#ios-forensik"><img src="docs/readme/forensik.svg?v=0841f185af7e" height="24" alt="Forensik"></a>
  <a href="#auto-lesen"><img src="docs/readme/auto.svg?v=fe8280db12b3" height="24" alt="Auto"></a>
  <a href="#passive-live-werte"><img src="docs/readme/obd.svg?v=fd5928896846" height="24" alt="OBD"></a>
</p>

**An Ollama coding agent for your terminal.** Review the diff before a local model edits your files, approve the test command, then check the result alongside live RAM and VRAM usage.

[Quick start](#quick-start) · [Hardware dashboard](#hardware-dashboard) · [Deutsche Anleitung](#installation) · [License](LICENSE)

![DGKN edits a VAT calculation, asks for approval and runs three tests](docs/screenshots/dgkn-Code.gif?v=3.0.0)

*Recorded in DGKN's terminal UI with scripted model responses. The file edit and pytest run are real. The demo uses German. Set `DGKN_LANG=en` for English CLI help, command menus, approval controls and dashboard labels. Some advanced dialogs remain in German.*

**[3.0.0 · Enterprise Edition](docs/RELEASE.md)** · [Operations guide](docs/OPERATIONS.md) · Run offline Docker tests, review proposed repairs, compare code submissions and check local Ollama replicas with `dgkn --ops console`.

**[Two-hour Ollama test](docs/ENDURANCE.md)** · The 1.5B model completed 220 probes without a service error. It passed 141 of 198 arithmetic checks and no complete three-task coding round in 22 attempts. This measures one model and configuration.

## Quick start

On Windows 10 or 11, install [Ollama](https://ollama.com/download), Git and Python 3.10+.
With Ollama running, open PowerShell in a folder where you keep your projects.

```powershell
ollama pull qwen2.5-coder:7b
git clone https://github.com/dogenc/dgkn-code-local.git
cd dgkn-code-local
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\dgkn.exe -m qwen2.5-coder:7b
```

Try **“Explain how this project handles file edits.”** Use `/caps` to check model capabilities.
Editing requires native tool calling. Press **F3** to inspect context or **F4** to review changes and test output.

For longer tasks, DGKN summarizes earlier work and can continue across step limits.
Press **Esc** to stop. Local inference needs no cloud API key. Remote models, web tools and connected services can send data off your machine.

## Hardware dashboard

Press **F2** to see how much memory the model and context are expected to use.
Live NVIDIA metrics require `nvidia-smi`. The screenshot below uses sample hardware and model data.


![dgkn Code Local mit Pferdelogo, GPU, VRAM, RAM, Kontext, Codeänderung und Testlauf](docs/screenshots/main.png?v=3.0.0)

*Simulierte Sitzung in der Terminaloberfläche von dgkn Code v3.0.0. Das Pferdelogo ist in Originalqualität eingebettet. Hardwarewerte, Modellantwort und Testlauf sind Beispieldaten.*

<p align="center">
  <a href="#highlights"><strong>Alle Funktionen</strong></a> &nbsp;·&nbsp;
  <a href="#installation"><strong>Installation</strong></a> &nbsp;·&nbsp;
  <a href="#bedienung">Bedienung</a> &nbsp;·&nbsp;
  <a href="#was-kann-mein-modell">Modellfähigkeiten</a> &nbsp;·&nbsp;
  <a href="#konnektoren-und-mcp">Konnektoren</a> &nbsp;·&nbsp;
  <a href="#eigenen-server-oder-raspberry-pi-per-ssh-verbinden">SSH</a> &nbsp;·&nbsp;
  <a href="#usb-und-esp-live-erkennen">USB &amp; ESP</a> &nbsp;·&nbsp;
  <a href="#sicherheit">Sicherheit</a>
</p>

**dgkn Code Local** (`dgkn-code`) startet mit `dgkn`. Beschreibe deine Aufgabe im Terminal. Der Agent durchsucht dein Projekt, zeigt dir
die geplanten Änderungen und führt Tests aus. Mit `F3` prüfst du den Modellkontext, mit
`F4` die Änderungen und Testergebnisse.

**Neu in v3.0.0** · [Enterprise Edition](docs/RELEASE.md) · [Systemrichtlinien, Modellwahl und geprüfte Updates](docs/OPERATIONS.md#enterprise-edition)

**[Zweistündiger Modelltest](docs/ENDURANCE.md)** · Bei 220 Prüfungen mit `qwen2.5-coder:1.5b` trat kein Verfügbarkeitsfehler auf. 141 von 198 Rechenaufgaben waren richtig. Keine der 22 Coding-Runden bestand alle drei Aufgaben. Für dieses Modell empfehlen wir die manuelle Prüfung von Änderungen und unabhängige Tests.

**Seit v2.5.0** · [Betriebsmodus und Grenzen](docs/OPERATIONS.md)

Mit `dgkn --ops console` öffnest du die lokale Konsole. Gib `help` für die Befehle und `lang en` oder `lang de` für die Sprache ein. In der klassischen Oberfläche liefern `/ops status`, `/ops nodes`, `/ops metrics` und `/ops audit` einen Überblick.

- **Reparaturen** laufen mit bis zu drei Entwürfen und isolierten Tests. Vor dem Schreiben prüfst du den Diff. Nach der Übernahme läuft pytest erneut.
- **Betrieb** umfasst drei lokale Rollen, ein prüfbares Protokoll, verschlüsselte Notizen und die Verteilung auf passende Ollama-Instanzen.
- **Qualität** lässt sich mit Plugins, Codeaufgaben und Dauertests prüfen. Offizielle Updates prüfen den GitHub-Herkunftsnachweis mit einer aktuellen GitHub CLI.

Die klassische Sitzung behält ihre bisherigen Freigaben. Der Betriebsmodus allein ersetzt keine Benutzertrennung im Betriebssystem.

**Seit v2.4.1** · [Silberblaue Mähne und kompakte Statusanzeige](#kopfzeile-und-intro)

**Seit v2.4.0** · [Funktionen direkt im Chat aufrufen](#befehle-in-normaler-sprache)

**Seit v2.3.1** · [Dauerlauf und Speicherverwaltung](#dauerlauf-und-speicherverwaltung)

**Seit v2.2.0** · [Dateiprüfung und Vorschau](#dateien-und-ergebnisse-prüfen) · [DGKNuse 2.0](#bildschirm-kamera-und-desktop)

Verbinde [GitHub direkt im Chat](#verbindungen-direkt-im-chat),
öffne ein [SSH-Terminal](#eigenen-server-oder-raspberry-pi-per-ssh-verbinden)
oder speichere [verschlüsselte Projektprofile](#verschlüsselte-verbindungsprofile).
Mit `/connect models` prüfst du, welche lokalen Modelle Konnektoren nutzen können.

Mit `/ios` startest du die [iOS-Forensik](#ios-forensik) auch ohne Modell.
Mit `/radios` prüfst du [WLAN, Bluetooth und Android](#wlan-bluetooth-und-android). Mit `/obd` kannst du [Motorwerte passiv auswerten und Messungen vergleichen](#obd-menü-und-messberichte) und [Fernseher und Elektronik bedienen](#fernseher-und-elektronik).

[Bestehende Installation aktualisieren](#bestehende-installation-aktualisieren)

## Dashboard im Vergleich

Mit `F2` blendest du das [Hardware-Dashboard](#dashboard-f2-oder-dash-einaus) ein oder aus.
Die Ansicht passt sich automatisch an die Fenstergröße an.

### Vollständige Ansicht

Ab **100 Spalten und 28 Zeilen** siehst du links GPU, VRAM, CPU und RAM.
Rechts kannst du die Kontextlänge einstellen und den Speicherbedarf deines Modells prüfen.


**Hardware im Detail** · Im Beispiel sind 9,3 von 12 GB Grafikspeicher
belegt. Davon nutzt Ollama 8,1 GB. Der Arbeitsspeicher liegt bei 13,4 von 32 GB.

### Kompakte Ansicht

In kleineren Fenstern bleiben GPU-Last, RAM und VRAM direkt unter der Kopfzeile sichtbar.

## Inhalt

- [Dateien und Ergebnisse prüfen](#dateien-und-ergebnisse-prüfen)
- [Lokale Modellverwaltung](#lokale-modellverwaltung)
- [Codequalität und Paketprüfung](#codequalität-und-paketprüfung)
- [Mission Control](#mission-control)
- [Highlights](#highlights)
- [Programme installieren und Dateien entfernen](#programme-installieren-und-dateien-entfernen)
- [WLAN, Bluetooth und Android](#wlan-bluetooth-und-android)
- [Android-Forensik und OTA](#android-forensik-und-ota)
  - [Android SDK installieren](#android-sdk-installieren)
  - [Fastboot und Bootloader](#fastboot-und-bootloader)
- [iOS-Forensik](#ios-forensik)
- [Auto lesen](#auto-lesen)
  - [OBD-Menü und Messberichte](#obd-menü-und-messberichte)
  - [Messkurven und eigene Grenzwerte](#messkurven-und-eigene-grenzwerte)
- [Fernseher und Elektronik](#fernseher-und-elektronik)
- [USB und ESP live erkennen](#usb-und-esp-live-erkennen)
- [Was kann mein Modell?](#was-kann-mein-modell)
- [Installation](#installation)
- [Start](#start)
- [Agentenarbeit mit drei Modellplätzen](#agentenarbeit-mit-drei-modellplätzen)
- [Lokales Projektwissen](#lokales-projektwissen)
- [Konnektoren und MCP](#konnektoren-und-mcp)
  - [Verschlüsselte Verbindungsprofile](#verschlüsselte-verbindungsprofile)
  - [SSH und Raspberry Pi](#eigenen-server-oder-raspberry-pi-per-ssh-verbinden)
- [GitHub und GitLab verbinden](#github-und-gitlab-verbinden)
- [Agententeam, Jobs und Checkpoints](#agententeam-jobs-und-checkpoints)
- [Terminal und Pipelines](#terminal-und-pipelines)
- [Bedienung](#bedienung)
- [Kopfzeile und Intro](#kopfzeile-und-intro)
- [Dashboard (F2)](#dashboard-f2-oder-dash-einaus)
- [Modellkontext (F3)](#modellkontext-f3)
- [Aufgabenergebnis (F4)](#aufgabenergebnis-f4)
- [Befehlsmenü (F1)](#befehlsmenü-f1)
- [Befehle in normaler Sprache](#befehle-in-normaler-sprache)
- [Sitzungen fortsetzen](#sitzungen-fortsetzen)
- [Effort](#effort)
- [Skills und Plugins](#skills-und-plugins)
- [Sicherheit](#sicherheit)
- [Tools des Agenten](#tools-des-agenten)
- [Projekt-Anweisungen](#projekt-anweisungen)
- [Dateien](#dateien)
- [Tests](#tests)
- [Lizenz](#lizenz)

## Dauerlauf und Speicherverwaltung

**Der Dauerlauf ist standardmäßig eingeschaltet.** Starte deinen Auftrag wie
gewohnt. Die Kopfzeile zeigt neben Effort, ob Loop aktiv, pausiert oder aus
ist. Mit `/loop` kannst du den Status jederzeit im Leerlauf abfragen.

- **Esc** stoppt den aktuellen Auftrag.
- `/loop off` stellt das normale Schrittlimit wieder her. `/loop on` schaltet
  den Dauerlauf wieder ein. DGKN merkt sich deine Wahl auch nach einem
  Neustart oder Projektwechsel.
- Fehlen die Voraussetzungen, pausiert der Dauerlauf automatisch. Sobald sie
  wieder erfüllt sind, gilt deine gespeicherte Einstellung. YOLO bleibt
  unabhängig davon standardmäßig aus.
- Am Schrittlimit sichert DGKN die Sitzung und beginnt die nächste Runde,
  solange der Auftrag weitere Werkzeugaufrufe oder Textabschnitte braucht.
  Eine normale Schlussantwort beendet den Auftrag.
- Meldet der Server ein Ausgabelimit (`done_reason=length`), fordert DGKN die
  Fortsetzung des Texts an. Unvollständige native Werkzeugaufrufe werden im
  Dauerlauf verworfen. Nach einer Zusammenfassung innerhalb des Auftrags
  erhält das Modell zusätzlich die ersten 1.200 Zeichen des Auftrags und bei
  unterbrochenen Antworten die letzten 700 Zeichen des Textabschnitts.
- Der Dauerlauf hat keine feste Rundenzahl. Das Kontextfenster bleibt begrenzt,
  und Zusammenfassungen können Details verlieren. Sichere wichtige Ergebnisse
  in Projektdateien. Ein einzelner zu großer Auftrag kann weiterhin scheitern.
- Voraussetzung sind ein lokaler Modellserver auf dem eigenen Rechner, ein
  aktivierter Schleifenschutz und kein verbundener Konnektor. Die normalen
  Freigabeeinstellungen gelten weiterhin. Wiederholungen, fünf Werkzeugfehler
  in Folge oder eine fehlgeschlagene Rundensicherung halten den Lauf an.
  Ohne eindeutige Wiederholung kann ein Modell lange weiterarbeiten. Behalte
  deshalb Laufzeit und Ressourcenverbrauch im Blick.

### Nach dem Projekt aufräumen

Öffne den Projektordner auch später wieder und rufe `/storage` auf.
Die Anzeige läuft lokal ohne Modell. Sie zeigt Dateigrößen, die Summe der
erfassten Dateien und separat die Größe der Suchdatenbank.

| Befehl | Wirkung |
|---|---|
| `/storage`, `/storage 2` | Je 30 Einträge mit ID, Name, Größe und Schutzstatus anzeigen |
| `/storage show ID` | Cache-Bild öffnen oder die ersten 4.096 Bytes einer Projektdatei als Text zeigen |
| `/storage delete ID` | Genau eine angezeigte Datei nach Bestätigung endgültig löschen |
| `/storage clean` | Alle erkannten Vorschau- und Browservergleichsbilder dieses Projekts nach Bestätigung löschen. Der nächste Bildvergleich erhält eine neue Referenz. |
| `/storage index` | Suchindex nach Bestätigung leeren, Datenbank verkleinern und automatische Indexierung ausschalten. Lösungsnotizen bleiben erhalten. Mit `/index` lässt sich der Index neu erstellen. |

**Kein Papierkorb und kein Undo für Löschungen.** Die Sammelbereinigung
behält Projektdateien, Backups, Sitzungen und Nachweise. Für Projektdateien
speichert DGKN ab v2.3.0 bis zu 2.000 relative Namen und SHA-256-Prüfsummen
unter `~/.dgkn/workbench/<Projektkennung>/created.json`. Erfasst werden über
die CLI-Dateihistorie neu angelegte Dateien bis 2 MB. Schon bestehende,
über die Shell erzeugte oder ältere Dateien werden nicht nachträglich erfasst.
Bei abweichendem Inhalt ist die Löschung gesperrt. Verlinkte Dateien werden
übersprungen. Die Liste ist keine vollständige Analyse der Festplatte.

## Dateien und Ergebnisse prüfen

Nach `write_file` und `edit_file` liest DGKN die gespeicherten Bytes zurück.
Bei Änderungen vergleicht es den Inhalt am Ende des Chat-Auftrags erneut.
`F4` zeigt die Nachweise unter den Diffs und Befehlen. Falls ein späterer
Befehl eine Datei verändert hat oder sie sich nicht mehr prüfen lässt, bleibt
der Teststatus offen. Der Endvergleich gilt für reguläre Projektdateien bis
2 MB. Über die Shell oder externe Programme angelegte Dateien werden nicht
vollständig erfasst.

Die Syntaxprüfung unterstützt Python, JSON, TOML ab Python 3.11, YAML mit
PyYAML und JavaScript mit Node.js. Fehlende Prüfer erscheinen als offen.
Auch bei einem Syntaxfehler ist die Änderung bereits geschrieben.
Prüfe bei Bedarf den Diff und nutze `/undo`.

**Automatische Nachprüfung** ist im Chat standardmäßig aktiv. Ein lokales
Modell mit nativen Werkzeugen kann nach Änderungen eine passende Vorschau
oder einen Test in Docker angeboten bekommen. Jede Ausführung braucht ein
eigenes Ja. Nach der Prüfung erhält das Modell das Ergebnis und kann
nachbessern. Pro Aufgabe sind höchstens zwei automatische Prüfrunden und
nur eine pro Änderungsstand vorgesehen. Ohne Dauerlauf gilt das reguläre Schrittlimit.
Das Kontextlimit gilt weiterhin. Mit `/autoverify off` deaktivierst du diese Zusatzrunden,
mit `/autoverify on` aktivierst du sie wieder. Einzelne Werkzeuganfragen
bleiben möglich. Bei mehreren Dateitypen hat die HTML-Vorschau Vorrang.

### Vorschau im Terminal

```text
/preview index.html
/live index.html
/preview bericht.pdf
/preview vision folien.pptx
/preview video.mp4
```

Installiere für Browser und Dokumente einmalig die optionalen Pakete.

```shell
python -m pip install -e ".[preview]"
python -m playwright install chromium
```

| Format | Was die Vorschau prüft |
|---|---|
| HTML mit lokalen Styles und Skripten | Chromium mit 375, 768 und 1440 Pixeln, Überbreite, Browserfehler, leere Bildquellen, fehlende Alternativtexte und Beschriftungen |
| PDF | Bis zu zwölf Seiten rendern, einfarbige Seiten und auffällige Zeichenpositionen markieren |
| DOCX, PPTX, XLSX | Über `soffice` mit privatem LibreOffice-Profil als PDF rendern. In Excel zusätzlich Formeln, gespeicherte Fehlerzellen und Diagramme zählen |
| PNG, JPEG, GIF, WebP, BMP, TIFF | Größe, Farbmodus, Transparenz und erstes Bild |
| MP4, MOV, WebM, MKV, AVI | Laufzeit, Anzahl der Tonspuren und Einzelbilder bei 0, 50 und 90 Prozent mit FFmpeg und ffprobe |
| UTF-8-Text | Auszug der ersten 5.000 Zeichen bei Dateien bis 256 KiB |

Mit ← und → wechselst du die Ansicht, R aktualisiert und Esc schließt sie.
`/live` lädt die statische HTML-Datei alle fünf Sekunden neu, solange die Galerie
geöffnet ist. Die letzte Darstellung jeder Seite dient für den Pixelvergleich.
Die Bilder liegen im privaten Projektordner unter `~/.dgkn/workbench/`.
Die Vorschau akzeptiert reguläre Dateien bis 64 MiB. Bei Bildern gelten 32 Megapixel.

Für die reine Anzeige ist kein Modell nötig. `/preview vision Datei` sendet
die gerenderten Ansichten an das ausgewählte lokale Vision-Modell. Das neue
Chat-Werkzeug `preview_file` liefert nach Freigabe technische Prüfdaten und
bei Vision-Unterstützung das erste Bild. Die Angaben aus Dateien und Bildern
bleiben unvertrauenswürdige Daten.

Öffne nur vertrauenswürdige Dokumente. Die Vorschau verwendet lokale Programme.
HTML führt JavaScript aus und kann freigegebene Projektressourcen laden.
Der statische Browser blockiert externe Ressourcen und WebSockets.
Diese Prüfungen garantieren weder korrekte Excel-Berechnungen noch vollständige
Barrierefreiheit, fehlerfreie Layouts oder die Wiedergabequalität von Tonspuren.

### Entwickeln und testen

Die folgenden Jobs laufen mit dem [lokalen Docker-Image](#codequalität-und-paketprüfung).
Über `/logs ID` siehst du die Ausgabe und mit `/stop ID` stoppst du den Job.

| Befehl | Wirkung |
|---|---|
| `/build` | Erkennt Cargo, CMake, npm, Go oder Python anhand des ersten passenden Manifests |
| `/build main.cpp` | Eine C- oder C++-Datei kompilieren und in der Kopie starten. Python und JS werden als Einzeldatei auf Syntax geprüft |
| `/webtest` | npm-Skript dev oder start in der Kopie starten und die Webseite über Port 4173 mit Chromium in drei Breiten prüfen |
| `/debug demo.py:24 --steps 3` | Haltepunkt setzen, einfache lokale Werte zeigen und drei weitere Zeilenereignisse derselben Datei verfolgen. Ohne steps endet der Prozess am ersten Treffer. Maximal 20 Schritte |
| `/profile demo.py` | Laufzeit, CPU-Zeit, maximale RAM-Belegung des Python-Prozesses und Funktionsprofil messen |
| `/coverage` | pytest mit Branch-Coverage ausführen und fehlende Zeilen melden |
| `/gate ID` | Regressionen durch Vergleich von Original und Entwurf erkennen |

Verwende ein Image mit der benötigten Toolchain und vorinstallierten
Projektabhängigkeiten. Der Python-Beispielbuild enthält auch coverage.
Für `/webtest` müssen Node, npm, Playwright, Chromium und die Abhängigkeiten
des jeweiligen Frameworks im Image auffindbar sein. Das npm-Skript muss
auf 127.0.0.1:4173 erreichbar sein. Je nach React-, Vue- oder Angular-Projekt
ist dafür eine Skriptanpassung nötig. Die Container haben keinen Netzzugang
nach außen. Ein Exitcode 0 allein ist kein Nachweis bestandener Funktionstests.
Variablen im Debugger können vertrauliche Daten enthalten.

### Aufträge und Nachweise

```text
/requirements plan Die Rechnung muss Rabatte und Rundung korrekt darstellen
/requirements add Der Endbetrag hat zwei Nachkommastellen
/requirements review
/requirements accept 1 Beispielrechnung geprüft
/requirements reopen 1
/evidence
/evidence 2
```

`plan` erzeugt bis zu zehn Vorschläge zur Bestätigung. Der lokale Chat erhält
einen Auszug der Kriterien. `review` bewertet die Kriterien anhand des letzten
Aufgabenberichts. Die endgültige Abnahme bleibt bei dir. Unter
`~/.dgkn/workbench/` liegen getrennt pro Projekt eine Kriterienliste und
bis zu 50 aktuelle Nachweise mit Jobstatus, Ausgabeauszügen oder Dateiprüfungen.
Debug-Variablen werden dabei ausgelassen. Die Ablage ist im Klartext und
bleibt nach `/clear` erhalten. Prüfe sensible Inhalte vor dem Weitergeben.

- `/environment` zeigt gefundene Programme im PATH.
  `/environment install node` installiert unter Windows ein ausgewähltes
  WinGet-Paket nach Bestätigung. Die erlaubte Liste zeigt `/environment help`.
- `/testgen preis.py tests/test_preis.py` erstellt oder ergänzt pytest-Tests.
  Der Zielordner muss bereits existieren. Prüfe den Diff und starte danach
  `/verify`. Der generierte Code wird beim Schreiben nicht ausgeführt.
- `/docs` schlägt eine README aus der Projektübersicht vor.
  `/docs API.md` erstellt eine zusätzliche Übersicht. `/docs CHANGELOG.md`
  nutzt den nicht vorgemerkten Git-Diff. Änderungen erfordern eine Diff-Freigabe.
- `/workspace` listet Git-Worktrees. `/workspace new rechnung` legt einen
  benachbarten Ordner und den Branch `dgkn/rechnung` aus HEAD an. Lokale
  uncommittete Änderungen werden nicht übernommen. Öffne den neuen Ordner
  in einer eigenen DGKN-Sitzung.
- `/recover` zeigt einen unterbrochenen privaten Sitzungsstand und bietet
  dessen Wiederaufnahme an. Befehle und gestoppte Jobs starten nicht von selbst.

### Anwendungen separat starten

`/apk emulator-5554 app.apk` verlangt ein mit ADB verbundenes Testgerät
mit Emulator-ID und bestätigter QEMU-Eigenschaft. Nach Freigabe installiert
DGKN das APK und prüft bei genau einem neu erkannten Paket den Launcher-Start
und die laufende Prozess-ID. Nutze einen leeren, entbehrlichen Emulator.
Der Emulator kann online sein und die Installation bleibt bestehen.

`/exe app.exe` übergibt eine einzelne EXE an Windows Sandbox. Das Gastprofil
deaktiviert Netz, Zwischenablage, Audio- und Videoeingabe sowie virtuelle GPU.
Ein schreibgeschützter Ordner enthält die Testkopie. Prüfe den Start und
Dialoge selbst im Gast. Das Startsignal belegt keine erfolgreiche Bedienung.
Die lokale Kopie bleibt im ausgegebenen Ordner. Ohne Windows Sandbox erfolgt
kein Start auf dem Host.

## Lokale Modellverwaltung

Mit `/hub` siehst du die installierten Modelle, ihre Größe, Quantisierung,
VRAM-Belegung und die ersten Zeichen der Modellversion. Wenn noch kein Modell
installiert ist, kannst du in einem vertrauten Projekt direkt mit `/advisor code`
beginnen. Für die Verwaltung muss Ollama auf diesem Computer laufen.

| Befehl | Wirkung |
|---|---|
| `/advisor code`, `/advisor vision`, `/advisor plan` | Größenklassen mit grober Q4- und Q8-Schätzung für dein verfügbares RAM- und VRAM-Budget |
| `/hub pull qwen2.5-coder:7b` | Modell aus der Registry herunterladen |
| `/hub update qwen2.5-coder:7b` | Vorhandenen Tag aktualisieren |
| `/hub load qwen2.5-coder:7b` | Modell für zehn Minuten in den Speicher laden |
| `/hub unload qwen2.5-coder:7b` | Modell serverweit aus dem Speicher entladen |
| `/hub delete qwen2.5-coder:7b` | Inaktives, entladenes Modell nach Freigabe entfernen |
| `/model qwen2.5-coder:7b` | Chatmodell wählen |
| `/memory on` und `/memory off` | Speicherverwaltung für diese Sitzung aktivieren oder beenden |

Die Größenangaben sind Schätzungen für kurzen Kontext. Das Modellangebot
ist eine lokale Beispielliste ohne Registry-Abfrage. Prüfe Modelllizenz,
verfügbare Tags und tatsächliche Fähigkeiten vor dem Einsatz. Pull und Update
benötigen Internet am Ollama-Server und können mehrere GiB übertragen.
Für Änderungen sind ein exakter Name mit Tag, eine getrennte Verbindung,
abgeschlossene Hintergrundjobs und eine eigene Freigabe erforderlich.
Ein abgebrochener Download kann bereits Daten auf dem Server hinterlassen.

Bei aktiver Speicherverwaltung setzt DGKN für normale Chat-Anfragen die
Ollama-Haltezeit auf fünf Minuten. Bei weniger als 12 % freiem VRAM oder
15 % freiem RAM gelten mindestens 1 GiB bzw. 2 GiB als Reserve. Wird eine
Reserve unterschritten, fordert DGKN die Freigabe des verwendeten Modells
nach der Antwort an. Weitere Werkzeugrunden können es neu laden.
Andere Clients am selben Server können das ebenfalls merken.
Bei aktiven Jobs oder Konnektoren bleibt die normale Haltezeit bestehen.

### Modellwahl mit Messwerten

```text
/benchmark qwen2.5-coder:7b qwen3:8b
/challenge qwen2.5-coder:7b qwen3:8b
/metrics
/route Finde die Ursache für den fehlgeschlagenen Warenkorbtest
/auto on
```

- `/benchmark` prüft eine kurze Rechenaufgabe und bei gemeldeter Unterstützung
  Tool Calling und Bilderkennung. Eine misslungene Tool-Probe schließt diese
  Modellversion bis zur erfolgreichen Wiederholung oder zum Löschen der Messwerte
  aus der automatischen Code- und Bildauswahl aus.
- `/challenge` vergleicht ein bis sechs Modelle anhand von drei Python-Aufgaben.
  DGKN führt die generierten Funktionen nach Freigabe in separaten, netzlosen
  Docker-Containern ohne Projektdateien aus und vergleicht die Ergebnisse mit
  vorgegebenen Werten. Pro Container gelten 20 Sekunden. Das ist ein kleiner
  Funktionstest. Er belegt keine allgemeine Überlegenheit eines Modells.
- `/route Auftrag` zeigt die Rangfolge mit Punkten und Ausschlussgründen, ohne
  den Auftrag auszuführen. `/auto on` berücksichtigt die Werte bei künftigen
  Aufgaben. Zwei aufeinanderfolgende gewertete Fehlschläge senken die Priorität
  und lösen nach Möglichkeit einen Alternativvorschlag aus. DGKN wiederholt
  ausgeführte Befehle dabei nicht.
- `/metrics` zeigt Testergebnisse, durchschnittliche Dauer und verfügbare
  Tokenraten. Die Punkte bei `challenge` sind anteilig. Eine Aufgabe ohne
  prüfbaren Test zählt nur zur Zeitmessung. Ausführungsfehler können auch durch
  die Umgebung entstehen. Die Werte sind Hinweise für die Auswahl.
- Die SQLite-Datei `~/.dgkn/models/evidence.sqlite3` speichert maximal 5.000
  Messungen für alle Projekte. Je Server, Modellversion und Aufgabentyp zählen
  die letzten 30. Für die Codeaufgaben zählen bis zu drei Challenge-Läufe.
  Die Messdaten enthalten keine Prompts, Dateiinhalte oder Testausgaben.
  `/metrics clear` löscht nach Freigabe die Messungen des aktuellen Hosts.

## Codequalität und Paketprüfung

```text
/preflight src/preis.py
/pipeline src/preis.py src/steuer.py -- Verwende einheitliche Rundung auf Cent
/mission
/risk 1
/gate 1
```

Ersetze `1` durch die angezeigte Entwurfs-ID. `/preflight` prüft die Syntax
von Python oder JSON. Für Python ermittelt DGKN zusätzlich statische Abhängigkeiten
und schlägt passende pytest-Dateien vor. `/risk ID` markiert unter anderem
entfernte öffentliche Python-Funktionen, veränderte Signaturen, entfernte
Assertions und neue Testausnahmen. Dynamische Abhängigkeiten und semantische
Fehler können unentdeckt bleiben.

`/pipeline` bearbeitet zwei bis fünf vorhandene Python-Quelldateien. DGKN
prüft das Original, erzeugt bis zu drei Pakete auf demselben Ausgangsstand
und startet jeweils `python -m pytest -q` in einer frischen Containerumgebung.
Die gewählten Dateien, Diff und Fehlerauszüge gehen an das lokale Modell.
Testdateien nach üblicher pytest-Namenskonvention sind als Ziele ausgeschlossen.
Erst nach einem erkannten Testerfolg und einem Modellreview erscheint ein Paket.
Prüfe den Diff und übernimm ihn gegebenenfalls mit `/apply ID`.

`/gate ID` vergleicht Original und Einzelentwurf oder Paket in zwei isolierten
Kopien. DGKN wählt betroffene Python-Tests und fällt bei fehlender Zuordnung
auf den vollständigen pytest-Aufruf zurück. Mit `/gate ID python -m pytest -q`
kannst du selbst einen Prüfbefehl festlegen. Fehlt ein vom Testparser erkanntes
Ergebnis, bleibt die Prüfung offen. Prüfe auch die Ausgabe unter `/logs ID`
mit der Jobnummer des Vergleichs. Keine dieser Prüfungen schreibt den Entwurf
ins Originalprojekt.

**Testumgebung vorbereiten.** Für einfache Python-Projekte gibt es ein
[Beispiel-Image](docs/sandbox/Dockerfile). Der einmalige Build benötigt Netz.
Ergänze projektspezifische Abhängigkeiten im Image vor dem Einsatz.

```powershell
docker build -t dgkn-pytest:local docs/sandbox
$env:DGKN_SANDBOX_IMAGE = "dgkn-pytest:local"
dgkn
```

Unter Linux und macOS verwende `export DGKN_SANDBOX_IMAGE=dgkn-pytest:local`.
Weitere Speicher- und Laufzeitgrenzen stehen unter [Mission Control](#mission-control).

### Kontextübergabe

Vor der Komprimierung sichert DGKN in vertrauten Projekten außerhalb von
Gerätesitzungen den bisherigen Verlauf und eine strukturierte Übergabe.
`/handover` zeigt das letzte Ziel, Modell, geänderte Pfade, Teststatus und
den nächsten Schritt. Die private Klartextdatei unter
`~/.dgkn/sessions/<Projektkennung>.handover.json` wird bei der nächsten
Übergabe ersetzt. `/clear` entfernt sie zusammen mit der Sitzung.
Mit `/resume` setzt du die private Sitzung fort. `/handoff ID Ziel`
übergibt weiterhin einen konkreten Hintergrundjob an den Chat.

## Mission Control

Mit `/mission` siehst du laufende Aufträge, RAM, GPU und VRAM. Wähle mit ↑ und ↓
einen Job, öffne mit Enter das Protokoll und stoppe ihn dort mit Strg+X.
`/logs ID` und `/stop ID` funktionieren direkt. F1 zeigt alle Befehle.
Für die folgenden Funktionen muss der Arbeitsordner als vertrauenswürdig markiert sein.

### Vom Fehler zum getesteten Entwurf

Angenommen, `preis.py` rundet Centbeträge falsch und du hast dafür einen Test.
Mit diesen Befehlen prüfst du zuerst das Original und lässt danach Änderungen testen.

```text
/snapshot preis.py
/reproduce python -m pytest -q tests/test_preis.py
/autopilot preis.py Runde auf volle Cent -- python -m pytest -q tests/test_preis.py
/mission
```

Der Autopilot testet den Ausgangszustand und bis zu drei Entwürfe. Bei
`/overnight Datei Ziel -- Testbefehl` sind es maximal acht Entwürfe. DGKN gibt
dem lokalen Modell die Datei, das Ziel und bei Bedarf den letzten Fehlerauszug.
Nach Exitcode 0 prüft das Modell den Diff. Lies das Ergebnis im Job und übernimm
es bei Bedarf mit `/apply ID`. Das Review kann Fehler übersehen. Ein bestandener
Befehl sagt nur etwas über die tatsächlich ausgeführten Prüfungen aus.
Der Prozess muss während des Laufs geöffnet bleiben.

**Docker vorbereiten.** Verwende einen lokalen Linux-Containerdienst mit dem
Standard-Socket bzw. Docker Desktop im Linux-Modus. Setze `DGKN_SANDBOX_IMAGE`
auf ein bereits vorhandenes, vertrauenswürdiges Image mit `/bin/sh`, `tar`,
deinen Projektabhängigkeiten und Testwerkzeugen. Der Standard `python:3.12-slim`
enthält normalerweise weder pytest noch build. Für die Beispiele brauchst du
ein entsprechend vorbereitetes Image. DGKN lädt keine Images automatisch.

- `/sandbox Befehl` und `/reproduce Befehl` starten je einen isolierten Lauf.
  `/verify` verwendet standardmäßig `python -m pytest -q`. Ein eigener Befehl ist möglich.
- `/deps` führt pip check und pip list für die Python-Umgebung im Container aus.
  `/release` prüft mit pytest, baut ein Wheel ohne Build-Isolation und führt pip check aus.
  Das Wheel bleibt im temporären Container. Es erfolgt keine Veröffentlichung.
- Pro Test erhält der Container eine frische Kopie über die Standardeingabe.
  Versteckte Dateien, geschützte Pfade, Links und typische Build-Ordner fehlen.
  Auch normale Dateien können Geheimnisse enthalten. Grenze der Kopie sind 128 MiB
  und 10.000 Einträge. Keine Host-Verzeichnisse, kein externes Netz, 1 GiB RAM,
  zwei CPUs, 128 Prozesse, 180 Sekunden pro Lauf. Fehlt Docker, endet der Auftrag.
  Die älteren Befehle `/try`, `/bench` und `!` laufen weiterhin auf dem Host.

### Code, Modelle und Agenten

| Eingabe | Ergebnis |
|---|---|
| `/outline preis.py` | Python-Importe, Definitionen und Aufrufe mit Zeilennummern |
| `/impact preis.py` | Statische Python-Importketten bis zu möglichen Tests. Dynamische Importe können fehlen. |
| `/symbol preis.py brutto Runde auf Cent` | Nur eine eindeutige Funktion oder Klasse auf Modulebene als syntaxgeprüfter Entwurf |
| `/lsp preis.py` | Pyright-Diagnose einer temporären Einzeldatei. Benötigt ein ausführbares pyright-langserver im PATH. Projektimporte können fehlen. |
| `/tests tests/test_preis.py preis.py -- Prüfe Rundung` | Entwurf für eine bestehende Testdatei mit dem angegebenen Quelltext als Kontext |
| `/migrate preis.py Auf Decimal umstellen` | Änderungsvorschlag für eine einzelne Datei |
| `/parallel preis.py Behebe Rundungsfehler` | Drei parallele Varianten wie bei `/race` |
| `/swarm preis.py` | Drei manuell gewählte Modellplätze prüfen nacheinander je drei Aspekte. Mehrfachwahl desselben Modells ist möglich. |
| `/agents preis.py Ziel` | Planung, Implementierung und Prüfung mit drei frei wählbaren Modellplätzen |
| `/benchmark ModellA ModellB` | Zeit und Python-Kurzaufgabe, bei gemeldeter Unterstützung zusätzlich Tool-Aufruf und Bilderkennung am Pferdelogo. Ohne Namen wird das aktuelle Modell geprüft. |
| `/semantic nomic-embed-text Wo wird gerundet?` | Bis zu sechs ähnliche Treffer aus den ersten 256 indexierten Abschnitten mit lokalem Ollama-Embedding-Modell |

Für lokale Server mit kompatibler Chat-Completions-API wie LM Studio, llama.cpp
oder vLLM kannst du beispielsweise `/set host http://127.0.0.1:1234/v1` verwenden
und anschließend mit `/model` ein Modell wählen. Der Adapter bietet Textchat
ohne Bild- oder Werkzeugaufrufe. Der Server selbst muss offline konfiguriert sein.
Zurück zu Ollama geht es mit `/set host http://localhost:11434` und `/model`.

### Projektgedächtnis und Sicherungen

- `/teach Rundung | Geldbeträge mit Decimal rechnen` ergänzt die lokale
  Wissensdatenbank. `/recall Rundung` zeigt passende Einträge.
- `/watch-code` aktualisiert den lokalen Index bis zu 30 Minuten alle 15 Sekunden
  und protokolliert geänderte Pfade. `/watch` bleibt für Geräte reserviert.
- `/replay` zeigt die letzten 30 Phasen der neuen Hintergrundaufträge.
  `.dgkn/session/missions.json` enthält bis zu 100 Zeitpunkte, Befehlsnamen,
  Jobnummern und Zustände. Die ausführliche [Sitzungsübergabe](#sitzungen-fortsetzen)
  bleibt separat. Ein gestarteter Auftrag wird nach einem Neustart nicht erneut ausgeführt.
- `/snapshot Datei` ersetzt nach Freigabe die letzte private Klartextkopie dieser Textdatei.
  `/restore Datei` erzeugt einen prüfbaren Entwurf für die noch vorhandene Datei.
  Erst `/apply ID` schreibt ihn. Die Sicherung und Browserbilder liegen projektbezogen
  unter `~/.dgkn/workbench/` und bleiben auch nach `/clear` erhalten.

### Browser, Geräte und eigene Rechner

`/visual http://localhost:3000` öffnet eine lokale Seite mit Playwright in
375, 768 und 1440 Pixel Breite. DGKN meldet Überläufe, JavaScript-Fehler und
den Anteil geänderter Pixel seit der letzten Aufnahme. Pro Größe wird ein PNG
ersetzt. Dynamische Inhalte verändern den Vergleich. Für
`/design app.css http://localhost:3000 Behebe den Überlauf` wählst du vorher
ein lokales Vision-Modell. Es erhält die drei Bilder und erstellt anhand der
Bildanalyse einen Änderungsvorschlag. Benötigt das Extra `services` und Chromium
über `python -m playwright install chromium` oder `DGKN_CHROMIUM`.

`/devices` zeigt Geräte, Änderungen und gefundene Hilfsprogramme. Die
[Windows-Desktopsteuerung DGKNuse](#bildschirm-kamera-und-desktop) hat einen eigenen Modus.
Für eigene Rechner setzt du `DGKN_MESH` auf bis zu sechs durch Leerzeichen getrennte
SSH-Ziele, beispielsweise `entwickler@192.168.1.20 build-pi`. Jeder Rechner braucht
OpenSSH-Zugang per Schlüssel, einen bereits geprüften Hostschlüssel und ein
funktionierendes `dgkn` im nichtinteraktiven PATH. `/mesh` fragt die Diagnosen parallel ab.
`/mesh review preis.py` sendet nach Freigabe die komplette Datei über SSH an **alle**
angegebenen Rechner für eine Modellprüfung. Verwende nur eigene vertrauenswürdige
Ziele und prüfe vorher den Dateiinhalt sowie deren Modellkonfiguration.

`/research https://docs.python.org/3/library/decimal.html Wie runde ich?` ruft
nach Freigabe eine HTTPS-Quelle ohne Weiterleitung ab. Das Modell erhält maximal
6.000 Zeichen Text. Überprüfe Zitate im Original.
Mit `python -m pip install -e ".[voice]"` und einem absoluten lokalen
Whisper-Modellordner in `DGKN_WHISPER` schreibt `/voice` acht Sekunden deutsches
Diktat ins Eingabefeld. Du prüfst und sendest selbst. `/voice speak Text` liest
über die lokale Sprachengine vor. Audioeingabe erfordert ein Mikrofon und PortAudio.

## Highlights

- **[Android-Forensik und OTA](#android-forensik-und-ota)** – Systemstatus ohne KI prüfen und passende Herstellerupdates über die Original-Recovery einspielen.
- **[iOS-Forensik](#ios-forensik)** – iPhone und iPad auslesen, Backup-Indizes vergleichen und SHA-256-Prüfsummen ohne Modell berechnen. Auf Wunsch den Kurzbefund von lokalen Modellen erklären lassen.
- **[Agentenarbeit](#agentenarbeit-mit-drei-modellplätzen)** mit eigener Modellwahl pro Rolle.
- **[Projektwissen](#lokales-projektwissen)** mit lokaler Codesuche und Fehlernotizen.
- **[MCP und Konnektoren](#konnektoren-und-mcp)** direkt oder über lokale Modelle nutzen.
- **[GitHub und GitLab](#github-und-gitlab-verbinden)** direkt im Terminal lesen. Für GitHub kannst du Branches, Commits, Push und Pull Requests einzeln freigeben.
- **[Änderungen über mehrere Dateien](#änderungen-über-mehrere-dateien)** gemeinsam planen, testen und zurücknehmen.
- **[Variantenvergleich](#drei-lösungswege-im-vergleich)** mit drei KI-Entwürfen, Testläufen gegen das Original und Fehleranalyse.
- **[Entwürfe](#entwürfe-testen-und-übernehmen)** vergleichen, vom Team prüfen lassen und in einer Projektkopie testen.
- **[Lokales Agententeam](#agententeam-jobs-und-checkpoints)** mit drei Rollen, Live-Logs über F5 und bestätigter Übergabe.
- **[Dateiänderungen rückgängig machen](#änderungen-rückgängig-machen)** mit Vorschau, Konfliktprüfung und Redo.
- **[Terminal und Pipelines](#terminal-und-pipelines)** für Fehlerdiagnosen, Projektübersichten, Git-Reviews und JSON-Ausgabe.
- **[Geräte erkennen und steuern](#geräte-erkennen-und-steuern)** mit Änderungsvergleich und Freigabe pro Aktion.
- **Lokale KI** mit Ollama auf deinem Rechner. Für externe Konnektoren und Webabfragen brauchst du eine Internetverbindung.
- **Echte Werkzeuge:** Dateien lesen, schreiben und editieren, `glob`/`grep`, PowerShell-Befehle,
  Webseiten abrufen – mit Diff-Vorschau vor jeder Änderung.
- **Prüft sich selbst:** Syntax-Check nach jeder Änderung, Testläufe, Ergebnisbericht mit echten Diffs
  und Befehlsausgaben (F4).
- **Skills wie bei Claude Code:** Pakete wie [obra/superpowers](https://github.com/obra/superpowers)
  oder [anthropics/skills](https://github.com/anthropics/skills) installieren – der Agent sucht bei
  Bedarf sogar selbst nach passenden Skills.
- **Hardware-Dashboard:** VRAM/RAM live, Kontext-Regler mit KV-Cache-Rechnung und Selbst-Eichung über
  Ollama – du siehst sofort, welche Kontextlänge komplett in die GPU passt.
- **Sicherheit ab Werk:** Ordner-Vertrauen, Schutz vor Geheimnis-Dateien, Warnung bei riskanten
  Befehlen, Audit-Log – auch im YOLO-Modus.
- **[Sitzungen fortsetzen](#sitzungen-fortsetzen)** mit Projekt-JSON, privater Übergabenotiz,
  Kontextwarnungen und automatischer Zusammenfassung.
- **Bedienbar wie ein Profi-Tool:** Textual-TUI mit Pferdeporträt, Matrix-Intro, durchsuchbarem
  Befehlsmenü (F1) und Befehlen in normaler Sprache.

## Programme installieren und Dateien entfernen

Mit einem Modell mit nativem Tool-Calling kannst du beispielsweise schreiben:

- „Installiere Git und Visual Studio Code. Prüfe danach beide Installationen.“
- „Welche Version von VLC ist installiert? Deinstalliere VLC nach meiner Bestätigung.“
- „Zeig mir den Inhalt von build und verschiebe den Ordner danach in den Papierkorb.“

Unter Windows nutzt `windows_package` den App Installer (WinGet) aus dem WindowsApps-Ordner.
DGKN sucht nach Namen, verwendet für Änderungen eine exakte Paket-ID aus der Quelle
`winget` und prüft den Zustand vor und nach jeder Änderung. Bei mehreren Treffern
soll das Modell nachfragen. Jede Suche und jede Änderung benötigt eine Bestätigung.
Bei einem Fehler stoppt der laufende Auftrag. Bereits installierte Programme bleiben
erhalten. Paketquellen und Downloads können Internet benötigen, auch bei lokalen Modellen.
Falls eine Quellenvereinbarung aussteht, prüfe sie zuerst interaktiv mit `winget source list`
und einer Suche im Terminal. DGKN akzeptiert keine Lizenzbedingungen automatisch.

`trash_path` verschiebt jeweils eine Datei oder einen Ordner samt Inhalt im Projekt
in den Papierkorb. Kontrolliere besonders bei Ordnern den vollständigen Zielpfad.
Die Projektwurzel, direkte sensible Pfade, Links, Platzhalter und Pfade außerhalb des
Projekts sind gesperrt. Der Inhalt eines Ordners wird nicht auf einzelne sensible Dateien
geprüft. Ein Wiederherstellen erfolgt über den Papierkorb des Betriebssystems.
Die Freigaben dieser Werkzeuge gelten auch im YOLO-Modus. Separat ausgeführte
Shell-Befehle haben eigene Regeln und können Dateien endgültig löschen.

## WLAN, Bluetooth und Android

Starte in einem vertrauten Projekt mit **„Welche Hardware fehlt?“** oder
`/radios`. Die Prüfung funktioniert ohne Modell. Sie zeigt sichtbare WLAN-
und Bluetooth-Adapter, serielle Ports, fehlende Projektboards und gespeicherte
serielle Geräte sowie die Verfügbarkeit von ADB, SSH und PlatformIO.
Windows meldet auch Geräte mit Fehlerstatus. Unter Linux prüft DGKN zusätzlich
Funksperren über `rfkill`. „Nicht sichtbar“ kann auch an Treibern,
Berechtigungen oder fehlender Hardwarefreigabe in einer VM liegen.

| Chat | Direkter Befehl |
|---|---|
| „WLAN-Status“ | `/wifi status` |
| „Zeige meine WLAN-Profile“ | `/wifi list` |
| „Verbinde mich mit dem WLAN Werkstatt“ | `/wifi connect Werkstatt` |
| „Bluetooth-Geräte suchen“ | `/bluetooth scan` |
| „Verbinde Bluetooth AA:BB:CC:DD:EE:FF“ | `/connect ble AA:BB:CC:DD:EE:FF` |
| „ADB-Geräte anzeigen“ | `/adb list` |
| „Kopple ADB 192.168.1.20:37123“ | `/adb pair 192.168.1.20:37123` |
| „Verbinde ADB 192.168.1.20:39451“ | `/adb connect 192.168.1.20:39451` |

### WLAN wechseln

Wähle den exakten Namen eines **gespeicherten WLAN-Profils**. Lege neue
Netze und Passwörter in den Systemeinstellungen an. Windows nutzt `netsh`,
Linux den NetworkManager mit `nmcli`. Unter Windows bestätigt der Befehl
zunächst die Anforderung. Prüfe mit `/wifi status`, ob der Wechsel gelungen
ist. Die Verbindung zu SSH, Home Assistant oder ADB kann dabei abbrechen.
WLAN stellt die Netzwerkverbindung her. Für die Bedienung eines Geräts brauchst
du zusätzlich dessen unterstützten Dienst und die passende Autorisierung.

### Bluetooth Low Energy

Aktiviere Bluetooth und gib dem Terminal bei Bedarf die Systemberechtigung.
`/bluetooth scan` sucht nach deiner Freigabe fünf Sekunden nach sichtbaren
BLE-Geräten. Wähle ausschließlich eigene Geräte. Adressen können sich ändern.

```text
/connect ble AA:BB:CC:DD:EE:FF
/call status
/call battery
/call temperature
/call humidity
/connect off
```

Ersetze die Beispieladresse. Die Auswahl prüft die Verbindung und zeigt
die lesbaren Standardwerte des Geräts. Jeder Aufruf öffnet kurz eine
BLE-Verbindung und schließt sie danach. Akku, Temperatur und Luftfeuchte
funktionieren nur bei entsprechender GATT-Unterstützung. Eine erforderliche
Kopplung erledigst du im Betriebssystem. Der BLE-Konnektor bietet keine
Schreibbefehle, keine proprietären Geräteprotokolle und kein Bluetooth-Audio.

### Android per USB oder WLAN

Installiere die [Android SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools)
und füge `adb` zum PATH hinzu. Für USB ein Datenkabel verwenden,
USB-Debugging aktivieren und am Gerät den eigenen Rechner bestätigen.
Dann direkt mit `/adb list` fortfahren.

Für WLAN-Debugging ab Android 11 müssen Rechner und Android-Gerät einander
im lokalen Netz erreichen. Verwende die tatsächlich angezeigten Adressen
und Ports deines Geräts. DGKN akzeptiert für ADB private IPv4-Adressen
und IPv4-Link-Local-Adressen mit einem expliziten Port.

1. In den Entwickleroptionen „Debugging über WLAN“ aktivieren und
   „Gerät mit Kopplungscode koppeln“ öffnen.
2. `/adb pair 192.168.1.20:37123` mit dem **Kopplungsport** eingeben.
   Den sechsstelligen Code ausschließlich im maskierten Dialog eingeben.
   DGKN leitet ihn über die Standardeingabe an ADB weiter.
3. `/adb connect 192.168.1.20:39451` mit dem **Debugging-Port** der
   Übersichtsseite ausführen. DGKN prüft den Autorisierungsstatus.
4. `/adb list` zeigt erkannte Geräte und für autorisierte Transporte
   einen passenden Auswahlbefehl. Beispiel mit einer fiktiven ID:

```text
/connect adb adb-0123456789ab
/call battery
/call version
/call volume_down
/connect off
/adb disconnect 192.168.1.20:39451
```

Auch `home`, `back` und `volume_up` stehen zur Verfügung. Beim Wechsel der
Transport-ID erneut auswählen. `/connect off` beendet die Auswahl in DGKN,
`/adb disconnect` trennt das konkrete Netzwerkziel. Entferne bei Bedarf
zusätzlich die Kopplung in Android und deaktiviere Debugging.

Die Funkbefehle laufen lokal mit Freigabe und werden im DGKN-Eingabeverlauf
ausgelassen. Gerätekennungen und Profile können im Terminal sichtbar sein.
Bei ausgewähltem BLE- oder ADB-Ziel kann das Modell nur die angebotenen
Konnektoraktionen nach Freigabe verwenden. Im OBD-Modus sind die separaten
Funkbefehle gesperrt. Die Fahrzeugdiagnose bleibt passiv.

## Android-Forensik und OTA

### Android SDK installieren

DGKN lädt auf Wunsch **nur die Werkzeuge** von Google. ROMs, Firmware,
Systemabbilder, Treiber und ein JDK sind nicht enthalten. Für Windows, Linux
und macOS sind Platform-Tools **37.0.3** (`adb`, `fastboot`) und Command-Line
Tools **24.0** (`android`, `sdkmanager`, `avdmanager`, `apkanalyzer`, `lint`)
hinterlegt. Die Downloads sind auf diese Versionen festgelegt. Prüfe bei
Bedarf neuere Versionen auf [Googles SDK-Seite](https://developer.android.com/studio#command-tools).

Wähle einen **neuen Ordner außerhalb deiner Projekte**. DGKN prüft beide
ZIP-Dateien vor dem Entpacken mit SHA-256 und überschreibt keine bestehende
SDK-Installation. Lies die [SDK-Lizenzbedingungen](https://developer.android.com/studio/terms).
Gib bei Zustimmung `SDK` ein. Die folgenden Beispiele setzen die Pfade nur
für das aktuelle Terminal. Für eine vorhandene Installation überspringst du
den ersten Befehl und passt den Pfad an.

**Windows · PowerShell**

```powershell
dgkn --android-setup "$HOME\DGKN-Android-SDK"
$env:ANDROID_HOME = "$HOME\DGKN-Android-SDK"
$env:Path = "$env:ANDROID_HOME\platform-tools;$env:ANDROID_HOME\cmdline-tools\latest\bin;$env:Path"
dgkn --android-tools
```

**Linux und macOS**

```sh
dgkn --android-setup "$HOME/DGKN-Android-SDK"
export ANDROID_HOME="$HOME/DGKN-Android-SDK"
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
dgkn --android-tools
```

`/android tools` oder „SDK Tools anzeigen“ prüft den PATH im Chat.
`dgkn --android-tools --json` liefert die gefundenen Pfade. Starte die
DGKN-Oberfläche nach einer Pfadänderung aus demselben Terminal neu.
Für manche SDK-Werkzeuge brauchst du Java. Google leitet `sdkmanager`
in dieser Version an `android sdk` weiter. Beim ersten Start kann Google
die Android CLI nachladen. Unter Windows kann außerdem der
[USB-Treiber des Herstellers](https://developer.android.com/studio/run/oem-usb)
erforderlich sein.

### Fastboot und Bootloader

**Schreibzugriffe können alle persönlichen Daten löschen oder das Gerät
unbrauchbar machen.** Sichere deine Daten vorab. Verwende nur ein eigenes,
ausreichend geladenes Gerät und prüfe Modell, Hardwarevariante, Partition,
Slot und Image anhand der Herstellerdokumentation. Keine Schreibzugriffe
während einer Beweissicherung. Gerät während der Übertragung nicht trennen.

1. Starte dein Gerät manuell in den Fastboot-Modus und verbinde genau ein
   Gerät per USB. `dgkn --fastboot-info` liest Produktcode und Sperrstatus.
   Geräte ohne die nötigen Fastboot-Angaben werden nicht unterstützt.
2. **Nur falls erforderlich** und vom Hersteller vorgesehen, aktiviere die
   OEM-Entsperrung in Android. `dgkn --fastboot-unlock PRODUKT` fordert
   nach Eingabe von `RESET PRODUKT` den offiziellen Vorgang
   `fastboot flashing unlock` an. Bestätige am Gerät. **Werksreset und
   Datenverlust einplanen.** Herstellerfreigaben bleiben erforderlich.
   Prüfe anschließend den tatsächlichen Status erneut.
3. **Vorprüfung ohne Schreiben** mit
   `dgkn --fastboot-check PRODUKT PARTITION DATEI SHA256`. Ersetze die
   Platzhalter durch den Produktcode aus Schritt 1, den exakten Partitionsnamen
   (bei A/B inklusive `_a` oder `_b`), eine lokale `.img`- oder `.bin`-Datei
   und die 64-stellige SHA-256-Referenz einer vertrauenswürdigen Quelle.
   Die Prüfung vergleicht Code, Prüfsumme und Größe mit der Zielpartition.
   Bei Android-Sparse-Dateien zählt die im Header angegebene expandierte Größe.
   **Die Prüfung kann die Kompatibilität des Inhalts nicht feststellen.**
4. **Eine Partition schreiben** mit
   `dgkn --fastboot-flash PRODUKT PARTITION DATEI SHA256`. Der Bootloader
   muss bereits entsperrt sein. Nach der interaktiven Bestätigung prüft DGKN
   die temporäre Kopie, das Gerät und die Zielgröße erneut. Es erfolgt kein
   automatischer Neustart, Slotwechsel oder erneuter Flashversuch.

Im Chat zeigen `/android fastboot` und „Bootloader entsperren“ ausschließlich
die Anleitung. Nur die beiden Lesebefehle unterstützen `--json`. Für die
Schreibbefehle brauchst du ein eigenes interaktives Terminal.

### Android-Forensik ohne KI

Schreibe **„Starte Android Forensik“** oder wähle `/android` im Chat.
Nach Bestätigung liest DGKN die Systeminformationen von genau einem
[autorisierten ADB-Gerät](#android-per-usb-oder-wlan). Die kostenlosen
Android SDK Platform-Tools genügen. Für die direkte Abfrage in der Shell
brauchst du weder ein Modell noch ein Projekt. Der Befehl startet sofort.

```sh
dgkn --android-forensics
dgkn --android-forensics --json
```

Der lokale Kurzbericht enthält Modell, Gerätecode, Android-Version, API-Level,
Build, Sicherheitspatch, Verified Boot, Bootloader-Status, Verschlüsselung,
SELinux und die Anzahl sichtbarer Drittanbieterpakete. Unbekannte Werte
erscheinen als Strich oder `null`. ADB liest die Paketliste zum Zählen.
Der Bericht enthält weder Paketnamen noch Seriennummer. DGKN schreibt keinen
automatischen Bericht auf die Festplatte und sendet nichts an ein Modell.

Die Abfrage verwendet feste Lesebefehle ohne Root. Sie erfasst keine Nachrichten,
Fotos oder App-Inhalte. Die Angaben stammen vom laufenden System und sind
kein unabhängiger Integritätsnachweis. Schon das Aktivieren und Autorisieren von
ADB kann den Gerätezustand verändern. Für Beweissicherung keine Updates starten.

### Android-Update per ADB Sideload

**„Android flashen“** oder `/android ota` zeigt im Chat nur die Anleitung.
DGKN unterstützt offizielle A/B-OTA-ZIPs für Geräte mit gesperrtem Bootloader,
grünem Verified Boot und passender Original-Recovery. Das ist ein eigener
Terminalablauf über `adb sideload`. Für einzelne Partitionsimages und die offizielle OEM-Entsperrung
gibt es einen [eigenen Fastboot-Ablauf](#fastboot-und-bootloader).

**Vorbereitung.** Sichere deine Daten und lade den Akku. Ein fehlerhaftes Update
kann zu Datenverlust oder Startproblemen führen. Nutze das für dein Gerät
bestimmte Update und die separat veröffentlichte SHA-256-Prüfsumme des Herstellers.
Verbinde genau ein eigenes, normal gestartetes Gerät per USB und autorisiere ADB.
Ersetze in den Beispielen den Dateinamen und `HERSTELLER_SHA256` durch den
64-stelligen Hexwert. Für die temporäre Kopie ist Platz für eine weitere ZIP nötig.

1. **Nur prüfen** mit `dgkn --android-ota "update.zip" HERSTELLER_SHA256`.
   Optional ist `--json` möglich. Geprüft werden Prüfsumme, Paketstruktur,
   Gerätecode, gegebenenfalls Ausgangsbuild, neuerer Build-Zeitstempel sowie
   der Sicherheitspatchstand. Fehlende Pflichtangaben führen zum Abbruch.
2. **Update starten** mit `dgkn --android-flash "update.zip" HERSTELLER_SHA256`.
   Die Vorprüfung läuft erneut. Erst nach der Aufforderung am Gerät manuell die
   Original-Recovery starten und **Apply update from ADB** wählen.
3. **Bestätigen** durch Eingabe der angezeigten Phrase im interaktiven Terminal.
   DGKN prüft die Kopie erneut und gleicht die USB-Seriennummer ab. Wenn die
   Recovery eine andere Kennung liefert, bricht DGKN vor der Übertragung ab.
4. **Am Gerät prüfen**, ob die Recovery Signatur und Installation akzeptiert hat.
   Die SHA-256-Prüfung ersetzt die Signaturprüfung nicht. Während des Updates
   Kabel angeschlossen lassen. Bei einer Fehlermeldung zuerst den Status in
   der Recovery prüfen. DGKN unternimmt keinen automatischen zweiten Versuch.

## iOS-Forensik

Gib **„Starte iOS-Forensik“**, **„Lies mein iPhone aus“** oder `/ios` in einem
vertrauten Projekt ein. Bei deaktivierter Spracherkennung (`/nl aus`) funktioniert
`/ios` weiterhin. Nutze nur eigene Geräte oder Backups, für die du eine Freigabe hast.

| Auswahl | Was passiert |
|---|---|
| DGKN iOS-Forensik | Zeigt die Metadaten direkt im Terminal. Kein Modell erforderlich. |
| Ein lokales Modell | Du wählst das Modell und bestätigst die angezeigten Werte vor der Anfrage. |
| Drei lokale Agenten | Wähle je ein Modell für Befund, Prüfung und nächste Schritte. Dasselbe Modell ist mehrfach möglich. |
| Dateiinventar | Zählt Dateien und Domains und berechnet Prüfsummen lokal. |
| Zwei Backups vergleichen | Zeigt Unterschiede zwischen zwei Apple-Backup-Indizes ohne KI. |
| Studio öffnen | Startet die installierte Windows-Anwendung nach Pfadbestätigung. Keine Übergabe von Chat, Backup oder Gerätewerten. |

### iPhone oder iPad per USB

Installiere im Repository mit der Python-Umgebung von `dgkn` das optionale Extra
`python -m pip install ".[ios]"`. Verbinde genau ein Gerät per Datenkabel.
Entsperre es und bestätige das Vertrauen am Gerät. Bei Verbindungsproblemen
prüfe unter Windows den Apple Mobile Device Service, unter Linux `usbmuxd`.

`/ios` nutzt wie DGKN iOS-Forensik
`pymobiledevice3` ohne automatisches Pairing. Die Vorschau zeigt Gerätetyp,
Systemversion, Build und, soweit verfügbar, die Verschlüsselungseinstellung
für das **nächste** Backup. Sofern das Gerät die Werte liefert, siehst du auch
den belegten und freien Platz im Datenbereich. Die CLI erstellt kein Backup und ändert keine Geräteeinstellungen.

### Apple-Backup ohne Gerät prüfen

```text
/ios backup "D:\Meine Backups\iPhone"
```

Wähle den einzelnen Backup-Ordner mit `Info.plist` und `Manifest.plist`.
Die Prüfung funktioniert ohne USB-Extra. Aus `Status.plist` kommen, sofern vorhanden,
Datum und Abschlussstatus. Ein abgeschlossener Snapshot belegt keine Integrität.
Verschlüsselte Inhalte bleiben verschlüsselt. Bewahre Backups außerhalb des
Projektordners auf, damit sie nicht in den Projektindex geraten.

**Datenschutz.** Die Kurzprüfung beschränkt sich auf Metadaten. Seriennummer,
UDID, Gerätename, Dateipfad, Nachrichten und Fotos gehören nicht zum Modellbericht.
Esc vor der Freigabe verwirft die Modellanfrage. Die Auswertung nutzt lokales
Ollama im einmaligen Lesemodus ohne Werkzeuge oder bisherigen Chatverlauf.
Die Vorschau bleibt im Terminal sichtbar. Ein Kurzbefund ist kein Nachweis für
oder gegen eine Kompromittierung.

### Inventar und Vergleich direkt im Terminal

Du brauchst dafür weder Studio noch Ollama. Gib im Chat **„Apple-Backup prüfen“**
oder **„Zwei iPhone-Backups vergleichen“** ein. Mit `/ios backup` und `/ios compare`
geht es auch ohne Spracherkennung. DGKN fragt nach den Ordnern und zeigt sie
vor dem Lesen zur Bestätigung an. Bei `/ios backup "Ordner"` kannst du zwischen
der Kurzprüfung, der optionalen Modellanalyse und dem Dateiinventar wählen.

Für Skripte und die direkte Nutzung in PowerShell oder deiner Shell starten
diese Befehle die Prüfung sofort. Die grafische Terminaloberfläche bleibt geschlossen.

```powershell
dgkn --ios-usb
dgkn --ios-backup "D:\Backups\A"
dgkn --ios-compare "D:\Backups\A" "D:\Backups\B" --json
```

- **Inventar** zählt die Dateieinträge in `Manifest.db`, deren Domains,
  App-Domains und Einträge aus Kamera- und Mediendomains. DGKN öffnet keine
  Nutzdateien und gibt weder App-Namen noch interne Dateipfade aus.
- **Vergleich** zählt Datei-IDs, die nur in A, nur in B oder in beiden Indizes
  vorkommen. Beispiel für das JSON-Feld `comparison`:
  `{"only_a":2,"only_b":1,"common":3}`. Gleiche IDs bedeuten keine identischen
  Inhalte. Unterschiede allein beweisen weder Löschungen noch Manipulationen.
- **SHA-256** wird für die vorhandenen Steuerdateien `Info.plist`,
  `Manifest.plist`, `Status.plist` und `Manifest.db` berechnet. Vergleiche
  diese Werte mit einer vertrauenswürdigen Referenz. Sie decken keine
  Nutzdateien ab. Inventar und Prüfsummen bleiben außerhalb des Modellkontexts.

Nutze eine abgeschlossene, ruhende Kopie. Bei fehlendem, verschlüsseltem oder
unlesbarem Index sowie bei vorhandenem WAL oder Journal liefert die Einzelprüfung
`inventory: null` und eine Warnung. Der Vergleich benötigt zwei lesbare Indizes.
Grenzen pro Sicherung sind 8 MiB je Plist, 2 GiB für die Datenbank, eine Million
Dateieinträge, 50.000 Domains und rund 30 Sekunden für die SQL-Abfragen.
Alle drei Direktbefehle unterstützen `--json`. Bei einem Abbruch gibt die CLI
`ok: false` und Exitcode 1 zurück.

### Optionales Intelligence Studio unter Windows

Setze in PowerShell vor dem Start den Pfad zur vertrauenswürdigen Installation.
Prüfe die Herkunft der EXE und passe den Beispielpfad an.

```powershell
$env:DGKN_IOS_STUDIO = 'C:\Tools\DGKN-iOS-Forensik\DGKN-iOS-Forensik.exe'
dgkn
```

Wähle `/ios` → **Studio öffnen** für die vollständige Fallbearbeitung.
Das Studio wird separat installiert und verwendet seine eigenen Einstellungen.

## Auto lesen

DGKN Local kann ausgewählte Motorwerte aus einer Aufzeichnung oder aus einem
bereits laufenden, passiven Datenstrom anzeigen. Das funktioniert auch ohne KI.
Die lokale Auswertung unterstützt CSV-Dateien mit eindeutiger Steuergerätekennung.

**Sicherheitsgrenze** · DGKN sendet über diesen Konnektor keine Anfragen ans
Fahrzeug. Es gibt keine freie Adresse, keine Rohbefehle, keine SRS-, Airbag-
oder Gurtstrafferfunktion, keine Stellgliedtests, keine Codierung und kein
Fehlerlöschen. Der lokale Agent hat bei aktiver OBD-Auswahl ausschließlich
Zugriff auf die angezeigten Konnektoraktionen. Er kann weder Shell noch
andere Gerätewerkzeuge verwenden. Die Freigabe gilt jeweils für einen Aufruf.

### OBD-Menü und Messberichte

Schreibe **„Starte OBD Commander“** oder gib `/obd` ein. Das Menü läuft direkt
in DGKN Code Local, ohne separate Anwendung und ohne Modell. Wähle eine
CSV-Auswertung oder einen passiven Empfänger. Im Chat bestätigst du die
Dateiauswahl vor dem Lesen. Mit Esc brichst du ab.

| Eingabe | Funktion |
|---|---|
| `/obd report` oder „OBD-Bericht erstellen“ | Messwerte einer Aufzeichnung auswerten |
| `/obd check` oder „OBD-Grenzwerte prüfen“ | Eigene Messbereiche prüfen und erste Abweichung finden |
| `/obd compare` oder „Zwei OBD-Messungen vergleichen“ | Zwei Projektdateien auswählen und gemeinsame Kanäle vergleichen |
| `/obd ports` | Mögliche serielle Empfänger und SocketCAN-Schnittstellen anzeigen, ohne sie zu öffnen |
| `/obd live` | Passiven Empfänger wählen und Freigabe prüfen |
| `/obd` bei gewähltem Empfänger | Motorwerte oder bereits gesendete Motorcodes für vier Sekunden empfangen oder OBD-Modus verlassen |

**Direkt in der Shell** liest DGKN die angegebenen CSV-Dateien sofort. Die
Befehle öffnen keinen Fahrzeuganschluss und benötigen kein Ollama.
Verwende relative Pfade innerhalb des Projektordners.

```sh
dgkn --obd-report docs/examples/motor.csv
dgkn --obd-report docs/examples/motor.csv --json
dgkn --obd-compare vorher.csv nachher.csv --json
```

Der Bericht enthält pro Kanal Start- und Endwert, Minimum, Maximum,
arithmetischen Mittelwert, Anzahl, Zeitspanne und mittlere Abtastrate.
Die Beispielmessung ergibt für die Drehzahl **820 U/min** bei **1 Hz**.
Die Rate ist die Zahl der Intervalle geteilt durch die verstrichene Zeit.
Fehlt eine positive Zeitspanne, steht im Bericht ein Strich und im JSON `null`.

Beim Vergleich enthält `mean_delta` die Differenz der Mittelwerte **B minus A**
je gemeinsamer PID. Ein fehlender Kanal zählt nicht als Null. Vergleiche
Aufnahmen unter ähnlichen Betriebsbedingungen. Geänderte Mittelwerte allein
belegen weder einen Defekt noch eine erfolgreiche Reparatur.

### Messkurven und eigene Grenzwerte

Öffne **„OBD-Grenzwerte prüfen“** oder `/obd check`. Gib die gewünschten
Bereiche ein, wähle anschließend die CSV und bestätige das Lesen. Im
Messbericht und im Vergleich erscheinen die Kurven automatisch.

Teste die [synthetische Drehzahlkurve](docs/examples/motor-trend.csv) im
Repository direkt im Terminal:

```sh
dgkn --obd-report docs/examples/motor-trend.csv --obd-limit 0C=800:900
```

```text
▂▃▃▃▃▄▄▃▃····▂▃▃▃█▃▂▂▁▁▂▂▃▃▃▃▃▂▂▂▂▂▂▃▂▂▂  Max · 780…960 rpm
▂▃▃▃▃▄▄▃▃····▂▃▃▃▃▃▂▂▁▁▂▂▃▃▃▃▃▂▂▂▂▂▂▃▂▂▂  Min
```

Der erste Wert außerhalb des Beispielbereichs liegt **20,1 Sekunden** nach
dem ersten gültigen Messpunkt des Kanals bei **960 U/min**. Vier Messpunkte
liegen unter 800, einer über 900. Das sind einzelne Messpunkte, keine Zeitdauern.
Die Grenzen gelten inklusive und sind frei gewählte Vergleichswerte ohne
Aussage zur Fahrsicherheit oder zu Herstellervorgaben.

- **Kurve** · Von links nach rechts siehst du bis zu 40 gleich lange Zeitfenster.
  Ein Punkt steht für ein leeres Fenster. Bei sichtbaren Unterschieden zeigt die
  obere Zeile die Maxima und die untere die Minima. Beim Vergleich teilen sich
  A und B pro PID die Werteskala. Die Zeitachse umfasst jeweils die eigene Aufnahme.
- **Datenqualität** · Der Bericht zählt ungültige Zeilen, fremde Quellen oder
  Kanäle und rückläufige Zeiten getrennt. Er zeigt auch den größten Abstand
  zwischen zwei Messpunkten und mehrfach vorkommende Zeitstempel je Kanal.
- **Mehrere Bereiche** · Im Chat etwa `0C=800:900 05=:100 42=12:`.
  In der Shell wiederholst du `--obd-limit` für jede PID. Eine leere Seite
  verwendet die jeweilige Grenze des kodierbaren Bereichs. Dezimalpunkt verwenden.
- **JSON** · `quality` enthält die Prüfzahlen und fehlende PIDs. Pro Kanal liefert
  `bins` Min/Max-Paare oder `null` für leere Fenster. Bei vorgegebenem Bereich
  enthält `check` die Zähler und `first_hit` den ersten abweichenden Wert mit
  Sekunden seit Kanalbeginn. Ohne Abweichung ist `first_hit` gleich `null`.

### Ohne Fahrzeug ausprobieren

Öffne DGKN im Ordner dieses Repositories und verwende die
[synthetische Beispielmessung](docs/examples/motor.csv).

```text
/connect obd docs/examples/motor.csv
/call summary
/call metric {"pid":"0C"}
/connect off
```

`summary` zeigt letzten Wert, Minimum, Maximum, Änderung seit der ersten
Messung und Anzahl pro Kanal. Eigene CSV-Dateien müssen im Projekt liegen,
UTF-8 und die Kopfzeile `utc,pid,value,unit,ecu` verwenden. Dezimalpunkt,
ISO-Zeitstempel mit Zeitzone, passende Einheit und Motorquelle `7E8` sind
erforderlich. Dateien ohne ECU-Spalte werden abgelehnt. Ungültige Zeilen,
unbekannte Kanäle und rückläufige Zeiten werden übersprungen.
Maximal 24 MB und 500.000 Datenzeilen.

### Passive Live-Werte

Nur im Stand mit einem für das Fahrzeug geprüften, auf Empfang beschränkten
Adapter nutzen. Prüfe anhand der Fahrzeugunterlagen, dass `7E8` tatsächlich
die Motorantwort ist. Eine CAN-ID allein identifiziert das Steuergerät nicht
zuverlässig. Das Programm kann den Betriebsmodus eines Adapters nicht prüfen.

1. Schreibe „Auto auslesen“ und danach „OBD Quellen“ oder nutze
   `/connect obd` und `/call sources`. Die Liste zeigt mögliche Schnittstellen.
   Der Anschluss allein löst keine Abfrage aus.
2. Wähle eine bereits eingerichtete Linux-SocketCAN-Schnittstelle mit
   `/connect obd can0` oder einen seriellen Empfänger mit
   `/connect obd serial-0123456789ab:38400`. Ersetze die Beispiel-ID durch
   die angezeigte ID. Erlaubt sind 9600, 38400 (Standard), 57600 und 115200 Baud.
3. „Motorwerte anzeigen“, „Drehzahl anzeigen“ oder „Motorcodes anzeigen“
   werten jeweils vier Sekunden aus. `/connect off` beendet die Auswahl.

Der Empfänger muss bereits Antworten liefern. Ein gewöhnlicher ELM327 im
Ruhezustand wird nicht initialisiert oder aktiv abgefragt. Am seriellen Port
erwartet DGKN zeilenweise ASCII-Hex mit Header und Längenbyte, etwa
`7E8 04 41 0C 0C 80 00 00 00`. Das Öffnen eines Ports kann Hardware zurücksetzen.
Niemals unbekannte Steuergeräte direkt an einen seriellen Port anschließen.

| Kanal | PID | Kanal | PID |
|---|---|---|---|
| Motorlast | `04` | Kühlmittel | `05` |
| Saugrohrdruck | `0B` | Drehzahl | `0C` |
| Geschwindigkeit | `0D` | Ansaugluft | `0F` |
| Luftmasse | `10` | ECU-Spannung | `42` |
| Umgebungstemperatur | `46` | Motoröltemperatur | `5C` |

`/call codes` zeigt ausschließlich empfangene Angaben zur Motorkontrollleuchte
und vollständige einzelne Antwortframes mit P0- oder P2-Codes (gespeichert,
ausstehend oder permanent). Mehrteilige Antworten, 29-Bit-IDs, VIN und
Herstellerdiagnose sind ausgeschlossen. Fehlende Werte oder Codes erlauben
keinen Rückschluss auf Fehlerfreiheit oder Fahrsicherheit. Keine Fahrzeugabnahme.
Die Sperren gelten für den Konnektor und den aktiven Gerätemodus. Andere Programme,
bereits laufende Jobs und eigenständige Hardware sind davon unabhängig.

## Fernseher und Elektronik

`/connect tv` und `/call list` zeigen freigegebene Home-Assistant-Mediaplayer
sowie bereits autorisierte Android-TV-Geräte mit ADB-Transport an.
DGKN sucht keine fremden Geräte im Netzwerk. Wähle genau ein Ziel aus der Liste.

```text
/connect tv media_player.wohnzimmer
/call status
/call volume_down
/call pause
/connect off
```

Im Chat funktionieren auch „Fernseher verbinden“, „Fernseher anzeigen“,
„Verbinde TV media_player.wohnzimmer“, „Fernseher leiser“ und „Fernseher Pause“.
Weitere Aktionen sind `play`, `stop`, `next`, `previous`, `volume_up`, `on` und
`off`. Mit `/connect tv adb-ID` (vollständige ID einsetzen) gibt es zusätzlich
`up`, `down`, `left`, `right`, `ok`, `back`, `home` und `mute`. ADB meldet den
Autorisierungsstatus. Einschalten funktioniert nur, wenn der Fernseher weiter
erreichbar ist. Geräte und Integrationen unterstützen unterschiedliche Befehle.

Für Home Assistant richte die [lokalen Zugangsdaten](#geräte-erkennen-und-steuern)
ein und liste jede erlaubte Entität einzeln in `DGKN_HA_ENTITIES` auf.
Gib nur ungefährliche Verbraucher frei. Keine sicherheitskritischen Geräte,
Fahrzeugfunktionen oder Automationen mit unklaren Folgewirkungen anbinden.

```text
/connect electronics
/call list
/connect electronics sensor.temperatur
/call status
/connect electronics light.schreibtisch
/call on
/call off
/connect off
```

Sensoren und Binärsensoren sind nur lesbar. Für Licht, Schalter, Lüfter und
`input_boolean` stehen Status, Ein und Aus bereit. Für eigene programmierbare
Boards wie ESP32 und Arduino gibt es separat [PlatformIO und den Hardware-Konnektor](#docker-ssh-datenbanken-browser-und-projektgeräte).
Anhand ihrer Bezeichnung erkannte Fahrzeugadapter werden von der Boardliste
ausgeschlossen. Generische USB-Brücken lassen sich nicht zuverlässig zuordnen.
Prüfe das Ziel vor jeder Programmierung.

## USB und ESP live erkennen

In vertrauten Arbeitsordnern prüft die Oberfläche alle zwei Sekunden lokal die seriellen
Ports und unter Windows und Linux zusätzlich USB-Geräte. `/ports` zeigt den letzten Stand.
`/ports off` schaltet die Erkennung dauerhaft aus, `/ports on` wieder ein. Sie funktioniert
auch ohne Vision und ohne Modellaufruf. Beim Anstecken erscheint eine Meldung im Terminal.
Ein Board kann sowohl als USB-Gerät als auch als serieller Port auftauchen.

- Espressif-VID `303A` weist auf Espressif-Hardware hin. Eine genaue Chipversion lässt
  sich daraus allein nicht bestimmen.
- Bei CP210x, CH340, CH9102 und FT232 ist nur der USB-Seriell-Adapter bekannt. Ohne
  passenden Treiber oder Datenkabel erscheint eventuell kein COM-Port.
- Die passive Erkennung öffnet keinen Port, flasht nichts und sendet keine Daten ans
  Modell. Für einen bestätigten Modellscan frage „Welche Geräte sind angeschlossen?“.
  Erst dieser Scan wertet auch die gespeicherten `/watch`-Regeln aus.

## Was kann mein Modell?

Ab 1.1.0 zeigt DGKN beim Start, beim Modellwechsel und mit `/caps` die Angaben aus
Ollamas `/api/show` und die Freigaben dieses Rechners. Beispiel für ein Coding-Modell
mit Tool-Calling ohne Vision:

```text
Native Werkzeuge aktiv
Geräte · mit Bestätigung
Bildschirm · gesperrt (Vision fehlt)
Kamerabild · gesperrt (Vision fehlt)
DGKNuse · Klick · gesperrt (Vision fehlt)
```

| Voraussetzung | Funktion |
|---|---|
| Keine Meldung von `tools` | Nur Chat. Auch als Text ausgegebene Werkzeugaufrufe lösen keine Aktionen aus. |
| `tools` | Werkzeuge für Code, Dateien, Shell und Geräte. Akkustand und Sensorwerte brauchen keine Bilderkennung. |
| `tools` + `vision` | Einzelbilder von Kamera oder Windows-Hauptbildschirm an ein lokales Modell senden. |
| Zusätzlich DGKNuse-Freigabe | Einzeln bestätigte Eingaben pro aktueller Windows-Aufnahme. Erweiterte Aktionen erfordern eine App-Freigabeliste. |
| `thinking` | Unterstützt den Denkmodus. Das gibt keine weiteren Werkzeuge frei. |

Die Modellangaben zeigen, welche Eingaben Ollama akzeptiert. Sie belegen keine zuverlässige
Maussteuerung. DGKN prüft häufige direkte Anfragen vor der ersten Modellanfrage, filtert
Werkzeuge und blockiert unzulässige Geräteaufrufe vor der Ausführung. Die Sprachprüfung
erkennt nur ausgewählte Formulierungen. Diese Grenzen gelten für die integrierten Werkzeuge.
Shell, Plugins und selbst gestartete Programme können eigene Hardwarezugriffe haben.

### Bildschirm, Kamera und Desktop

**DGKNuse 2.0** ist die Desktopsteuerung für Windows. Mit `/dgknuse` prüfst du die
Freigabe des aktuellen Modells. Bei `/dgknuse Öffne die Registerkarte Ansicht`
erhält es nach Bestätigung ein Bildschirmfoto und kann bis zu fünf Eingaben
vorschlagen. Ohne App-Liste stehen Linksklick und Navigationstasten bereit.
Jede Aktion erfordert ein eigenes Ja. Enter im Freigabedialog lehnt ab.
Nach jedem Schritt vergleicht DGKNuse die Bilder. Bei identischen Pixeln folgt nur
noch eine Modellbewertung. Sichtbare Änderungen allein belegen keinen Erfolg.

#### Erweiterte Windows-Steuerung

```powershell
python -m pip install -e ".[desktop]"
$env:DGKN_USE_APPS = "C:\Windows\System32\notepad.exe"
dgkn
```

Trage die tatsächlichen vollständigen EXE-Pfade der erlaubten Programme
mit Semikolon getrennt ein. Ein Launcher kann einen anderen Prozess öffnen.
Bei gesetzter Liste laufen Modellaktionen am Desktop über `/dgknuse Ziel`.
Dafür ist weiterhin `DGKN_COMPUTER_MODELS` erforderlich. Zusätzlich stehen
Scrollen, Ziehen im selben Fenster, Verschieben, Maximieren, Wiederherstellen,
Schließen und das Ersetzen von Text in einem fokussierten UI-Automation-Feld
zur Verfügung. Passwortfelder sind für die Texteingabe gesperrt.
Die Liste begrenzt das Eingabeziel. Auf Bildschirmfotos können weiterhin andere
Fenster sichtbar sein. Schließe vertrauliche Inhalte vor der Freigabe.

Für direkte Aktionen ohne Modell verwendest du `/desktop`. Bei Eingaben
zeigt DGKN vor der zweiten Bestätigung den Zielprozess an. Wechsle jeweils
innerhalb von drei Sekunden zum Ziel. Ein geändertes Bild kann die Aktion
abbrechen. Die manuellen Befehle senden keine Bildschirmfotos an ein Modell.

| Befehl | Aktion |
|---|---|
| `/desktop windows` · `/desktop inspect` | Fenster auflisten oder sichtbare UI-Automation-Elemente prüfen |
| `/desktop start C:\Windows\System32\notepad.exe` | Freigegebene Anwendung ohne Argumente starten |
| `/desktop move 100 80` · `/desktop maximize` · `/desktop restore` · `/desktop close` | Fensterposition in Pixeln oder Fensterzustand ändern |
| `/desktop text Beispiel` · `/desktop key tab` | Textfeld ersetzen oder eine Navigationstaste senden |
| `/desktop copy Beispiel` | Zwischenablage überschreiben. Windows-Verlauf und Synchronisierung beachten |
| `/desktop scroll -2` · `/desktop click 300 500` · `/desktop drag 100 200 300 400` | Mausrad, Klick oder Ziehen. Bildschirmkoordinaten für Klick und Ziehen reichen von 0 bis 999 |

Ein sichtbarer Unterschied ist kein Beweis für einen erfolgreichen Vorgang.
Schließen kann ungesicherte Arbeit betreffen. Dialoge selbst prüfen. Die
Freigabeliste ist auf DGKNuse beschränkt. Shell und selbst gestartete Programme
haben eigene Berechtigungen.

Für die Kamera im Projektordner optional `python -m pip install -e ".[vision]"` ausführen.
„Was zeigt die Kamera?“ fordert ein Bild von Kamera 0 an. „Was siehst du auf meinem
Bildschirm?“ erfasst den Hauptbildschirm. Bestätige erst, wenn keine privaten Inhalte
sichtbar sind. Für das Zielfenster bleiben nach Bestätigung drei Sekunden zum Wechseln.
Das Bild geht einmal an die nächste Modellanfrage. DGKN speichert die Bilddaten nicht im
Chat oder Audit-Log. Die Antwort kann Bildinhalte enthalten. Verwende einen rein lokalen
Ollama-Dienst ohne Weiterleitung. DGKN sperrt externe Hosts und erkannte Cloud-Modelle.

**DGKNuse und Desktop-Klicks sind experimentell und standardmäßig aus.** Nur für ein Modell mit
nachgewiesener visueller Zielerkennung aktivieren. Exakten Modellnamen aus `/models`
eintragen, mehrere Namen mit Komma trennen.

```powershell
$env:DGKN_COMPUTER_MODELS = "dein-getestetes-modell:tag"
dgkn
```

Beispiel „Klicke auf die Registerkarte Ansicht“. Prüfe die Zielkoordinaten (0 bis 999 je
Achse, Ursprung oben links) und wechsle nach jeder Bestätigung wieder zum Ziel.
Bei geänderter Umgebung des Klickpunkts, abweichender Auflösung oder nach 90 Sekunden
bricht DGKN ab. Ein gleich aussehendes Ziel kann trotzdem falsch sein. Nur an unkritischen
Fenstern testen. Nach der Aktion erhält das Modell ein frisches Bild zum Vergleich. Bei
geändertem Fokus oder gedrückten Zusatztasten fällt die Aktion aus. Erlaubt sind
Tab, Escape, Pfeiltasten, Bild auf/ab, Enter und Leertaste. Auch Enter kann Dialoge
bestätigen. Jede Eingabe braucht eine eigene Freigabe. Mit `DGKN_ALL_SCREENS=1`
erfasst du ausdrücklich den gesamten virtuellen Windows-Desktop.

## Installation

Voraussetzungen: **Windows 10/11**, **Python 3.10+** und **[Ollama](https://ollama.com/download)**.

### 1. Ollama installieren und ein Modell laden

```powershell
winget install Ollama.Ollama
ollama pull qwen2.5-coder:7b
```

Für Agentenaufgaben ein Modell mit nativem Tool-Calling wählen. Mit `/caps` die Freigaben prüfen.

### 2. dgkn Code installieren

```powershell
git clone https://github.com/dogenc/dgkn-code-local.git
cd dgkn-code-local
python -m pip install -e .
```

Die Abhängigkeiten (`bleak`, `cryptography`, `mcp`, `textual`, `httpx`, `textual-image`, `pillow`, `pyserial`, `Send2Trash`) werden automatisch mitinstalliert.

### Bestehende Installation aktualisieren

Schließe DGKN und öffne das Terminal im geklonten Ordner `dgkn-code-local`.
Verwende dieselbe Python-Umgebung wie bei der Installation. Prüfe mit
`git remote get-url origin`, dass das Ziel `dogenc/dgkn-code-local` ist.

```powershell
git switch main
git pull --ff-only origin main
python -m pip install -e .
dgkn --version
```

Die Versionsabfrage zeigt `dgkn Code v3.0.0`.

## Start

```powershell
dgkn                 # im aktuellen Ordner
dgkn C:\pfad\projekt # in einem bestimmten Ordner
dgkn -m qwen         # Modell per Teilname wählen
dgkn --no-intro      # Matrix-Intro beim Start überspringen
```

Am besten in **Windows Terminal** (Truecolor, Unicode).

## Agentenarbeit mit drei Modellplätzen

Öffne **F1 → Agentenarbeit starten** oder gib den Auftrag direkt ein.

```text
/agents src/parser.py Behebe den Absturz bei leeren Zeilen.
```

Wähle nacheinander mit Pfeiltasten und Enter die Modelle für **Planung**,
**Programmierung** und **Prüfung** aus. Du kannst dieselbe Auswahl dreimal treffen.
Esc bricht die Auswahl ab. Vor der dritten Bestätigung startet kein Auftrag.
Die Modelle arbeiten nacheinander, damit der Programmierer den Plan und der Prüfer
den tatsächlichen Diff erhält. Alle drei laufen über lokales Ollama ohne Shellzugriff.

Mit `F5` siehst du Plan, Diff und Kritik. Teste den Entwurf mit `/try ID Befehl`
und übernimm ihn bei Bedarf mit `/apply ID`. Das funktioniert für eine vorhandene
Textdatei mit denselben Grenzen wie `/draft`. Die Prüfung ersetzt keinen Testlauf.
Die früheren Analysebefehle wie `/team` und `/brief` behalten ihren eigenen Lesemodus.

### Automatische Modellwahl

`/auto on` aktiviert für diese Sitzung die automatische Auswahl bei normalen
Aufträgen und `/plan`. DGKN prüft die lokal angebotenen Fähigkeiten und das
Kontextlimit. Für Code bevorzugt es Tool-Modelle mit Code-Spezialisierung im Namen,
für Planung Modelle mit Thinking und für Kamera oder Bildschirm Modelle mit
Vision und Tool Calling. Messwerte aus [Modelltests](#modellwahl-mit-messwerten), Speicherbedarf und belegte Fehler ergänzen diese Heuristik.
`/auto off` beendet die Automatik. Die Auswahl der drei Agentenrollen bleibt manuell.
Ein Wechsel des Hauptmodells wirkt wie `/model` und aktualisiert das zuletzt genutzte Modell.

`/image "bilder/ansicht.png" Wo überlappt der Text?` sendet ein PNG oder JPEG
aus dem Projekt bis 8 MiB an ein lokales Vision-Modell. Dieser Einzelaufruf
benötigt kein Tool Calling. Das Bild landet nicht im Gesprächsverlauf.
Ohne Automatik muss das gewählte Modell Vision unterstützen.

## Lokales Projektwissen

| Eingabe | Wirkung |
|---|---|
| `/index` | Privaten Volltextindex erneuern und gelöschte Dateien entfernen |
| `/find parse_invoice` | Bis zu drei passende Codeabschnitte mit Pfad und Zeile anzeigen |
| `/index on` | Index erneuern und passende Auszüge bei normalen lokalen Aufträgen ergänzen |
| `/index off` | Automatische Auszüge und automatische Fehlernotizen deaktivieren |
| `/learn ImportError beim Start \| Virtuelle Umgebung prüfen` | Eigene Lösung festhalten |
| `/recall ImportError` | Passende frühere Lösungen anzeigen |
| `/index clear` | Index und Fehlernotizen dieses Projekts nach Freigabe löschen |

Die SQLite-FTS5-Suche verarbeitet maximal 4.000 Quelldateien, Manifeste und
Dokumente mit zusammen 32 MiB. Sie überspringt versteckte und geschützte Pfade,
Links und Dateien über 256 KiB. Bei der Suche werden geänderte Dateien bis zum
nächsten Indexlauf ausgeblendet. Für neue Treffer erneut `/index` ausführen.
Bei aktiver Automatik merkt DGKN sich erkannte Fehler- und Testnamen mit
geänderten Pfaden, wenn derselbe Testbefehl nach einer Änderung erfolgreich ist.
Das ist ein Hinweis auf frühere Arbeit. Beschreibe die konkrete Lösung mit `/learn`.

Der Index enthält Quelltext im Klartext unter `~/.dgkn/knowledge/`, getrennt nach
Projektpfad. Auch reguläre Quelltexte können Geheimnisse enthalten. Automatisch
verwendete Auszüge werden Teil der privaten Sitzung. `/clear` löscht den Chat,
`/index clear` den separaten Wissensspeicher. Die automatischen Modi starten
beim Sitzungs- oder Ordnerwechsel wieder ausgeschaltet.

## Konnektoren und MCP

`/connect` listet Anbieter, die aktive Verbindung und konfigurierte MCP-Server.
Pro Sitzung ist ein Ziel gleichzeitig ausgewählt. `/connect off` trennt es.
Beim Ordner- oder Sitzungswechsel wird die Auswahl verworfen.
Für GitHub, GitLab und MCP prüft DGKN beim Verbinden den tatsächlichen Zugriff.
Andere Dienste werden beim ersten Aufruf angesprochen.

```text
/connect github
/call issues
/call issue {"number":42}
/connect sqlite data/demo.db
/call tables
/call columns {"table":"tasks"}
/call sample {"table":"tasks","limit":3}
/connect off
```

Bei einer aktiven Verbindung kann ein lokales Modell mit nativem Tool Calling
das Werkzeug `connector_call` nutzen. Beispiel nach der Verbindung mit GitHub
ist „Lies Issue 42 und fasse die Akzeptanzkriterien zusammen“. Mit `/call`
funktionieren die Werkzeuge auch ohne Modell. Vor jedem Aufruf zeigt DGKN
das Ziel und die Argumente. **J** gibt genau diesen Aufruf frei. Enter lehnt
auch bei YOLO ab. Bei Modellaufrufen gelangen Argumente und Ergebnisse in
den privaten Sitzungsverlauf. Direkte `/call`-Eingaben überspringen den
DGKN-Eingabeverlauf. Verwende keine Passwörter als Argumente.

### Verbindungen direkt im Chat

In einem vertrauten Projekt erkennt DGKN diese Sätze lokal, auch wenn gerade
kein Modell geladen ist. Mit `/nl aus` schaltest du die Satzerkennung aus.
Die Slash-Befehle funktionieren weiterhin.

| Deine Eingabe | Was passiert |
|---|---|
| „Welche Modelle können GitHub verbinden?“ | `/connect models` zeigt die installierten Modelle, Ausschlussgründe und eine Auswahl geeigneter Modelle. Esc behält das aktuelle Modell. |
| „Teste mein Modell“ | `/connect test` prüft einen nativen Testaufruf ohne Projekt, Kontodaten oder Ausführung eines Werkzeugs. |
| „Ich möchte mich bei GitHub anmelden“ | `/login github` öffnet nach Freigabe den offiziellen Anmeldedialog von `gh`. Für GitLab gibt es `/login gitlab`. |
| „Ich will GitHub verbinden“ | `/connect github` zeigt das Projekt aus `origin` und prüft nach Freigabe den Lesezugriff. |
| „Zeig mir GitHub Issue 42“ | Prüfe `/github issue 42` und drücke Enter. F5 öffnet die Ergebnisse. |
| „Erstelle einen GitHub-Branch feature/login“ | Zeigt vor dem lokalen Branchwechsel die Git-Aktion zur Freigabe. |
| „GitHub Commit Login testen“, „Pushe auf GitHub“, „GitHub PR nach main Login testen“ | Übernimm jeweils den vorgeschlagenen Befehl mit Enter und prüfe die separate Freigabe. |
| „SSH verbinden“ oder „Verbinde mich per SSH mit mein-pi“ | Fragt bei Bedarf nach Benutzer@Host:Port oder Alias und wählt ihn nach Freigabe aus. |
| „Zeig mir den SSH-Status“, „SSH Speicher“, „SSH Dienste“ | Fragt nach Freigabe das aktive SSH-Ziel ab. |
| „Verbindung trennen“ | `/connect off` entfernt die Auswahl. Die Anmeldung beim Anbieter bleibt bestehen. |

**Welches Modell passt?** GitHub und SSH verwenden dieselbe Werkzeugschnittstelle.
Die Anmeldung übernimmt die CLI. Für Modellaufrufe braucht DGKN ein lokales
Ollama auf Loopback und ein lokales Modell, das `tools` meldet. Bei ungeeigneter
Modellwahl bietet DGKN nach dem Verbinden passende Alternativen an. Bei aktiver
Verbindung berücksichtigt auch `/auto` nur passende Modelle. Bis zur Auswahl
bleiben `/call` und die direkten Befehle verfügbar. Für normalen Chat mit einem
ungeeigneten Modell zuerst `/connect off` eingeben.

Der optionale Test fordert vom aktiven Modell genau einen strukturierten Aufruf
mit festem Argument an. Eine Textantwort reicht nicht. Bei ungültiger Antwort
sperrt DGKN das Modell für Konnektoren bis zu einem erfolgreichen Wiederholungstest
oder Neustart. Der Test belegt weder Kontorechte noch die Zuverlässigkeit bei anderen Aufgaben.

### Verschlüsselte Verbindungsprofile

Nach der Auswahl eines Ziels kannst du es projektbezogen sichern.

| Chat | Befehl |
|---|---|
| „Speichere Verbindung als arbeit“ | `/vault save arbeit` |
| „Zeige meine Profile“ | `/vault list` |
| „Öffne Profil arbeit“ | `/vault open arbeit` |
| „Lösche Profil arbeit“ | `/vault delete arbeit` |

Wähle einen neutralen Profilnamen und eine lange, einzigartige Passphrase
(mindestens 16 Zeichen). Gib sie ausschließlich im maskierten Dialog ein.
DGKN fragt beim Speichern zweimal und beim Öffnen erneut. **Ohne Passphrase
gibt es keine Wiederherstellung.** Bestehende Profile werden nicht überschrieben.
Beim Öffnen prüft DGKN die Konfiguration und verlangt erneut die Freigabe.
Ein abweichendes GitHub-Repository oder geänderter MCP-Startbefehl stoppt den Vorgang.

- Unter `~/.dgkn/vault/` liegen einzelne authentifiziert verschlüsselte Profile
  (AES-256-GCM, zufälliger 96-Bit-Nonce, scrypt mit N=131072, r=8, p=1,
  zufälligem 128-Bit-Salt und rund 128 MiB Arbeitsspeicher). Projektpfad und
  Profilname sind kryptografisch gebunden. Verschieben oder Umbenennen
  erfordert ein neues Profil. Profilnamen sind als Dateinamen sichtbar.
- Das Profil enthält die Zielauswahl und einen Prüfwert der Konfiguration.
  Tokens, SSH-Schlüssel und Passphrasen gehören nicht ins Profil. Bei SSH
  bleibt der Alias an deine aktuelle OpenSSH-Konfiguration gebunden. Prüfe
  Änderungen dort und verifiziere den Hostschlüssel vor dem ersten Zugriff.
  Der Agent nutzt Public-Key-Anmeldung und deaktiviert die Wiederverwendung
  vorhandener SSH-Steuerverbindungen, lokale Befehle und Portweiterleitungen.
- Nutze für Anbieter-CLIs einen funktionierenden Betriebssystem-Schlüsselbund.
  Manche CLIs können ohne ihn Tokens im Klartext ablegen. Prüfe die gewählte
  Ablage vor der Anmeldung. Die SSH-Schlüssel verwaltet OpenSSH.
- Der Tresor schützt die gespeicherten Profile. Terminalausgaben, Chatverlauf,
  Anbieter-Konfigurationen und der laufende Prozess haben eigene Schutzgrenzen.
  DGKN blockiert typische Token-, Passwort- und Schlüsselmuster bei der
  Chat-Eingabe vor dem Verlauf und Modellaufruf. Der Filter erkennt nicht jedes
  Geheimnis. Gib deshalb keine Zugangsdaten im Chat ein.

### Eigene MCP-Server

DGKN nutzt das offizielle Python-SDK für lokale **stdio**-Server. Erstelle
`~/.dgkn/mcp.json` im Benutzerprofil. Die Konfiguration im Projekt wird ignoriert.
Ein Beispiel für einen bereits installierten Zeitserver unter Windows steht hier.

```json
{
  "mcpServers": {
    "zeit": {
      "command": "C:\\Tools\\mcp-server-time.exe",
      "args": [],
      "tools": ["get_current_time"],
      "envNames": []
    }
  }
}
```

Passe den absoluten Programmpfad an. Unter Linux kann er beispielsweise
`/home/me/.local/bin/mcp-server-time` lauten. Starte `/connect mcp zeit` und dann
`/call get_current_time {"timezone":"Europe/Berlin"}`. Gib 1 bis 12 Werkzeugnamen
frei. Über `envNames` kannst du zusätzlich zu den SDK-Standardvariablen gezielt
benötigte Umgebungsvariablen durchreichen. Schreibe keine Tokens in `args`.
Der Server startet beim Verbinden und für jeden Aufruf neu. Er läuft mit deinen
Benutzerrechten und kann selbst Daten versenden. Verwende nur geprüfte Programme.
DGKN unterstützt hier Werkzeugaufrufe und Textausgaben, keine dauerhaften
Sitzungen oder HTTP-MCP-Endpunkte. SQLite verwendet den mitgelieferten
MCP-Server. Er öffnet eine vorhandene Projektdatei lesend und bietet
Tabellen, Spalten und Stichproben bis 20 Zeilen an.

### Eigenen Server oder Raspberry Pi per SSH verbinden

Starte DGKN auf einem Rechner, von dem aus der SSH-Port des Servers erreichbar
ist, zum Beispiel im Heimnetz oder per VPN. Auf dem Server muss ein SSH-Dienst
laufen. Die Beispiele verwenden eine fiktive lokale Adresse. Ersetze Benutzer,
IP und Port durch deine Werte.

**Selbst im Server-Terminal arbeiten** geht auch ohne KI-Modell. Schreibe
„Öffne SSH-Terminal für pi@192.168.1.12:2222“ oder gib
`/ssh pi@192.168.1.12:2222` ein. Nach deiner Freigabe übergibt DGKN das Terminal
an OpenSSH. Bei der ersten Verbindung den angezeigten SHA256-Fingerabdruck
über eine unabhängige Quelle vergleichen. Auf einem Linux-Server kannst du
z. B. direkt an der Konsole für einen ED25519-Hostschlüssel
`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` ausführen.
Bei Abweichungen abbrechen und die Ursache prüfen.

Falls der Server Passwortanmeldung zulässt, gib dein Passwort nur bei der
OpenSSH-Abfrage ein. Im Terminal führst du Befehle selbst aus, ohne weitere
DGKN-Freigaben. DGKN übergibt diese Sitzung keinem Modell. Mit `exit` kommst
du zurück. `/ssh` ohne Argument verwendet das aktive SSH-Ziel oder fragt danach.

**Den Agenten einzelne Aufgaben erledigen lassen** setzt einen auf dem Server
zugelassenen SSH-Schlüssel voraus. Lade passphrasegeschützte Schlüssel vorab
in deinen lokalen SSH-Agenten. Beispiel für den Chat:

```text
Verbinde mich per SSH mit 192.168.1.12 als pi auf Port 2222
Zeig mir den SSH-Status
SSH Speicher
Speichere Verbindung als heimserver
```

Der erste Satz entspricht `/connect ssh pi@192.168.1.12:2222`. DGKN prüft nach
Freigabe die Anmeldung mit dem Unix-Befehl `true`. Jeder weitere Zugriff baut
eine eigene SSH-Verbindung auf und erfordert eine Freigabe. Mit „Öffne Profil
heimserver“ kannst du die Zielauswahl später erneut laden. Das Profil enthält
keine SSH-Anmeldedaten. Eine interaktive Passwortanmeldung gilt nur für die
jeweilige Terminalsitzung.

IPv6-Adressen stehen in eckigen Klammern, z. B. `pi@[fd00::12]:2222`. Direkte Ziele
mit IP, Benutzer oder Port verwenden OpenSSH ohne lokale SSH-Konfigurationsdateien.
Ohne Port gilt 22, ohne Benutzer der lokale Benutzername. Für eigene Schlüsselpfade
oder Sprungserver nutze einen vertrauenswürdigen Alias wie `/connect ssh mein-pi`.
Hier greift deine OpenSSH-Konfiguration. Der erste Werkzeugaufruf prüft den
Zugriff und verlangt einen bekannten Hostschlüssel. Bei Bedarf vorher mit
`/ssh mein-pi` interaktiv prüfen.

### Docker, SSH, Datenbanken, Browser und Projektgeräte

Für PostgreSQL, MySQL und den Browser installiere die Dienst-Erweiterungen.
Die übrigen Konnektoren verwenden die angegebenen lokalen Programme oder HTTPS.

```powershell
python -m pip install -e ".[services]"
python -m playwright install chromium
```

| Verbindung | Beispiele nach der Auswahl |
|---|---|
| `/connect docker` | `/call containers`, `/call logs {"container":"api"}`, `/call restart {"container":"api"}`, `/call compose_status` |
| `/connect ssh mein-pi` | `/call status`, `/call disk`, `/call services`, `/call service {"unit":"myapp.service"}`, `/call restart {"unit":"myapp.service"}` |
| `/connect postgres` · `/connect mysql` | `/call tables`, `/call columns {"table":"orders"}`, `/call sample {"table":"orders","limit":5}` |
| `/connect browser http://localhost:3000` | `/call inspect {"width":390}`, `/call click {"selector":"#menu"}`, `/call fill {"selector":"#search","text":"Beispiel"}` |
| `/connect hardware` | `/call boards`, `/call bind {"device":"serial-…"}`, `/call monitor {"baud":115200}`, `/call build`, `/call upload` |

- Docker braucht die Docker-CLI und Zugriff auf den verwendeten Docker-Kontext.
  `start`, `stop`, `restart`, `compose_up` und `compose_stop` ändern laufende Dienste.
  Compose verwendet das aktuelle Projekt und kann Projektcode starten.
- SSH-Werkzeuge verwenden OpenSSH mit bekanntem Hostschlüssel und Schlüsselanmeldung.
  Dienstaktionen setzen systemd und passende Benutzerrechte voraus.
  Das separate Terminal `/ssh` unterstützt auch Passwortanmeldung.
- PostgreSQL verwendet `DGKN_POSTGRES_DSN`, MySQL `DGKN_MYSQL_JSON` mit
  `host`, `user`, `password`, `database` und optional `port` und `ssl`.
  Verwende Lesekonten. Die Abfragen nutzen schreibgeschützte Transaktionen,
  zeigen bis zu 100 Tabellen und unterstützen kein frei eingegebenes SQL.
- Der Browser prüft eigene lokale HTTP- oder HTTPS-Seiten. Jede Aktion öffnet
  die Startadresse in einer frischen Chromium-Sitzung und liefert DOM-Text,
  JavaScript-Fehler und Hinweise auf horizontalen Überlauf. Es findet kein
  pixelgenauer Bildvergleich statt. Klicks können echte Änderungen auslösen.
  `DGKN_CHROMIUM` kann einen absoluten Pfad zu einem vorhandenen Chromium angeben.
- Für ESP32 und Arduino kopiere die vollständige Geräte-ID aus `boards`.
  Die Zuordnung wird privat pro Projekt gespeichert. Der Monitor liest höchstens
  drei Sekunden. Das Öffnen des Ports kann Boards zurücksetzen. Build und Upload
  brauchen die PlatformIO-CLI `pio` und eine passende `platformio.ini`.
  Der Upload überschreibt die Firmware des ausgewählten Geräts.

### Slack, Discord und Jira

Hinterlege Zugangsdaten außerhalb der CLI in der Umgebung des Prozesses.
Verwende ein Konto oder einen Bot mit den benötigten Leserechten.

| Verbindung | Zugang und Beispiele |
|---|---|
| `/connect slack` | `DGKN_SLACK_TOKEN` · `/call channels` · `/call messages {"channel":"C123"}` |
| `/connect discord` | `DGKN_DISCORD_TOKEN` als Bot-Token · `/call channels {"guild":"123"}` · `/call messages {"channel":"456"}` |
| `/connect jira team.atlassian.net` | `DGKN_JIRA_EMAIL` und `DGKN_JIRA_TOKEN` · `/call issues {"project":"APP"}` · `/call issue {"key":"APP-42"}` |

Die Abrufe lesen jeweils einen Ausschnitt. Die Chat-Konnektoren versenden
keine Nachrichten. Die Anbieter erhalten die jeweilige API-Anfrage.

## GitHub und GitLab verbinden

Die interaktive CLI kann über [GitHub CLI](https://cli.github.com/) oder
[GitLab CLI](https://gitlab.com/gitlab-org/cli) Projektdaten lesen. Installiere nur
die benötigte CLI und melde dich einmal in einem separaten Terminal an.
Wenn du bereits angemeldet bist, überspringe diesen Schritt.

```powershell
dgkn --login github
dgkn --login gitlab
```

Starte `dgkn` im vertrauten Git-Projekt. `/connect` zeigt das erkannte Projekt
und prüft lokal, ob `gh` und `glab` verfügbar sind. Der Kontotest `/github me`
oder `/gitlab me` fragt den Benutzernamen online ab. Die Anmeldung verwaltet die
jeweilige CLI. Gib keine Tokens oder Passwörter in den DGKN-Chat ein.

| GitHub | GitLab | Inhalt |
|---|---|---|
| `/github issues` | `/gitlab issues` | Offene Issues |
| `/github issue 42` | `/gitlab issue 42` | Titel, Status und Beschreibung |
| `/github prs` | `/gitlab mrs` | Offene Pull Requests oder Merge Requests |
| `/github pr 7` | `/gitlab mr 7` | Beschreibung, Quell- und Zielbranch |
| `/github files 7` | – | Betroffene Dateien mit Anzahl hinzugefügter und entfernter Zeilen |
| `/github runs` | `/gitlab pipelines` | Letzte CI-Läufe mit Status |

Jeder Abruf läuft als Hintergrundjob. Mit `F5` oder `/logs ID` liest du das Ergebnis.
Die Listen zeigen einen Ausschnitt der ersten Seite mit bis zu 15 Einträgen, bei
Dateien bis zu 30 und bei CI-Läufen bis zu 10. Das Zeitlimit beträgt 30 Sekunden,
die maximale API-Antwortgröße 2 MiB. Lange Beschreibungen werden gekürzt.

### Vom Issue zum lokalen Arbeitsplan

```text
/github issue 42
/logs 1
/brief 1 Welche Akzeptanzkriterien und Regressionstests ergeben sich daraus?
/logs 2
```

Ersetze die Jobnummern durch die Werte aus `/jobs`. Warte den jeweiligen Job ab.
`/brief` zeigt dir den ausgewählten Auszug. Erst `J` übergibt ihn an die drei
lokalen Analyse-Rollen ohne Werkzeuge. `Enter` bricht auch bei YOLO ab.
Du kannst dafür jeden erfolgreich abgeschlossenen Job mit Ausgabe nutzen.
Das Team erhält den Auszug und deinen Auftrag. Es liest dabei keine weiteren
Projektdateien. Für eine anschließende Umsetzung kannst du die Einschätzung per
`/handoff 2 Prüfe den Plan am aktuellen Code und ergänze die Tests.` an den
Hauptagenten weitergeben. Prüfe die Vorschau, da dieser Werkzeuge nutzen kann.

**Projektgrenze und Datenschutz.** Die Konnektoren unterstützen github.com und
gitlab.com. Sie verwenden ausschließlich die im Projekt hinterlegte, eindeutige
`origin`-URL mit HTTPS oder Git-SSH. Andere Hosts, eingebettete Zugangsdaten und
freie API-Pfade werden abgelehnt. Die oben beschriebenen Leseaktionen nutzen feste GET-Abfragen.
Sie senden keine Chatnachrichten oder Arbeitsdateien an den Anbieter und führen
keine Pushes oder Kommentare aus. Der Anbieter erhält die angeforderte Ressource
und die Anmeldung der jeweiligen CLI. Abgerufene Texte können vertrauliche oder
irreführende Inhalte enthalten. Sie bleiben zunächst im Jobprotokoll der Sitzung.
Eine bestätigte Übergabe per `/handoff` wird Teil des gespeicherten Gesprächs.

### Branch, Commit, Push und Pull Request

Diese vier manuellen Befehle erfordern **jeweils eine eigene Freigabe mit J**.
Der Agent erhält darüber keinen GitHub-Schreibzugriff. Starte DGKN im Git-Stamm.

```text
/github branch feature/csv
/github commit CSV-Import mit leeren Zeilen absichern
/github push
/github pr-create main CSV-Import mit leeren Zeilen absichern
```

Wechsle zuerst auf den neuen Branch, bearbeite Dateien und merke die gewünschten
Änderungen vor dem Commit mit `git add` vor. DGKN prüft den vorgemerkten Diff.
`push` veröffentlicht den angezeigten Commit auf dem gleichnamigen Branch ohne
Force. Der PR benötigt einen bereits gepushten Branch. DGKN verwendet den
Titel auch als Beschreibung. Bei abweichendem Push-Ziel oder geändertem Stand
seit der Vorschau bricht die Aktion ab. Git-Hooks können lokal Code ausführen.
Für Git-Push ist eine funktionierende Git-Anmeldung erforderlich.

## Agententeam, Jobs und Checkpoints

### Drei Perspektiven auf eine Aufgabe

In der interaktiven Oberfläche kannst du ein Team im Hintergrund starten und während der
Analyse weiterarbeiten. Das folgende Beispiel setzt vorgemerkte Git-Änderungen voraus.

```text
/team-review Prüft den neuen CSV-Import auf Datenverlust und fehlende Tests.
/jobs
/logs 1
/handoff 1 Prüfe die Befunde am aktuellen Code und ergänze die fehlenden Tests.
```

Ersetze `1` durch die angezeigte Job-ID. Mit `F5` öffnest du den neuesten Job.
`/team-review` übergibt den vorgemerkten Git-Diff. Für die Planung neuer Funktionen
verwendet `/team <Ziel>` stattdessen die [Projektübersicht](#projekt-verstehen-und-änderungen-planen)
mit Pfaden und Symbolen. Sie enthält keine vollständigen Dateiinhalte.

**Architektur**, **Fehlersuche** und **Tests** erhalten jeweils dieselbe Eingabe mit
eigenem Auftrag. DGKN sendet drei unabhängige Anfragen an das ausgewählte lokale
Ollama-Modell. Ob sie gleichzeitig berechnet werden, hängt von Ollama und dem verfügbaren
Speicher ab. Eine weitere Anfrage fasst die Berichte zusammen und benennt Widersprüche.
Bei zu wenig Kontext kann diese Zusammenfassung auf gekürzten Berichten beruhen.
Die Einzelberichte bleiben in der Ausgabe. Fällt eine Rolle aus, kennzeichnet DGKN
das Teilergebnis. Scheitern alle drei, meldet der Job einen Fehler.

Auch direkt aus PowerShell kannst du gezielt Quelltext zur Analyse übergeben.

```powershell
dgkn --team "Wo kann der Import fehlschlagen?" -f src/import.py -f tests/test_import.py
dgkn --team "Prüft die Änderungen vor dem Commit" --staged --json
```

`-f` ersetzt beim Team die Projektübersicht durch die angegebenen Dateien.
`--staged` verwendet den Git-Index-Diff und lässt sich mit `-f` kombinieren.
Die JSON-Ausgabe enthält die Einzelberichte unter `agents`, die gemeinsame Antwort
unter `answer` und das Feld `partial`. Prüfe dieses Feld in Skripten auch bei Exitcode 0.
Die Teammitglieder arbeiten im Lesemodus ohne Werkzeugzugriff.

### Entwürfe testen und übernehmen

Du kannst eine Änderung ausprobieren, während die Originaldatei unverändert bleibt.
Das Beispiel beginnt mit einer leeren Jobliste. Warte vor dem nächsten Schritt jeweils
auf das Ergebnis und verwende die IDs aus `/jobs`.

```text
/draft src/import.py Überspringe leere CSV-Zeilen und erhalte die Zeilennummern.
/logs 1
/refine 1 Behandle auch Zeilen, die nur Leerzeichen enthalten.
/audit 2 Prüft besonders die Zeilennummern in den Fehlermeldungen.
/try 2 python -m pytest -q tests/test_import.py
/apply 2
```

- **Entwerfen.** `/draft` sendet eine vorhandene UTF-8-Projektdatei und dein Ziel an
  das lokale Modell. Setze Pfade mit Leerzeichen in doppelte Anführungszeichen.
  Das Modell braucht kein Tool Calling. Es muss eindeutige Textersetzungen als JSON
  liefern. DGKN verwirft mehrdeutige oder überlappende Treffer. Python- und JSON-Dateien
  durchlaufen zusätzlich eine Syntaxprüfung. Für andere Formate siehst du einen Textvergleich.
- **Vergleichen.** `/refine` erzeugt eine weitere Variante. Beide Diffs beziehen sich
  auf dasselbe Original. Wechsle mit `F5` und den Pfeiltasten zwischen den Jobs.
  `/audit ID [Fokus]` gibt dem lokalen Dreierteam den ausgewählten Diff zur Prüfung.
  Review und Testlauf haben jeweils eigene Job-IDs. Verwende für `/apply` die ID des Entwurfs.
- **Testen.** `/try` startet deinen Befehl in einer temporären Kopie des aktuellen
  Projekts mit der gewählten Variante. Nach dem Lauf wird die Kopie entfernt.
  Punktdateien und -ordner, erkannte sensible Pfade, Links sowie typische Build- und
  Abhängigkeitsordner wie `node_modules` und `.venv` fehlen dort. Grenze der Kopie
  sind 128 MiB und 10.000 Einträge. Prüfe den Exitcode und die Ausgabe im Jobfenster.
- **Übernehmen.** `/apply` zeigt den Diff und prüft vor dem Schreiben erneut den
  Dateiinhalt. Bei zwischenzeitlichen Änderungen bricht DGKN ab. Mit `/undo`
  kannst du die Übernahme zurücknehmen. Review und Testlauf sind optional.

**Die Kopie ist keine Sandbox.** Ein Test kann vorgeschlagenen Code ausführen und
mit deinen Benutzerrechten auf das Original, andere Dateien, Geräte und das Netzwerk
zugreifen. Prüfe den Diff und den Befehl. Sowohl `/try` als auch `/apply` erfordern
auch bei YOLO eine ausdrückliche Bestätigung mit `J`. `Enter` bricht ab.

Entwürfe bleiben im Speicher, solange der zugehörige Job vorhanden ist. Pro Einzelentwurf
gilt eine Datei bis 256 KiB, maximal 20 Ersetzungen und ein Diff bis 16.000 Zeichen.
Der verfügbare Modellkontext kann die Eingabe weiter begrenzen.

### Änderungen über mehrere Dateien

Mit `/patch` lässt du das lokale Modell zusammengehörige Änderungen in einem
Auftrag entwerfen. So kann es zum Beispiel eine Schnittstelle und deren Aufrufer
gemeinsam aktualisieren. Trenne die Pfade mit Leerzeichen und den Auftrag mit
` -- `. Setze Pfade mit Leerzeichen in doppelte Anführungszeichen.

```text
/patch src/parser.py src/cli.py tests/test_parser.py -- Ergänze einen optionalen CSV-Trenner und teste das Standardverhalten.
/logs 1
/audit 1 Prüft, ob der bisherige Aufruf weiter funktioniert.
/try 1 python -m pytest -q
/apply 1
```

Ersetze `1` durch die Paket-ID aus `/jobs`. Warte vor dem Übernehmen auf Review
und Testausgabe. Beide haben eigene Job-IDs. Alternativ bündelt `/bundle 3,5`
zwei offene Einzelentwürfe für unterschiedliche Dateien ohne weitere Modellanfrage.

- **Umfang.** Ein Paket enthält zwei bis fünf vorhandene UTF-8-Dateien. Die Grenzen
  für Einzelentwürfe gelten je Datei, der gemeinsame Diff darf höchstens 32.000 Zeichen
  umfassen. Für `/patch` müssen alle Dateien zusammen in den Modellkontext passen.
  Das Modell liefert Ersetzungen zu nummerierten Dateien. Fehlende, doppelte oder
  unbekannte IDs sowie ungültige Änderungen verwerfen das gesamte Ergebnis.
- **Prüfen.** `/audit` gibt dem Agententeam den gemeinsamen Diff. `/try` setzt alle
  Änderungen in derselben temporären Kopie ein. Der Befehl läuft nach Bestätigung
  mit deinen Benutzerrechten. Auch hier ist die Kopie keine Sandbox.
- **Übernehmen.** `/apply` zeigt alle Diffs und verlangt selbst bei YOLO ein `J`.
  DGKN prüft alle Originale vor dem ersten Schreiben und jede Datei direkt vor dem
  Ersetzen. Mit `F4` kannst du die Diffs anschließend einzeln lesen. Der Prüfstand
  für das echte Projekt ist wieder offen. `/undo` und `/redo` behandeln das gesamte
  Paket als einen Checkpoint.
- **Schreibfehler.** DGKN versucht bereits ersetzte Dateien in umgekehrter Reihenfolge
  wiederherzustellen. Sind Dateien inzwischen verändert oder gesperrt, meldet es die
  betroffenen Pfade zur manuellen Prüfung. Ein Absturz oder Stromausfall kann ein
  teilweise geschriebenes Paket hinterlassen. Die Historie liegt im Arbeitsspeicher.

### Drei Lösungswege im Vergleich

Mit `/race` lässt du dasselbe lokale Modell drei Entwürfe für **eine Datei** erstellen.
Die drei Aufträge setzen unterschiedliche Schwerpunkte auf eine minimale Änderung,
Randfälle und die Struktur des Codes. Sie lesen denselben Ausgangsstand. Ollama
kann die Anfragen je nach Hardware nacheinander bearbeiten. Die Vorschläge können
identisch ausfallen. Ein fehlgeschlagener Entwurf stoppt die anderen nicht.

Angenommen, die Entwürfe bekommen die IDs 1 bis 3 und der Vergleich die ID 4.
Verwende die tatsächlichen Nummern aus `/jobs`. Warte vor dem Vergleich auf die
Entwürfe und wähle nur die Varianten aus, die du geprüft hast.

```text
/race src/import.py Behebe den Absturz bei leeren CSV-Zeilen.
/compare 1,2
/bench 1,2,3 python -m pytest -q tests/test_import.py
/score 4
```

- `/compare 1,2` zeigt den direkten Unterschied zwischen zwei offenen Varianten.
- `/bench` braucht ein bis drei Entwurfs-IDs mit demselben Original. Ein Dialog zeigt
  den Befehl, die Anzahl der Läufe und alle Diffs. Nur `J` startet den Vergleich,
  auch bei YOLO. DGKN legt zuerst für das Original und jeden Entwurf eine eigene
  [Testkopie](#entwürfe-testen-und-übernehmen) an. Dann läuft derselbe Befehl
  nacheinander in jeder Kopie. Zeitlimit je Lauf sind fünf Minuten. Mit `F5`
  siehst du die Ausgabe, mit `/stop 4` brichst du den Vergleich ab.
- `/score 4` zeigt Exitcodes, Laufzeiten und Hinweise auf erkannte Testergebnisse.
  Ein Exitcode von 0 allein belegt keinen bestandenen Test. Vergleiche die Ausgaben,
  bevor du einen Entwurf mit `/apply ID` übernimmst.
- `/diagnose 4:0` analysiert nur die Ausgabe des Originals, `/diagnose 4:2` die
  von Entwurf 2. Die Zahl nach dem Doppelpunkt ist die Entwurfs-ID.
- Ist Entwurf 2 gescheitert, erzeugt `/repair 4:2` nach Bestätigung einen weiteren
  Entwurf aus seiner Dateiversion und dem angezeigten Fehlerauszug. Für das Original
  verwende `/repair 4:0`. Du kannst einen Hinweis anhängen. Der Vergleich bleibt
  erhalten, solange der Job gespeichert ist. Prüfe den neuen Entwurf erneut mit
  `/bench`. DGKN führt ihn nicht automatisch aus.

**Verwende nur wiederholbare Testbefehle.** Die Kopien sind keine Sandbox. Der Befehl
und der getestete Code laufen zwei- bis viermal mit deinen Benutzerrechten.
Zugriffe auf externe Dateien, Dienste, Geräte und Datenbanken können dauerhafte
Auswirkungen haben. Die Messwerte stammen aus je einem Lauf pro Variante.

### Live-Logs und Übergabe an den Hauptagenten

```text
/bg python -m pytest -q
/jobs
/logs 2
/diagnose 2
/handoff 2 Behebe den ersten reproduzierbaren Fehler und starte den betroffenen Test erneut.
```

| Eingabe | Wirkung |
|---|---|
| `/bg <Befehl>` | Eigenen Shell-Befehl sofort im Hintergrund starten |
| `/jobs` | IDs, Laufzeiten, Status und Exitcodes anzeigen |
| `F5` oder `/logs ID` | Neueste oder ausgewählte Ausgabe öffnen |
| `←` / `→` im Logfenster | Zwischen Jobs wechseln |
| `F` im Logfenster | Automatisches Scrollen ein- oder ausschalten |
| `Esc` im Logfenster | Fenster schließen und Job weiterlaufen lassen |
| `Strg+X` im Logfenster oder `/stop ID` | Job abbrechen |
| `/diagnose ID` | Aktuellen Logauszug einmalig im Lesemodus auswerten |
| `/handoff ID Auftrag` | Ausgabe eines beendeten Jobs nach Vorschau mit einem eigenen Auftrag an den Hauptagenten senden |

Wie `!befehl` führt `/bg` deine Eingabe direkt mit deinen Benutzerrechten aus.
Verwende nur geprüfte Befehle. Es gibt keine interaktive Standardeingabe und kein
automatisches Zeitlimit für `/bg`. Für `/bench` gelten fünf Minuten pro Lauf. Programme können Ausgaben puffern.
Maximal vier Jobs laufen gleichzeitig. Die letzten 20 Jobs und bis zu 65.536 Zeichen
je Ausgabe bleiben im Arbeitsspeicher. Bei Vergleichen bleibt zusätzlich je Lauf ein Log mit bis zu 65.536 Zeichen erhalten. Beim Ordner- oder Sitzungswechsel und regulären Beenden
stoppt DGKN laufende Jobs. Unabhängig gestartete Dienste können weiterlaufen.
Der Eingabeverlauf und das Audit-Log können Befehle enthalten.

Das Jobprotokoll landet nicht automatisch im Modellkontext. `/handoff` zeigt dir
vorher den gegebenenfalls gekürzten Auszug und das Zielmodell. Prüfe den Text auf
Geheimnisse. Die bestätigte Übergabe wird Teil der Unterhaltung. Der Hauptagent
kann Werkzeuge nach den üblichen Freigaben nutzen, einschließlich deiner YOLO-Einstellung.
Drücke im Übergabedialog `J` zum Bestätigen. `Enter` bricht ab.

### Änderungen rückgängig machen

`/checkpoints` listet gespeicherte Dateiänderungen auf, die neueste zuerst.
`/undo` zeigt die Rücknahme der letzten Änderung als Diff. `/redo` wiederholt sie.
Beide Befehle fragen auch bei YOLO nach. Bestätige mit `J`. Hat sich die Datei
inzwischen geändert, bricht DGKN ab. Beim Rückgängigmachen einer neu erstellten
Datei wandert diese in den Papierkorb. Eine neue Änderung verwirft den Redo-Verlauf.

Ein Checkpoint gilt für einen erfolgreichen Aufruf von `write_file`, `edit_file` oder
`/apply` im Projekt. Ein gemeinsam übernommenes Paket belegt einen Checkpoint. Shell-Befehle, Papierkorb-Aktionen, Geräte,
Installationen und Git-Operationen sind davon ausgenommen. Die Historie sichert
Dateiinhalte, keine Verzeichnisse oder vollständigen Dateimetadaten. Sie überspringt
geschützte Pfade und Inhalte über 2 MB. Maximal 40 Änderungen mit zusammen 20 MB
bleiben im Arbeitsspeicher. `/clear`, Sitzungswechsel, Ordnerwechsel oder Beenden
verwerfen die Historie. Prüfe nach dem Wiederherstellen die betroffenen Tests erneut.

## Terminal und Pipelines

Mit den folgenden Befehlen bekommst du direkt eine Antwort im Terminal. DGKN öffnet dafür
keine interaktive Sitzung. Ohne Zusatzoptionen startet `dgkn` weiterhin die gewohnte Oberfläche.

### Einen Fehler untersuchen

```powershell
python -m pytest -q 2>&1 | dgkn --diagnose
npm run build 2>&1 | dgkn -p "Welche Änderung behebt diesen Buildfehler?"
```

`2>&1` nimmt auch die Fehlerausgabe mit. Bei langen Logs behält `--diagnose` bevorzugt die
erste erkannte Fehlerstelle und das Ende mit der Zusammenfassung. Die Zeilennummern beziehen
sich auf die ursprüngliche Eingabe. DGKN kennzeichnet gekürzte Auszüge. In der Oberfläche
analysiert `/diagnose` die letzte Shell-Ausgabe aus dem aktuellen Projekt, auch nach
`!python -m pytest -q`. Dabei wird der Befehl kein zweites Mal ausgeführt.

### Projekt verstehen und Änderungen planen

```powershell
dgkn --map
dgkn --map run_analysis
dgkn --plan "Wie ergänze ich eine neue Ansicht im Dashboard?" -f dgkn_code/dashboard.py
dgkn -p "Welche Fehlerfälle fehlen in den Tests?" -f dgkn_code/project.py -f tests/test_terminal.py
```

`--map` arbeitet ohne Ollama. Die Übersicht enthält Dateinamen und, soweit erkannt,
Symbole mit Zeilennummern. Für Python nutzt DGKN den Syntaxbaum, für weitere Sprachen
einfache Deklarationsmuster. Der Filter sucht in Pfaden und Symbolnamen. Große Projekte
werden begrenzt (4.000 Dateien, 16 MiB Quelltext, 150 Treffer). Die Anzeige markiert
unvollständige Übersichten und kürzt lange Symbollisten je Datei.

`--plan` erhält die Übersicht und die ausdrücklich mit `-f` gewählten Dateien.
`-p` erhält die Frage, gegebenenfalls die Pipe und bis zu zwölf mit `-f` angegebene
UTF-8-Dateien. Verwende relative Pfade im Projekt. Für einen anderen Projektordner
steht der Pfad vor dem Befehl, zum Beispiel `dgkn C:\Projekte\shop --map`.

### Git vor dem Commit prüfen

```powershell
dgkn --review
dgkn --review --staged
dgkn --commit-message
```

`--review` prüft Änderungen an verfolgten Dateien gegenüber dem Git-Index. Mit
`--staged` prüfst du nur vorgemerkte Änderungen. `--commit-message` entwirft daraus
einen Commit-Text. Beide verwenden den Diff im gewählten Ordner einschließlich seiner
Unterordner. Neue Dateien sind erst nach dem Vormerken enthalten. DGKN verändert weder
Git-Index noch Branch und führt keinen Commit aus.

### Diagnose und Skripte

```powershell
dgkn --doctor
dgkn --doctor --json
$review = dgkn --review --staged --json | ConvertFrom-Json
if ($review.ok) { $review.answer } else { $review.error }
```

`--doctor` prüft Ollama und listet Modelle, GPU, Speicher sowie die Verfügbarkeit von
Git und ADB. Mit `--json` liefert jeder Einmalbefehl ein JSON-Objekt mit `ok` und
`mode`. Modellantworten enthalten `answer`, `model`, `input_tokens` und `output_tokens`.
Bei einem gekürzten Diagnose-Log kommt `truncated: true` hinzu. Exitcode 0 bedeutet
erfolgreiche Ausführung, 1 einen Laufzeitfehler und 2 ungültige Argumente. Der Exitcode
eines Reviews bewertet nicht die Qualität des Codes. Argumentfehler zeigt die CLI auf stderr.

| In der Oberfläche | Im Terminal |
|---|---|
| `/map [Filter]` | `dgkn --map [Filter]` |
| `/plan Ziel` | `dgkn --plan "Ziel"` |
| `/review` oder `/review staged` | `dgkn --review` oder `dgkn --review --staged` |
| `/commit-message` | `dgkn --commit-message` |
| `/diagnose` | `… 2>&1 \| dgkn --diagnose` |
| `/doctor` | `dgkn --doctor` |

**Lesemodus.** Diese Analysen geben dem Modell keine Werkzeuge, auch bei aktiviertem
YOLO. Sie nutzen keinen bisherigen Chatverlauf und werden nicht als neue Agentenrunde
gespeichert. Die normalen Regeln für Eingabeverlauf und frühere Shell-Ausgaben gelten weiter.
Für KI-Analysen ist lokales Ollama erforderlich. Bei mehreren Modellen wählt `-m` einen
Namen oder eindeutigen Teilnamen. Ohne `-m` gilt das gespeicherte Modell oder das einzige
installierte Modell. Bei fehlendem Tool-Calling funktionieren die Textanalysen weiterhin.

Prüfe Logs und Diffs vorab auf vertrauliche Inhalte. Die Pfadprüfung sperrt bekannte
sensible Dateinamen wie `.env` bei `-f` und Git-Reviews. Sie erkennt keine eingebetteten
Geheimnisse. Die Projektübersicht kann auch lokal ignorierte Dateien berücksichtigen.
Pipes, Diffs und einzelne Dateien sind auf jeweils 256 KiB begrenzt. Zusätzlich gilt
ein vom Modellkontext abgeleiteter Richtwert. Zu große Anfragen werden mit einem Hinweis
abgebrochen. Nur die Logdiagnose wählt bei knappem Kontext automatisch Auszüge aus.

## Bedienung

| Eingabe | Wirkung |
|---|---|
| Text | Aufgabe an den Agenten |
| `!befehl` | Shell-Befehl direkt, Ausgabe landet im Kontext |
| `/android tools` · `/android fastboot` | SDK-Werkzeuge prüfen und Fastboot-Anleitung anzeigen |
| `/android` · `/android forensic` · `/android ota` | Android-Kurzbericht und OTA-Anleitung |
| `/ios` · `/ios backup` · `/ios compare` | iOS-Metadaten prüfen, Backups inventarisieren und vergleichen |
| `/radios` · `/wifi` · `/bluetooth` · `/adb` | Funkadapter prüfen, WLAN wechseln, BLE suchen und Android koppeln |
| `/connect ble` · `/connect adb` | Bluetooth-Sensor oder autorisiertes Android-Gerät auswählen |
| `/obd` · `/obd report` · `/obd check` · `/obd compare` | Passiven Empfang auswählen oder Aufzeichnungen lokal vergleichen |
| `/connect obd` · `/connect tv` · `/connect electronics` | Motorwerte, Fernseher oder Elektronik auswählen |
| `/ssh [BENUTZER@HOST:PORT]` | Interaktives SSH-Terminal öffnen, mit `exit` zurückkehren |
| `/login` · `/vault` · `/connect models` · `/connect test` | Anmelden, Projektprofile verschlüsseln und lokale Modelle prüfen |
| `/connect` · `/github` · `/gitlab` | Projektverbindungen prüfen und Daten abrufen |
| `/brief ID [Ziel]` | Jobauszug mit dem lokalen Team analysieren |
| `/ports [on/off]` | Lokale USB- und COM-Erkennung |
| `/caps` | Fähigkeiten und Sperrgründe des aktiven Modells |
| `/device` · `/watch` | Gerätenamen und Regeln verwalten |
| `/model` | Modell-Auswahlliste (`/model name` direkt) |
| `/set temperature 0.7` · `/set num_ctx 32k` | Parameter ändern (dauerhaft gespeichert) |
| `F5` | Neuesten Hintergrundjob mit Live-Log öffnen |
| `F1` oder Klick oben rechts | Durchsuchbares Befehlsmenü mit Beschreibungen |
| `/effort high` | Gründlichkeit: `low` · `medium` · `high` · `max` (ohne Angabe = Auswahlliste) |
| `/skills add <link>` | Skills installieren, z.B. `https://github.com/obra/superpowers` |
| `/skill <name> [aufgabe]` | Einen Skill gezielt für eine Aufgabe nutzen |
| `/resume` `/sessions` | Letzte Sitzung fortsetzen · gespeicherte Sitzungen anzeigen |
| normale Sprache | z.B. „mach den skill x aus“, „setz effort auf high“ (`/nl aus` schaltet es ab) |
| `/menu` `/params` `/models` `/think` `/yolo` `/cd` `/compact` `/clear` `/save` `/logo` `/help` | siehe `/help` |
| `Esc` | Antwort/Aktion abbrechen |
| `↑ / ↓` | Eingabeverlauf |
| `Strg+C` 2× | Beenden |

Schreiben, Bearbeiten und Shell fragen vorher mit Diff-Vorschau nach (`J` Ja, `A` immer, `N` Nein).
`/yolo` schaltet die Nachfrage ab.

## Kopfzeile und Intro

Das Pferdeporträt hat eine anthrazitfarbene Mähne mit silberblauen Strähnen und cyanblauem Seitenlicht.
Ab 60 Spalten und 22 Zeilen erscheint es auch links in der Kopfzeile.
Terminals ohne Grafikprotokoll zeigen eine Blockgrafik. Falls die Oberfläche grau erscheint,
prüfe die Farbeinstellungen des Terminals und die Umgebungsvariable `NO_COLOR`.
Rechts daneben stehen drei Zeilen mit
Name, Version und Modell · Parameter, Thinking, Effort, Loop und Anzahl aktiver Skills · Kontext-Füllstand, Tokens,
Tempo und Pfad. Bei wenig Platz haben der Loop-Status und die YOLO-Warnung Vorrang.
Mit `/logo` öffnest du die große Ansicht. Das Bild erscheint dort ab 60 Spalten.

Beim Start entsteht der Schriftzug **dgkn Code** aus blauem Matrix-Regen. Das Intro dauert vier
Sekunden. Eine Taste oder ein Klick überspringt es. Mit `/intro zeigen` lässt es sich erneut abspielen.

## Dashboard (F2 oder `/dash` ein/aus)

[Beide Ansichten vergleichen](#dashboard-im-vergleich) · [Vollständig](#vollständige-ansicht) · [Kompakt](#kompakte-ansicht)

Die CLI aktualisiert die Messwerte ungefähr alle zwei Sekunden. In sehr schmalen Fenstern
erscheinen die Speicherwerte als Prozentangaben. GPU-Last, Temperatur und VRAM-Belegung
erfordern aktuell eine NVIDIA-GPU mit `nvidia-smi`. Ein Strich bedeutet, dass kein Messwert vorliegt.

- **Links, System live:** GPU-Modell, VRAM-Belegung (lila = Ollama), Temperatur und Last, CPU-Modell mit Kernen und Threads, RAM-Belegung und RAM-Marke, Typ, Takt und Bestückung.
- **Rechts, Kontext-Regler:** klicken, ziehen, Mausrad oder `←`/`→`. `−`/`+` gehen eine Stufe weiter, `AUTO` setzt die Empfehlung. Die Spur zeigt farbig, welche Kontextlänge komplett in die GPU passt (grün), teilweise auf die CPU wandert (gelb/orange) oder gar nicht passt (rot).
- **Rechnung:** Bedarf = Modell + KV-Cache. Der KV-Cache pro Token wird aus der Modellarchitektur berechnet. Hybrid-Modelle wie Qwen3.5/Qwen3-Next und Sliding-Window-Modelle wie Gemma werden berücksichtigt, ebenso `OLLAMA_KV_CACHE_TYPE`.
- **Selbst-Eichung:** Sobald Ollama ein Modell geladen hat, liest DGKN über `/api/ps` den echten Verbrauch und eicht damit die Basis und die VRAM-Reserve. Die Eichwerte liegen in `%USERPROFILE%\.dgkn\calib.json`.
- **Auto-Kontext:** Beim Modellwechsel wird automatisch die empfohlene Kontextlänge gesetzt. Schiebst du den Regler von Hand, wird Auto abgeschaltet, `AUTO` schaltet es wieder an.

`/model` zeigt alle erkannten Modelle mit Passt-Anzeige (z.B. „✓ 100% GPU @32k“ oder „⚠ 18% CPU @24k“) und
Fähigkeiten (Tools/Think/Vision). `/usage` zeigt Tokens, Tempo, Hardware live und die geladenen Modelle mit GPU/CPU-Aufteilung.

## Modellkontext (F3)

Ein Klick auf den Kontextbalken oder `/kontext` öffnet die Aufteilung nach System, Projektregeln,
Skills, Dateien, Tool-Ausgaben und Gespräch. Die Tokenzahlen sind Schätzungen. Wähle einen Eintrag,
um den Text im Modellkontext zu lesen. Bei langen Shell-Ausgaben zeigt **Kürzung ansehen** eine
Vorschau mit Anfang, Ende und erkannten Fehlerstellen. **Übernehmen** ersetzt nur diese Ausgabe.
**Merken** bewahrt die ausgewählte Dateilesung oder Shell-Ausgabe wörtlich bei der nächsten
Zusammenfassung. **Lösen** hebt die Markierung auf. Während einer Aufgabe ist die Ansicht schreibgeschützt.

## Aufgabenergebnis (F4)

Nach einer Aufgabe öffnet ein Klick auf **Ergebnis** die tatsächlich geschriebenen Diffs und die
aufgezeichneten Befehlsausgaben. **F4** oder `/ergebnis` öffnet den neuesten Bericht. Beim Fortsetzen
einer Sitzung ist der letzte Bericht wieder verfügbar. Der Dateizähler erfasst Schreib- und Editierwerkzeuge sowie übernommene und wiederhergestellte Dateien.
Ein erkannter Testlauf braucht für „bestanden“ Exitcode 0 und eine passende Erfolgsmeldung.
Der Bericht unterscheidet gezielte Läufe vom pytest-Standardlauf und zeigt, wenn nach dem Test
weitere Änderungen oder Shell-Befehle folgten. Das Kürzen des Modellkontexts erhält die Originalausgabe im Bericht.

## Befehlsmenü (F1)

**F1** oder ein Klick auf `☰ Menü` oben rechts öffnet ein durchsuchbares Dropdown mit allen Befehlen,
nach Themen gruppiert und mit Beschreibung. Tippen filtert, Enter übernimmt: Befehle mit Argument landen
im Eingabefeld (du ergänzt den Wert), Befehle ohne Argument laufen sofort. Ganz unten listet es alle **Skills** –
dort schaltet **Enter** den markierten Skill an/aus (Menü bleibt offen). Auch über `/menu` erreichbar.

In allen Ja/Nein-Dialogen (Bestätigung, Ordner-Vertrauen, Skill aktivieren/installieren) bestätigt **Enter** die
vorausgewählte Option – bei heiklen Aktionen ist das bewusst „Nein“/„Abbrechen“.

## Befehle in normaler Sprache

Schreib deinen Wunsch direkt in den Chat. In einem vertrauten Projekt durchsucht
DGKN lokal die Einträge des F1-Menüs. Die Erkennung selbst braucht kein Modell.
Die gewählte Funktion kann weiterhin ein passendes Modell, eine Verbindung
oder zusätzliche Programme benötigen.

| So kannst du es sagen | Was DGKN anbietet oder anzeigt |
|---|---|
| „Schalte den Dauerlauf aus“ | Normales Schrittlimit wiederherstellen |
| „Zeig mir den Speicherverbrauch“ | Erfasste Projektdateien, Cache und Suchindex |
| „Leere den Cache“ | Vorschau-Cache nach Freigabe bereinigen |
| „Welche Geräte sind angeschlossen?“ | Geräteübersicht |
| „Ich möchte GitHub verbinden“ | Verbindung über die GitHub-CLI prüfen |
| „Erstelle einen Branch Feature/Ticket“ | Branch mit dem angegebenen Namen vorbereiten |
| „Welches Modell eignet sich zum Programmieren?“ | Lokale Modellberatung für Code |
| „Öffne Bericht.pdf“ | Dokumentvorschau im Terminal |
| „Starte Agentenarbeit“ | Datei und Ziel ergänzen, anschließend Modelle auswählen |
| „Starte den Debugger“ | Python-Datei und Haltepunkt angeben, etwa `main.py:42` |
| „Zeige mir die Testabdeckung“ | Testlauf mit Abdeckungsmessung auswählen |
| „Zeig mir die offenen Fenster“ | Fenster über DGKNuse auflisten |
| „Was hast du geändert?“ | Ergebnisansicht öffnen |
| „Wo haben wir aufgehört?“ | Gespeicherten Arbeitsstand anzeigen |

**Wenn dir der Name fehlt**, probiere „Funktion für Modellverwaltung“ oder
„Funktion prüfen“. Die Suche nutzt deutsche Bezeichnungen, Befehlsnamen und
Menübeschreibungen. Bei mehreren Treffern wählst du eine Aktion aus. Du kannst
auch mit **Esc** abbrechen oder den Satz als normale Nachricht an den Agenten
schicken. Für Plugins gibt es „Plugin NAME“.

**Alle 146 eingebauten Hauptbefehle** lassen sich auch mit „Funktion NAME“
ohne Schrägstrich ansprechen. Mit „Funktion Planung: Neue API“ übergibst du
gleich ein Ziel. Bei fehlenden Pflichtangaben zeigt DGKN das benötigte Format.
Bei komplexen Aktionen können mehrere Werte in einer Zeile nötig sein.
Prüfe vor der Bestätigung den vorbereiteten Befehl. Die Freigaben der jeweiligen
Funktion gelten weiterhin.

Die Erkennung arbeitet mit Sprachmustern und einer lokalen Textsuche. Freie
Formulierungen können unentdeckt bleiben. Normale Coding-Aufträge wie
„Baue ein Dashboard in meine App“ gehen weiterhin an den Agenten.
Während einer laufenden Aufgabe kannst du „Stoppe den aktuellen Auftrag“,
„Zeig mir die Jobs“ oder „Zeig mir die Logs von Job 3“ schreiben.
Mit `/nl aus` deaktivierst du die Erkennung und mit `/nl an` aktivierst du sie wieder.

Weitere Beispiele für bestehende Kurzformen

- „Starte OBD Commander“ → `/obd` für Messberichte und passive Motorwerte
- „Starte iOS-Forensik“ oder „Lies mein iPhone aus“ → `/ios` mit Auswahl vor dem Lesen
- „such nach skills für pdf“ → `/skills find pdf`
- „mach den skill superpowers aus“ → `/skills off superpowers`, „schalt skill pdf an“ → `/skills on pdf`
- „setz effort auf high“, „arbeite gründlicher“ → `/effort …`
- „wechsel zu modell qwen3“ → `/model qwen3`
- „mach weiter wo du aufgehört hast“ → `/resume`, „zeig mir die befehle“ → `/menu`

Erkannte Befehle werden angezeigt („🗣 verstanden als Befehl: …“). Heikles wie „neue sitzung“ wird nur
vorbereitet und erst auf dein Enter ausgeführt. Echte Programmieraufgaben (z.B. „schreibe einen Skill-Manager“)
bleiben Aufgaben für den Agenten. Abschalten: `/nl aus`.

## Sitzungen fortsetzen

Mit `/pause` kannst du vor Feierabend festhalten, was als Nächstes ansteht.

```text
/pause Den CSV-Import mit leeren Zeilen testen. Danach die Fehlermeldungen prüfen.
/stand
/exit
```

Starte `dgkn` später im selben Ordner und wähle **Fortsetzen**. Die Vorschau zeigt
den letzten Auftrag, den Prüfstand der letzten Aufgabe und deine Notiz. Beim Fortsetzen
wartet DGKN auf deine Eingabe. Schreib zum Beispiel „Mach weiter“. Die Notiz ergänzt
den nächsten Auftrag. DGKN startet beim Laden keine alten Befehle oder Jobs.

| Befehl | Wirkung |
|---|---|
| `/stand` | Zuletzt gespeicherten Stand dieses Ordners anzeigen |
| `/pause [Notiz]` | Stand und optional bis zu 1.000 Zeichen für die nächste Aufgabe sichern. Die CLI und Hintergrundjobs laufen weiter |
| `/resume` · `/sessions` | Sitzung dieses Ordners laden oder gespeicherte Sitzungen auflisten |
| `/new` | Leeren Chat öffnen. Der vorherige Stand bleibt bis zur nächsten Speicherung eines befüllten Chats verfügbar |
| `/clear` | Chat und gespeicherten Sitzungsstand dieses Ordners verwerfen |
| `/cd <Ordner>` | Alten Stand sichern, Projekt wechseln und mit leerem Verlauf beginnen |

Beim Wechsel des Projekts oder der Sitzung werden Hintergrundjobs beendet, Entwürfe,
Undo-Verlauf und Sitzungsfreigaben zurückgesetzt. Beende die CLI mit `/exit`.
Wenn der Agent noch arbeitet, stoppe ihn zuerst mit `Esc`. Bei einem Abbruch
prüfe den tatsächlichen Dateistand und laufende Prozesse, bevor du Aktionen wiederholst.

### Wo DGKN den Stand sichert

In einem vertrauten Projekt sichert die interaktive CLI den Auftrag vor der Modellanfrage,
nach vollständigen Werkzeugrunden, nach der Aufgabe und beim regulären Beenden.
Ein harter Abbruch kann die letzte Aktion vor der nächsten Sicherung treffen.

- **Im Projekt** enthält `.dgkn/session/state.json` die Kennung der Sicherung, Zeit,
  Status, Kontextverbrauch, Prüfstand und bis zu 40 relative Dateipfade aus dem letzten
  Änderungsbericht. Eine eigene `.gitignore` blendet den Ordner für Git aus. Bereits
  versionierte Dateien bleiben versioniert. Die Projektdatei enthält keine Chattexte,
  Befehlsausgaben, Diffs oder Übergabenotizen.
- **Im Benutzerprofil** liegt unter `~/.dgkn/sessions/` eine private JSON-Datei je
  Arbeitsordner. Sie enthält bis zu 400 Nachrichten, gegebenenfalls eine Zusammenfassung,
  den letzten Bericht und die Notiz im Klartext. Auch der lokale Eingabeverlauf kann die Notiz enthalten. Die Projektdatei allein reicht für
  einen Umzug auf einen anderen Rechner nicht aus. DGKN vergleicht die Kennungen und
  lädt ausschließlich den privaten Verlauf. Einträge im Projekt können keine
  Anweisungen zum Fortsetzen einschleusen.

### Wenn der Kontext knapp wird

Die Kopfzeile zeigt die geschätzte Belegung in Prozent. Ab **70 %** warnt DGKN.
Prüfe mit `F3` einzelne Ausgaben oder starte `/compact`. Ab **85 %** versucht DGKN,
den bisherigen Verlauf vor der nächsten Aufgabe oder zwischen Werkzeugrunden
zusammenzufassen. Eine leere, abgebrochene oder zu große Zusammenfassung ersetzt
den bisherigen Verlauf nicht. Bleibt die Belegung vor dem nächsten regulären Modellaufruf
bei mindestens **95 %**, hält der Agent an. Kürze den Kontext oder erhöhe das Limit.
Eine Zusammenfassung kann Details auslassen. Wichtige Auszüge kannst du in
[der Kontextansicht](#modellkontext-f3) mit **Merken** sichern.

## Effort

Lokale Modelle kennen kein echtes „Effort“ wie Claude. DGKN baut es aus dem, was geht:

| Stufe | Thinking | Denk-Budget | Schritte | Arbeitsweise |
|---|---|---|---|---|
| `low` | aus | 1.500 | 20 | schnell, wenig prüfen |
| `medium` | an | 6.000 | 40 | Standard |
| `high` | an | 10.000 | 80 | Plan zuerst, gründlich lesen, jede Änderung testen |
| `max` | an | 20.000 | 150 | Plan, Ursachenanalyse, Selbst-Review am Ende |

- **Thinking:** Modelle wie Qwen3/DeepSeek-R1 kennen nur an/aus. gpt-oss kennt Stufen, dort setzt Effort die Stufe (`low`/`medium`/`high`) direkt.
- **Denk-Budget:** Grübelt das Modell länger als erlaubt, bricht DGKN das Denken ab und fordert es auf zu handeln, ohne Thinking und mit dem Ende seiner Überlegung als Hinweis. Das Budget ist höchstens der halbe Kontext. Einzeln ändern: `/set think_budget 6000` (0 = aus).
- **Arbeitsanweisungen:** `high` und `max` ergänzen den Systemprompt um Regeln (planen, verifizieren, nach 2 Fehlschlägen umdenken).
- **Schleifen-Schutz** (immer aktiv): Ruft der Agent 3× dasselbe Tool mit denselben Argumenten auf, kommt derselbe Fehler zweimal oder schlagen 3 Aufrufe hintereinander fehl, bekommt er einen Hinweis zum Umdenken (ist ein Debugging-Skill installiert, wird er empfohlen). Nach 5 identischen Aufrufen hält DGKN an. Eine erfolgreiche Dateiänderung setzt den Zähler zurück, Tests dürfen also erneut laufen.
- **Leere Antwort:** Denkt das Modell nur und sagt nichts, wird es einmal angestoßen.

## Skills und Plugins

Skills sind Anleitungen in Markdown (`SKILL.md`), z.B. für systematisches Debuggen, TDD oder Planen. Sie
benötigen zum automatischen Laden ein Modell mit Tool-Calling. Format wie bei Claude Code, damit laufen Pakete wie
[obra/superpowers](https://github.com/obra/superpowers) oder [anthropics/skills](https://github.com/anthropics/skills).

```
/skills add https://github.com/obra/superpowers               # ganzes Repo
/skills add https://github.com/anthropics/skills/tree/main/skills/pdf   # einzelner Ordner
/skills add obra/superpowers   ·   C:\pfad\zu\skills   ·   https://…/pack.zip   ·   Raw-Link auf SKILL.md
/skills                       # Übersicht mit Status und Kontext-Kosten
/skills off using-git-worktrees · /skills on alle · /skills remove superpowers · /skills update
/skills show systematic-debugging
/skill systematic-debugging der Login wirft einen 500er    # Skill gezielt für eine Aufgabe
```

**Automatische Auswahl.** In vertrauten Ordnern mit nativem Tool Calling erkennt DGKN
eindeutige Aufträge wie „Erstelle eine Excel-Tabelle“ oder „Behebe den Absturz“ für
installierte Skills wie `xlsx` und `systematic-debugging`. Die Auswahl verwendet feste
Muster für Fehlersuche, TDD, Code-Review, Umsetzungspläne, PDF, Excel, Word und PowerPoint. Mit
`$paket:name Auftrag` oder einem eindeutigen `$name Auftrag` wählst du selbst.
Bei Mehrdeutigkeit entscheidet die Vorauswahl nicht. Das Modell kann wie bisher
`use_skill` anfordern.

Die Vorauswahl lädt höchstens einen passenden Skill für die Dauer des Auftrags.
DGKN zeigt den Namen an und fragt vor dem Aktivieren eines ausgeschalteten Skills.
Übersteigt die Anleitung 12.000 Zeichen oder würde sie den Kontext auf mindestens
85 % füllen, erscheint ein Hinweis. Die Vorauswahl installiert keine Pakete.

**Skills starten standardmäßig aus.** Bei jedem Start ist kein Skill aktiv (kein Skill-Zähler in der Kopfzeile). Der Agent
sieht in seiner Liste trotzdem alle installierten Skills und fragt bei einer passenden Aufgabe nach, ob er einen
**aktivieren** darf (Dialog mit **Enter = Aktivieren & nutzen**). Einschalten gilt nur für die laufende Sitzung –
beim nächsten Start ist wieder alles aus. Im **F1-Menü** lässt sich jeder Skill mit **Enter** direkt an/aus schalten.
Wer den Zustand doch behalten will: `/skills autostart an`.

So funktioniert es:

- Im Systemprompt stehen Name und Beschreibung aller installierten Skills (mit Status `[active]`/`[ask to activate]`). Superpowers kostet so etwa 1.800 Tokens.
- Passt ein Skill, lädt das Modell ihn selbst mit dem Tool `use_skill`. Dateien im Skill-Ordner darf es ohne Nachfrage **lesen**, aber nicht ändern.
- Einstiegs-Skills (z.B. `using-superpowers`) kommen komplett in den Systemprompt, wie es Superpowers für fremde Agenten vorsieht. Dazu kommt eine Übersetzung der Claude-Code-Begriffe (Bash → `run_shell`, Skill → `use_skill`, TodoWrite → Checkliste, keine Subagenten).
- Skills, die Subagenten brauchen, werden beim Installieren deaktiviert.
- Plugin-Befehle (`commands/*.md`) werden zu eigenen Slash-Befehlen, `$ARGUMENTS` wird ersetzt.
- Projekt-Skills: `.dgkn/skills/` oder `.claude/skills/` im Arbeitsordner (nur in vertrauten Ordnern).
- Installation: Es wird nichts ausgeführt, nur Dateien kopiert (Schutz gegen `..`-Pfade und Symlinks, Größenlimits). Vorher zeigt ein Dialog alle Skills. Gespeichert wird unter `%USERPROFILE%\.dgkn\skills\<paket>\`, Status in `skills.json`.
- Sicherheit: Skills sind Anweisungen an das Modell. Installiere nur aus Quellen, denen du vertraust. Deine Bestätigungen für Schreiben und Shell gelten weiter.

### Der Agent sucht selbst Skills

Fehlt dem Agenten Fachwissen (z.B. Excel, Word, ein Framework), sucht er selbst mit dem Tool `find_skills`:
zuerst in deinen installierten, auch deaktivierten Skills, dann in der offiziellen Sammlung `anthropics/skills`
(wird bevorzugt) und in GitHub-Repos mit den Topics `claude-skills`/`agent-skills`. Einen Fund schlägt er mit
`install_skill` vor, oder DGKN bietet ihn automatisch an, wenn das Modell einen gefundenen Skill direkt laden will.

- Installiert wird **immer erst nach deiner Bestätigung** im Installationsdialog, auch im YOLO-Modus. Dort steht die
  Begründung des Agenten, und „Abbrechen“ ist vorausgewählt.
- Lehnst du ab, macht der Agent ohne den Skill weiter.
- Die GitHub-Suche ist ein Webzugriff und fragt wie `fetch_url` einmal pro Domain (`api.github.com`).
- Selbst suchen: `/skills find excel`. Ausschalten: `/skills auto aus` (spart ≈250 Tokens).
- Sterne sind kein Sicherheitsbeweis: Prüfe im Dialog, was installiert wird.

Tipp bei kleinen Modellen und knappem Kontext: nur die Skills anlassen, die du wirklich brauchst (`/skills off …`).
MCP-Server werden separat über die private mcp.json eingerichtet. Plugin-Hooks werden nicht geladen.

## Sicherheit

**Ordner-Vertrauen:** Beim Start und bei `/cd` in einen neuen Ordner fragt DGKN, ob du dem Ordner vertraust
(dauerhaft, nur diese Sitzung oder nein). Ohne Vertrauen läuft kein einziges Tool, und `DGKN.md` wird nicht geladen.
Vertrauen gilt auch für Unterordner. Bei Benutzerordner, Laufwerkswurzel oder Systemordnern erscheint eine rote Warnung.

| Aktion | Normal | YOLO (`/yolo`) |
|---|---|---|
| Lesen/Suchen im Projektordner | frei | frei |
| Lesen außerhalb des Ordners | fragt (auch „Ordner immer lesen“) | fragt |
| Schreiben/Bearbeiten im Ordner | fragt mit Diff | frei |
| Schreiben außerhalb des Ordners | ⛔ fragt immer | ⛔ fragt immer |
| Geheimnisse (`.env`, Keys, `.ssh`, Credentials …) | ⛔ fragt immer | ⛔ fragt immer |
| Normale Shell-Befehle | fragt | frei |
| Riskante Befehle (`rm -rf`, `format`, `git push --force`, `iex`, Registry …) | ⛔ fragt immer | ⛔ fragt immer |
| Webabruf | fragt (auch „immer für Domain“) | frei |
| Webabruf auf lokale/private Adressen | ⛔ fragt immer | ⛔ fragt immer |

⛔ = rote Warnung, „Nein“ ist vorausgewählt, und es gibt kein „Immer erlauben“.

Außerdem gilt:

- Geheimnis-Dateien tauchen nicht in Grep- und Glob-Ergebnissen auf. Glob-Muster mit `..` oder absoluten Pfaden werden abgelehnt.
- Sitzungs-Freigaben werden bei `/cd` und `/clear` zurückgesetzt.
- `/trust` zeigt den Vertrauensstatus, die Freigaben und den Pfad zum Audit-Log. `/trust remove` entzieht das Vertrauen.
- Jede Aktion (Tool, Ablehnung, Sperre, Vertrauen, YOLO, eigene `!`-Befehle) wird in
  `%USERPROFILE%\.dgkn\logs\audit-JJJJ-MM-TT.jsonl` protokolliert.
- Grenzen: Ein bestätigter Shell-Befehl kann alles, was dein Windows-Benutzer darf. Die Liste riskanter Befehle
  ist ein Warnsystem, keine Sandbox. Lies Befehle also vor dem Bestätigen.

## Tools des Agenten

`read_file` · `write_file` · `edit_file` · `list_dir` · `glob` · `grep` · `run_shell` (PowerShell) · `fetch_url` · `windows_package` · `trash_path` · `screen_view` · `camera_view` · `desktop_click` · `desktop_key` · `preview_file` · `scan_devices` · `control_device` · `use_skill` (nur wenn Skills installiert sind)

HTTPS-Abrufe nutzen den Windows-Zertifikatsspeicher, so klappen sie auch hinter Virenscannern, die HTTPS prüfen.

Nur Modelle mit gemeldeter `tools`-Fähigkeit dürfen Werkzeuge nutzen. Geräte und Bilder erfordern native Aufrufe.

### Geräte erkennen und steuern

Frage zum Beispiel „Welche Geräte sind angeschlossen?“, stecke ein Gerät ein und frage
„Was ist neu?“. `scan_devices` vergleicht mit dem letzten erfolgreichen Scan im laufenden
Arbeitsbereich. `+` bedeutet neu, `-` entfernt, `~` geändert und `=` unverändert.
Beim ersten Scan sind alle Geräte neu. Eine physische Hardware kann mehrere Einträge haben.
Die Liste hinter dem Status nennt die verfügbaren Aktionen für `control_device`.

| Schnittstelle | Was geht? |
| --- | --- |
| Windows Plug & Play | Übersicht und Treiberstatus u. a. für USB, Bluetooth, Netzwerk, Drucker, Audio, Kameras, Speicher und Sensoren. Ein Eintrag garantiert keine aktive Verbindung. |
| Windows WMI | Bei unterstützten Displays Helligkeit lesen, auf 30 oder 70 Prozent setzen und erneut auslesen. |
| Linux | USB-Produktnamen aus sysfs. |
| Serielle Anschlüsse | COM- und USB-Seriell-Ports erkennen, CTS, DSR, RI und CD lesen. Öffnen kann einen Mikrocontroller zurücksetzen. |
| Android | Mit Android SDK Platform-Tools im PATH und autorisiertem Debugging Akku und Version lesen, Home, Zurück und Lautstärke bedienen. Auch bereits verbundene Netzwerkziele und Emulatoren sind sichtbar. |
| Home Assistant | Status freigegebener Entitäten lesen. Lampen, Schalter, Lüfter und input_boolean ein- oder ausschalten und den aktuellen Status abfragen. |

**Beispiel für lokales Home Assistant mit PowerShell** (nach der Installation in einem neuen Terminal).
Adresse und Entitäten ersetzen. Verwende nur einen eigenen vertrauenswürdigen Server,
möglichst HTTPS, und ein Konto mit möglichst wenig Rechten. Für reinen Offline-Betrieb
müssen auch die verwendeten Integrationen lokal funktionieren.

```powershell
$env:DGKN_HA_URL = "https://ha.example.org"
$env:DGKN_HA_ENTITIES = "light.schreibtisch,sensor.temperatur,media_player.wohnzimmer"
$env:DGKN_HA_TOKEN = (Get-Credential -UserName "HomeAssistant" -Message "Token als Passwort eingeben").GetNetworkCredential().Password
try { dgkn } finally { Remove-Item Env:DGKN_HA_TOKEN }
```

Frage „Schalte die Schreibtischlampe ein und prüfe den Zustand“. Der Adapter liest die
Zustandsliste des Servers und filtert sie lokal vor der Übergabe an das Modell.
Ohne gesetzte URL bleibt der Adapter aus. Eine Rückmeldung direkt nach dem Schalten kann
noch den alten Zustand zeigen.

Beide Tools fragen auch mit YOLO jedes Mal nach. Prüfe Ziel und Wirkung, besonders bei
Schaltern und Automationen. Die Freigaben gelten für diese Tools. Shell und selbst
ausgeführter Code haben eigene Rechte. Nutze nur vertrauenswürdige Projekte und lasse YOLO
bei angeschlossener Hardware aus. Gerätenamen und Ergebnisse können im Verlauf und
Audit-Log stehen. Das Token gehört weder in den Chat noch in Projektdateien.

### Gerätegedächtnis und Regeln

Nach dem ersten Scan die tatsächliche ID aus der Ausgabe einsetzen. Beispiele:

```text
/device ha-0123456789ab Schreibtisch
/watch ha-0123456789ab changed
/watch serial-0123456789ab added signals
/device
```

`/device` listet gespeicherte Namen und Regeln aus der benutzerweiten `config.json`.
Eine Regel pro ID reagiert auf `added`, `removed` oder `changed` und meldet das Ereignis.
Optional folgt eine für das Gerät verfügbare Aktion, die DGKN zur Bestätigung vorlegt.
Bei `removed` ist nur eine Meldung möglich. Der erste Scan je Quelle bildet den
Vergleichsstand. Regeln laufen bei weiteren bestätigten Scans, ohne Hintergrundüberwachung.
`/watch ID -` löscht die Regel, `/device ID -` das Profil. IDs können sich beim
Umstecken ändern, besonders bei ADB-Verbindungen. Ein Profil erteilt keine Freigabe.

### Geräte-Plugins

Installierte Python-Pakete können Adapter über einen Entry Point in ihrer `pyproject.toml`
bereitstellen. Dieses Beispiel registriert ein Modul namens `mein_adapter`:

```toml
[project.entry-points."dgkn.devices"]
lampe = "mein_adapter"
```

```python
# mein_adapter.py – Demo ohne echte Hardware
state = "off"

def discover():
    yield "demo-1", "Leselampe", state, ["status", "turn_on", "turn_off"]

def control(uid, action):
    global state
    if uid != "demo-1" or action not in ("turn_on", "turn_off"):
        raise ValueError("Unbekannte Aktion")
    state = "on" if action == "turn_on" else "off"
    return state
```

Im selben Python-Umfeld installieren und vor dem Start mit
`$env:DGKN_DEVICE_PLUGINS = "lampe"` aktivieren. Mehrere Namen mit Komma trennen.
`discover()` liefert stabile ID, Anzeigenamen, Zustand und erlaubte Aktionen.
`status` verwendet den frisch ermittelten Zustand. Für `turn_on` und `turn_off` ruft
DGKN nach Bestätigung `control(uid, action)` auf. Plugins laufen mit den Rechten von
DGKN. Nur geprüfte Pakete aktivieren und im Adapter Zeitlimits für Gerätezugriffe setzen.

## Projekt-Anweisungen

Liegt eine `DGKN.md` (oder `AGENTS.md`/`CLAUDE.md`) im Arbeitsordner, wird sie automatisch in den Systemprompt geladen.

## Dateien

- Einstellungen: `%USERPROFILE%\.dgkn\config.json`
- Eingabeverlauf: `%USERPROFILE%\.dgkn\history.txt`
- Sitzungen: `%USERPROFILE%\.dgkn\sessions\`
- Skills: `%USERPROFILE%\.dgkn\skills\` · Status in `skills.json`
- Verschlüsselte Verbindungsprofile: `%USERPROFILE%\.dgkn\vault\`
- Audit-Log: `%USERPROFILE%\.dgkn\logs\audit-JJJJ-MM-TT.jsonl`

Code in `dgkn_code/`:

| Datei | Aufgabe |
|---|---|
| `app.py` | Textual-TUI, Dialoge, Befehle, Kopfzeile |
| `maintenance.py` | WinGet und Papierkorb |
| `model_center.py`, `challenge.py` | Modellverwaltung, Messungen und Python-Aufgaben |
| `quality.py` | Risikoanalyse, Paketprüfungen und Testvergleich |
| `lab.py`, `missions.py`, `workbench.py` | Missionen, Containerläufe, Sicherungen und Browservergleich |
| `intelligence.py` | Python-Analyse, LSP, Embeddings und Modellproben |
| `verification.py`, `preview.py`, `preview_screen.py` | Nachprüfung und Terminalgalerie |
| `checks.py`, `targets.py`, `delivery.py` | Entwicklungswerkzeuge, Testziele und Nachweise |
| `dgknuse.py`, `desktop.py`, `computer.py` | Fähigkeiten, Einzelbilder und DGKNuse |
| `wireless.py` | Funkdiagnose, WLAN-Profile, Bluetooth LE und ADB |
| `devices.py` | Geräteadapter, Profile und Ereignisse |
| `history.py` | Checkpoints im Arbeitsspeicher, Undo und Redo |
| `links.py` · `services.py` · `sqlite_server.py` | Freigaben, Konnektoren und MCP |
| `knowledge.py` · `routing.py` | Projektindex, Fehlernotizen und Modellwahl |
| `obd.py` | Passive Motorwerte, begrenzte Fehlercodeanzeige und DGKN-CSV |
| `electronics.py` | Android TV und freigegebene Home-Assistant-Entitäten |
| `ssh_client.py` | SSH-Ziele prüfen, Terminal und Schlüsselanmeldung starten |
| `vault.py` | Verbindungsprofile verschlüsseln und beim Öffnen prüfen |
| `publish.py` | Bestätigte GitHub-Schreibaktionen |
| `connectors.py` | Lesender GitHub- und GitLab-Zugriff über die Anbieter-CLIs |
| `drafts.py` | Entwürfe, Prüfung und temporäre Projektkopien |
| `jobs.py` · `job_view.py` | Hintergrundprozesse und Live-Logs |
| `terminal.py` | Einmalbefehle, Logdiagnose und JSON-Ausgabe |
| `project.py` | Projektübersicht, Dateiauswahl und Git-Diffs |
| `agent.py` | Agenten-Schleife, Tool-Calls, Effort, Schleifen-Schutz |
| `tools.py` | Werkzeuge: Dateien, Suche, Shell, Web |
| `skills.py` | Skills & Plugin-Befehle installieren, finden, verwalten |
| `dashboard.py` | System-Dashboard und Kontext-Regler |
| `estimate.py` | VRAM/RAM-Rechner für Modell + KV-Cache |
| `hw.py` | Hardware-Erkennung (GPU, CPU, RAM) |
| `security.py` | Ordner-Vertrauen, Geheimnisse, riskante Befehle, Audit-Log |
| `session.py` | Sitzungen speichern und fortsetzen |
| `context_view.py` | Aufteilung und Kürzung des Modellkontexts |
| `inspection.py` | Ansichten für Kontext (F3) und Ergebnis (F4) |
| `report.py` | Aufgabenergebnis: Diffs, Befehle, Teststatus |
| `android_sdk.py` · `fastboot.py` | SDK einrichten, Bootloader prüfen, einzelne Partitionen flashen |
| `android.py` | Android-Metadaten und interaktives A/B-OTA-Update |
| `ios.py` · `ios_inventory.py` | USB, Backup-Inventar, Prüfsummen, Vergleich und optionaler Studio-Start |
| `intent.py` | Befehle in normaler Sprache |
| `intro.py` | Matrix-Intro |
| `banner.py` · `horse.png` · `theme.py` | Pferdeporträt, Logo, Farbsystem |
| `ollama_client.py` · `config.py` | Ollama-API, Einstellungen |
| `__main__.py` | Einstiegspunkt `python -m dgkn_code` (Kommando `dgkn`) |

## Tests

```powershell
python -m pytest tests -q
```

## Lizenz

**`dgkn-code` ist ein Projekt von dgkn (DGKN@Labs).** KI hat die Entwicklung
unterstützt. Hinter der Auswahl der Funktionen, den Sicherheitsregeln, den
Tests und der Weiterentwicklung steckt viel persönliche Arbeit. Deshalb sollen
der Projektname und der vertraute Aufruf auch in Forks erhalten bleiben.

Die [DGKN Name Preservation License 1.0](LICENSE) erlaubt Nutzung, Änderungen
und Weitergabe, auch kommerziell. Für die Weitergabe der Anwendung, einschließlich
öffentlicher Forks, gelten insbesondere diese Bedingungen.

- Behalte **`dgkn-code`** als Projekt- und Paketnamen in Dokumentation und
  Paketmetadaten bei. Du darfst einen Zusatz für deine Variante verwenden.
- **`dgkn`** muss weiterhin die CLI starten. Weitere Befehle und Aliasse sind erlaubt.
- Kennzeichne geänderte Varianten als solche. Lege den vollständigen Lizenztext
  einschließlich des Urheberrechtshinweises bei.

> Copyright © 2026–2027 dgkn (DGKN@Labs)

Maßgeblich ist die [Lizenzdatei](LICENSE) des jeweiligen Stands. Die neue
Lizenz gilt ab dem Commit, der sie einführt. Für frühere, unter MIT erhaltene
Stände bleiben die damaligen Rechte bestehen. Die Versionsnummer allein
unterscheidet diese Stände nicht.
