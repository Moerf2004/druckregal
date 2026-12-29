"""
Druckregal – deine 3D-Druck-Bibliothek
Start:  python druckregal.py      (oder start.bat doppelklicken)
"""
import gzip
import hashlib
import hmac
import json
import zipfile
import re
import multiprocessing
import os
import secrets
import socket
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from concurrent.futures import ProcessPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote


def _ensure_deps():
    """Fehlende Bibliotheken (numpy, Pillow) beim ersten Start nachinstallieren."""
    try:
        import numpy  # noqa: F401
        import PIL  # noqa: F401
        return
    except ImportError:
        if os.name != "nt" or __name__ != "__main__":
            raise
    import ctypes
    r = ctypes.windll.user32.MessageBoxW(
        0, "Druckregal braucht noch die Bibliotheken numpy und Pillow.\n\n"
           "Jetzt automatisch aus dem Internet installieren? (ca. 1 Minute)",
        "Druckregal", 0x04 | 0x40)
    if r != 6:
        sys.exit(1)
    py = os.path.join(os.path.dirname(sys.executable), "python.exe")
    subprocess.call([py, "-m", "pip", "install", "--no-warn-script-location", "numpy", "pillow"])
    subprocess.call([py, "-m", "pip", "install", "--no-warn-script-location", "pywebview"])
    subprocess.Popen([sys.executable] + sys.argv)
    sys.exit(0)


_ensure_deps()
import analyzer  # noqa: E402

APP = "Druckregal"
VERSION = "2.9.1"

# Änderungen je Version (neueste zuerst) – wird im Programm unter „Was ist neu?“ angezeigt
CHANGELOG = [
    {"version": "2.9.1", "date": "29.12.2026", "changes": [
        "Neu: Druckregal auf dem Handy – im selben WLAN, solange Druckregal am PC läuft. Einschalten unter Einstellungen → Handy, dann den QR-Code mit dem Handy scannen",
        "Auf dem Handy: Modelle ansehen und suchen, als gedruckt abhaken (mit Filament-Abzug), Tags und Notizen, Druckliste, Favoriten und Filamentlager – und Dateien am PC im Slicer öffnen",
        "Über „Zum Startbildschirm hinzufügen“ in Chrome wird Druckregal zur App auf dem Handy",
        "Sicher: Ohne den Zugangscode kommt niemand an deine Bibliothek. Löschen, Verschieben, Umbenennen und Einstellungen gehen nur am PC. Der Handy-Zugriff ist aus, bis du ihn einschaltest",
    ]},
    {"version": "2.9.0", "date": "29.12.2026", "changes": [
        "Neu: Modelle als „Gedruckt“ abhaken – mit Datum und Anzahl. Die Druckhistorie steht im Detailbereich, die Kacheln zeigen „✓ 2×“. Neuer Filter „Noch nie gedruckt“ und Sortierung „Zuletzt gedruckt“",
        "Neu: Mehrere Modelle auswählen – mit Strg + Klick einzeln, mit Umschalt + Klick einen ganzen Bereich, Strg + A für alle. Dann zusammen verschieben, archivieren, löschen, taggen, als gedruckt markieren oder zur Druckliste",
        "Neu: Tags und Notizen für jedes Modell, z. B. „Geschenk“ oder „mit 0,2 mm drucken“. Die Suche findet beides, dazu gibt es einen Tag-Filter. Tags lassen sich in den Einstellungen umbenennen oder löschen",
        "Neu: Filamentlager in der Seitenleiste – Spulen mit Material, Farbe, Restmenge und Preis anlegen. Druckregal zeigt bei jedem Modell und in der Druckliste, ob dein Filament reicht",
        "Beim Abhaken als „Gedruckt“ kann Druckregal das verbrauchte Filament direkt von der passenden Spule abziehen",
    ]},
    {"version": "2.8.7", "date": "06.12.2026", "changes": [
        "Behoben: Ordner, deren Dateien alle im Archiv liegen, wurden leer angezeigt („Keine Dateien in diesem Ordner“), obwohl links eine Anzahl stand",
        "Ein Klick auf einen Ordner zeigt jetzt alle Dateien darin – archivierte sind blass und mit „ARCHIV“ markiert. „Alle Modelle“ blendet sie weiter aus",
    ]},
    {"version": "2.8.6", "date": "06.12.2026", "changes": [
        "Neu: Design „Modern“ mit Glasflächen, Farbverläufen und schwebender Seitenleiste – auswählbar unter Einstellungen → Design → Stil",
        "Dein bisheriges Design bleibt eingestellt und lässt sich dort jederzeit wieder auswählen",
    ]},
    {"version": "2.8.5", "date": "06.12.2026", "changes": [
        "Neu: Einstellungen → Allgemein → „Cache & Speicher“ zeigt, wie viel Platz Druckregal belegt, aufgeteilt nach 3D-Ansichten, Vorschaubildern, Slicer-Kopien und Update-Resten",
        "Neu: Jeder Bereich lässt sich einzeln oder komplett leeren – mit Erklärung, was dabei passiert. Deine Modelle, Einstellungen, Favoriten und die Druckliste bleiben immer erhalten",
    ]},
    {"version": "2.8.4", "date": "30.10.2026", "changes": [
        "Neu: „Mit Einstellungen öffnen …“ bei 3MF-Projekten – Schichthöhe, Füllung, Wände, Stützen, Brim, Druckplatte, Prime-Tower und Filamentfarben festlegen, bevor Bambu Studio öffnet",
        "Druckregal öffnet dafür eine Kopie mit deinen Werten – die Originaldatei bleibt unverändert",
    ]},
    {"version": "2.8.3", "date": "30.10.2026", "changes": [
        "Geändert: Ein Klick auf einen Ordner links zeigt nur die Dateien, die direkt in diesem Ordner liegen – ohne die Unterordner",
        "Neu: Beim Auswählen eines Ordners klappen links seine Unterordner auf"]},
    {"version": "2.8.2", "date": "24.10.2026", "changes": [
        "Neu: Entf-Taste löscht das ausgewählte Modell (mit Rückfrage, landet im Papierkorb)",
        "Neu: Löschen-Rückfrage lässt sich mit Enter bestätigen und mit Esc abbrechen",
        "Neu: Modelle per Gedrückthalten und Ziehen frei anordnen – die eigene Reihenfolge wird gespeichert",
        "Neu: In der Druckliste ändert Ziehen die Reihenfolge der Druckliste",
        "Geändert: Ordner (Projekte) stehen immer an erster Stelle – bei jeder Sortierung"]},
    {"version": "2.8.1", "date": "19.10.2026", "changes": [
        "Neu: Rechtsklick auf ein Modell öffnet ein Menü – z. B. zum Verschieben in einen anderen Ordner",
        "Neu: In Ordner verschieben: Ordner auswählen oder direkt einen neuen anlegen",
        "Neu: Nach einem Update startet Druckregal automatisch wieder",
        "Behoben: Der Neustart nach dem Update blieb manchmal aus, wenn das alte Fenster noch nicht ganz geschlossen war"]},
    {"version": "2.8", "date": "19.10.2026", "changes": [
        "Neu: Neu hinzugefügte Dateien stehen ganz oben und tragen ein „Neu“-Schild",
        "Neu: Das Schild verschwindet, sobald du das Modell angesehen hast (spätestens nach 14 Tagen)",
        "Neu: Hinweis „X neue Modelle seit dem letzten Mal“ mit „Alle als gesehen markieren“"]},
    {"version": "2.7.1", "date": "17.10.2026", "changes": [
        "Geändert: Test-Update – prüft, ob die automatische Update-Funktion über GitHub funktioniert",
    ]},
    {"version": "2.7", "date": "17.10.2026", "changes": [
        "Neu: Archiv – länger nicht benutzte Modelle werden aus der Liste ausgeblendet, die Dateien bleiben an ihrem Platz",
        "Neu: Zeitraum fürs Archiv einstellbar: nie, 7, 15 oder 30 Tage, 3, 6 oder 12 Monate",
        "Neu: Modelle von Hand archivieren und zurückholen, Sortierung „Zuletzt benutzt“",
    ]},
    {"version": "2.6", "date": "17.10.2026", "changes": [
        "Neu: Schalter „Ersteller-Fotos“ oben – aus: Slicer-Bilder der Dateien, an: Fotos der Ersteller (MakerWorld)",
    ]},
    {"version": "2.5", "date": "17.10.2026", "changes": [
        "Neu: Neue Designs: Klar, Weich und Galerie – mit Vorschaubildern in den Einstellungen",
        "Neu: Englische Sprache – umschaltbar unter Einstellungen → Allgemein",
        "Behoben: Projekt-Kennzeichnung behält ihre Farbe in allen Stilen",
    ]},
    {"version": "2.4.1", "date": "17.10.2026", "changes": [
        "Neu: Discord-Kontakt im Info-Reiter – Benutzername kopieren oder Discord öffnen",
    ]},
    {"version": "2.4", "date": "17.10.2026", "changes": [
        "Neu: Einstellungen in Reiter aufgeteilt – Allgemein, Design, Updates und Info",
        "Neu: Info-Reiter mit Version, Patchlog, Projektseite und Datenordner",
        "Behoben: Beim Wechsel des Farbdesigns sprang die Ansicht in die Einstellungen",
    ]},
    {"version": "2.3", "date": "17.10.2026", "changes": [
        "Neu: Portable Version als einzelne Druckregal_Portable.exe – herunterladen, doppelklicken, fertig",
        "Geändert: Die portable Version speichert ihre Daten im Ordner „Druckregal-Daten“ neben der .exe",
    ]},
    {"version": "2.2", "date": "17.10.2026", "changes": [
        "Neu: „Was ist neu?“-Button beim Update-Hinweis zeigt alle Änderungen",
        "Neu: Nach einem Update erscheint einmal eine Übersicht der Neuerungen",
        "Neu: Komplette Versionshistorie unter Einstellungen → Updates",
    ]},
    {"version": "2.1", "date": "17.10.2026", "changes": [
        "Neu: Automatische Updates über GitHub – Druckregal sucht selbst nach neuen Versionen",
        "Neu: Link zur Projektseite in den Einstellungen",
    ]},
    {"version": "2.0", "date": "16.10.2026", "changes": [
        "Geändert: Duplikate sind jetzt unter Einstellungen → Aufräumen",
    ]},
    {"version": "1.9", "date": "16.10.2026", "changes": [
        "Neu: Update-Funktion – neue Versionen werden erkannt und mit einem Klick installiert",
    ]},
    {"version": "1.8", "date": "16.10.2026", "changes": [
        "Neu: 8 Farbdesigns sowie Hell-, Dunkel- und System-Modus",
    ]},
    {"version": "1.7", "date": "16.10.2026", "changes": [
        "Neu: Duplikate finden (identisch und ähnliche Namen) und in den Papierkorb verschieben",
        "Neu: Löschen-Button in der Detailansicht",
    ]},
    {"version": "1.6", "date": "16.10.2026", "changes": [
        "Neu: Designer-Fotos aus MakerWorld-3MF als Vorschaubild, Bildergalerie, Vorschaubild wählbar",
        "Neu: Ordner mit mehreren STL-Dateien als Projekt zusammenfassen",
    ]},
    {"version": "1.5", "date": "16.10.2026", "changes": [
        "Behoben: Python-Prozesse blieben nach dem Schließen im Hintergrund",
        "Geändert: Nur noch eine Druckregal-Instanz gleichzeitig",
        "Geändert: Installer beendet ein laufendes Druckregal selbst",
    ]},
    {"version": "1.4", "date": "16.10.2026", "changes": [
        "Behoben: „Im Ordner zeigen“ öffnete bei Kommas oder Leerzeichen im Namen den falschen Ordner",
    ]},
    {"version": "1.3", "date": "16.10.2026", "changes": [
        "Neu: Dateien umbenennen (Stift-Symbol, Doppelklick oder F2)",
        "Neu: Portable Version ohne Installation",
    ]},
    {"version": "1.2", "date": "16.10.2026", "changes": [
        "Neu: Drehbare 3D-Ansicht mit Vollbild",
    ]},
    {"version": "1.1", "date": "16.10.2026", "changes": [
        "Neu: Windows-Installer und eigenes Programmsymbol",
        "Neu: „Aktualisieren“-Button (F5) und automatisches Erkennen neuer Dateien",
    ]},
    {"version": "1.0", "date": "16.10.2026", "changes": [
        "Erste Version: Bibliothek für STL, OBJ, 3MF und G-Code mit Vorschau, Druckzeit, Material und Kosten",
    ]},
]
HERE = os.path.dirname(os.path.abspath(__file__))
ICON = next((c for c in (os.path.join(HERE, "druckregal.ico"), os.path.join(HERE, "..", "druckregal.ico"))
             if os.path.exists(c)), None)
_ARG_DATA = next((sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == "--data"), None) \
    or os.environ.get("DRUCKREGAL_DATA")
PORTABLE = bool(_ARG_DATA) or os.path.exists(os.path.join(HERE, "..", "portable.ini"))
if _ARG_DATA:  # portable Einzel-.exe: Daten im Ordner neben der .exe
    DATA = os.path.abspath(_ARG_DATA)
    os.environ["DRUCKREGAL_DATA"] = DATA
elif PORTABLE:  # portable Version: alle Daten neben der Druckregal.exe
    DATA = os.path.abspath(os.path.join(HERE, "..", "Daten"))
elif os.name == "nt":
    DATA = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), APP)
else:
    DATA = os.path.join(os.path.expanduser("~"), ".druckregal")
THUMBS = os.path.join(DATA, "thumbs")
MESHES = os.path.join(DATA, "meshes")
CONFIG_FILE = os.path.join(DATA, "config.json")
CACHE_FILE = os.path.join(DATA, "cache.json")
CACHE_VERSION = 3

DEFAULT_SETTINGS = {
    "density": 1.24,        # g/cm³ (PLA)
    "infill": 15,           # % Füllung für Schätzungen
    "shell": 0.9,           # mm Wand/Deckschicht-Dicke für Schätzungen
    "rate": 22,             # g pro Stunde (Bambu Standard-Profil, grob)
    "overhead": 6,          # min Aufheizen/Kalibrieren
    "price": 20,            # € pro kg
    "color": "#E9A23B",     # Vorschaufarbe für STL/OBJ
    "slicer": "",           # Pfad zu Bambu Studio / OrcaSlicer (leer = automatisch)
    "prefer_photo": True,   # Designer-Foto (MakerWorld) als Vorschaubild bevorzugen
    "show_photos": False,   # Schalter: Ersteller-Fotos statt Slicer-Bilder auf den Kacheln
    "archive_after": 30,    # Tage ohne Nutzung bis ins Archiv (0 = nie)
    "mode": "dark",         # dark | light | auto
    "update_dir": "",       # zusätzlicher Ordner für Update-Pakete (leer = Downloads)
    "update_repo": "",      # GitHub-Projekt für Online-Updates (leer = eingebautes Projekt)
    "auto_online": True,    # automatisch online nach Updates suchen
    "seen_version": "",     # zuletzt gesehene Version (für „Neu in dieser Version“)
    "accent": "kupfer",     # Farbschema
    "style": "clean",       # Stil: clean | soft | gallery | studio | modern
    "lang": "de",           # Sprache: de | en
}

SLICER_GUESSES = [
    r"C:\Program Files\Bambu Studio\bambu-studio.exe",
    r"C:\Program Files\OrcaSlicer\orca-slicer.exe",
    r"C:\Program Files\OrcaSlicer\OrcaSlicer.exe",
]

WINDOW = None


def _load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, path)


def file_id(path):
    return hashlib.sha1(os.path.normcase(os.path.abspath(path)).encode("utf-8")).hexdigest()[:16]


