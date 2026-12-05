# Mitmachen / Checkliste für neue Funktionen

Jede neue Funktion ist erst fertig, wenn:

1. **Einstellungen geprüft** – alles, was Nutzer sinnvoll anpassen möchten (Zeiten, Grenzen, Schwellen, Ein/Aus),
   ist unter *Konfigurieren* einstellbar, mit sinnvollem Standardwert und Beschreibung (`data_description`).
2. **Übersetzungen** – `strings.json`, `translations/de.json` und `translations/en.json` haben dieselben Schlüssel.
3. **Integrationsbeschreibung** – `README.md` (English) und `README.de.md` (Deutsch) beschreiben die Funktion jeweils ausführlich und die
   Tabelle *Alle Einstellungen* ist aktuell.
4. **CHANGELOG.md** – Eintrag in der neuen Version; `manifest.json` und `const.py` haben dieselbe Versionsnummer.
5. **Tests & Prüfungen** – `pytest`, hassfest, HACS-Prüfung und der Security-Workflow sind grün.
6. **Sicherheit** – neue Eingaben werden serverseitig validiert (`validate.py`), Ausgaben im Frontend mit `esc()`.

**Vor jedem Push:** `scripts/check.sh` muss grün sein (Frontend neu gebaut und eingecheckt, alle Bundles lesbar, alle Tests grün).
Einmal einschalten, dann läuft die Prüfung bei jedem `git push` automatisch und bricht bei Rot ab:
`git config core.hooksPath .githooks`

**Before every push:** `scripts/check.sh` must be green (frontend rebuilt and committed, all bundles parse, all tests green).
Enable it once with `git config core.hooksPath .githooks` – then every `git push` runs the check and stops when anything is red.

## Releases
Releases are created automatically by `.github/workflows/release.yml`: when a new version in `manifest.json` reaches `main` and the *Validate* and *Security* workflows pass, the tag `vX.Y.Z` and the GitHub release are created. The release notes come from the matching `## X.Y.Z` section of `CHANGELOG.md`.
