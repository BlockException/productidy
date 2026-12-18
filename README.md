# Viertelzeit

Viertelzeit ist eine schlanke, native GTK-3-Uhr für Linux Mint. Sie zeigt die
lokale Uhrzeit mit Sekunden an, sagt sie alle 15 Minuten auf Deutsch an und
speichert die letzten Ansagen. Statt eines eingebetteten Browsers nutzt sie
direkt den Linux-Desktop.

## Unter Linux Mint installieren

```sh
sudo apt install ./dist/viertelzeit_1.0.1_all.deb
```

Danach **Viertelzeit** im Anwendungsmenü öffnen. Unter **Einstellungen** lässt
sich **Mit Linux Mint starten** aktivieren. Dadurch wird ein Cinnamon-
Autostart-Eintrag angelegt und die Uhr startet bei der Anmeldung im
Hintergrund. Über das Anwendungsmenü lässt sich das Fenster jederzeit wieder
öffnen.

Mit der Vollbild-Schaltfläche oder **F11** werden der App-Kopf und die
Desktop-Leisten ausgeblendet. **Esc** beendet den Vollbildmodus. Beim Schließen
des Fensters läuft die Uhr weiter; zum Beenden **Viertelzeit beenden** in den
Einstellungen oder **Strg+Q** verwenden.

## Debian-Paket erstellen

`packaging/build-deb.sh` erstellt
`dist/viertelzeit_1.0.1_all.deb` ohne zusätzliche Build-Abhängigkeiten. Das
App-Icon wird sowohl im hicolor-Icon-Theme als auch direkt unter
`/usr/share/pixmaps` installiert, damit es auch ohne aktualisierten Icon-Cache
erscheint.

Benötigt werden Python 3, GTK 3 mit PyGObject, Speech Dispatcher und dessen
eSpeak-NG-Sprachmodul. Die Sprachausgabe erfolgt lokal mit `spd-say`; ein
Netzwerkdienst oder Konto ist nicht erforderlich.

## Tests

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
```