# --------------------------------------------------------------------------
#  Bibliothek
# --------------------------------------------------------------------------
class Library:
    def __init__(self):
        os.makedirs(THUMBS, exist_ok=True)
        self.lock = threading.RLock()
        cfg = _load_json(CONFIG_FILE, {})
        self.sources = cfg.get("sources", [])
        self.favorites = set(cfg.get("favorites", []))
        self.queue = cfg.get("queue", [])
        self.order = cfg.get("order", [])     # eigene Reihenfolge (per Ziehen)
        self.settings = dict(DEFAULT_SETTINGS, **cfg.get("settings", {}))
        self.covers = cfg.get("covers", {})   # gewähltes Vorschaubild je Modell
        self.usage = cfg.get("usage", {})     # zuletzt benutzt (Zeitstempel) je Modell
        self.archived = cfg.get("archived", {})  # von Hand archivierte Modelle
        self.added = cfg.get("added", {})        # neu hinzugekommene Dateien (Zeitstempel), bis angesehen
        self.prints = cfg.get("prints", {})      # Druckhistorie je Modell: [{t, n, use:[{spool, g}]}]
        self.tags = cfg.get("tags", {})          # Tags je Modell: [str]
        self.notes = cfg.get("notes", {})        # Notiz je Modell
        self.spools = cfg.get("spools", [])      # Filamentlager
        self.remote = cfg.get("remote", {})      # Handy-Zugriff: {on, port, key}
        cache = _load_json(CACHE_FILE, {})
        self.cache = cache.get("files", {}) if cache.get("v") == CACHE_VERSION else {}
        self.models = {}
        self.version = 0
        self.progress = {"scanning": False, "done": 0, "total": 0, "current": "", "last": None}
        self.scan_count = 0
        self._quiet = False
        self._force = False   # alle Dateien neu analysieren (nach „Vorschaubilder leeren“)
        self._rescan = threading.Event()
        self._stop = False
        now = time.time()
        for path, rec in self.cache.items():
            self.models[rec["id"]] = rec
            self.usage.setdefault(rec["id"], now)   # Schonfrist für schon bekannte Dateien
        threading.Thread(target=self._scan_loop, daemon=True).start()
        self._rescan.set()

    # ---- Persistenz
    def save_config(self):
        with self.lock:
            _save_json(CONFIG_FILE, {"sources": self.sources, "favorites": sorted(self.favorites),
                                     "queue": self.queue, "order": self.order, "settings": self.settings, "covers": self.covers,
                                     "usage": self.usage, "archived": self.archived,
                                     "prints": self.prints, "tags": self.tags, "notes": self.notes, "spools": self.spools,
                                     "remote": self.remote,
                                     "added": {k: v for k, v in self.added.items()
                                               if time.time() - float(v) < NEW_DAYS * 86400}})

    def save_cache(self):
        with self.lock:
            _save_json(CACHE_FILE, {"v": CACHE_VERSION, "files": self.cache})

    # ---- Scannen
    def request_scan(self):
        self._rescan.set()

    def _scan_loop(self):
        while not self._stop:
            # alle 10 Minuten automatisch nach neuen Dateien schauen
            self._rescan.wait(timeout=600)
            self._rescan.clear()
            try:
                self._scan()
            except Exception as ex:
                print("Scan-Fehler:", ex)
            self.progress["scanning"] = False
            self.progress["current"] = ""

    def _scan(self):
        self.progress.update(scanning=True, done=0, total=0, current="Suche Dateien …")
        found = {}
        for src in list(self.sources):
            for root, dirs, files in os.walk(src):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for fn in files:
                    if fn.lower().endswith(analyzer.SUPPORTED) and not fn.startswith("~"):
                        p = os.path.join(root, fn)
                        try:
                            st = os.stat(p)
                        except OSError:
                            continue
                        found[p] = (st.st_mtime, st.st_size, src)
        with self.lock:
            removed = 0
            for p in list(self.cache):
                if p not in found:
                    rec = self.cache.pop(p)
                    self.models.pop(rec["id"], None)
                    removed += 1
            force, self._force = self._force, False
            todo = [p for p, (mt, sz, _) in found.items()
                    if force or p not in self.cache or self.cache[p]["mtime"] != mt or self.cache[p]["size"] != sz
                    or (self.cache[p]["ext"] == "3mf"
                        and (self.cache[p].get("info") or {}).get("v", 1) < analyzer.INFO_VERSION)]
            upgraded = sum(1 for p in todo if p in self.cache and self.cache[p]["mtime"] == found[p][0])
            added = sum(1 for p in todo if p not in self.cache)
            # „Neu“ nur für Dateien, die in einem schon bekannten Ordner dazukommen –
            # nicht beim ersten Einlesen eines Ordners oder beim Neu-Rendern.
            known = {r["source"] for r in self.cache.values()}
            fresh = set() if self._quiet else {p for p in todo if p not in self.cache and found[p][2] in known}
            self.version += 1
        self.scan_count += 1
        last = {"id": self.scan_count, "added": added, "changed": len(todo) - added - upgraded, "removed": removed}
        if self._quiet:
            last.update(added=0, changed=0, removed=0)
            self._quiet = False
        self.progress.update(total=len(todo), done=0)
        try:
            if todo:
                # Hilfsprozesse nur während der Analyse – danach werden sie sofort beendet,
                # damit kein Speicher belegt bleibt.
                workers = max(1, min(3, (os.cpu_count() or 2) - 1, len(todo)))
                with ProcessPoolExecutor(max_workers=workers) as pool:
                    self._analyze(pool, todo, found, fresh)
        finally:
            self.progress["last"] = last

    def _analyze(self, pool, todo, found, fresh=()):
        color = self.settings.get("color")
        futs = {}
        for p in todo:
            fid = file_id(p)
            futs[pool.submit(analyzer.analyze, p, os.path.join(THUMBS, fid), color)] = p
        last_save = time.time()
        for fut in as_completed(futs):
            p = futs[fut]
            mt, sz, src = found[p]
            try:
                info = fut.result()
            except Exception as ex:
                info = {"kind": os.path.splitext(p)[1][1:].lower(), "error": str(ex), "plates": [],
                        "filaments": [], "thumb": False}
            rec = {"id": file_id(p), "path": p, "name": os.path.splitext(os.path.basename(p))[0],
                   "ext": os.path.splitext(p)[1][1:].lower(), "mtime": mt, "size": sz, "source": src,
                   "rel": os.path.relpath(os.path.dirname(p), src).replace("\\", "/"), "info": info}
            if rec["rel"] == ".":
                rec["rel"] = ""
            with self.lock:
                self.cache[p] = rec
                self.models[rec["id"]] = rec
                self.usage.setdefault(rec["id"], time.time())
                if p in fresh:
                    self.added.setdefault(rec["id"], time.time())
                self.version += 1
            self.progress["done"] += 1
            self.progress["current"] = os.path.basename(p)
            if time.time() - last_save > 10:
                self.save_cache()
                last_save = time.time()
        self.save_cache()
        if fresh:
            self.save_config()

    def rename(self, mid, new_name):
        """Datei umbenennen (Endung bleibt). Gibt die neue ID zurück."""
        new_name = (new_name or "").strip().rstrip(". ")
        bad = set('<>:"/\\|?*') | {chr(i) for i in range(32)}
        if not new_name:
            raise ValueError("Der Name darf nicht leer sein.")
        if any(ch in bad for ch in new_name):
            raise ValueError('Diese Zeichen sind nicht erlaubt: < > : " / \\ | ? *')
        if new_name.upper() in {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}:
            raise ValueError("Dieser Name ist unter Windows reserviert.")
        with self.lock:
            rec = self.models.get(mid)
            if not rec:
                raise ValueError("Modell nicht gefunden.")
            old_path = rec["path"]
            ext = os.path.splitext(old_path)[1]
            if new_name.lower().endswith(ext.lower()):
                new_name = new_name[: -len(ext)]
            new_path = os.path.join(os.path.dirname(old_path), new_name + ext)
            if new_path == old_path:
                return mid
            if os.path.exists(new_path) and os.path.normcase(new_path) != os.path.normcase(old_path):
                raise ValueError("Es gibt in diesem Ordner schon eine Datei mit diesem Namen.")
            return self._relocate(rec, new_path)

    def _relocate(self, rec, new_path):
        """Datei verschieben/umbenennen und alle Verweise (Favorit, Liste, Bilder …) mitnehmen."""
        with self.lock:
            mid, old_path = rec["id"], rec["path"]
            shutil.move(old_path, new_path)
            nid = file_id(new_path)
            for fn in os.listdir(THUMBS):
                if fn == mid + ".png" or fn.startswith(mid + "_"):
                    try:
                        os.replace(os.path.join(THUMBS, fn), os.path.join(THUMBS, nid + fn[len(mid):]))
                    except OSError:
                        pass
            if os.path.isdir(MESHES):
                for fn in os.listdir(MESHES):
                    if fn.startswith(mid + "_"):
                        try:
                            os.remove(os.path.join(MESHES, fn))
                        except OSError:
                            pass
            st = os.stat(new_path)
            self.cache.pop(old_path, None)
            self.models.pop(mid, None)
            src = self.source_of(new_path)
            moves = {"favorites": mid in self.favorites, "cover": self.covers.pop(mid, None),
                     "added": self.added.pop(mid, None)}
            meta = {k: getattr(self, k).pop(mid, None) for k in ("prints", "tags", "notes")}
            self.favorites.discard(mid)
            self.usage.pop(mid, None)
            self.archived.pop(mid, None)
            if src is None:   # außerhalb aller Quellen → nicht mehr in der Bibliothek
                self.queue = [q for q in self.queue if q != mid]
                self.order = [q for q in self.order if q != mid]
            else:
                rel = os.path.relpath(os.path.dirname(new_path), src).replace("\\", "/")
                rec = dict(rec, id=nid, path=new_path, source=src, rel="" if rel == "." else rel,
                           name=os.path.splitext(os.path.basename(new_path))[0],
                           mtime=st.st_mtime, size=st.st_size)
                self.cache[new_path] = rec
                self.models[nid] = rec
                if moves["favorites"]:
                    self.favorites.add(nid)
                self.queue = [nid if q == mid else q for q in self.queue]
                self.order = [nid if q == mid else q for q in self.order]
                if moves["cover"] is not None:
                    self.covers[nid] = moves["cover"]
                if moves["added"] is not None:
                    self.added[nid] = moves["added"]
                for k, v in meta.items():
                    if v:
                        getattr(self, k)[nid] = v
                self.usage[nid] = time.time()
            self.version += 1
        self.save_config()
        self.save_cache()
        return nid if src is not None else None

    def source_of(self, path):
        p = os.path.normcase(os.path.abspath(path))
        best = None
        for src in self.sources:
            sp = os.path.normcase(os.path.abspath(src))
            if p.startswith(sp.rstrip("\\/") + os.sep) and (best is None or len(src) > len(best)):
                best = src
        return best

    def move(self, ids, dest):
        """Dateien in einen anderen Ordner verschieben."""
        dest = os.path.abspath(dest or "")
        if not os.path.isdir(dest):
            raise ValueError("Zielordner nicht gefunden.")
        moved, errors = {}, []
        for mid in ids:
            rec = self.models.get(mid)
            if not rec:
                continue
            target = os.path.join(dest, os.path.basename(rec["path"]))
            if os.path.normcase(os.path.dirname(rec["path"])) == os.path.normcase(dest):
                moved[mid] = mid
                continue
            if os.path.exists(target):
                errors.append(f"{rec['name']}: Im Zielordner gibt es schon eine Datei mit diesem Namen.")
                continue
            try:
                moved[mid] = self._relocate(rec, target)
            except PermissionError:
                errors.append(f"{rec['name']}: Die Datei ist gerade geöffnet (z. B. in Bambu Studio).")
            except OSError as ex:
                errors.append(f"{rec['name']}: {ex}")
        return moved, errors

    def folders(self):
        """Alle Ordner der Quellen (für „In Ordner verschieben“)."""
        out = []
        for src in list(self.sources):
            out.append({"source": src, "rel": "", "path": src})
            for root, dirs, _ in os.walk(src):
                dirs[:] = sorted(d for d in dirs if not d.startswith("."))
                for d in dirs:
                    p = os.path.join(root, d)
                    out.append({"source": src, "rel": os.path.relpath(p, src).replace("\\", "/"), "path": p})
                if len(out) > 3000:
                    break
        order = {src: i for i, src in enumerate(self.sources)}
        out.sort(key=lambda f: (order.get(f["source"], 0), [x.lower() for x in f["rel"].split("/")] if f["rel"] else []))
        return out

    def mkdir(self, parent, name):
        name = (name or "").strip().rstrip(". ")
        if not name or any(ch in set('<>:"/\\|?*') for ch in name):
            raise ValueError('Ungültiger Ordnername (nicht erlaubt: < > : " / \\ | ? *).')
        if self.source_of(os.path.join(parent, name)) is None:
            raise ValueError("Der Ordner muss in einer deiner Quellen liegen.")
        p = os.path.join(parent, name)
        os.makedirs(p, exist_ok=True)
        return p

    # ---- Duplikate
    def _ensure_hashes(self):
        """Inhalts-Prüfsumme nur für Dateien berechnen, deren Größe mehrfach vorkommt."""
        with self.lock:
            recs = list(self.models.values())
        by_size = {}
        for r in recs:
            by_size.setdefault(r["size"], []).append(r)
        for size, group in by_size.items():
            if len(group) < 2 or size == 0:
                continue
            for r in group:
                if r.get("hash") and r.get("hash_mtime") == r["mtime"]:
                    continue
                try:
                    h = hashlib.sha1()
                    with open(r["path"], "rb") as f:
                        for chunk in iter(lambda: f.read(1 << 20), b""):
                            h.update(chunk)
                    r["hash"], r["hash_mtime"] = h.hexdigest(), r["mtime"]
                except OSError:
                    pass

    @staticmethod
    def _base_name(name):
        n = name.lower().strip()
        for _ in range(3):
            n2 = re.sub(r"\s*[\(\[]\d{1,3}[\)\]]\s*$", "", n)          # Name(2), Name (3), Name[1]
            n2 = re.sub(r"(\s*-\s*|\s+|_)(kopie|copy)(\s*\(?\d+\)?)?$", "", n2)  # - Kopie, _copy
            n2 = re.sub(r"^(kopie von|copy of)\s+", "", n2)
            if n2 == n:
                break
            n = n2
        return re.sub(r"[\s_\-]+", " ", n).strip()

    def duplicates(self):
        self._ensure_hashes()
        with self.lock:
            recs = list(self.models.values())
        exact, seen = [], set()
        by_hash = {}
        for r in recs:
            if r.get("hash") and r.get("hash_mtime") == r["mtime"]:
                by_hash.setdefault((r["hash"], r["size"]), []).append(r)
        for g in by_hash.values():
            if len(g) > 1:
                exact.append([r["id"] for r in g])
                seen.update(r["id"] for r in g)
        by_name = {}
        for r in recs:
            by_name.setdefault((self._base_name(r["name"]), r["ext"]), []).append(r)
        similar = []
        for (base, ext), g in by_name.items():
            if len(g) < 2 or not base:
                continue
            ids = [r["id"] for r in g]
            # Gruppen, die komplett identisch sind, stehen schon bei "exakt"
            if any(set(ids) <= set(e) for e in exact):
                continue
            similar.append(ids)
        return {"exact": exact, "similar": similar}

    def delete(self, ids):
        """Dateien in den Papierkorb verschieben und aus der Bibliothek entfernen."""
        done, errors = [], []
        for mid in ids:
            rec = self.get(mid)
            if not rec:
                continue
            try:
                to_trash(rec["path"])
            except Exception as ex:
                errors.append(f"{rec['name']}: {ex}")
                continue
            done.append(mid)
            with self.lock:
                self.cache.pop(rec["path"], None)
                self.models.pop(mid, None)
                self.favorites.discard(mid)
                self.queue = [q for q in self.queue if q != mid]
                self.order = [q for q in self.order if q != mid]
                self.covers.pop(mid, None)
                self.usage.pop(mid, None)
                self.archived.pop(mid, None)
                self.added.pop(mid, None)
                self.prints.pop(mid, None)
                self.tags.pop(mid, None)
                self.notes.pop(mid, None)
                self.version += 1
            for folder in (THUMBS, MESHES):
                if os.path.isdir(folder):
                    for fn in os.listdir(folder):
                        if fn.startswith(mid + ".") or fn.startswith(mid + "_"):
                            try:
                                os.remove(os.path.join(folder, fn))
                            except OSError:
                                pass
        self.save_config()
        self.save_cache()
        return done, errors

    def touch(self, mid, unarchive=True):
        """Modell als benutzt markieren (setzt die Archiv-Uhr zurück)."""
        with self.lock:
            if mid in self.models:
                self.usage[mid] = time.time()
                if unarchive:
                    self.archived.pop(mid, None)
                self.version += 1

    def rerender_meshes(self):
        """Nach Änderung der Vorschaufarbe: STL/OBJ neu rendern."""
        with self.lock:
            for p in [p for p, r in self.cache.items() if r["ext"] in ("stl", "obj")]:
                rec = self.cache.pop(p)
                self.models.pop(rec["id"], None)
            self.version += 1
            self._quiet = True
        shutil.rmtree(MESHES, ignore_errors=True)
        self.request_scan()

    def clear_thumbs(self):
        """Vorschaubilder löschen und alle Modelle im Hintergrund neu analysieren.
        Die Modelle bleiben dabei in der Liste sichtbar."""
        with self.lock:
            self._force = True
            self._quiet = True
            self.version += 1
        res = _clear_dir(THUMBS)
        os.makedirs(THUMBS, exist_ok=True)
        self.request_scan()
        return res

    # ---- Gedruckt-Status
    def _spool(self, sid):
        return next((sp for sp in self.spools if sp.get("id") == sid), None)

    def mark_printed(self, ids, n=1, t=None, use=None):
        """Druck(e) eintragen. use = [{spool, g}] wird von den Spulen abgezogen (nur bei einem Modell)."""
        n = max(1, min(999, int(n or 1)))
        t = float(t) if t else time.time()
        with self.lock:
            ids = [i for i in ids if i in self.models]
            for i in ids:
                entry = {"t": t, "n": n}
                if use and len(ids) == 1:
                    taken = []
                    for u in use:
                        sp = self._spool(u.get("spool"))
                        g = max(0.0, float(u.get("g") or 0))
                        if sp is None or g <= 0:
                            continue
                        g = round(min(g, float(sp.get("rest") or 0)), 1)
                        sp["rest"] = round(float(sp.get("rest") or 0) - g, 1)
                        taken.append({"spool": sp["id"], "g": g})
                    if taken:
                        entry["use"] = taken
                self.prints.setdefault(i, []).append(entry)
                self.usage[i] = time.time()
                self.archived.pop(i, None)
            self.version += 1
        self.save_config()
        return ids

    def unmark_printed(self, mid, index=None):
        """Einen Eintrag (Standard: den letzten) aus der Druckhistorie entfernen.
        Abgezogenes Filament kommt zurück auf die Spule."""
        with self.lock:
            log = self.prints.get(mid) or []
            if not log:
                return False
            i = len(log) - 1 if index is None else int(index)
            if not 0 <= i < len(log):
                return False
            e = log.pop(i)
            for u in e.get("use") or []:
                sp = self._spool(u.get("spool"))
                if sp is not None:
                    sp["rest"] = round(min(float(sp.get("total") or 0) or 1e9, float(sp.get("rest") or 0) + float(u.get("g") or 0)), 1)
            if not log:
                self.prints.pop(mid, None)
            self.version += 1
        self.save_config()
        return True

    # ---- Tags & Notizen
    @staticmethod
    def _clean_tag(t):
        t = re.sub(r"\s+", " ", str(t or "")).strip().lstrip("#").strip()
        return t[:40]

    def set_tags(self, ids, add=(), remove=(), replace=None):
        add = [x for x in (self._clean_tag(t) for t in add) if x]
        rm = {self._clean_tag(t).lower() for t in remove}
        with self.lock:
            for i in ids:
                if i not in self.models:
                    continue
                cur = list(self.tags.get(i) or []) if replace is None else []
                if replace is not None:
                    add2 = [x for x in (self._clean_tag(t) for t in replace) if x]
                else:
                    add2 = add
                cur = [x for x in cur if x.lower() not in rm]
                for x in add2:
                    if x.lower() not in {c.lower() for c in cur}:
                        cur.append(x)
                if cur:
                    self.tags[i] = cur[:30]
                else:
                    self.tags.pop(i, None)
            self.version += 1
        self.save_config()

    def rename_tag(self, old, new):
        """Tag überall umbenennen – leerer neuer Name löscht ihn."""
        old_l = self._clean_tag(old).lower()
        new = self._clean_tag(new)
        n = 0
        with self.lock:
            for i, lst in list(self.tags.items()):
                if not any(x.lower() == old_l for x in lst):
                    continue
                n += 1
                out = []
                for x in lst:
                    x = new if x.lower() == old_l else x
                    if x and x.lower() not in {o.lower() for o in out}:
                        out.append(x)
                if out:
                    self.tags[i] = out
                else:
                    self.tags.pop(i, None)
            self.version += 1
        self.save_config()
        return n

    def set_note(self, mid, text):
        text = str(text or "").strip()[:5000]
        with self.lock:
            if mid not in self.models:
                return
            if text:
                self.notes[mid] = text
            else:
                self.notes.pop(mid, None)
            self.version += 1
        self.save_config()

    # ---- Filamentlager
    def save_spool(self, d):
        def num(k, lo=0.0, hi=1e6, default=0.0):
            try:
                return round(max(lo, min(hi, float(d.get(k)))), 2)
            except (TypeError, ValueError):
                return default
        color = str(d.get("color") or "#888888")
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
            color = "#888888"
        total = num("total", 1, 100000, 1000.0)
        sp = {"material": str(d.get("material") or "PLA").strip()[:30] or "PLA",
              "brand": str(d.get("brand") or "").strip()[:60],
              "name": str(d.get("name") or "").strip()[:60],
              "color": color.upper(), "total": total,
              "rest": min(num("rest", 0, 100000, total), total), "price": num("price", 0, 100000, 0.0),
              "note": str(d.get("note") or "").strip()[:500]}
        with self.lock:
            old = self._spool(d.get("id")) if d.get("id") else None
            if old is not None:
                old.update(sp)
                sp = old
            else:
                sp["id"] = hashlib.sha1(f"{time.time()}{len(self.spools)}".encode()).hexdigest()[:10]
                sp["created"] = time.time()
                self.spools.append(sp)
            self.version += 1
        self.save_config()
        return sp

    def delete_spool(self, sid):
        with self.lock:
            self.spools = [sp for sp in self.spools if sp.get("id") != sid]
            self.version += 1
        self.save_config()

    # ---- Aufbereitung für die Oberfläche
    def enrich(self, rec):
        s = self.settings
        inf = rec.get("info") or {}
        out = {
            "id": rec["id"], "name": rec["name"], "ext": rec["ext"], "size": rec["size"], "mtime": rec["mtime"],
            "source": rec["source"], "rel": rec["rel"], "path": rec["path"],
            "thumb": bool(inf.get("thumb")), "sliced": bool(inf.get("sliced")),
            "dims": inf.get("dims"), "volume": inf.get("volume_mm3"), "triangles": inf.get("triangles"),
            "multicolor": bool(inf.get("multicolor")), "error": inf.get("error"),
            "printer": inf.get("printer") or "", "layer_height": inf.get("layer_height"),
            "infill": inf.get("infill"), "slicer": inf.get("slicer") or "", "title": inf.get("title") or "",
            "designer": inf.get("designer") or "", "length_m": inf.get("length_m"),
            "fav": rec["id"] in self.favorites, "queued": rec["id"] in self.queue,
            "photos": inf.get("photos") or 0,
            "tags": list(self.tags.get(rec["id"]) or []), "note": self.notes.get(rec["id"]) or "",
        }
        log = self.prints.get(rec["id"]) or []
        out["print_log"] = [{"t": e.get("t"), "n": e.get("n", 1), "g": round(sum(u.get("g", 0) for u in e.get("use") or []), 1)}
                            for e in log]
        out["prints"] = sum(int(e.get("n", 1) or 1) for e in log)
        out["last_printed"] = max((float(e.get("t") or 0) for e in log), default=0) or None
        cov = self.covers.get(rec["id"])
        if cov is None:
            cov = "m1" if out["photos"] and s.get("prefer_photo", True) else "plate"
        if cov.startswith("m") and int(cov[1:] or 0) > out["photos"]:
            cov = "plate"
        out["cover"] = cov
        out["cover_set"] = rec["id"] in self.covers
        last = max(float(self.usage.get(rec["id"], 0) or 0), float(rec.get("mtime") or 0))
        out["last_used"] = last
        days = int(s.get("archive_after") or 0)
        auto = days > 0 and time.time() - last > days * 86400 and not out["fav"] and not out["queued"]
        out["archived"] = rec["id"] in self.archived or auto
        ts = self.added.get(rec["id"])
        out["added"] = float(ts) if ts and time.time() - float(ts) < NEW_DAYS * 86400 else 0
        out["new"] = bool(out["added"])
        if out["new"]:
            out["archived"] = False
        filaments = [dict(f) for f in inf.get("filaments") or []]
        out["filaments"] = filaments
        weight, tsec, est = inf.get("weight_g"), inf.get("time_s"), False
        if not inf.get("sliced") and inf.get("volume_mm3"):
            V = inf["volume_mm3"]
            A = inf.get("area_mm2") or 0
            dens = inf.get("density") or float(s["density"])
            infill = (inf.get("infill") if inf.get("infill") is not None else float(s["infill"])) / 100.0
            shell = inf.get("shell_mm") or float(s["shell"])
            sv = min(V, A * shell)
            weight = (sv + (V - sv) * infill) * dens / 1000.0
            tsec = float(s["overhead"]) * 60 + weight / max(float(s["rate"]), 0.1) * 3600
            est = True
        out["weight"] = round(weight, 1) if weight else None
        out["time"] = round(tsec) if tsec else None
        out["estimated"] = est
        out["cost"] = round(weight / 1000 * float(s["price"]), 2) if weight else None
        out["materials"] = sorted({(f.get("type") or "").upper() for f in filaments if f.get("type")})
        plates = []
        for p in inf.get("plates") or []:
            plates.append({"index": p["index"], "time": p.get("time_s"), "weight": p.get("weight_g"),
                           "thumb": bool(p.get("thumb")), "filaments": p.get("filaments") or [],
                           "objects": p.get("objects") or [],
                           "cost": round(p["weight_g"] / 1000 * float(s["price"]), 2) if p.get("weight_g") else None})
        out["plates"] = plates
        return out

    def all_models(self):
        with self.lock:
            return [self.enrich(r) for r in self.models.values()]

    def get(self, mid):
        with self.lock:
            return self.models.get(mid)


