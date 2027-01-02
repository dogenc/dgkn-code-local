# DGKN Code Local 3.0.0 · Ollama endurance report

[Release](https://github.com/dogenc/dgkn-code-local/releases/tag/v3.0.0) · [Test run](https://github.com/dogenc/dgkn-code-local/actions/runs/53191685293) · [Recorded results](endurance-3.0.0.json) · [Test implementation](https://github.com/dogenc/dgkn-code-local/blob/69048091e6fcb042dbb9b9092a3aa2183a09d20f/dgkn_code/operations.py)

A GitHub-hosted Ubuntu runner ran Ollama 0.11.10 and `qwen2.5-coder:1.5b` locally for 7,200 seconds. The `--endurance` exit status checks service availability and duration. It does not certify the quality of generated code.

| Measurement | Result |
| --- | ---: |
| Probes with a recorded availability error | 0 / 220 |
| Exact arithmetic answers | 141 / 198 (71.2%) |
| Coding rounds with all three tasks passed | 0 / 22 |
| 95th percentile of probe duration, including coding rounds | 22.76 s |
| Peak sampled DGKN process RSS | 70.9 MiB |

A coding round runs the same three Python exercises using the offline Docker sandbox. The original run retained an aggregate pass flag per round. Individual task scores and causes of failure cannot be recovered from these measurements. The repeated probes are not 220 independent programming challenges. Memory figures exclude Ollama and the test containers.

## Einordnung

Das Modell blieb im zweistündigen Test erreichbar. Bei 57 Rechenaufgaben entsprach die Antwort nicht exakt der erwarteten Zahl. In allen 22 Coding-Runden scheiterte mindestens eine Aufgabe. Aus der Aufzeichnung lässt sich nicht ableiten, welche der 66 Einzellösungen richtig waren oder ob Format, Ausführung oder Inhalt zur Ablehnung führten.

Für dieses Modell empfehlen wir, Diffs zu prüfen und die Ergebnisse mit eigenen Projekttests abzusichern. Der Lauf erlaubt keine Aussage über andere Modelle, vollständige Agentensitzungen oder reale Geräte.

## Reproduktion

Voraussetzungen sind ein lokaler Ollama-Dienst, Docker mit Linux-Containern und die installierte CLI. Die ersten beiden Befehle benötigen Netzwerkzugriff. Vergleiche den Modell-Digest in der Ausgabe von `nodes` mit dem [Messprotokoll](endurance-3.0.0.json).

```sh
docker pull python:3.12-slim
ollama pull qwen2.5-coder:1.5b
dgkn --ops nodes
dgkn --ops --model qwen2.5-coder:1.5b bench local
dgkn --ops --model qwen2.5-coder:1.5b soak 120 --coding --endurance
```

Der separate Befehl `bench local` zeigt Einzelwerte für eine neue Runde. Die Modellausgaben und die Laufzeiten können vom ursprünglichen Test abweichen.
