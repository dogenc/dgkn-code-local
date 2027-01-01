# DGKN Code Local 2.5.0

## Managed operations

Run `dgkn --ops console`, then type `lang en` and `help`. Use `status` to see your role and commands. Try `ask Explain binary search`, `plan Add a health check`, or `review` to inspect the working-tree diff. `quit` closes the console. For scripts, use `dgkn --ops --model MODEL ask "your question"`. Commands return JSON and a nonzero exit code on failure. Confirmation prompts require interactive input.

Set `DGKN_LANG=en` before launch for English help, model replies, the welcome panel, selected controls and approval buttons. Some menus, diagnostics and tool output remain German. The classic terminal and managed jobs have different permissions. Anyone controlling their own shell can change process settings. Use separate OS accounts and a controlled launcher for shared systems.

## Einstieg

Alle Beispiele laufen im aktuellen Projekt. Für Tests brauchst du einen lokalen Docker-Dienst mit Linux-Containern und ein bereits vorhandenes, vertrauenswürdiges Image mit Python, tar, sh und den Testabhängigkeiten. Das Standardimage `python:3.12-slim` enthält kein pytest. Ein minimales Beispiel für ein eigenes Image steht in [Dockerfile.ops](Dockerfile.ops). Der Build lädt Abhängigkeiten aus dem Netz. Die anschließenden Prüfungen laufen offline.

```powershell
docker build -t dgkn-pytest:local -f docs/Dockerfile.ops docs
$env:DGKN_SANDBOX_IMAGE = "dgkn-pytest:local"
dgkn --ops status
dgkn --ops test
dgkn --ops repair src/price.py "Rundung bei negativen Werten korrigieren"
dgkn --ops metrics
```

Unter Linux und macOS setzt du Variablen mit `export DGKN_SANDBOX_IMAGE=dgkn-pytest:local`. Docker muss über den lokalen Standardsocket erreichbar sein. Unter Windows nutzt DGKN die lokale Docker-Pipe.

## Reparatur und Rücknahme

DGKN kopiert eine gefilterte Projektauswahl für pytest in einen kurzlebigen Container. Keine Projekt-Mounts, kein Netzwerk, keine zusätzlichen Linux-Capabilities. Das Root-Dateisystem ist schreibgeschützt. Für temporäre Dateien stehen 512 MiB zur Verfügung. Der Container erhält maximal zwei CPUs, 1 GiB RAM und 128 Prozesse. Bei fehlendem Docker bricht der Auftrag ab.

Sind die Tests grün, endet die Reparatur sofort. Sonst erhält das lokale Modell die Fehlerausgabe und bis zu drei Versuche für **eine** Datei. Du prüfst Review und Diff. Erst nach Bestätigung ersetzt DGKN die unveränderte Ausgangsdatei und prüft das Projekt erneut. Bei einem Fehler stellt DGKN den alten Stand wieder her, sofern niemand die Datei zwischenzeitlich geändert hat. `dgkn --ops undo` bietet die letzte übernommene Reparatur des Projektpfads zur Rücknahme an. Die Sicherung ist verschlüsselt. Abbruch während eines Schreibvorgangs oder ein defektes Laufwerk können eine manuelle Wiederherstellung erfordern. Git bleibt empfehlenswert.

## Rollen und lokale Daten

| DGKN_ROLE | Freigaben |
| --- | --- |
| viewer | status, metrics, nodes, tasks, audit |
| developer | zusätzlich ask, plan, review, test, repair, undo, plugin, bench, soak und Notizen |
| admin | zusätzlich update und rollback |

Ohne Variable verwendet `--ops` developer. Eine explizite Rolle begrenzt den CLI-Einstieg auf `--ops`, Hilfe und Version. Ohne Rolle bleibt die klassische Sitzung inklusive freigegebener Host-Befehle verfügbar. Für verbindliche Richtlinien müssen Administratoren Umgebungsvariablen, Dateizugriff und Prozessstart außerhalb der CLI kontrollieren. Docker-Zugriff ist selbst privilegiert.

`~/.dgkn/operations` enthält lokale Daten. DGKN erzeugt getrennte Schlüssel für HMAC-SHA256 und Fernet. Auf Unix werden neue Schlüssel mit Modus 0600 angelegt. Alternativ vor dem ersten Start zwei unabhängige, URL-sicher Base64-kodierte 32-Byte-Schlüssel als `DGKN_AUDIT_KEY` und `DGKN_MEMORY_KEY` aus einem geschützten Speicher bereitstellen. Schlüssel sicher sichern. Ein Wechsel ohne Migration macht alte Daten unlesbar oder ungültig. Wer Schlüssel und Daten gemeinsam kontrolliert, kann sie verändern. Auf Windows die Zugriffsrechte des Profilordners prüfen.