LIB = None


# --------------------------------------------------------------------------
#  Systemaktionen
# --------------------------------------------------------------------------
def find_slicer():
    p = LIB.settings.get("slicer") or ""
    if p and os.path.exists(p):
        return p
    for g in SLICER_GUESSES:
        if os.path.exists(g):
            return g
    return ""


def to_trash(path):
    """Datei in den Windows-Papierkorb verschieben (wiederherstellbar)."""
    if not os.path.exists(path):
        raise OSError("Datei nicht gefunden")
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class SHFILEOPSTRUCTW(ctypes.Structure):
            _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", ctypes.c_wchar_p),
                        ("pTo", ctypes.c_wchar_p), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                        ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", ctypes.c_wchar_p)]
        buf = ctypes.create_unicode_buffer(os.path.abspath(path) + "\0")  # doppelt nullterminiert
        op = SHFILEOPSTRUCTW()
        op.wFunc = 3  # FO_DELETE
        op.pFrom = ctypes.cast(buf, ctypes.c_wchar_p)
        op.fFlags = 0x40 | 0x10 | 0x04 | 0x400  # ALLOWUNDO | NOCONFIRMATION | SILENT | NOERRORUI
        r = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        if r != 0 or op.fAnyOperationsAborted or os.path.exists(path):
            raise OSError("Konnte nicht in den Papierkorb verschoben werden (Datei geöffnet?)")
    else:
        trash = os.path.join(DATA, "Papierkorb")
        os.makedirs(trash, exist_ok=True)
        dst = os.path.join(trash, os.path.basename(path))
        i = 1
        while os.path.exists(dst):
            b, e = os.path.splitext(os.path.basename(path))
            dst = os.path.join(trash, f"{b} ({i}){e}")
            i += 1
        shutil.move(path, dst)


def _detached(args):
    """Fremdprogramm starten, das unabhängig von Druckregal weiterläuft."""
    if os.name == "nt":
        # CREATE_BREAKAWAY_FROM_JOB | CREATE_NO_WINDOW | DETACHED_PROCESS
        try:
            subprocess.Popen(args, creationflags=0x01000000 | 0x00000008, close_fds=True)
        except OSError:
            subprocess.Popen(args, creationflags=0x00000008, close_fds=True)
    else:
        subprocess.Popen(args)


def open_file(path, with_slicer=True):
    sl = find_slicer() if with_slicer else ""
    if sl:
        _detached([sl, path])
    elif os.name == "nt":
        _detached(["cmd", "/c", "start", "", path])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


# --------------------------------------------------------------------------
#  Druckeinstellungen für Bambu Studio / OrcaSlicer (nur 3MF-Projekte)
# --------------------------------------------------------------------------
# Schlüssel aus Metadata/project_settings.config, die man im Fenster ändern kann.
# "process": gehört zum Prozess-Profil (wird in different_settings_to_system vermerkt)
PRINT_KEYS = {
    "layer_height":          {"kind": "float", "process": True},
    "sparse_infill_density": {"kind": "percent", "process": True},
    "sparse_infill_pattern": {"kind": "enum", "process": True},
    "wall_loops":            {"kind": "int", "process": True},
    "top_shell_layers":      {"kind": "int", "process": True},
    "bottom_shell_layers":   {"kind": "int", "process": True},
    "enable_support":        {"kind": "bool", "process": True},
    "support_type":          {"kind": "enum", "process": True},
    "brim_type":             {"kind": "enum", "process": True},
    "enable_prime_tower":    {"kind": "bool", "process": True},
    "curr_bed_type":         {"kind": "enum", "process": False},
}
PRINT_ENUMS = {
    "sparse_infill_pattern": ["grid", "gyroid", "cubic", "honeycomb", "adaptivecubic", "triangles", "tri-hexagon",
                              "crosshatch", "lightning", "zig-zag", "line", "3dhoneycomb", "concentric"],
    "support_type": ["normal(auto)", "tree(auto)", "normal(manual)", "tree(manual)"],
    "brim_type": ["auto_brim", "no_brim", "outer_only", "inner_only", "outer_and_inner", "brim_ears"],
    "curr_bed_type": ["Textured PEI Plate", "Cool Plate", "Engineering Plate", "High Temp Plate", "Supertack Plate"],
}
COPY_DIR = os.path.join(DATA, "Slicer-Kopien")


# --------------------------------------------------------------------------
#  Cache & Speicher (Einstellungen → Allgemein)
# --------------------------------------------------------------------------
# config.json (Quellen, Einstellungen, Favoriten, Druckliste, Reihenfolge …) wird hier NIE angefasst.
CACHE_PARTS = {
    "meshes": [MESHES],
    "thumbs": [THUMBS],
    "copies": [COPY_DIR],
    "updates": [os.path.join(DATA, "updates"), os.path.join(DATA, "backup")],
}


def _dir_size(path):
    total = n = 0
    for root, _dirs, files in os.walk(path):
        for fn in files:
            try:
                total += os.path.getsize(os.path.join(root, fn))
                n += 1
            except OSError:
                pass
    return total, n


def _clear_dir(path):
    """Inhalt eines Cache-Ordners löschen. Gibt (freigegebene Bytes, nicht löschbare Dateien) zurück."""
    freed = failed = 0
    if not os.path.isdir(path):
        return freed, failed
    for root, dirs, files in os.walk(path, topdown=False):
        for fn in files:
            fp = os.path.join(root, fn)
            try:
                sz = os.path.getsize(fp)
                os.remove(fp)
                freed += sz
            except OSError:
                failed += 1
        for dn in dirs:
            try:
                os.rmdir(os.path.join(root, dn))
            except OSError:
                pass
    return freed, failed


def cache_info():
    parts = {}
    for k, dirs in CACHE_PARTS.items():
        b = n = 0
        for d in dirs:
            db, dn = _dir_size(d)
            b += db
            n += dn
        parts[k] = {"bytes": b, "files": n}
    total, _ = _dir_size(DATA)
    keep = 0
    for f in (CONFIG_FILE, CACHE_FILE):
        try:
            keep += os.path.getsize(f)
        except OSError:
            pass
    return {"parts": parts, "total": total, "keep": keep,
            "other": max(0, total - keep - sum(p["bytes"] for p in parts.values())), "dir": DATA}


def cache_clear(which, lib):
    freed = failed = 0
    for k in which:
        if k not in CACHE_PARTS:
            continue
        if k == "thumbs":
            b, f = lib.clear_thumbs()
        else:
            b = f = 0
            for d in CACHE_PARTS[k]:
                db, df = _clear_dir(d)
                b += db
                f += df
        freed += b
        failed += f
    return {"freed": freed, "failed": failed}


def _read_project_settings(z):
    n = next((n for n in z.namelist() if n.lower() == "metadata/project_settings.config"), None)
    if not n:
        return None, {}
    try:
        return n, json.loads(z.read(n).decode("utf-8", "replace"))
    except ValueError:
        return n, {}


def print_settings_get(path):
    """Aktuelle Druckeinstellungen einer 3MF fürs Einstellungsfenster."""
    with zipfile.ZipFile(path) as z:
        n, ps = _read_project_settings(z)
    if n is None:
        raise ValueError("Diese 3MF enthält keine Slicer-Einstellungen (nicht mit Bambu Studio / OrcaSlicer erstellt).")
    vals = {}
    for k, spec in PRINT_KEYS.items():
        v = ps.get(k)
        if isinstance(v, list):
            v = v[0] if v else None
        if v is None:
            continue
        v = str(v)
        try:
            if spec["kind"] == "float":
                vals[k] = float(v)
            elif spec["kind"] == "percent":
                vals[k] = float(v.rstrip("%"))
            elif spec["kind"] == "int":
                vals[k] = int(float(v))
            elif spec["kind"] == "bool":
                vals[k] = v.strip().lower() in ("1", "true")
            else:
                vals[k] = v
        except ValueError:
            pass
    cols = ps.get("filament_colour") or []
    types = ps.get("filament_type") or []
    fil = [{"color": c, "type": types[i] if i < len(types) else ""} for i, c in enumerate(cols)]
    return {"values": vals, "filaments": fil, "enums": PRINT_ENUMS,
            "printer": ps.get("printer_settings_id") or "", "process": ps.get("print_settings_id") or ""}


def _fmt_setting(k, v):
    kind = PRINT_KEYS[k]["kind"]
    if kind == "float":
        f = float(v)
        if not 0.04 <= f <= 1.0:
            raise ValueError("Schichthöhe muss zwischen 0,04 und 1 mm liegen")
        return ("%.3f" % f).rstrip("0").rstrip(".")
    if kind == "percent":
        f = float(v)
        if not 0 <= f <= 100:
            raise ValueError("Füllung muss zwischen 0 und 100 % liegen")
        return ("%g" % f) + "%"
    if kind == "int":
        i = int(float(v))
        if not 0 <= i <= 100:
            raise ValueError("Ungültige Anzahl")
        return str(i)
    if kind == "bool":
        return "1" if v else "0"
    v = str(v)
    if v not in PRINT_ENUMS[k]:
        raise ValueError("Ungültiger Wert für " + k)
    return v


def _drop_overrides(xml, keys):
    """Objekt-/Teil-eigene Werte für geänderte Schlüssel entfernen, damit die neuen Werte überall gelten."""
    for k in keys:
        xml = re.sub(r'[ \t]*<metadata key="%s" value="[^"]*"\s*/>\r?\n?' % re.escape(k), "", xml)
    return xml


def print_settings_apply(path, values, colors):
    """Kopie der 3MF mit geänderten Einstellungen schreiben. Das Original bleibt unverändert."""
    changes = {}
    for k, v in (values or {}).items():
        if k in PRINT_KEYS and v is not None:
            changes[k] = _fmt_setting(k, v)
    with zipfile.ZipFile(path) as z:
        n_ps, ps = _read_project_settings(z)
        if n_ps is None or not ps:
            raise ValueError("Diese 3MF enthält keine Slicer-Einstellungen.")
        changed = [k for k, v in changes.items() if str(ps.get(k)) != v]
        for k in changed:
            ps[k] = changes[k]
        if isinstance(colors, list) and isinstance(ps.get("filament_colour"), list):
            fc = ps["filament_colour"]
            for i, c in enumerate(colors[:len(fc)]):
                if isinstance(c, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?", c) and c.upper() != str(fc[i]).upper():
                    fc[i] = c.upper()
        # Geänderte Prozesswerte im Profil als "abweichend" vermerken
        diff = ps.get("different_settings_to_system")
        proc = [k for k in changed if PRINT_KEYS[k]["process"]]
        if proc and isinstance(diff, list) and diff:
            have = [x for x in str(diff[0]).split(";") if x]
            diff[0] = ";".join(have + [k for k in proc if k not in have])
        base = os.path.splitext(os.path.basename(path))[0]
        os.makedirs(COPY_DIR, exist_ok=True)
        dst = os.path.join(COPY_DIR, base + ".3mf")
        i = 2
        while True:
            try:
                tmp = dst + ".tmp"
                _write_3mf_copy(z, tmp, n_ps, ps, changed)
                os.replace(tmp, dst)
                break
            except PermissionError:  # Kopie ist noch in Bambu Studio geöffnet
                try:
                    os.remove(tmp)
                except OSError:
                    pass
                if i > 20:
                    raise
                dst = os.path.join(COPY_DIR, f"{base} ({i}).3mf")
                i += 1
    return dst


def _write_3mf_copy(z, dst, n_ps, ps, changed):
    drop_gcode = True  # alte Slice-Ergebnisse passen nicht mehr zu den neuen Einstellungen
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as out:
        for info in z.infolist():
            n = info.filename
            low = n.lower()
            if drop_gcode and re.match(r"metadata/plate_\d+\.gcode(\.md5)?$", low):
                continue
            if n == n_ps:
                out.writestr(n, json.dumps(ps, indent=4, ensure_ascii=False))
                continue
            data = z.read(n)
            if low == "metadata/model_settings.config":
                xml = data.decode("utf-8", "replace")
                keys = list(changed)
                if "curr_bed_type" in changed:
                    keys.append("bed_type")
                xml = _drop_overrides(xml, keys)
                if drop_gcode:
                    xml = re.sub(r'(<metadata key="gcode_file" value=")[^"]*(")', r"\1\2", xml)
                data = xml.encode("utf-8")
            elif low.endswith(".rels") and drop_gcode:
                xml = data.decode("utf-8", "replace")
                xml = re.sub(r'[ \t]*<Relationship [^>]*Target="/?Metadata/plate_\d+\.gcode[^"]*"[^>]*/>\r?\n?', "", xml)
                data = xml.encode("utf-8")
            out.writestr(info, data)


def _reveal_windows(path):
    """Öffnet den Explorer im Ordner der Datei und markiert sie (Shell-API,
    funktioniert auch mit Leerzeichen, Kommas und Umlauten im Pfad)."""
    import ctypes
    from ctypes import wintypes
    path = os.path.abspath(os.path.normpath(path))
    ole32, shell32 = ctypes.windll.ole32, ctypes.windll.shell32
    ole32.CoInitialize(None)
    shell32.ILCreateFromPathW.restype = ctypes.c_void_p
    shell32.ILCreateFromPathW.argtypes = [wintypes.LPCWSTR]
    shell32.SHOpenFolderAndSelectItems.argtypes = [ctypes.c_void_p, wintypes.UINT, ctypes.c_void_p, wintypes.DWORD]
    shell32.ILFree.argtypes = [ctypes.c_void_p]
    pidl = shell32.ILCreateFromPathW(path)
    if not pidl:
        raise OSError("Pfad nicht gefunden")
    try:
        hr = shell32.SHOpenFolderAndSelectItems(pidl, 0, None, 0)
        if hr != 0:
            raise OSError(f"Explorer-Fehler {hr}")
    finally:
        shell32.ILFree(pidl)


def reveal_file(path):
    if os.name == "nt":
        try:
            _reveal_windows(path)
        except Exception:
            # Ersatz: ganzer Befehl als ein String, Pfad in Anführungszeichen
            _detached('explorer /select,"%s"' % os.path.normpath(path))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", path])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(path)])


# --------------------------------------------------------------------------
#  Updates
# --------------------------------------------------------------------------
UPDATE_FILES = {"druckregal.py", "analyzer.py", "index.html"}
# GitHub-Projekt, in dem neue Versionen veröffentlicht werden ("besitzer/projekt")
NEW_DAYS = 14   # so lange bleibt „Neu“ höchstens stehen
UPDATE_REPO = "Moerf2004/druckregal"
REMOTE_INTERVAL = 6 * 3600   # alle 6 Stunden online nachsehen
GITHUB_API = "https://api.github.com"
UPD_RX = re.compile(r"^Druckregal_Update_(\d+(?:\.\d+){1,2})\.zip$", re.I)
SETUP_RX = re.compile(r"^Druckregal_Setup_(\d+(?:\.\d+){1,2})\.exe$", re.I)


def _ver(s):
    t = tuple(int(x) for x in re.findall(r"\d+", str(s))[:3])
    return t + (0,) * (3 - len(t))


def downloads_dir():
    if os.name == "nt":
        try:
            import ctypes
            import uuid
            from ctypes import wintypes

            class GUID(ctypes.Structure):
                _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]
            u = uuid.UUID("374DE290-123F-4565-9164-39C4925E467B")  # FOLDERID_Downloads
            g = GUID(u.fields[0], u.fields[1], u.fields[2], (ctypes.c_ubyte * 8)(*u.bytes[8:]))
            p = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)) == 0:
                path = p.value
                ctypes.windll.ole32.CoTaskMemFree(p)
                return path
        except Exception:
            pass
    return os.path.join(os.path.expanduser("~"), "Downloads")


