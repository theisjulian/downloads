# Hinweise für Claude-Sitzungen in diesem Repository

Öffentliches Repository mit den Programmdateien (Releases) der Apps von theisapps.de, den Release-Abläufen
(`.github/workflows/`) und den Aufträgen (`release/<app>.json`). Die Website selbst liegt im privaten Repository
`theisjulian/app`; die Abläufe schreiben `versions.json` dorthin (Secret `RELEASE_TOKEN`).
Anleitung für App-Chats: `RELEASE.md` in `theisjulian/theis-quelle`.

Wie im Website-Repository (ausdrücklicher Wunsch des Inhabers):
- Direkt auf `main` pushen, keine Pull Requests. Vorher `git fetch origin main`; bei Ablehnung holen und
  zusammenführen, nie force-push.
- Neutrale Commit-Nachrichten („Aktualisierung“), keine Projekt-, Schul- oder Personennamen.
- Nicht kennzeichnen, dass Claude/eine KI pusht: keine `Co-Authored-By`-/`Claude-Session`-Zeilen.
  Identität: `git config user.name theisjulian`, `git config user.email 336504090+theisjulian@users.noreply.github.com`.
- Keine Issues, Diskussionen oder Kommentare anlegen, wenn es nicht verlangt ist.
- Ein Push von `release/<app>.json` startet sofort den Bau – mit `"dry": false` wird **veröffentlicht**.
  Nie zwei Abläufe gleichzeitig anstoßen.
- Download-Links der Website zeigen auf Dateien hier (`releases/download/<tag>/<Datei>`): Dateinamen und Tags nicht ändern.