- `dgkn --ops audit` prüft die verketteten Einträge. Den Wert von `checkpoint` extern aufbewahren. `dgkn --ops audit --anchor WERT` erkennt auch einen fehlenden früheren Stand. Aufträge außerhalb der viewer-Liste erhalten Start- und Abschlussereignisse. Reine Statusabfragen und abgewiesene Rollenprüfungen fehlen im Protokoll.
- `dgkn --ops metrics` aggregiert abgeschlossene Aufträge aus den letzten 1.000 Ereignissen. Laufzeiten in ms, Fehlerquote, verfügbare Ausgabetokens und höchster gemessener Prozessspeicher in Bytes. `DGKN_TELEMETRY=1` ergänzt lokale Messungen der klassischen Agentenschleife. Es erfolgt kein Upload. Die Ereignisdatenbank wächst weiter.
- `remember Für Python 3.12 pytest verwenden`, `recall pytest` und `forget 1` in der Konsole verwalten gemeinsame Notizen. Bis zu 250 Einträge mit je 4.096 Bytes, Ablauf nach 90 Tagen beim nächsten Zugriff. Keine automatische Übergabe an Modelle. Keine Geheimnisse eingeben. Kommandozeilenargumente können im Shell-Verlauf stehen.

## Modellverteilung

`DGKN_REPLICAS=http://127.0.0.1:11435,http://127.0.0.1:11436` ergänzt den primären Ollama-Server. `dgkn --ops nodes` zeigt den Bestand. Maximal acht lokale HTTP-Endpunkte inklusive primärem Server. Nur vertrauenswürdige Dienste oder selbst abgesicherte Tunnel verwenden. Gleicher Modellname und Digest sind erforderlich. Die Verteilung berücksichtigt aktive und bisherige Aufrufe im Prozess. Bei Verbindungsfehlern vor dem ersten Teilstück kann ein anderer Server übernehmen. Nach dem ersten Teilstück erfolgt kein erneuter Versand. Modellwahl und Metadaten benötigen weiterhin den primären Server. Keine Hochverfügbarkeitsgarantie.

## Plugins und Vergleichstests

Kopiere [quality.json](plugins/quality.json) nach `~/.dgkn/operations/plugins/quality.json`. Lege den Ordner bei Bedarf an. Starte `dgkn --ops plugin quality`. Vor der Ausführung siehst du die angeforderten Rechte und bestätigst sie. Das deklarative SDK erzeugt Manifeste mit `dgkn_code.plugin_sdk.manifest("quality", ["map", "compile", "pytest"])`. Bis zu acht Schritte aus map, metrics, compile, pytest und unittest. Beliebige Python-Imports oder Host-Shell-Befehle sind als Plugin-Schritte ausgeschlossen.

```shell
dgkn --ops tasks
dgkn --ops --model qwen2.5-coder:7b bench local
dgkn --ops bench other-agent.json
dgkn --ops --model qwen2.5-coder:7b soak 240 --coding
```

Für einen Vergleich jedem Agenten dieselben drei Aufgaben stellen. Pro Aufgabe genau eine Python-Funktion `solve(values)` als String unter dem jeweiligen JSON-Schlüssel `stable`, `runs`, `balance` speichern. Gleiches Image und gleiche Ressourcen verwenden. Die lokale Zeit enthält Modellerzeugung, die externe nur die Prüfung. Vergleiche die bestandenen Aufgaben. Drei öffentliche Übungen erlauben keine allgemeine Rangliste.

Der Dauertest akzeptiert 1 bis 1.440 Minuten. Er prüft Rechenantworten, wartet zwischen Durchläufen bis zu 30 Sekunden und bricht nach drei anfänglichen Fehlschlägen ab. Mit `--coding` startet er im ersten und danach in jedem zehnten Durchlauf die drei Codeaufgaben. Einzelmessungen bleiben im Protokoll. Prüfe am Ende Laufzeit, Fehler und 95. Perzentil. Ein eingerichteter Test belegt noch keinen erfolgreichen Langzeitbetrieb.

## Updates und CI

Nur in einem separaten, beschreibbaren venv verwenden. Der Herausgeber signiert ein gebautes Wheel offline mit `python scripts/sign_release.py PFAD_ZUM_WHEEL`. Dazu den privaten Ed25519-Schlüssel ausschließlich im Signierprozess als `DGKN_RELEASE_PRIVATE_KEY` bereitstellen (32 Rohbytes in Base64). Wheel, zugehörige Datei mit Endung `.whl.sig` und `wheel.txt` gehören zusammen in den GitHub-Release. Den öffentlichen Schlüssel über einen unabhängigen vertrauenswürdigen Kanal verteilen. Kein privater Schlüssel gehört ins Repository.

Mit `DGKN_ROLE=admin` und geprüftem `DGKN_RELEASE_PUBLIC_KEY` installiert `dgkn --ops update PFAD_ZUM_WHEEL` ein neueres, verifiziertes Paket. Ohne Pfad verwendet DGKN den neuesten GitHub-Release. `update --auto` ist für einen ausdrücklich konfigurierten Zeitplan vorgesehen und überspringt die Bestätigung. Abhängigkeiten werden nicht aktualisiert. `rollback` benötigt die zuvor im selben Cache gespeicherte signierte Version und prüft sie erneut. Nach einem Update die CLI neu starten. Ohne eingerichteten Herausgeberschlüssel und signierte Assets gibt es keine automatischen offiziellen Updates.

Die Quality-Matrix sieht Python 3.10 und 3.12 auf Linux, Windows und macOS vor. Lokale Tests decken weder die anderen Betriebssysteme noch reale Geräte oder einen mehrstündigen Modelllauf ab.