class Updater:
    def __init__(self):
        self.available = None
        self.state = "idle"     # idle | applying | restarting | error
        self.error = ""
        self._cache = {}
        self._last_remote = 0
        self.remote_error = ""
        self.remote_checked = None
        self._wake = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def dirs(self):
        ds = []
        custom = (LIB.settings.get("update_dir") or "").strip()
        for d in (custom, downloads_dir(), os.path.join(HERE, "..", "Updates"), os.path.join(DATA, "updates")):
            if d and os.path.isdir(d) and os.path.abspath(d) not in ds:
                ds.append(os.path.abspath(d))
        return ds

    def _read_zip(self, path):
        st = os.stat(path)
        key = (path, st.st_mtime, st.st_size)
        if key in self._cache:
            return self._cache[key]
        info = None
        try:
            with zipfile.ZipFile(path) as z:
                man = json.loads(z.read("manifest.json").decode("utf-8"))
                files = [f for f in man.get("files", []) if f in UPDATE_FILES and f in z.namelist()]
                if files and man.get("version"):
                    clog = [c for c in man.get("changelog", []) if isinstance(c, dict)
                            and _ver(c.get("version", "0")) > _ver(VERSION)]
                    info = {"version": str(man["version"]), "notes": man.get("notes", []), "path": path,
                            "kind": "zip", "files": files, "pip": man.get("pip", []), "changelog": clog}
        except Exception:
            info = None
        self._cache[key] = info
        return info

    def check(self):
        best = None
        cur = _ver(VERSION)
        for d in self.dirs():
            try:
                names = os.listdir(d)
            except OSError:
                continue
            for fn in names:
                p = os.path.join(d, fn)
                cand = None
                if UPD_RX.match(fn):
                    cand = self._read_zip(p)
                elif SETUP_RX.match(fn) and not PORTABLE and os.name == "nt":
                    v = SETUP_RX.match(fn).group(1)
                    cand = {"version": v, "notes": [], "path": p, "kind": "setup"}
                if cand and _ver(cand["version"]) > cur:
                    # Update-Paket bevorzugen (kleiner, ohne Installer); sonst höchste Version
                    if (best is None or _ver(cand["version"]) > _ver(best["version"])
                            or (_ver(cand["version"]) == _ver(best["version"]) and cand["kind"] == "zip")):
                        best = cand
        self.available = best
        return best

    def repo(self):
        r = (LIB.settings.get("update_repo") or UPDATE_REPO or "").strip().strip("/")
        r = re.sub(r"^https?://github\.com/", "", r)
        return r if re.fullmatch(r"[\w.-]+/[\w.-]+", r) else ""

    def check_remote(self, force=False):
        """Neueste Version aus GitHub-Releases holen und ins Update-Verzeichnis laden."""
        repo = self.repo()
        if not repo or not LIB.settings.get("auto_online", True) and not force:
            return
        if not force and time.time() - self._last_remote < REMOTE_INTERVAL:
            return
        self._last_remote = time.time()
        import urllib.request
        try:
            req = urllib.request.Request(f"{GITHUB_API}/repos/{repo}/releases/latest",
                                         headers={"Accept": "application/vnd.github+json",
                                                  "User-Agent": f"Druckregal/{VERSION}"})
            with urllib.request.urlopen(req, timeout=15) as r:
                rel = json.loads(r.read().decode("utf-8"))
            self.remote_checked = time.time()
            self.remote_error = ""
            if _ver(rel.get("tag_name", "0")) <= _ver(VERSION):
                return
            asset = next((a for a in rel.get("assets", []) if UPD_RX.match(a.get("name", ""))), None)
            if not asset:
                return
            udir = os.path.join(DATA, "updates")
            os.makedirs(udir, exist_ok=True)
            dest = os.path.join(udir, asset["name"])
            if os.path.exists(dest) and os.path.getsize(dest) == asset.get("size"):
                return
            req = urllib.request.Request(asset["browser_download_url"], headers={"User-Agent": f"Druckregal/{VERSION}"})
            with urllib.request.urlopen(req, timeout=120) as r, open(dest + ".part", "wb") as f:
                shutil.copyfileobj(r, f)
            os.replace(dest + ".part", dest)
            # alte heruntergeladene Pakete aufräumen
            for fn in os.listdir(udir):
                if fn != asset["name"] and UPD_RX.match(fn):
                    try:
                        os.remove(os.path.join(udir, fn))
                    except OSError:
                        pass
        except Exception as ex:
            self.remote_error = f"Online-Prüfung nicht möglich: {ex}"

    def _loop(self):
        while True:
            try:
                if self.state == "idle":
                    self.check_remote()
                    self.check()
            except Exception as ex:
                print("Update-Prüfung:", ex)
            self._wake.wait(30)
            self._wake.clear()

    def public(self):
        a = self.available
        out = {"state": self.state, "error": self.error, "current": VERSION, "dirs": self.dirs(),
               "repo": self.repo(), "remote_error": self.remote_error, "remote_checked": self.remote_checked}
        if a:
            out["available"] = {"version": a["version"], "notes": a["notes"], "kind": a["kind"],
                                "changelog": a.get("changelog") or [],
                                "file": os.path.basename(a["path"]), "folder": os.path.dirname(a["path"])}
        return out

    def apply(self):
        a = self.check()
        if not a:
            raise ValueError("Kein Update gefunden.")
        self.state, self.error = "applying", ""
        try:
            if a["kind"] == "setup":
                _detached([a["path"]])
                self._quit_soon()
                return
            import py_compile
            import tempfile
            with zipfile.ZipFile(a["path"]) as z:
                new = {f: z.read(f) for f in a["files"]}
            # 1) neue Python-Dateien vorher prüfen
            tmpd = tempfile.mkdtemp(prefix="druckregal_upd_")
            for f, data in new.items():
                if f.endswith(".py"):
                    tp = os.path.join(tmpd, f)
                    with open(tp, "wb") as fh:
                        fh.write(data)
                    py_compile.compile(tp, doraise=True)
            # 2) benötigte Bibliotheken nachinstallieren
            if a.get("pip"):
                py = os.path.join(os.path.dirname(sys.executable), "python.exe" if os.name == "nt" else "python3")
                if not os.path.exists(py):
                    py = sys.executable
                subprocess.call([py, "-m", "pip", "install", "--disable-pip-version-check",
                                 "--no-warn-script-location"] + [str(x) for x in a["pip"]])
            # 3) Sicherung der aktuellen Version
            bdir = os.path.join(DATA, "backup", VERSION)
            os.makedirs(bdir, exist_ok=True)
            for f in UPDATE_FILES:
                src = os.path.join(HERE, f)
                if os.path.exists(src):
                    shutil.copy2(src, os.path.join(bdir, f))
            # 4) Dateien ersetzen
            for f, data in new.items():
                tgt = os.path.join(HERE, f)
                with open(tgt + ".new", "wb") as fh:
                    fh.write(data)
                os.replace(tgt + ".new", tgt)
            shutil.rmtree(os.path.join(HERE, "__pycache__"), ignore_errors=True)
            shutil.rmtree(tmpd, ignore_errors=True)
            self.state = "restarting"
            self._restart()
        except Exception as ex:
            self.state, self.error = "error", f"Update fehlgeschlagen: {ex}"
            raise

    def _restart(self):
        """Nach dem Update: warten, bis dieses Fenster wirklich zu ist, dann Druckregal neu starten."""
        exe, script = sys.executable, os.path.join(HERE, "druckregal.py")
        args = [a for a in sys.argv[1:] if a != "--after-update"] + ["--after-update"]
        code = (
            "import os,sys,time,subprocess\n"
            f"pid={os.getpid()}\n"
            "if os.name=='nt':\n"
            "    import ctypes\n"
            "    k=ctypes.windll.kernel32\n"
            "    h=k.OpenProcess(0x00100000,False,pid)\n"
            "    if h:\n"
            "        k.WaitForSingleObject(h,30000); k.CloseHandle(h)\n"
            "else:\n"
            "    for _ in range(60):\n"
            "        try: os.kill(pid,0)\n"
            "        except OSError: break\n"
            "        time.sleep(0.5)\n"
            "time.sleep(0.8)\n"
            f"subprocess.Popen([{exe!r},{script!r}]+{args!r},cwd={HERE!r})\n")
        _detached([exe, "-c", code])
        self._quit_soon()

    def _quit_soon(self):
        def bye():
            time.sleep(0.8)
            try:
                LIB.save_cache()
            except Exception:
                pass
            if WINDOW is not None:
                try:
                    WINDOW.destroy()
                except Exception:
                    pass
                time.sleep(1.0)
            os._exit(0)
        threading.Thread(target=bye, daemon=True).start()


UPD = None


def pick_folder():
    if WINDOW is not None:
        import webview
        kind = getattr(getattr(webview, "FileDialog", None), "FOLDER", None) or webview.FOLDER_DIALOG
        res = WINDOW.create_file_dialog(kind)
        if res:
            return res[0] if isinstance(res, (list, tuple)) else res
        return None
    code = ("import tkinter as t, tkinter.filedialog as f; r=t.Tk(); r.withdraw(); "
            "r.attributes('-topmost', True); print(f.askdirectory(title='Ordner mit 3D-Dateien wählen'))")
    try:
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=600)
        return out.stdout.strip() or None
    except Exception:
        return None


# --------------------------------------------------------------------------
#  HTTP-Server
# --------------------------------------------------------------------------
LAST_PING = [time.time()]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", cache=False):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=31536000" if cache else "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except ValueError:
            return {}

    def do_GET(self):
        u = urlparse(self.path)
        p = u.path
        LAST_PING[0] = time.time()
        if p in ("/", "/index.html"):
            with open(os.path.join(HERE, "index.html"), "rb") as f:
                html = f.read().decode("utf-8")
            mode = re.sub(r"[^a-z]", "", str(LIB.settings.get("mode", "dark"))) or "dark"
            accent = re.sub(r"[^a-z]", "", str(LIB.settings.get("accent", "kupfer"))) or "kupfer"
            eff = "light" if mode == "light" else "dark"
            style = re.sub(r"[^a-z]", "", str(LIB.settings.get("style", "clean"))) or "clean"
            lang = "en" if LIB.settings.get("lang") == "en" else "de"
            html = html.replace('<html lang="de">',
                                f'<html lang="{lang}" data-mode="{mode}" data-accent="{accent}" data-eff="{eff}" '
                                f'data-style="{style}" data-lang="{lang}">', 1)
            return self._send(200, html, "text/html; charset=utf-8")
        if p == "/api/state":
            return self._send(200, {"version": LIB.version, "progress": LIB.progress, "sources": LIB.sources,
                                    "settings": LIB.settings, "queue": LIB.queue, "order": LIB.order, "slicer": find_slicer(),
                                    "app_version": VERSION, "portable": PORTABLE,
                                    "update": UPD.public() if UPD else None, "changelog": CHANGELOG,
                                    "data_dir": DATA, "spools": LIB.spools})
        if p == "/api/cache":
            return self._send(200, cache_info())
        if p == "/api/remote":
            return self._send(200, REMOTE.public())
        if p == "/api/remote/qr.svg":
            urls = REMOTE.urls()
            try:
                i = int((parse_qs(u.query).get("i") or ["0"])[0])
            except ValueError:
                i = 0
            if not urls:
                return self._send(404, {"error": "Kein Netzwerk gefunden"})
            return self._send(200, qr_svg(urls[min(max(i, 0), len(urls) - 1)] + "?k=" + REMOTE.key), "image/svg+xml")
        if p == "/api/models":
            return self._send(200, {"version": LIB.version, "models": LIB.all_models()})
        if p.startswith("/api/mesh/"):
            rec = LIB.get(p[10:])
            if not rec or rec["ext"] not in ("stl", "obj", "3mf") or not os.path.exists(rec["path"]):
                return self._send(404, {"error": "keine 3D-Daten"})
            os.makedirs(MESHES, exist_ok=True)
            fp = os.path.join(MESHES, f"{rec['id']}_{int(rec['mtime'])}.bin")
            if not os.path.exists(fp):
                for old in os.listdir(MESHES):
                    if old.startswith(rec["id"] + "_"):
                        try:
                            os.remove(os.path.join(MESHES, old))
                        except OSError:
                            pass
                data = analyzer.mesh_for_view(rec["path"], LIB.settings.get("color"))
                with open(fp + ".tmp", "wb") as f:
                    f.write(data)
                os.replace(fp + ".tmp", fp)
            with open(fp, "rb") as f:
                return self._send(200, f.read(), "application/octet-stream")
        if p.startswith("/thumb/"):
            name = os.path.basename(unquote(p[7:]))
            fp = os.path.join(THUMBS, name)
            if name.endswith((".png", ".jpg")) and os.path.exists(fp):
                with open(fp, "rb") as f:
                    return self._send(200, f.read(), "image/png" if name.endswith(".png") else "image/jpeg", cache=True)
            return self._send(404, {"error": "nicht gefunden"})
        return self._send(404, {"error": "nicht gefunden"})

    def do_POST(self):
        p = urlparse(self.path).path
        d = self._body()
        lib = LIB
        try:
            if p == "/api/pick_folder":
                return self._send(200, {"path": pick_folder()})
            if p == "/api/sources/add":
                path = os.path.abspath(d.get("path") or "")
                if not os.path.isdir(path):
                    return self._send(400, {"error": "Ordner nicht gefunden"})
                with lib.lock:
                    if path not in lib.sources:
                        lib.sources.append(path)
                lib.save_config()
                lib.request_scan()
                return self._send(200, {"ok": True})
            if p == "/api/sources/remove":
                with lib.lock:
                    if d.get("path") in lib.sources:
                        lib.sources.remove(d["path"])
                lib.save_config()
                lib.request_scan()
                return self._send(200, {"ok": True})
            if p == "/api/rescan":
                lib.request_scan()
                return self._send(200, {"ok": True})
            if p == "/api/archive":
                ids = [i for i in (d.get("ids") or []) if isinstance(i, str)]
                with lib.lock:
                    for i in ids:
                        if d.get("on"):
                            lib.archived[i] = time.time()
                        else:
                            lib.archived.pop(i, None)
                            lib.usage[i] = time.time()
                    lib.version += 1
                lib.save_config()
                return self._send(200, {"ok": True})
            if p == "/api/favorite":
                ids = [i for i in (d.get("ids") or [d.get("id")]) if isinstance(i, str)]
                with lib.lock:
                    for i in ids:
                        (lib.favorites.add if d.get("on") else lib.favorites.discard)(i)
                    lib.version += 1
                if d.get("on"):
                    for i in ids:
                        lib.touch(i)
                lib.save_config()
                return self._send(200, {"ok": True})
            if p == "/api/seen":
                ids = d.get("ids") or ([d["id"]] if d.get("id") else [])
                with lib.lock:
                    hit = [i for i in ids if lib.added.pop(i, None) is not None]
                    if hit:
                        lib.version += 1
                if hit:
                    lib.save_config()
                return self._send(200, {"ok": True})
            if p == "/api/queue":
                ids = [i for i in (d.get("ids") or [d.get("id")]) if isinstance(i, str)]
                with lib.lock:
                    for i in ids:
                        if d.get("on") and i not in lib.queue:
                            lib.queue.append(i)
                        elif not d.get("on") and i in lib.queue:
                            lib.queue.remove(i)
                    lib.version += 1
                if d.get("on"):
                    for i in ids:
                        lib.touch(i)
                lib.save_config()
                return self._send(200, {"ok": True})
            if p == "/api/printed":
                ids = [i for i in (d.get("ids") or [d.get("id")]) if isinstance(i, str)]
                try:
                    done = lib.mark_printed(ids, d.get("n") or 1, d.get("t"), d.get("use") or None)
                except (TypeError, ValueError):
                    return self._send(400, {"error": "Ungültige Angabe"})
                if d.get("dequeue"):
                    with lib.lock:
                        lib.queue = [q for q in lib.queue if q not in set(done)]
                        lib.version += 1
                    lib.save_config()
                return self._send(200, {"ok": True, "ids": done, "spools": lib.spools, "queue": lib.queue})
            if p == "/api/unprinted":
                ok = lib.unmark_printed(d.get("id"), d.get("index"))
                return self._send(200, {"ok": ok, "spools": lib.spools})
            if p == "/api/tags":
                ids = [i for i in (d.get("ids") or [d.get("id")]) if isinstance(i, str)]
                lib.set_tags(ids, d.get("add") or [], d.get("remove") or [], d.get("set"))
                return self._send(200, {"ok": True})
            if p == "/api/tags/rename":
                n = lib.rename_tag(d.get("old"), d.get("new"))
                return self._send(200, {"ok": True, "count": n})
            if p == "/api/note":
                lib.set_note(d.get("id"), d.get("text"))
                return self._send(200, {"ok": True})
            if p == "/api/spools/save":
                sp = lib.save_spool(d.get("spool") or {})
                return self._send(200, {"ok": True, "spool": sp, "spools": lib.spools})
            if p == "/api/spools/delete":
                lib.delete_spool(d.get("id"))
                return self._send(200, {"ok": True, "spools": lib.spools})
            if p == "/api/order":
                ids = [i for i in (d.get("ids") or []) if isinstance(i, str)]
                with lib.lock:
                    lib.order = list(dict.fromkeys(ids))[:100000]
                lib.save_config()
                return self._send(200, {"ok": True})
            if p == "/api/queue_order":
                ids = [i for i in (d.get("ids") or []) if isinstance(i, str)]
                with lib.lock:
                    old = set(lib.queue)
                    new = [i for i in dict.fromkeys(ids) if i in old]
                    lib.queue = new + [q for q in lib.queue if q not in set(new)]
                    lib.version += 1
                lib.save_config()
                return self._send(200, {"ok": True})
            if p == "/api/settings":
                old_color = lib.settings.get("color")
                with lib.lock:
                    for k, v in d.items():
                        if k in DEFAULT_SETTINGS:
                            lib.settings[k] = v
                    lib.version += 1
                lib.save_config()
                if lib.settings.get("color") != old_color:
                    lib.rerender_meshes()
                return self._send(200, {"ok": True})
            if p in ("/api/print_settings", "/api/open_custom"):
                rec = lib.get(d.get("id"))
                if not rec or not os.path.exists(rec["path"]):
                    return self._send(404, {"error": "Datei nicht gefunden"})
                if not rec["path"].lower().endswith(".3mf"):
                    return self._send(400, {"error": "Einstellungen gehen nur bei 3MF-Projekten"})
                try:
                    if p == "/api/print_settings":
                        return self._send(200, print_settings_get(rec["path"]))
                    dst = print_settings_apply(rec["path"], d.get("values") or {}, d.get("colors"))
                except (ValueError, OSError, zipfile.BadZipFile) as ex:
                    return self._send(400, {"error": str(ex)})
                open_file(dst)
                lib.touch(rec["id"])
                lib.save_config()
                return self._send(200, {"ok": True, "path": dst})
            if p in ("/api/open", "/api/reveal", "/api/open_default"):
                rec = lib.get(d.get("id"))
                if not rec or not os.path.exists(rec["path"]):
                    return self._send(404, {"error": "Datei nicht gefunden"})
                if p == "/api/reveal":
                    reveal_file(rec["path"])
                else:
                    open_file(rec["path"], with_slicer=(p == "/api/open"))
                lib.touch(rec["id"])
                lib.save_config()
                return self._send(200, {"ok": True})
            if p == "/api/folders":
                return self._send(200, {"folders": lib.folders()})
            if p == "/api/mkdir":
                try:
                    return self._send(200, {"path": lib.mkdir(d.get("parent") or "", d.get("name"))})
                except (ValueError, OSError) as ex:
                    return self._send(400, {"error": str(ex)})
            if p == "/api/move":
                try:
                    moved, errors = lib.move([i for i in (d.get("ids") or []) if isinstance(i, str)], d.get("dest"))
                except (ValueError, OSError) as ex:
                    return self._send(400, {"error": str(ex)})
                return self._send(200, {"moved": moved, "errors": errors})
            if p == "/api/rename":
                try:
                    nid = lib.rename(d.get("id"), d.get("name"))
                except (ValueError, OSError) as ex:
                    msg = str(ex)
                    if isinstance(ex, PermissionError):
                        msg = "Die Datei ist gerade geöffnet (z. B. in Bambu Studio) – bitte dort schließen."
                    return self._send(400, {"error": msg})
                return self._send(200, {"ok": True, "id": nid})
            if p == "/api/cache/clear":
                which = [k for k in (d.get("parts") or []) if isinstance(k, str)]
                res = cache_clear(which, lib)
                res["info"] = cache_info()
                return self._send(200, res)
            if p == "/api/open_data":
                if os.name == "nt":
                    os.startfile(DATA)  # noqa
                else:
                    subprocess.Popen(["xdg-open", DATA])
                return self._send(200, {"ok": True})
            if p == "/api/open_url":
                u = str(d.get("url") or "")
                if not u.startswith(("https://github.com/", "https://discord.gg/", "https://discord.com/")):
                    return self._send(400, {"error": "Ungültige Adresse"})
                webbrowser.open(u)
                return self._send(200, {"ok": True})
            if p == "/api/update/check":
                UPD.check_remote(force=True)
                UPD.check()
                return self._send(200, UPD.public())
            if p == "/api/update/apply":
                try:
                    UPD.apply()
                except Exception as ex:
                    return self._send(400, {"error": str(ex)})
                return self._send(200, {"ok": True})
            if p == "/api/duplicates":
                return self._send(200, lib.duplicates())
            if p == "/api/delete":
                ids = [i for i in (d.get("ids") or []) if isinstance(i, str)]
                done, errors = lib.delete(ids)
                return self._send(200, {"ok": True, "deleted": done, "errors": errors})
            if p == "/api/cover":
                with lib.lock:
                    if d.get("cover"):
                        lib.covers[d.get("id")] = str(d["cover"])
                    else:
                        lib.covers.pop(d.get("id"), None)
                    lib.version += 1
                lib.save_config()
                return self._send(200, {"ok": True})
            if p == "/api/remote":
                r = lib.remote
                restart = False
                if "on" in d and bool(d["on"]) != bool(r.get("on")):
                    r["on"] = bool(d["on"])
                    restart = True
                if d.get("port") is not None:
                    try:
                        port = int(d["port"])
                    except (TypeError, ValueError):
                        return self._send(400, {"error": "Ungültiger Port"})
                    if not 1024 <= port <= 65535:
                        return self._send(400, {"error": "Der Port muss zwischen 1024 und 65535 liegen"})
                    if port != REMOTE.port:
                        r["port"] = port
                        restart = True
                if d.get("newkey"):
                    r["key"] = _new_key()
                    REMOTE.devices.clear()
                lib.save_config()
                if restart:
                    REMOTE.apply()
                return self._send(200, REMOTE.public())
            if p == "/api/remote/firewall":
                try:
                    firewall_allow(REMOTE.port)
                except OSError as ex:
                    return self._send(400, {"error": str(ex)})
                return self._send(200, {"ok": True})
            if p == "/api/ping":
                return self._send(200, {"ok": True})
        except Exception as ex:
            return self._send(500, {"error": str(ex)})
        return self._send(404, {"error": "nicht gefunden"})


# --------------------------------------------------------------------------
#  QR-Code (Byte-Modus, Fehlerkorrektur M, Version 1–20) – als SVG
# --------------------------------------------------------------------------
_QR_ECC_M = [None, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26]
_QR_BLOCKS_M = [None, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16]


def _qr_raw_modules(ver):
    r = (16 * ver + 128) * ver + 64
    if ver >= 2:
        n = ver // 7 + 2
        r -= (25 * n - 10) * n - 55
        if ver >= 7:
            r -= 36
    return r


def _qr_align_pos(ver):
    if ver == 1:
        return []
    n = ver // 7 + 2
    step = (ver * 8 + n * 3 + 5) // (n * 4 - 4) * 2
    res = [ver * 4 + 10 - i * step for i in range(n - 1)] + [6]
    return sorted(res)


def _gf_mul(x, y):
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z & 0xFF


def _rs_divisor(deg):
    res = [0] * (deg - 1) + [1]
    root = 1
    for _ in range(deg):
        for j in range(deg):
            res[j] = _gf_mul(res[j], root)
            if j + 1 < deg:
                res[j] ^= res[j + 1]
        root = _gf_mul(root, 0x02)
    return res


def _rs_remainder(data, div):
    res = [0] * len(div)
    for b in data:
        f = b ^ res.pop(0)
        res.append(0)
        for i, c in enumerate(div):
            res[i] ^= _gf_mul(c, f)
    return res


def qr_matrix(text):
    data = text.encode("utf-8")
    for ver in range(1, 21):
        cap = _qr_raw_modules(ver) // 8 - _QR_ECC_M[ver] * _QR_BLOCKS_M[ver]
        cc = 8 if ver < 10 else 16
        if 4 + cc + len(data) * 8 <= cap * 8:
            break
    else:
        raise ValueError("Text zu lang für QR-Code")
    bits = []
    def put(v, n):
        bits.extend((v >> i) & 1 for i in range(n - 1, -1, -1))
    put(4, 4); put(len(data), cc)
    for b in data:
        put(b, 8)
    put(0, min(4, cap * 8 - len(bits)))
    put(0, (8 - len(bits) % 8) % 8)
    pad = 0xEC
    while len(bits) < cap * 8:
        put(pad, 8); pad ^= 0xEC ^ 0x11
    dc = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    # Blöcke + Fehlerkorrektur
    nb, ecl = _QR_BLOCKS_M[ver], _QR_ECC_M[ver]
    raw = _qr_raw_modules(ver) // 8
    short = nb - raw % nb
    slen = raw // nb
    div = _rs_divisor(ecl)
    blocks, k = [], 0
    for i in range(nb):
        n = slen - ecl + (0 if i < short else 1)
        d = dc[k:k + n]; k += n
        e = _rs_remainder(d, div)
        if i < short:
            d = d + [0]
        blocks.append(d + e)
    out = []
    for i in range(len(blocks[0])):
        for j, b in enumerate(blocks):
            if i != slen - ecl or j >= short:
                out.append(b[i])
    size = ver * 4 + 17
    M = [[False] * size for _ in range(size)]
    F = [[False] * size for _ in range(size)]
    def setf(x, y, v):
        M[y][x] = v; F[y][x] = True
    for i in range(size):
        setf(6, i, i % 2 == 0); setf(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < size and 0 <= y < size:
                    setf(x, y, max(abs(dx), abs(dy)) not in (2, 4))
    ap = _qr_align_pos(ver)
    for i, ax in enumerate(ap):
        for j, ay in enumerate(ap):
            if (i == 0 and j == 0) or (i == 0 and j == len(ap) - 1) or (i == len(ap) - 1 and j == 0):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    setf(ax + dx, ay + dy, max(abs(dx), abs(dy)) != 1)
    def draw_format(mask):
        d = (0 << 3) | mask  # ECC M = 00
        rem = d
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        b = ((d << 10) | rem) ^ 0x5412
        g = lambda i: (b >> i) & 1 == 1
        for i in range(6):
            setf(8, i, g(i))
        setf(8, 7, g(6)); setf(8, 8, g(7)); setf(7, 8, g(8))
        for i in range(9, 15):
            setf(14 - i, 8, g(i))
        for i in range(8):
            setf(size - 1 - i, 8, g(i))
        for i in range(8, 15):
            setf(8, size - 15 + i, g(i))
        setf(8, size - 8, True)
    draw_format(0)
    if ver >= 7:
        rem = ver
        for _ in range(12):
            rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
        b = (ver << 12) | rem
        for i in range(18):
            v = (b >> i) & 1 == 1
            a, c = size - 11 + i % 3, i // 3
            setf(a, c, v); setf(c, a, v)
    # Daten einzeichnen
    allbits = [(out[i >> 3] >> (7 - (i & 7))) & 1 for i in range(len(out) * 8)]
    i = 0
    right = size - 1
    while right >= 1:
        if right == 6:
            right = 5
        for vert in range(size):
            for j in range(2):
                x = right - j
                up = ((right + 1) & 2) == 0
                y = size - 1 - vert if up else vert
                if not F[y][x] and i < len(allbits):
                    M[y][x] = allbits[i] == 1
                    i += 1
        right -= 2
    masks = [lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0,
             lambda x, y: (x + y) % 3 == 0, lambda x, y: (x // 3 + y // 2) % 2 == 0,
             lambda x, y: x * y % 2 + x * y % 3 == 0, lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
             lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0]
    def apply(m):
        for y in range(size):
            for x in range(size):
                if not F[y][x] and masks[m](x, y):
                    M[y][x] = not M[y][x]
    def penalty():
        p = 0
        for grid in (M, [list(r) for r in zip(*M)]):
            for row in grid:
                run, prev = 0, None
                for v in row:
                    if v == prev:
                        run += 1
                        if run == 5:
                            p += 3
                        elif run > 5:
                            p += 1
                    else:
                        run, prev = 1, v
                s = "".join("1" if v else "0" for v in row)
                p += 40 * (s.count("10111010000") + s.count("00001011101"))
        for y in range(size - 1):
            for x in range(size - 1):
                c = M[y][x]
                if c == M[y][x + 1] == M[y + 1][x] == M[y + 1][x + 1]:
                    p += 3
        dark = sum(sum(r) for r in M)
        tot = size * size
        k = (abs(dark * 20 - tot * 10) + tot - 1) // tot - 1
        p += max(0, k) * 10
        return p
    best, bp = 0, None
    for m in range(8):
        apply(m); draw_format(m)
        pv = penalty()
        if bp is None or pv < bp:
            best, bp = m, pv
        apply(m)
    apply(best); draw_format(best)
    return M


def qr_svg(text, fg="#000", bg="#fff"):
    M = qr_matrix(text)
    n = len(M) + 8
    path = "".join(f"M{x + 4},{y + 4}h1v1h-1z" for y, row in enumerate(M) for x, v in enumerate(row) if v)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges">'
            f'<rect width="{n}" height="{n}" fill="{bg}"/><path d="{path}" fill="{fg}"/></svg>')


# --------------------------------------------------------------------------
#  Handy-Zugriff: zweiter Server im Heimnetz (nur mit Zugangscode)
# --------------------------------------------------------------------------
REMOTE_PORT = 8642
KEY_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # ohne 0/O und 1/I
# Was das Handy darf – Löschen, Verschieben, Umbenennen, Ordner, Einstellungen und Updates gehen nur am PC
REMOTE_GET = ("/api/models", "/api/m/state", "/thumb/")
REMOTE_POST = {"/api/favorite", "/api/queue", "/api/queue_order", "/api/printed", "/api/unprinted", "/api/tags",
               "/api/note", "/api/spools/save", "/api/spools/delete", "/api/seen", "/api/open", "/api/archive",
               "/api/ping"}
_HOST_OK = re.compile(r"^(\d{1,3}(\.\d{1,3}){3}|\[[0-9a-fA-F:]+\]|[A-Za-z0-9-]+|[A-Za-z0-9-]+\.(local|fritz\.box|home|lan))(:\d+)?$")


def _new_key():
    return "".join(secrets.choice(KEY_CHARS) for _ in range(10))


def lan_ips():
    """IPv4-Adressen dieses PCs im Heimnetz (private Adressen zuerst)."""
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))   # schickt nichts, wählt nur die Netzwerkkarte
        ips.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for inf in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            if inf[4][0] not in ips:
                ips.append(inf[4][0])
    except OSError:
        pass
    ips = [i for i in ips if not i.startswith(("127.", "169.254.", "0."))]
    priv = lambda i: i.startswith(("192.168.", "10.")) or re.match(r"172\.(1[6-9]|2\d|3[01])\.", i)
    return [i for i in ips if priv(i)] + [i for i in ips if not priv(i)]


class Remote:
    def __init__(self, lib):
        self.lib = lib
        c = lib.remote
        if not re.fullmatch(f"[{KEY_CHARS}]{{10}}", str(c.get("key") or "")):
            c["key"] = _new_key()
            lib.save_config()
        self.srv = None
        self.error = ""
        self.fails = {}      # IP -> [Zeitpunkte falscher Codes]
        self.devices = {}    # IP -> {seen, ua}
        self.lock = threading.Lock()

    @property
    def key(self):
        return self.lib.remote.get("key") or ""

    @property
    def port(self):
        try:
            return max(1024, min(65535, int(self.lib.remote.get("port") or REMOTE_PORT)))
        except (TypeError, ValueError):
            return REMOTE_PORT

    def apply(self):
        """Server passend zur Einstellung starten oder stoppen."""
        with self.lock:
            if self.srv:
                try:
                    self.srv.shutdown()
                    self.srv.server_close()
                except Exception:
                    pass
                self.srv = None
            self.error = ""
            if not self.lib.remote.get("on"):
                return
            try:
                srv = ThreadingHTTPServer(("0.0.0.0", self.port), RemoteHandler)
            except OSError as ex:
                self.error = (f"Port {self.port} ist schon belegt – wähle einen anderen"
                              if getattr(ex, "errno", 0) in (98, 10048, 48) else f"Start nicht möglich: {ex}")
                return
            srv.daemon_threads = True
            self.srv = srv
            threading.Thread(target=srv.serve_forever, daemon=True).start()

    def urls(self):
        return [f"http://{ip}:{self.port}/" for ip in lan_ips()]

    def public(self):
        now = time.time()
        devs = sorted(({"ip": ip, **d} for ip, d in self.devices.items() if now - d["seen"] < 7 * 86400),
                      key=lambda d: -d["seen"])
        return {"on": bool(self.lib.remote.get("on")), "running": bool(self.srv), "port": self.port,
                "error": self.error, "urls": self.urls(), "key": self.key, "devices": devs[:10],
                "windows": os.name == "nt"}

    def check(self, code):
        return bool(code) and hmac.compare_digest(str(code).upper().replace("-", "").replace(" ", ""), self.key)

    def blocked(self, ip):
        now = time.time()
        f = [t for t in self.fails.get(ip, []) if now - t < 600]
        self.fails[ip] = f
        return len(f) >= 8

    def failed(self, ip):
        self.fails.setdefault(ip, []).append(time.time())

    def seen(self, ip, ua):
        self.devices[ip] = {"seen": time.time(), "ua": _device_name(ua)}


def _device_name(ua):
    ua = str(ua or "")
    m = re.search(r"Android [\d.]+; ([^;)]+?)(?: Build/[^;)]*)?\)", ua)
    if m and m.group(1).strip() not in ("K", "wv"):
        return m.group(1).strip()[:40]
    for k, n in (("Android", "Android-Handy"), ("iPhone", "iPhone"), ("iPad", "iPad"), ("Windows", "Windows-PC"),
                 ("Macintosh", "Mac"), ("Linux", "Linux")):
        if k in ua:
            return n
    return "Unbekanntes Gerät"


def firewall_allow(port):
    """Windows-Firewall: eingehende Verbindungen auf dem Port erlauben (fragt nach Admin-Rechten)."""
    if os.name != "nt":
        raise OSError("Nur unter Windows nötig")
    import ctypes
    name = "Druckregal Handy-Zugriff"
    cmd = (f'/c netsh advfirewall firewall delete rule name="{name}" & '
           f'netsh advfirewall firewall add rule name="{name}" dir=in action=allow protocol=TCP '
           f'localport={int(port)} profile=private,public,domain')
    r = ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", cmd, None, 0)
    if r <= 32:
        raise OSError("Abgebrochen")


_APP_ICON = {}


def app_icon_png(size):
    """App-Symbol für den Startbildschirm des Handys."""
    if size in _APP_ICON:
        return _APP_ICON[size]
    import io
    from PIL import Image, ImageDraw
    img = None
    if ICON:
        try:
            ico = Image.open(ICON)
            sizes = sorted(ico.info.get("sizes") or [ico.size])
            ico.size = sizes[-1]
            src = ico.convert("RGBA")
            img = Image.new("RGBA", (size, size), (20, 20, 22, 255))
            inner = int(size * 0.72)
            src = src.resize((inner, inner), Image.LANCZOS)
            img.alpha_composite(src, ((size - inner) // 2, (size - inner) // 2))
        except Exception:
            img = None
    if img is None:   # Ersatz: Regal-Symbol
        img = Image.new("RGBA", (size, size), (20, 20, 22, 255))
        d = ImageDraw.Draw(img)
        u = size / 24
        col = (224, 123, 60, 255)
        w = max(2, int(u * 1.6))
        d.line([(12 * u, 3 * u), (4 * u, 7.5 * u), (4 * u, 16.5 * u), (12 * u, 21 * u), (20 * u, 16.5 * u),
                (20 * u, 7.5 * u), (12 * u, 3 * u)], fill=col, width=w, joint="curve")
        d.line([(4 * u, 7.5 * u), (12 * u, 12 * u), (20 * u, 7.5 * u)], fill=col, width=w, joint="curve")
        d.line([(12 * u, 12 * u), (12 * u, 21 * u)], fill=col, width=w)
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG")
    _APP_ICON[size] = buf.getvalue()
    return _APP_ICON[size]


ACCENTS = {"kupfer": "#e07b3c", "salbei": "#7faf8e", "ozean": "#5d8fd0", "lavendel": "#9a88d4", "rose": "#cf8597",
           "sand": "#c8a46a", "petrol": "#4aa3a1", "graphit": "#8e96a3"}


class RemoteHandler(Handler):
    """Gleiche API wie am PC, aber nur mit Zugangscode und nur ausgewählte Aktionen."""

    def _send(self, code, body, ctype="application/json; charset=utf-8", cache=False, extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        gz = len(body) > 1500 and not ctype.startswith("image/") and "gzip" in (self.headers.get("Accept-Encoding") or "")
        if gz:
            body = gzip.compress(body, 5)
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "private, max-age=31536000" if cache else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        if gz:
            self.send_header("Content-Encoding", "gzip")
        for k, v in (extra or []):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _ip(self):
        return self.client_address[0]

    def _authed(self):
        m = re.search(r"(?:^|;\s*)drk=([A-Za-z0-9]+)", self.headers.get("Cookie") or "")
        ok = bool(m) and REMOTE.check(m.group(1))
        if ok:
            REMOTE.seen(self._ip(), self.headers.get("User-Agent"))
        return ok

    def _host_ok(self):
        # schützt vor fremden Webseiten, die sich per DNS als dein PC ausgeben
        return bool(_HOST_OK.match(self.headers.get("Host") or ""))

    def _cookie(self):
        return ("Set-Cookie", f"drk={REMOTE.key}; Max-Age=31536000; Path=/; HttpOnly; SameSite=Lax")

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "Unbekannte Adresse"})
        u = urlparse(self.path)
        p = u.path
        if p in ("/", "/index.html"):
            k = (parse_qs(u.query).get("k") or [""])[0]
            if k:
                ip = self._ip()
                if REMOTE.blocked(ip):
                    return self._send(429, "Zu viele falsche Versuche – bitte in 10 Minuten noch mal.",
                                      "text/plain; charset=utf-8")
                if REMOTE.check(k):
                    REMOTE.seen(ip, self.headers.get("User-Agent"))
                    return self._send(302, "", "text/plain", extra=[self._cookie(), ("Location", "/")])
                REMOTE.failed(ip)
            mode = re.sub(r"[^a-z]", "", str(LIB.settings.get("mode", "dark"))) or "dark"
            acc = ACCENTS.get(str(LIB.settings.get("accent")), ACCENTS["kupfer"])
            lang = "en" if LIB.settings.get("lang") == "en" else "de"
            html = MOBILE_HTML.replace("__MODE__", mode).replace("__ACCENT__", acc).replace("__LANG__", lang)
            return self._send(200, html, "text/html; charset=utf-8")
        if p == "/manifest.webmanifest":
            return self._send(200, {
                "name": APP, "short_name": APP, "start_url": "/", "scope": "/", "display": "standalone",
                "background_color": "#141416", "theme_color": "#141416", "lang": "de",
                "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
                          {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
                          {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]},
                "application/manifest+json")
        if p in ("/icon-192.png", "/icon-512.png", "/apple-touch-icon.png", "/favicon.ico"):
            try:
                png = app_icon_png(512 if "512" in p else 192)
            except Exception:
                return self._send(404, {"error": "kein Symbol"})
            return self._send(200, png, "image/png", cache=True)
        if not self._authed():
            return self._send(401, {"error": "Zugangscode nötig", "login": True})
        if p == "/api/m/state":
            LAST_PING[0] = time.time()
            s = LIB.settings
            return self._send(200, {"version": LIB.version, "spools": LIB.spools, "queue": LIB.queue,
                                    "app_version": VERSION, "pc": socket.gethostname(),
                                    "scanning": bool(LIB.progress.get("scanning")),
                                    "slicer": bool(find_slicer()),
                                    "settings": {k: s.get(k) for k in ("mode", "accent", "lang", "price")}})
        if any(p == g or (g.endswith("/") and p.startswith(g)) for g in REMOTE_GET):
            return Handler.do_GET(self)
        return self._send(404, {"error": "nicht gefunden"})

    def do_POST(self):
        if not self._host_ok():
            return self._send(403, {"error": "Unbekannte Adresse"})
        o = self.headers.get("Origin")
        if o and urlparse(o).netloc != (self.headers.get("Host") or ""):
            return self._send(403, {"error": "Fremde Seite"})
        p = urlparse(self.path).path
        if p == "/api/m/login":
            ip = self._ip()
            if REMOTE.blocked(ip):
                return self._send(429, {"error": "Zu viele falsche Versuche – bitte in 10 Minuten noch mal."})
            if not REMOTE.check(self._body().get("code")):
                REMOTE.failed(ip)
                return self._send(403, {"error": "Der Code stimmt nicht"})
            REMOTE.seen(ip, self.headers.get("User-Agent"))
            return self._send(200, {"ok": True}, extra=[self._cookie()])
        if not self._authed():
            return self._send(401, {"error": "Zugangscode nötig", "login": True})
        if p not in REMOTE_POST:
            return self._send(403, {"error": "Das geht nur am PC"})
        return Handler.do_POST(self)


REMOTE = None


def _set_window_icon(*_):
    if os.name != "nt" or not ICON:
        return
    try:
        import ctypes
        u = ctypes.windll.user32
        u.FindWindowW.restype = ctypes.c_void_p
        u.LoadImageW.restype = ctypes.c_void_p
        u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
        for _ in range(20):
            hwnd = u.FindWindowW(None, APP)
            if hwnd:
                break
            time.sleep(0.2)
        if not hwnd:
            return
        big = u.LoadImageW(None, ICON, 1, 256, 256, 0x10)
        small = u.LoadImageW(None, ICON, 1, 16, 16, 0x10)
        u.SendMessageW(hwnd, 0x80, 1, big)
        u.SendMessageW(hwnd, 0x80, 0, small)
    except Exception:
        pass


def _windows_setup():
    """Nur eine Druckregal-Instanz; Hilfsprozesse sterben immer mit dem Hauptprogramm."""
    import ctypes
    from ctypes import wintypes
    k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
    # 1) Einzelinstanz: läuft Druckregal schon, dieses Fenster nach vorne holen
    k32.CreateMutexW.restype = wintypes.HANDLE
    global _MUTEX
    _MUTEX = k32.CreateMutexW(None, False, "Local\\Druckregal_Einzelinstanz")
    if k32.GetLastError() == 183 and "--after-update" in sys.argv:
        # Neustart nach einem Update: kurz warten, bis die alte Version ganz beendet ist
        for _ in range(40):
            k32.CloseHandle(wintypes.HANDLE(_MUTEX))
            time.sleep(0.5)
            _MUTEX = k32.CreateMutexW(None, False, "Local\\Druckregal_Einzelinstanz")
            if k32.GetLastError() != 183:
                break
    if k32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        u32.FindWindowW.restype = wintypes.HWND
        hwnd = u32.FindWindowW(None, APP)
        if hwnd:
            u32.ShowWindow(hwnd, 9)  # SW_RESTORE
            u32.SetForegroundWindow(hwnd)
        sys.exit(0)
    # 2) Job-Objekt: beim Beenden werden alle Kindprozesse automatisch mit beendet
    class BASIC(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class IOC(ctypes.Structure):
        _fields_ = [(n, ctypes.c_uint64) for n in ("r", "w", "o", "rb", "wb", "ob")]

    class EXT(ctypes.Structure):
        _fields_ = [("Basic", BASIC), ("Io", IOC), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    global _JOB
    _JOB = k32.CreateJobObjectW(None, None)
    info = EXT()
    info.Basic.LimitFlags = 0x2000 | 0x800  # KILL_ON_JOB_CLOSE | BREAKAWAY_OK (für Bambu Studio)
    k32.SetInformationJobObject(wintypes.HANDLE(_JOB), 9, ctypes.byref(info), ctypes.sizeof(info))
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.AssignProcessToJobObject(wintypes.HANDLE(_JOB), k32.GetCurrentProcess())


def main():
    global LIB, WINDOW
    multiprocessing.freeze_support()
    if os.name == "nt":
        try:
            _windows_setup()
        except SystemExit:
            raise
        except Exception as ex:
            print("Windows-Setup:", ex)
    LIB = Library()
    global UPD
    UPD = Updater()
    global REMOTE
    REMOTE = Remote(LIB)
    REMOTE.apply()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"{APP} läuft unter {url}")

    headless = "--browser" in sys.argv or "--server" in sys.argv
    try:
        if headless:
            raise ImportError
        import webview
        if os.name == "nt":
            try:  # eigenes Taskleisten-Symbol statt Python-Symbol
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Druckregal.App")
            except Exception:
                pass
        WINDOW = webview.create_window(APP, url, width=1440, height=920, min_size=(900, 600),
                                       background_color="#141416")
        WINDOW.events.shown += _set_window_icon
        webview.start()
    except ImportError:
        if "--server" not in sys.argv:
            webbrowser.open(url)
        # Beenden, wenn der Browser-Tab länger als 2 Minuten zu ist
        while "--server" in sys.argv or time.time() - LAST_PING[0] < 120:
            time.sleep(2)
    LIB._stop = True
    LIB.save_cache()
    os._exit(0)


# Handy-Ansicht (eigene, schlanke Oberfläche – __MODE__/__ACCENT__/__LANG__ setzt der Server ein)
MOBILE_HTML = r'''<!DOCTYPE html>
<html lang="__LANG__" data-mode="__MODE__">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#141416">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Druckregal">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="icon" href="/icon-192.png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<title>Druckregal</title>
<style>
:root{--acc:__ACCENT__;--bg:#121214;--sf:#1b1b1f;--sf2:#24242a;--tx:#ececef;--dim:#9b9ba5;--ln:rgba(255,255,255,.08);--ok:#5fbf7f;--warn:#e0a14a;--bad:#e5655a;
  --r:14px;--top:env(safe-area-inset-top,0px);--bot:env(safe-area-inset-bottom,0px);color-scheme:dark}
:root[data-mode="light"]{--bg:#f3f3f5;--sf:#ffffff;--sf2:#ececf0;--tx:#1b1b1f;--dim:#6c6c76;--ln:rgba(0,0,0,.08);color-scheme:light}
@media (prefers-color-scheme: light){:root[data-mode="auto"]{--bg:#f3f3f5;--sf:#ffffff;--sf2:#ececf0;--tx:#1b1b1f;--dim:#6c6c76;--ln:rgba(0,0,0,.08);color-scheme:light}}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;background:var(--bg);color:var(--tx);font:15px/1.4 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;overscroll-behavior-y:contain}
body{padding-bottom:calc(64px + var(--bot))}
button,input,select,textarea{font:inherit;color:inherit}
button{cursor:pointer;-webkit-user-select:none;user-select:none;touch-action:manipulation}
svg.i{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;flex:none}
.hide{display:none!important}
/* Kopf */
#top{position:sticky;top:0;z-index:20;background:var(--bg);padding:calc(10px + var(--top)) 14px 8px;border-bottom:1px solid transparent;transition:border-color .2s}
#top.sh{border-color:var(--ln)}
.hd{display:flex;align-items:center;gap:10px;margin-bottom:10px}
.hd h1{font-size:21px;margin:0;font-weight:700;letter-spacing:-.01em;flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pc{display:flex;align-items:center;gap:6px;font-size:12px;color:var(--dim);max-width:46%}
.pc span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dot{width:8px;height:8px;border-radius:50%;background:var(--ok);flex:none}
.dot.off{background:var(--bad)}
.srch{display:flex;align-items:center;gap:8px;background:var(--sf);border:1px solid var(--ln);border-radius:12px;padding:0 12px;height:42px}
.srch input{flex:1;min-width:0;border:0;outline:0;background:transparent;font-size:16px;height:100%}
.srch .x{border:0;background:none;padding:6px;color:var(--dim);display:flex}
.chips{display:flex;gap:8px;overflow-x:auto;padding:10px 0 2px;scrollbar-width:none;margin:0 -14px;padding-left:14px;padding-right:14px}
.chips::-webkit-scrollbar{display:none}
.chip{flex:none;border:1px solid var(--ln);background:var(--sf);border-radius:999px;padding:7px 13px;font-size:13.5px;white-space:nowrap;display:flex;align-items:center;gap:6px}
.chip.on{background:var(--acc);border-color:var(--acc);color:#fff}
.chip select{appearance:none;-webkit-appearance:none;border:0;background:transparent;outline:0;font-size:13.5px;max-width:150px;padding-right:2px}
.chip svg.i{width:15px;height:15px}
/* Raster */
main{padding:12px 14px}
.cnt{font-size:12.5px;color:var(--dim);margin:0 2px 10px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px}
.card{background:var(--sf);border:1px solid var(--ln);border-radius:var(--r);overflow:hidden;display:flex;flex-direction:column;text-align:left;padding:0;position:relative}
.card:active{transform:scale(.98)}
.th{aspect-ratio:1/1;background:var(--sf2);display:flex;align-items:center;justify-content:center;position:relative;overflow:hidden}
.th img{width:100%;height:100%;object-fit:contain}
.th img.ph{object-fit:cover}
.th .no{color:var(--dim);font-size:12px;font-weight:600;letter-spacing:.05em}
.bdg{position:absolute;top:7px;left:7px;display:flex;gap:4px;flex-wrap:wrap}
.b{font-size:10.5px;font-weight:700;padding:2px 6px;border-radius:6px;background:rgba(0,0,0,.6);color:#fff;letter-spacing:.02em}
.b.acc{background:var(--acc)}
.b.ok{background:rgba(40,140,80,.9)}
.fav{position:absolute;top:6px;right:6px;color:#f5c542;filter:drop-shadow(0 1px 2px rgba(0,0,0,.5))}
.fav svg{width:18px;height:18px;fill:#f5c542;stroke:#f5c542}
.cb{padding:9px 10px 10px}
.cn{font-size:13.5px;font-weight:600;line-height:1.3;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;word-break:break-word}
.cm{font-size:12px;color:var(--dim);margin-top:4px;display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.sws{display:flex;gap:3px}
.sw{width:11px;height:11px;border-radius:50%;border:1px solid rgba(128,128,128,.4);display:inline-block;flex:none}
.empty{text-align:center;color:var(--dim);padding:60px 20px}
.empty svg.i{width:40px;height:40px;opacity:.5;margin-bottom:8px}
#more{height:1px}
/* Listen */
.row{display:flex;gap:12px;align-items:center;background:var(--sf);border:1px solid var(--ln);border-radius:var(--r);padding:10px;margin-bottom:10px}
.row .th{width:64px;height:64px;aspect-ratio:auto;border-radius:10px;flex:none}
.row .bd{flex:1;min-width:0}
.row .cn{-webkit-line-clamp:2}
.ibtn{border:1px solid var(--ln);background:var(--sf2);border-radius:10px;width:40px;height:40px;display:flex;align-items:center;justify-content:center;flex:none}
.ibtn.acc{background:var(--acc);border-color:var(--acc);color:#fff}
.sum{display:flex;gap:10px;margin-bottom:12px}
.sum div{flex:1;background:var(--sf);border:1px solid var(--ln);border-radius:var(--r);padding:10px 12px}
.sum b{display:block;font-size:18px}
.sum small{color:var(--dim);font-size:12px}
/* Spulen */
.sp{display:flex;gap:12px;align-items:center;background:var(--sf);border:1px solid var(--ln);border-radius:var(--r);padding:12px;margin-bottom:10px;width:100%;text-align:left}
.spc{width:42px;height:42px;border-radius:50%;flex:none;border:2px solid rgba(128,128,128,.35);position:relative}
.spc::after{content:"";position:absolute;inset:13px;border-radius:50%;background:var(--sf)}
.bar{height:6px;border-radius:3px;background:var(--sf2);overflow:hidden;margin-top:6px}
.bar i{display:block;height:100%;background:var(--acc);border-radius:3px}
.bar i.low{background:var(--warn)}
/* Unten */
#nav{position:fixed;left:0;right:0;bottom:0;z-index:30;display:flex;background:var(--sf);border-top:1px solid var(--ln);padding-bottom:var(--bot)}
#nav button{flex:1;border:0;background:none;display:flex;flex-direction:column;align-items:center;gap:3px;padding:9px 0 8px;font-size:11.5px;color:var(--dim);position:relative}
#nav button.on{color:var(--acc)}
#nav .n{position:absolute;top:4px;left:calc(50% + 6px);background:var(--acc);color:#fff;font-size:10px;font-weight:700;border-radius:8px;padding:0 5px;min-width:16px;line-height:16px}
.fab{position:fixed;right:16px;bottom:calc(76px + var(--bot));z-index:25;border:0;background:var(--acc);color:#fff;border-radius:16px;height:52px;padding:0 18px;display:flex;align-items:center;gap:8px;font-weight:600;box-shadow:0 6px 20px rgba(0,0,0,.35)}
/* Detail */
#det{position:fixed;inset:0;z-index:40;background:var(--bg);overflow-y:auto;transform:translateY(100%);transition:transform .28s cubic-bezier(.2,.8,.2,1);visibility:hidden;overscroll-behavior:contain}
#det.open{transform:none;visibility:visible}
.dtop{position:sticky;top:0;z-index:2;display:flex;align-items:center;gap:8px;padding:calc(8px + var(--top)) 10px 8px;background:var(--bg)}
.dtop h2{flex:1;font-size:16px;margin:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dbtn{border:0;background:var(--sf);border-radius:12px;width:42px;height:42px;display:flex;align-items:center;justify-content:center;flex:none}
.gal{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none;background:var(--sf2)}
.gal::-webkit-scrollbar{display:none}
.gal img{flex:none;width:100%;aspect-ratio:1/1;object-fit:contain;scroll-snap-align:center}
.gal img.ph{object-fit:cover}
.gdots{display:flex;justify-content:center;gap:5px;padding:8px 0 0}
.gdots i{width:6px;height:6px;border-radius:50%;background:var(--ln)}
.gdots i.on{background:var(--acc)}
.dsec{padding:14px 16px}
.dn{font-size:20px;font-weight:700;margin:0 0 2px;word-break:break-word}
.dsub{color:var(--dim);font-size:13px;word-break:break-all}
.facts{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:12px}
.fact{background:var(--sf);border:1px solid var(--ln);border-radius:12px;padding:9px 11px}
.fact small{display:block;color:var(--dim);font-size:11.5px}
.fact b{font-size:15px}
.acts{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:14px}
.btn{border:1px solid var(--ln);background:var(--sf);border-radius:12px;min-height:46px;padding:0 14px;display:flex;align-items:center;justify-content:center;gap:8px;font-weight:600;font-size:14px}
.btn.on{color:var(--acc);border-color:var(--acc)}
.btn.pri{background:var(--acc);border-color:var(--acc);color:#fff}
.btn.wide{grid-column:1/-1}
.btn:disabled{opacity:.5}
h3{font-size:13px;text-transform:uppercase;letter-spacing:.06em;color:var(--dim);margin:20px 0 8px;font-weight:600}
.fil{display:flex;align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid var(--ln);font-size:14px}
.fil:last-child{border:0}
.fil .g{margin-left:auto;color:var(--dim)}
.stk{font-size:12.5px;margin-top:2px}
.stk.ok{color:var(--ok)}.stk.warn{color:var(--warn)}.stk.none{color:var(--dim)}
.tags{display:flex;flex-wrap:wrap;gap:6px}
.tg{border:1px solid var(--ln);background:var(--sf);border-radius:999px;padding:5px 6px 5px 11px;font-size:13px;display:flex;align-items:center;gap:4px}
.tg button{border:0;background:none;padding:0 3px;color:var(--dim);display:flex}
.tg button svg{width:14px;height:14px}
.tadd{display:flex;gap:8px;margin-top:8px}
.inp{width:100%;background:var(--sf);border:1px solid var(--ln);border-radius:12px;padding:11px 12px;font-size:16px;outline:0}
.inp:focus{border-color:var(--acc)}
textarea.inp{min-height:90px;resize:vertical}
.hist{font-size:14px}
.hist div{display:flex;align-items:center;gap:8px;padding:7px 0;border-bottom:1px solid var(--ln)}
.hist div:last-child{border:0}
.hist .g{color:var(--dim);margin-left:auto}
.hist button{border:0;background:none;color:var(--dim);padding:4px;display:flex}
/* Bottom-Sheet */
#shade{position:fixed;inset:0;z-index:50;background:rgba(0,0,0,.5);opacity:0;visibility:hidden;transition:opacity .2s}
#shade.open{opacity:1;visibility:visible}
#sheet{position:fixed;left:0;right:0;bottom:0;z-index:51;background:var(--bg);border-radius:20px 20px 0 0;padding:8px 16px calc(16px + var(--bot));max-height:88vh;overflow-y:auto;transform:translateY(105%);transition:transform .25s cubic-bezier(.2,.8,.2,1);visibility:hidden}
#sheet.open{transform:none;visibility:visible}
#sheet .grab{width:38px;height:4px;border-radius:2px;background:var(--ln);margin:0 auto 12px}
#sheet h4{font-size:18px;margin:0 0 4px}
#sheet p{color:var(--dim);font-size:13.5px;margin:0 0 12px}
.fr{margin-bottom:12px}
.fr label{display:block;font-size:12.5px;color:var(--dim);margin-bottom:5px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.step{display:flex;align-items:center;gap:10px}
.step b{font-size:22px;min-width:40px;text-align:center}
.chk{display:flex;align-items:center;gap:10px;padding:8px 0;font-size:14.5px}
.chk input{width:20px;height:20px;accent-color:var(--acc)}
input[type=color].inp{padding:4px;height:46px}
select.inp{appearance:none;-webkit-appearance:none}
/* Sonstiges */
#toast{position:fixed;left:50%;bottom:calc(84px + var(--bot));transform:translateX(-50%) translateY(20px);z-index:60;background:#2c2c33;color:#fff;padding:10px 16px;border-radius:12px;font-size:14px;opacity:0;transition:.2s;pointer-events:none;max-width:90vw;text-align:center;box-shadow:0 6px 20px rgba(0,0,0,.3)}
#toast.on{opacity:1;transform:translateX(-50%)}
#off{position:fixed;left:12px;right:12px;top:calc(10px + var(--top));z-index:70;background:var(--bad);color:#fff;border-radius:12px;padding:10px 14px;font-size:13.5px;display:flex;gap:10px;align-items:center;box-shadow:0 6px 20px rgba(0,0,0,.3)}
#login{position:fixed;inset:0;z-index:80;background:var(--bg);display:flex;flex-direction:column;justify-content:center;padding:24px;gap:14px}
#login .lg{width:64px;height:64px;border-radius:18px;background:var(--sf);display:flex;align-items:center;justify-content:center;color:var(--acc)}
#login .lg svg{width:34px;height:34px}
#login h1{margin:0;font-size:24px}
#login p{margin:0;color:var(--dim)}
#login input{text-transform:uppercase;letter-spacing:.15em;font-size:20px;text-align:center}
.err{color:var(--bad);font-size:14px;min-height:20px}
.load{display:flex;justify-content:center;padding:60px}
.spin{width:28px;height:28px;border:3px solid var(--ln);border-top-color:var(--acc);border-radius:50%;animation:sp 1s linear infinite}
@keyframes sp{to{transform:rotate(360deg)}}
@media (min-width:600px){main{max-width:900px;margin:0 auto}.grid{grid-template-columns:repeat(auto-fill,minmax(180px,1fr))}}
</style>
</head>
<body>
<div id="top">
  <div class="hd"><h1 id="ttl">Modelle</h1><div class="pc"><i class="dot" id="dot"></i><span id="pcn"></span></div></div>
  <div id="filters">
    <div class="srch"><svg class="i" viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
      <input id="q" type="search" placeholder="Suchen …" autocomplete="off" enterkeyhint="search">
      <button class="x hide" id="qx" aria-label="Leeren"><svg class="i" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18"/></svg></button></div>
    <div class="chips" id="chips"></div>
  </div>
</div>
<main id="main"><div class="load"><div class="spin"></div></div></main>
<nav id="nav"></nav>
<div id="det"></div>
<div id="shade"></div>
<div id="sheet"></div>
<div id="toast"></div>
<div id="off" class="hide"><svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v6M12 16.5h.01"/></svg><span></span></div>
<div id="login" class="hide">
  <div class="lg"><svg class="i" viewBox="0 0 24 24"><path d="M12 2 3 7v10l9 5 9-5V7z"/><path d="M3 7l9 5 9-5M12 12v10"/></svg></div>
  <h1>Druckregal</h1>
  <p>Gib den Zugangscode ein. Du findest ihn am PC unter Einstellungen → Handy. Einfacher geht es mit dem QR-Code dort.</p>
  <input class="inp" id="code" placeholder="ABCD-EFGH-JK" autocomplete="one-time-code" autocapitalize="characters" spellcheck="false" maxlength="14">
  <div class="err" id="lerr"></div>
  <button class="btn pri" id="lbtn">Verbinden</button>
</div>
<script>
'use strict';
const LANG = document.documentElement.lang === 'en' ? 'en' : 'de';
const LOC = LANG === 'en' ? 'en-GB' : 'de-DE';
const EN = {
  'Modelle':'Models','Druckliste':'Print queue','Favoriten':'Favorites','Filament':'Filament','Suchen …':'Search …','Alle':'All','Neu':'New',
  'Nie gedruckt':'Never printed','Gedruckt':'Printed','Alle Ordner':'All folders','Alle Tags':'All tags','Neueste':'Newest','Name':'Name',
  'Zuletzt gedruckt':'Last printed','Druckzeit':'Print time','Gewicht':'Weight','Kosten':'Cost','Material':'Material','Maße':'Size',
  'Platten':'Plates','Format':'Format','Größe':'File size','Filament':'Filament','Tags':'Tags','Notiz':'Note','Druckhistorie':'Print history',
  'Favorit':'Favorite','Zur Druckliste':'Add to queue','In der Druckliste':'In print queue','Als gedruckt abhaken':'Mark as printed',
  'Am PC im Slicer öffnen':'Open in slicer on PC','Tag hinzufügen':'Add tag','Hinzufügen':'Add','Speichern':'Save','Abbrechen':'Cancel',
  'Notiz speichern':'Save note','Noch keine Notiz':'No note yet','geschätzt':'estimated','Noch nie gedruckt':'Never printed yet',
  'Keine Modelle gefunden':'No models found','Die Druckliste ist leer':'The print queue is empty','Noch keine Favoriten':'No favorites yet',
  'Noch keine Spulen im Lager':'No spools in stock yet','Spule anlegen':'Add spool','Spule bearbeiten':'Edit spool','Neue Spule':'New spool',
  'Hersteller':'Brand','Farbname':'Color name','Farbe':'Color','Spulengewicht':'Spool weight','Restmenge':'Remaining','Preis':'Price',
  'Löschen':'Delete','Spule löschen?':'Delete spool?','Anzahl':'Count','Filament abziehen von':'Deduct filament from','Nicht abziehen':'Don’t deduct',
  'Aus der Druckliste nehmen':'Remove from print queue','Eintragen':'Save','Gesamt':'Total','Modelle in der Liste':'Models in queue',
  'Verbinden':'Connect','Der Code stimmt nicht':'The code is wrong','Rückgängig':'Undo','Entfernen':'Remove','Notiz gespeichert':'Note saved',
  'Wird am PC geöffnet':'Opening on PC','PC nicht erreichbar – ist Druckregal am PC offen und bist du im selben WLAN?':'PC not reachable – is Druckregal open on the PC and are you on the same Wi-Fi?',
  'Gib den Zugangscode ein. Du findest ihn am PC unter Einstellungen → Handy. Einfacher geht es mit dem QR-Code dort.':'Enter the access code. You find it on the PC under Settings → Phone. The QR code there is even easier.',
  'Mehr laden':'Load more','Archiv':'Archive','übrig':'left','von':'of','Keine passende Spule':'No matching spool','Reicht':'Enough','Zu wenig':'Not enough',
  'Druck eingetragen':'Print saved','Eintrag entfernt':'Entry removed','Gespeichert':'Saved','Gelöscht':'Deleted','Aus der Druckliste genommen':'Removed from queue',
  'Zur Druckliste hinzugefügt':'Added to queue','Kein Vorschaubild':'No preview','Ersteller':'Designer','Ordner':'Folder','Schichthöhe':'Layer height','Füllung':'Infill'
};
const t = s => LANG === 'en' ? (EN[s] || s) : s;
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const IC = {
  grid:'<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  queue:'<path d="M6 9V3h12v6"/><rect x="3" y="9" width="18" height="8" rx="2"/><path d="M7 14h10v7H7z"/>',
  star:'<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1 6.2L12 17.3 6.5 20.2l1-6.2L3 9.6l6.2-.9z"/>',
  spool:'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3"/>',
  back:'<path d="m15 6-6 6 6 6"/>', x:'<path d="M6 6l12 12M18 6 6 18"/>', plus:'<path d="M12 5v14M5 12h14"/>', minus:'<path d="M5 12h14"/>',
  check:'<path d="m5 12 5 5 9-10"/>', printed:'<circle cx="12" cy="12" r="9"/><path d="m8 12.5 3 3 5-6"/>',
  monitor:'<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>', undo:'<path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/>',
  folder:'<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>', tag:'<path d="M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
  sort:'<path d="M7 4v16M4 17l3 3 3-3M17 20V4M14 7l3-3 3 3"/>', box:'<path d="M12 2 3 7v10l9 5 9-5V7z"/><path d="M3 7l9 5 9-5M12 12v10"/>',
  trash:'<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>', pencil:'<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>'
};
const ic = n => `<svg class="i" viewBox="0 0 24 24">${IC[n]}</svg>`;
const store = { get(k, d){ try{ const v = localStorage.getItem('drm_'+k); return v==null ? d : JSON.parse(v); }catch(e){ return d; } },
                set(k, v){ try{ localStorage.setItem('drm_'+k, JSON.stringify(v)); }catch(e){} } };

/* ---------- Format ---------- */
function fmtTime(s){ if (!s) return '–'; const m = Math.round(s/60), h = Math.floor(m/60), d = Math.floor(h/24);
  if (d >= 1) return `${d}d ${h%24}h`; return h ? `${h}h ${m%60}m` : `${m}m`; }
const fmtG = g => g==null ? '–' : (g >= 1000 ? (g/1000).toLocaleString(LOC,{maximumFractionDigits:2})+' kg' : Math.round(g).toLocaleString(LOC)+' g');
const fmtEur = e => e==null ? '–' : e.toLocaleString(LOC,{style:'currency',currency:'EUR'});
const fmtDate = ts => new Date(ts*1000).toLocaleDateString(LOC,{day:'2-digit',month:'2-digit',year:'numeric'});
function fmtSize(b){ if (b < 1024) return b+' B'; const u = ['KB','MB','GB']; let i = -1; do{ b /= 1024; i++; }while(b >= 1024 && i < 2); return b.toLocaleString(LOC,{maximumFractionDigits: b<10?1:0})+' '+u[i]; }
const COLOR_NAMES = [['#FFFFFF','Weiß','White'],['#000000','Schwarz','Black'],['#FF0000','Rot','Red'],['#00AE42','Grün','Green'],['#0A2989','Blau','Blue'],['#FFFF00','Gelb','Yellow'],['#FF6A13','Orange','Orange'],['#8E9089','Grau','Grey'],['#A3D8E1','Hellblau','Light blue'],['#5E43B7','Lila','Purple'],['#F55A74','Pink','Pink'],['#7D6556','Braun','Brown'],['#C0C0C0','Silber','Silver'],['#FFD700','Gold','Gold']];
function hexRgb(h){ h = String(h||'').replace('#',''); if (h.length===3) h = h.split('').map(c=>c+c).join(''); if (h.length < 6) return null; return [0,2,4].map(i=>parseInt(h.substr(i,2),16)); }
function colorName(hex){ const c = hexRgb(hex); if (!c) return ''; let best = '', bd = 1e9;
  for (const [h,de,en] of COLOR_NAMES){ const d = hexRgb(h).reduce((a,v,i)=>a+(v-c[i])**2,0); if (d < bd){ bd = d; best = LANG==='en'?en:de; } } return best; }
function cdist(a, b){ const x = hexRgb(a), y = hexRgb(b); if (!x || !y) return 0; return Math.sqrt(x.reduce((s,v,i)=>s+(v-y[i])**2,0)); }
const baseMat = s => String(s||'').toUpperCase().trim().split(/[\s\-_+/]/)[0] || '';
const MATERIALS = ['PLA','PLA Matte','PLA Silk','PLA-CF','PETG','PETG-CF','ABS','ASA','TPU','PA','PC','PVA','HIPS','Sonstiges'];

/* ---------- Zustand ---------- */
const S = { models: [], byId: {}, version: -1, st: null, tab: store.get('tab','models'), q: '', f: 'all', folder: '', tag: '',
  sort: store.get('sort','new'), shown: 40, detail: null, online: true, loaded: false };

async function api(path, body){
  const r = await fetch(path, body === undefined ? {credentials:'same-origin'} :
    {method:'POST', credentials:'same-origin', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)});
  const j = await r.json().catch(()=>({}));
  if (r.status === 401){ showLogin(); throw new Error(j.error || 'login'); }
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
function toast(msg){ const el = $('#toast'); el.textContent = msg; el.classList.add('on'); clearTimeout(toast.t); toast.t = setTimeout(()=>el.classList.remove('on'), 2400); }
function setOnline(on){
  if (S.online === on) return; S.online = on;
  $('#dot').classList.toggle('off', !on);
  const o = $('#off'); o.querySelector('span').textContent = t('PC nicht erreichbar – ist Druckregal am PC offen und bist du im selben WLAN?'); o.classList.toggle('hide', on);
}

/* ---------- Anmelden ---------- */
function showLogin(){ $('#login').classList.remove('hide'); setTimeout(()=>$('#code').focus(), 100); }
$('#code').addEventListener('input', e => { let v = e.target.value.toUpperCase().replace(/[^A-Z0-9]/g,'').slice(0,10);
  e.target.value = v.length > 8 ? v.slice(0,4)+'-'+v.slice(4,8)+'-'+v.slice(8) : v.length > 4 ? v.slice(0,4)+'-'+v.slice(4) : v; });
$('#code').addEventListener('keydown', e => { if (e.key === 'Enter') login(); });
$('#lbtn').addEventListener('click', login);
async function login(){
  $('#lerr').textContent = '';
  try{
    const r = await fetch('/api/m/login', {method:'POST', credentials:'same-origin', headers:{'Content-Type':'application/json'}, body: JSON.stringify({code: $('#code').value})});
    const j = await r.json().catch(()=>({}));
    if (!r.ok) throw new Error(j.error || r.statusText);
    $('#login').classList.add('hide'); S.version = -1; poll();
  }catch(e){ $('#lerr').textContent = t(e.message); }
}

/* ---------- Laden ---------- */
async function loadModels(){
  const j = await api('/api/models');
  S.models = j.models; S.byId = Object.fromEntries(j.models.map(m=>[m.id, m])); S.version = j.version; S.loaded = true;
}
let pollT = null;
async function poll(){
  clearTimeout(pollT);
  try{
    const st = await api('/api/m/state');
    setOnline(true);
    const first = !S.st; S.st = st;
    $('#pcn').textContent = st.pc || 'PC';
    if (st.version !== S.version){ await loadModels(); render(); if (S.detail) renderDetail(); }
    else if (first) render();
  }catch(e){ if (e.message !== 'login') setOnline(false); }
  pollT = setTimeout(poll, document.hidden ? 30000 : (S.online ? 4000 : 6000));
}
document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(); });

/* ---------- Hilfen ---------- */
const thumbUrl = (m, plate) => `/thumb/${m.id}${plate ? '_p'+plate : ''}.png?v=${Math.floor(m.mtime)}`;
function coverUrl(m){ if (m.cover && m.cover[0]==='m' && m.photos) return `/thumb/${m.id}_${m.cover}.jpg?v=${Math.floor(m.mtime)}`; return thumbUrl(m); }
function thumbHtml(m){
  if (!m.thumb && !(m.cover && m.cover[0]==='m' && m.photos)) return `<span class="no">${esc(m.ext.toUpperCase())}</span>`;
  return `<img loading="lazy" decoding="async" class="${m.cover && m.cover[0]==='m' ? 'ph' : ''}" src="${coverUrl(m)}" alt="" onerror="this.replaceWith(Object.assign(document.createElement('span'),{className:'no',textContent:'${esc(m.ext.toUpperCase())}'}))">`;
}
function swatches(m){ const c = [...new Set((m.filaments||[]).map(f=>f.color).filter(Boolean))].slice(0,5);
  return c.length ? `<span class="sws">${c.map(x=>`<i class="sw" style="background:${esc(x)}"></i>`).join('')}</span>` : ''; }
function folderKey(m){ return m.source + '|' + m.rel; }
function srcName(src){ const p = String(src).replace(/[\\/]+$/,'').split(/[\\/]/); return p[p.length-1] || src; }
function folderLabel(key){ const [src, rel] = key.split('|'); return srcName(src) + (rel ? ' / ' + rel : ''); }
function inFolder(m, key){ if (!key) return true; const [src, rel] = key.split('|'); return m.source === src && (!rel || m.rel === rel || m.rel.startsWith(rel + '/')); }
function filNeeds(m){
  const fl = (m.filaments||[]).filter(f=>f.used_g > 0);
  if (fl.length) return fl.map(f=>({type:f.type||'', color:f.color||'', g:f.used_g}));
  if ((m.filaments||[]).length === 1) return [{type:m.filaments[0].type||'', color:m.filaments[0].color||'', g:m.weight||null}];
  if ((m.filaments||[]).length > 1) return m.filaments.map(f=>({type:f.type||'', color:f.color||'', g:null}));
  return m.weight ? [{type:'', color:'', g:m.weight}] : [];
}
function matchSpools(r){
  const mat = baseMat(r.type);
  return ((S.st && S.st.spools) || []).filter(s=>s.rest > 0).map(s=>({s, d: r.color ? cdist(s.color, r.color) : 0}))
    .filter(x=>(!mat || baseMat(x.s.material) === mat) && x.d <= 80).sort((a,b)=>a.d-b.d || b.s.rest-a.s.rest).map(x=>x.s);
}
const spoolName = s => s.name || colorName(s.color) || s.color;
const spoolLabel = s => [s.brand, s.material, spoolName(s)].filter(Boolean).join(' ');

/* ---------- Liste ---------- */
function filtered(){
  let arr = S.models;
  if (S.tab === 'favs') arr = arr.filter(m=>m.fav);
  else if (S.f === 'new') arr = arr.filter(m=>m.new);
  else if (S.f === 'never') arr = arr.filter(m=>!m.prints && !m.archived);
  else if (S.f === 'printed') arr = arr.filter(m=>m.prints);
  else if (S.f === 'archive') arr = arr.filter(m=>m.archived);
  else if (!S.folder) arr = arr.filter(m=>!m.archived);
  if (S.folder) arr = arr.filter(m=>inFolder(m, S.folder));
  if (S.tag) arr = arr.filter(m=>(m.tags||[]).includes(S.tag));
  const q = S.q.trim().toLowerCase();
  if (q){ const w = q.split(/\s+/); arr = arr.filter(m=>{ const h = (m.name+' '+m.rel+' '+m.title+' '+m.designer+' '+(m.materials||[]).join(' ')+' '+(m.tags||[]).join(' ')+' '+(m.note||'')).toLowerCase(); return w.every(x=>h.includes(x)); }); }
  const by = {
    new: (a,b)=>(b.added||b.mtime)-(a.added||a.mtime),
    name: (a,b)=>a.name.localeCompare(b.name, LOC, {numeric:true, sensitivity:'base'}),
    printed: (a,b)=>(b.last_printed||0)-(a.last_printed||0) || a.name.localeCompare(b.name, LOC),
    time: (a,b)=>(a.time||9e9)-(b.time||9e9),
  };
  return [...arr].sort(by[S.sort] || by.new);
}
function cardHtml(m){
  const b = [];
  if (m.new) b.push(`<span class="b acc">${t('Neu').toUpperCase()}</span>`);
  if (m.prints) b.push(`<span class="b ok">✓ ${m.prints}×</span>`);
  if (m.queued) b.push(`<span class="b">${ic('queue').replace('class="i"','class="i" style="width:11px;height:11px;vertical-align:-1px"')}</span>`);
  if (m.archived) b.push(`<span class="b">${t('Archiv').toUpperCase()}</span>`);
  return `<button class="card" data-id="${m.id}"><div class="th">${thumbHtml(m)}${b.length?`<div class="bdg">${b.join('')}</div>`:''}${m.fav?`<span class="fav">${ic('star')}</span>`:''}</div>
    <div class="cb"><div class="cn">${esc(m.name)}</div><div class="cm">${m.time?`<span>${fmtTime(m.time)}</span>`:''}${m.weight?`<span>${fmtG(m.weight)}</span>`:''}${swatches(m)}${!m.time&&!m.weight?`<span>${esc(m.ext.toUpperCase())}</span>`:''}</div></div></button>`;
}
function renderChips(){
  const c = $('#chips');
  if (S.tab !== 'models' && S.tab !== 'favs'){ $('#filters').classList.add('hide'); return; }
  $('#filters').classList.remove('hide');
  const fl = S.tab === 'models' ? [['all','Alle'],['new','Neu'],['never','Nie gedruckt'],['printed','Gedruckt'],['archive','Archiv']] : [];
  const folders = [...new Set(S.models.map(folderKey))];
  // Ordner samt übergeordneten Ordnern anbieten
  const all = new Set();
  for (const k of folders){ const [src, rel] = k.split('|'); all.add(src+'|'); if (rel){ let acc = ''; for (const p of rel.split('/')){ acc = acc ? acc+'/'+p : p; all.add(src+'|'+acc); } } }
  const fOpts = [...all].sort((a,b)=>folderLabel(a).localeCompare(folderLabel(b), LOC, {numeric:true}));
  const tags = [...new Set(S.models.flatMap(m=>m.tags||[]))].sort((a,b)=>a.localeCompare(b, LOC));
  const sorts = [['new','Neueste'],['name','Name'],['printed','Zuletzt gedruckt'],['time','Druckzeit']];
  c.innerHTML = fl.map(([k,l])=>`<button class="chip${S.f===k?' on':''}" data-f="${k}">${t(l)}</button>`).join('')
    + (fOpts.length > 1 ? `<label class="chip${S.folder?' on':''}">${ic('folder')}<select id="fSel"><option value="">${t('Alle Ordner')}</option>${fOpts.map(k=>`<option value="${esc(k)}"${S.folder===k?' selected':''}>${esc(folderLabel(k))}</option>`).join('')}</select></label>` : '')
    + (tags.length ? `<label class="chip${S.tag?' on':''}">${ic('tag')}<select id="tSel"><option value="">${t('Alle Tags')}</option>${tags.map(k=>`<option value="${esc(k)}"${S.tag===k?' selected':''}>${esc(k)}</option>`).join('')}</select></label>` : '')
    + `<label class="chip">${ic('sort')}<select id="sSel">${sorts.map(([k,l])=>`<option value="${k}"${S.sort===k?' selected':''}>${t(l)}</option>`).join('')}</select></label>`;
}
$('#chips').addEventListener('click', e => { const b = e.target.closest('[data-f]'); if (!b) return; S.f = S.f === b.dataset.f && b.dataset.f !== 'all' ? 'all' : b.dataset.f; S.shown = 40; render(); window.scrollTo(0,0); });
$('#chips').addEventListener('change', e => {
  if (e.target.id === 'fSel') S.folder = e.target.value;
  if (e.target.id === 'tSel') S.tag = e.target.value;
  if (e.target.id === 'sSel'){ S.sort = e.target.value; store.set('sort', S.sort); }
  S.shown = 40; render(); window.scrollTo(0,0);
});
let qT = null;
$('#q').addEventListener('input', e => { S.q = e.target.value; $('#qx').classList.toggle('hide', !S.q); clearTimeout(qT); qT = setTimeout(()=>{ S.shown = 40; render(); }, 150); });
$('#qx').addEventListener('click', () => { $('#q').value = ''; S.q = ''; $('#qx').classList.add('hide'); S.shown = 40; render(); });

function renderNav(){
  const q = (S.st && S.st.queue || []).filter(id=>S.byId[id]).length;
  const tabs = [['models','grid','Modelle'],['queue','queue','Druckliste'],['favs','star','Favoriten'],['spools','spool','Filament']];
  $('#nav').innerHTML = tabs.map(([k,i,l])=>`<button class="${S.tab===k?'on':''}" data-tab="${k}">${ic(i)}<span>${t(l)}</span>${k==='queue'&&q?`<b class="n">${q}</b>`:''}</button>`).join('');
}
$('#nav').addEventListener('click', e => { const b = e.target.closest('[data-tab]'); if (!b) return;
  if (S.tab === b.dataset.tab){ window.scrollTo({top:0, behavior:'smooth'}); return; }
  S.tab = b.dataset.tab; store.set('tab', S.tab); S.shown = 40; render(); window.scrollTo(0,0); });

let io = null;
function render(){
  if (!S.st) return;
  renderNav(); renderChips();
  $('#ttl').textContent = t({models:'Modelle', queue:'Druckliste', favs:'Favoriten', spools:'Filament'}[S.tab]);
  const main = $('#main');
  document.querySelectorAll('.fab').forEach(f=>f.remove());
  if (!S.loaded){ main.innerHTML = '<div class="load"><div class="spin"></div></div>'; return; }
  if (S.tab === 'queue') return renderQueue(main);
  if (S.tab === 'spools') return renderSpools(main);
  const arr = filtered();
  if (!arr.length){ main.innerHTML = `<div class="empty">${ic(S.tab==='favs'?'star':'box')}<div>${t(S.tab==='favs' && !S.q ? 'Noch keine Favoriten' : 'Keine Modelle gefunden')}</div></div>`; return; }
  const n = Math.min(S.shown, arr.length);
  main.innerHTML = `<div class="cnt">${arr.length.toLocaleString(LOC)} ${t('Modelle')}</div><div class="grid">${arr.slice(0, n).map(cardHtml).join('')}</div>${n < arr.length ? '<div id="more"></div>' : ''}`;
  if (io) io.disconnect();
  const more = $('#more');
  if (more){ io = new IntersectionObserver(es => { if (es.some(x=>x.isIntersecting)){ S.shown += 40; render(); } }, {rootMargin:'800px'}); io.observe(more); }
}
$('#main').addEventListener('click', async e => {
  const act = e.target.closest('[data-act]');
  if (act){ e.stopPropagation(); return rowAction(act.dataset.act, act.dataset.id); }
  const c = e.target.closest('[data-id]'); if (c) openDetail(c.dataset.id);
});
window.addEventListener('scroll', () => $('#top').classList.toggle('sh', scrollY > 4), {passive:true});

/* ---------- Druckliste ---------- */
function renderQueue(main){
  const arr = (S.st.queue || []).map(id=>S.byId[id]).filter(Boolean);
  if (!arr.length){ main.innerHTML = `<div class="empty">${ic('queue')}<div>${t('Die Druckliste ist leer')}</div></div>`; return; }
  const tt = arr.reduce((a,m)=>a+(m.time||0),0), tw = arr.reduce((a,m)=>a+(m.weight||0),0), tc = arr.reduce((a,m)=>a+(m.cost||0),0);
  main.innerHTML = `<div class="sum"><div><b>${arr.length}</b><small>${t('Modelle')}</small></div><div><b>${fmtTime(tt)}</b><small>${t('Druckzeit')}</small></div><div><b>${fmtG(tw)}</b><small>${fmtEur(tc)}</small></div></div>`
    + arr.map(m=>`<div class="row" data-id="${m.id}"><div class="th">${thumbHtml(m)}</div><div class="bd"><div class="cn">${esc(m.name)}</div>
      <div class="cm">${m.time?`<span>${fmtTime(m.time)}</span>`:''}${m.weight?`<span>${fmtG(m.weight)}</span>`:''}${swatches(m)}${m.prints?`<span>✓ ${m.prints}×</span>`:''}</div></div>
      <button class="ibtn acc" data-act="print" data-id="${m.id}" aria-label="${t('Als gedruckt abhaken')}">${ic('check')}</button>
      <button class="ibtn" data-act="unqueue" data-id="${m.id}" aria-label="${t('Entfernen')}">${ic('x')}</button></div>`).join('');
}
async function rowAction(act, id){
  if (act === 'print') return printSheet(id);
  if (act === 'unqueue') return toggleQueue(id, false);
  if (act === 'spool') return spoolSheet(id);
}

/* ---------- Filamentlager ---------- */
function renderSpools(main){
  const sp = (S.st.spools || []);
  const fab = Object.assign(document.createElement('button'), {className:'fab', innerHTML:`${ic('plus')}${t('Spule anlegen')}`});
  fab.addEventListener('click', ()=>spoolSheet(null)); document.body.appendChild(fab);
  if (!sp.length){ main.innerHTML = `<div class="empty">${ic('spool')}<div>${t('Noch keine Spulen im Lager')}</div></div>`; return; }
  const tot = sp.reduce((a,s)=>a+(s.rest||0),0);
  const list = [...sp].sort((a,b)=>baseMat(a.material).localeCompare(baseMat(b.material)) || (b.rest-a.rest));
  main.innerHTML = `<div class="cnt">${sp.length} · ${fmtG(tot)} ${t('Gesamt').toLowerCase()}</div>` + list.map(s=>{
    const pct = s.total ? Math.max(0, Math.min(100, s.rest / s.total * 100)) : 0;
    return `<button class="sp" data-act="spool" data-id="${esc(s.id)}"><span class="spc" style="background:${esc(s.color)}"></span><div class="bd" style="flex:1;min-width:0">
      <div class="cn">${esc(spoolLabel(s))}</div><div class="cm"><span>${fmtG(s.rest)} ${t('von')} ${fmtG(s.total)}</span>${s.price?`<span>· ${fmtEur(s.price)}</span>`:''}</div>
      <div class="bar"><i class="${pct<15?'low':''}" style="width:${pct}%"></i></div></div></button>`; }).join('');
}

/* ---------- Detail ---------- */
function openDetail(id){
  if (!S.byId[id]) return;
  S.detail = id; renderDetail();
  $('#det').classList.add('open'); $('#det').scrollTop = 0;
  history.pushState({det:id}, '');
  if (S.byId[id].new) api('/api/seen', {id}).catch(()=>{});
}
function closeDetail(fromPop){
  if (!S.detail) return;
  S.detail = null; $('#det').classList.remove('open'); delete $('#det').dataset.id;
  if (!fromPop && history.state && history.state.det) history.back();
}
window.addEventListener('popstate', () => { if ($('#sheet').classList.contains('open')){ closeSheet(true); if (history.state && history.state.det) return; } if (S.detail && !(history.state && history.state.det)) closeDetail(true); });

function stockText(r){
  if (!((S.st.spools||[]).length)) return '';
  const ms = matchSpools(r), avail = ms.reduce((a,s)=>a+s.rest,0);
  if (!ms.length) return `<div class="stk none">${t('Keine passende Spule')}</div>`;
  if (r.g == null || avail >= r.g) return `<div class="stk ok">✓ ${r.g==null?'':t('Reicht')+' – '}${esc(spoolLabel(ms[0]))} · ${fmtG(ms[0].rest)} ${t('übrig')}</div>`;
  return `<div class="stk warn">${t('Zu wenig')}: ${fmtG(avail)} / ${fmtG(r.g)}</div>`;
}
function renderDetail(){
  const m = S.byId[S.detail]; const d = $('#det');
  if (!m){ closeDetail(); return; }
  // angefangene Eingaben behalten, wenn sich im Hintergrund etwas ändert
  const keep = d.dataset.id === m.id && $('#noteIn') ? {note: $('#noteIn').value, dirty: !$('#noteSave').classList.contains('hide'), tag: $('#tagIn').value, top: d.scrollTop} : null;
  d.dataset.id = m.id;
  const shots = [], photos = [];
  if ((m.plates||[]).length > 1) m.plates.filter(p=>p.thumb).forEach(p=>shots.push(`<img loading="lazy" src="${thumbUrl(m, p.index)}" alt="">`));
  else if (m.thumb) shots.push(`<img src="${thumbUrl(m)}" alt="">`);
  for (let i = 1; i <= (m.photos||0); i++) photos.push(`<img class="ph" loading="lazy" src="/thumb/${m.id}_m${i}.jpg?v=${Math.floor(m.mtime)}" alt="">`);
  const imgs = m.cover && m.cover[0] === 'm' ? photos.concat(shots) : shots.concat(photos);
  const gal = imgs.length ? `<div class="gal" id="gal">${imgs.join('')}</div>${imgs.length>1?`<div class="gdots" id="gdots">${imgs.map((_,i)=>`<i class="${i?'':'on'}"></i>`).join('')}</div>`:''}`
    : `<div class="gal"><div class="th" style="width:100%"><span class="no">${t('Kein Vorschaubild')}</span></div></div>`;
  const dims = m.dims ? m.dims.map(v=>Math.round(v)).join(' × ') + ' mm' : '–';
  const facts = [['Druckzeit', fmtTime(m.time) + (m.estimated && m.time ? ' *' : '')], ['Gewicht', fmtG(m.weight) + (m.estimated && m.weight ? ' *' : '')],
    ['Kosten', fmtEur(m.cost)], ['Material', (m.materials||[]).join(', ') || '–'], ['Maße', dims],
    [(m.plates||[]).length > 1 ? 'Platten' : 'Format', (m.plates||[]).length > 1 ? String(m.plates.length) : m.ext.toUpperCase() + ' · ' + fmtSize(m.size)]];
  if (m.layer_height) facts.push(['Schichthöhe', String(m.layer_height).replace('.', LANG==='en'?'.':',') + ' mm']);
  if (m.infill != null) facts.push(['Füllung', m.infill + ' %']);
  const needs = filNeeds(m).filter(r=>r.type || r.color);
  const log = (m.print_log || []).map((e,i)=>({...e, i})).reverse();
  d.innerHTML = `<div class="dtop"><button class="dbtn" id="dBack" aria-label="Zurück">${ic('back')}</button><h2>${esc(m.name)}</h2></div>
    ${gal}
    <div class="dsec">
      <div class="dn">${esc(m.title || m.name)}</div>
      <div class="dsub">${m.designer ? esc(t('Ersteller')) + ': ' + esc(m.designer) + ' · ' : ''}${esc(folderLabel(folderKey(m)))}</div>
      <div class="facts">${facts.map(([k,v])=>`<div class="fact"><small>${t(k)}</small><b>${esc(v)}</b></div>`).join('')}</div>
      ${m.estimated && (m.time || m.weight) ? `<div class="dsub" style="margin-top:6px">* ${t('geschätzt')}</div>` : ''}
      <div class="acts">
        <button class="btn pri wide" id="dPrint">${ic('printed')}${t('Als gedruckt abhaken')}</button>
        <button class="btn${m.fav?' on':''}" id="dFav">${ic('star')}${t('Favorit')}</button>
        <button class="btn${m.queued?' on':''}" id="dQueue">${ic(m.queued?'check':'queue')}${t(m.queued?'In der Druckliste':'Zur Druckliste')}</button>
        <button class="btn wide" id="dOpen">${ic('monitor')}${t('Am PC im Slicer öffnen')}</button>
      </div>
      ${needs.length ? `<h3>${t('Filament')}</h3><div>${needs.map(r=>`<div class="fil"><i class="sw" style="background:${esc(r.color||'#777')};width:16px;height:16px"></i><div style="min-width:0"><b>${esc(r.type||t('Filament'))}</b> <span class="dsub">${esc(colorName(r.color))}</span>${stockText(r)}</div><span class="g">${r.g!=null?fmtG(r.g):''}</span></div>`).join('')}</div>` : ''}
      <h3>${t('Tags')}</h3>
      <div class="tags">${(m.tags||[]).map(g=>`<span class="tg">${esc(g)}<button data-rmtag="${esc(g)}" aria-label="${t('Entfernen')}">${ic('x')}</button></span>`).join('')}</div>
      <div class="tadd"><input class="inp" id="tagIn" placeholder="${t('Tag hinzufügen')}" list="tagList" enterkeyhint="done" maxlength="40"><button class="btn" id="tagAdd">${ic('plus')}</button></div>
      <datalist id="tagList">${[...new Set(S.models.flatMap(x=>x.tags||[]))].filter(g=>!(m.tags||[]).includes(g)).map(g=>`<option value="${esc(g)}">`).join('')}</datalist>
      <h3>${t('Notiz')}</h3>
      <textarea class="inp" id="noteIn" placeholder="${t('Noch keine Notiz')}" maxlength="2000">${esc(m.note||'')}</textarea>
      <button class="btn hide" id="noteSave" style="margin-top:8px;width:100%">${ic('check')}${t('Notiz speichern')}</button>
      <h3>${t('Druckhistorie')}</h3>
      <div class="hist">${log.length ? log.map(e=>`<div><span>${fmtDate(e.t)}</span><b>${e.n}×</b>${e.g?`<span class="g">${fmtG(e.g)}</span>`:'<span class="g"></span>'}<button data-unprint="${e.i}" aria-label="${t('Rückgängig')}">${ic('undo')}</button></div>`).join('') : `<span class="dsub">${t('Noch nie gedruckt')}</span>`}</div>
      <div style="height:30px"></div>
    </div>`;
  $('#dBack').onclick = () => closeDetail();
  $('#dPrint').onclick = () => printSheet(m.id);
  $('#dFav').onclick = async () => { try{ await api('/api/favorite', {id:m.id, on:!m.fav}); m.fav = !m.fav; renderDetail(); render(); }catch(e){ if (e.message!=='login') toast(e.message); } };
  $('#dQueue').onclick = () => toggleQueue(m.id, !m.queued);
  if ($('#dOpen')) $('#dOpen').onclick = async () => { try{ await api('/api/open', {id:m.id}); toast(t('Wird am PC geöffnet')); }catch(e){ if (e.message!=='login') toast(e.message); } };
  const tagAdd = async () => { const v = $('#tagIn').value.trim(); if (!v) return;
    try{ await api('/api/tags', {id:m.id, add:[v]}); m.tags = [...new Set([...(m.tags||[]), v])]; renderDetail(); }catch(e){ if (e.message!=='login') toast(e.message); } };
  $('#tagAdd').onclick = tagAdd;
  $('#tagIn').onkeydown = e => { if (e.key === 'Enter'){ e.preventDefault(); tagAdd(); } };
  d.querySelectorAll('[data-rmtag]').forEach(b => b.onclick = async () => { const g = b.dataset.rmtag;
    try{ await api('/api/tags', {id:m.id, remove:[g]}); m.tags = (m.tags||[]).filter(x=>x!==g); renderDetail(); }catch(e){ if (e.message!=='login') toast(e.message); } });
  const ni = $('#noteIn');
  ni.oninput = () => $('#noteSave').classList.toggle('hide', ni.value === (m.note||''));
  $('#noteSave').onclick = async () => { try{ await api('/api/note', {id:m.id, text:ni.value}); m.note = ni.value; $('#noteSave').classList.add('hide'); toast(t('Notiz gespeichert')); }catch(e){ if (e.message!=='login') toast(e.message); } };
  d.querySelectorAll('[data-unprint]').forEach(b => b.onclick = async () => {
    try{ const r = await api('/api/unprinted', {id:m.id, index:+b.dataset.unprint}); if (r.spools) S.st.spools = r.spools; toast(t('Eintrag entfernt')); S.version = -1; poll(); }catch(e){ if (e.message!=='login') toast(e.message); } });
  if (keep){ if (keep.dirty){ ni.value = keep.note; $('#noteSave').classList.remove('hide'); } $('#tagIn').value = keep.tag; d.scrollTop = keep.top; }
  const g = $('#gal'), dots = $('#gdots');
  if (g && dots) g.addEventListener('scroll', () => { const i = Math.round(g.scrollLeft / g.clientWidth); dots.querySelectorAll('i').forEach((x,k)=>x.classList.toggle('on', k===i)); }, {passive:true});
}
async function toggleQueue(id, on){
  const m = S.byId[id];
  try{
    await api('/api/queue', {id, on});
    if (m) m.queued = on;
    const q = S.st.queue || []; S.st.queue = on ? (q.includes(id) ? q : [...q, id]) : q.filter(x=>x!==id);
    toast(t(on ? 'Zur Druckliste hinzugefügt' : 'Aus der Druckliste genommen'));
    render(); if (S.detail) renderDetail();
  }catch(e){ if (e.message!=='login') toast(e.message); }
}

/* ---------- Bottom-Sheet ---------- */
function openSheet(html){
  const sh = $('#sheet'); sh.innerHTML = '<div class="grab"></div>' + html;
  sh.classList.add('open'); $('#shade').classList.add('open');
  history.pushState({sheet:1, det: S.detail || undefined}, '');
}
function closeSheet(fromPop){
  if (!$('#sheet').classList.contains('open')) return;
  $('#sheet').classList.remove('open'); $('#shade').classList.remove('open');
  if (!fromPop && history.state && history.state.sheet) history.back();
}
$('#shade').addEventListener('click', () => closeSheet());

function printSheet(id){
  const m = S.byId[id]; if (!m) return;
  const needs = filNeeds(m).filter(r=>r.g);
  const sp = S.st.spools || [];
  let n = 1;
  const rows = sp.length ? needs.map((r,i)=>{ const ms = matchSpools(r); const opts = ms.length ? ms : sp.filter(s=>s.rest > 0);
    return `<div class="fr"><label>${esc(t('Filament abziehen von'))} – <b>${esc(r.type||t('Filament'))}</b> ${esc(colorName(r.color))} · ${fmtG(r.g)}</label>
      <div class="two"><select class="inp" data-need="${i}"><option value="">${t('Nicht abziehen')}</option>${opts.map((s,k)=>`<option value="${esc(s.id)}"${k===0&&ms.length?' selected':''}>${esc(spoolLabel(s))} (${fmtG(s.rest)})</option>`).join('')}</select>
      <input class="inp" type="number" inputmode="decimal" min="0" step="0.1" data-g="${i}" value="${Math.round(r.g*10)/10}"></div></div>`; }).join('') : '';
  openSheet(`<h4>${t('Als gedruckt abhaken')}</h4><p>${esc(m.name)}</p>
    <div class="fr"><label>${t('Anzahl')}</label><div class="step"><button class="ibtn" id="nMinus">${ic('minus')}</button><b id="nVal">1</b><button class="ibtn" id="nPlus">${ic('plus')}</button></div></div>
    ${rows}
    ${m.queued ? `<label class="chk"><input type="checkbox" id="deq" checked>${t('Aus der Druckliste nehmen')}</label>` : ''}
    <div class="two" style="margin-top:8px"><button class="btn" id="pCancel">${t('Abbrechen')}</button><button class="btn pri" id="pOk">${ic('check')}${t('Eintragen')}</button></div>`);
  const upd = () => { $('#nVal').textContent = n; document.querySelectorAll('[data-g]').forEach(el => { const r = needs[+el.dataset.g]; el.value = Math.round(r.g * n * 10) / 10; }); };
  $('#nMinus').onclick = () => { if (n > 1){ n--; upd(); } };
  $('#nPlus').onclick = () => { if (n < 99){ n++; upd(); } };
  $('#pCancel').onclick = () => closeSheet();
  $('#pOk').onclick = async () => {
    const use = [];
    document.querySelectorAll('[data-need]').forEach(el => { const g = parseFloat(String(document.querySelector(`[data-g="${el.dataset.need}"]`).value).replace(',', '.')); if (el.value && g > 0) use.push({spool: el.value, g}); });
    $('#pOk').disabled = true;
    try{
      const r = await api('/api/printed', {id, n, use: use.length ? use : null, dequeue: !!($('#deq') && $('#deq').checked)});
      if (r.spools) S.st.spools = r.spools; if (r.queue) S.st.queue = r.queue;
      closeSheet(); toast('✓ ' + t('Druck eingetragen')); S.version = -1; poll();
    }catch(e){ $('#pOk').disabled = false; if (e.message!=='login') toast(e.message); }
  };
}

function spoolSheet(id){
  const s = id ? (S.st.spools||[]).find(x=>x.id===id) : null;
  const v = s || {material:'PLA', brand:'', name:'', color:'#888888', total:1000, rest:1000, price:0};
  const mats = MATERIALS.includes(v.material) ? MATERIALS : [v.material, ...MATERIALS];
  openSheet(`<h4>${t(s ? 'Spule bearbeiten' : 'Neue Spule')}</h4>
    <div class="two"><div class="fr"><label>${t('Material')}</label><select class="inp" id="spMat">${mats.map(x=>`<option${x===v.material?' selected':''}>${esc(x)}</option>`).join('')}</select></div>
      <div class="fr"><label>${t('Farbe')}</label><input class="inp" type="color" id="spCol" value="${esc(v.color)}"></div></div>
    <div class="two"><div class="fr"><label>${t('Hersteller')}</label><input class="inp" id="spBrand" value="${esc(v.brand)}" maxlength="60"></div>
      <div class="fr"><label>${t('Farbname')}</label><input class="inp" id="spName" value="${esc(v.name)}" maxlength="60" placeholder="${esc(colorName(v.color))}"></div></div>
    <div class="two"><div class="fr"><label>${t('Spulengewicht')} (g)</label><input class="inp" type="number" inputmode="decimal" id="spTot" value="${v.total}"></div>
      <div class="fr"><label>${t('Restmenge')} (g)</label><input class="inp" type="number" inputmode="decimal" id="spRest" value="${v.rest}"></div></div>
    <div class="fr"><label>${t('Preis')} (€)</label><input class="inp" type="number" inputmode="decimal" step="0.01" id="spPrice" value="${v.price||''}"></div>
    <div class="two" style="margin-top:4px">${s ? `<button class="btn" id="spDel" style="color:var(--bad)">${ic('trash')}${t('Löschen')}</button>` : `<button class="btn" id="spCancel">${t('Abbrechen')}</button>`}
      <button class="btn pri" id="spOk">${ic('check')}${t('Speichern')}</button></div>`);
  $('#spCol').oninput = e => { $('#spName').placeholder = colorName(e.target.value); };
  if ($('#spCancel')) $('#spCancel').onclick = () => closeSheet();
  const num = el => parseFloat(String($(el).value).replace(',', '.'));
  $('#spOk').onclick = async () => {
    const tot = num('#spTot') || 1000;
    const sp = {id: s ? s.id : undefined, material: $('#spMat').value, color: $('#spCol').value, brand: $('#spBrand').value.trim(), name: $('#spName').value.trim(),
      total: tot, rest: Math.min(tot, Math.max(0, isNaN(num('#spRest')) ? tot : num('#spRest'))), price: num('#spPrice') || 0, note: s ? s.note || '' : ''};
    try{ const r = await api('/api/spools/save', {spool: sp}); S.st.spools = r.spools; closeSheet(); toast(t('Gespeichert')); render(); }catch(e){ if (e.message!=='login') toast(e.message); }
  };
  if ($('#spDel')) $('#spDel').onclick = async () => {
    if (!confirm(t('Spule löschen?'))) return;
    try{ const r = await api('/api/spools/delete', {id: s.id}); S.st.spools = r.spools; closeSheet(); toast(t('Gelöscht')); render(); }catch(e){ if (e.message!=='login') toast(e.message); }
  };
}

/* ---------- Start ---------- */
if (LANG === 'en'){ $('#q').placeholder = t('Suchen …'); document.querySelector('#login p').textContent = t(document.querySelector('#login p').textContent); $('#lbtn').textContent = t('Verbinden'); }
poll();
</script>
</body>
</html>
'''


if __name__ == "__main__":
    main()
