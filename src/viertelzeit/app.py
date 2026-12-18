from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk

from .core import (
    QuarterHourClock,
    format_announcement,
    format_clock,
    next_announcement,
)

APP_ID = "de.productidy.viertelzeit"
AUTOSTART_DESKTOP = """[Desktop Entry]
Type=Application
Name=Viertelzeit
Comment=Spricht die Uhrzeit alle 15 Minuten
Exec=viertelzeit --background
Icon=viertelzeit
Terminal=false
NoDisplay=true
X-GNOME-Autostart-enabled=true
StartupNotify=false
"""

CSS = """
window {
  background-color: #10171e;
  color: #e8eeea;
}
headerbar {
  background-color: #10171e;
  border: none;
  box-shadow: none;
  min-height: 64px;
  padding: 0 24px;
}
headerbar button {
  color: #cbd6d2;
  background: #182129;
  border: 1px solid #29363e;
  border-radius: 10px;
  box-shadow: none;
  min-height: 38px;
  min-width: 38px;
}
headerbar button:hover {
  background: #222e37;
  color: #f1f5f1;
}
.app-title {
  color: #e8eeea;
  font-family: Inter, "Noto Sans", sans-serif;
  font-size: 15px;
  font-weight: 600;
}
.app-subtitle {
  color: #839298;
  font-family: Inter, "Noto Sans", sans-serif;
  font-size: 11px;
}
.eyebrow {
  color: #92a19f;
  font-family: Inter, "Noto Sans", sans-serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 1.5px;
}
.clock-panel {
  background-color: #172129;
  border: 1px solid #293840;
  border-radius: 20px;
  padding: 30px 36px;
}
.clock-time {
  color: #edf2ed;
  font-family: "IBM Plex Mono", "DejaVu Sans Mono", monospace;
  font-size: 88px;
  font-weight: 500;
  letter-spacing: -5px;
}
.clock-caption {
  color: #829197;
  font-family: Inter, "Noto Sans", sans-serif;
  font-size: 12px;
}
.next-panel {
  background-color: #1d292f;
  border: 1px solid #30413f;
  border-radius: 13px;
  padding: 15px 18px;
}
.next-time {
  color: #ff907a;
  font-family: "IBM Plex Mono", "DejaVu Sans Mono", monospace;
  font-size: 25px;
  font-weight: 600;
}
.quarter-label {
  color: #809095;
  font-family: "IBM Plex Mono", "DejaVu Sans Mono", monospace;
  font-size: 11px;
}
.quarter-label.next {
  color: #ff907a;
  font-weight: 700;
}
.feed-panel {
  background-color: #141d24;
  border: 1px solid #26343b;
  border-radius: 16px;
  padding: 19px 22px;
}
.feed-row {
  border-top: 1px solid #263239;
  padding: 12px 0;
}
.feed-time {
  color: #7f9093;
  font-family: "IBM Plex Mono", "DejaVu Sans Mono", monospace;
  font-size: 12px;
}
.feed-message {
  color: #dce5df;
  font-family: Inter, "Noto Sans", sans-serif;
  font-size: 13px;
}
.feed-message.latest {
  color: #ff9a84;
  font-weight: 600;
}
.empty-message {
  color: #87969a;
  font-family: Inter, "Noto Sans", sans-serif;
  font-size: 13px;
  padding: 15px 0 5px;
}
.settings-popover {
  background-color: #172129;
  color: #e8eeea;
}
popover {
  background-color: #172129;
  border: 1px solid #293840;
}
popover label {
  color: #e8eeea;
}
.settings-heading {
  color: #92a19f;
  font-family: Inter, "Noto Sans", sans-serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 1.4px;
}
.setting-title {
  color: #e3ebe6;
  font-family: Inter, "Noto Sans", sans-serif;
  font-size: 13px;
  font-weight: 600;
}
.setting-description {
  color: #849397;
  font-family: Inter, "Noto Sans", sans-serif;
  font-size: 11px;
}
.quit-button {
  color: #ff9a84;
  background: transparent;
  border: 1px solid #3b3939;
  border-radius: 9px;
  padding: 8px 12px;
}
.quit-button:hover {
  background: #282828;
}
"""


def config_directory() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    return Path(base) / "viertelzeit" if base else Path.home() / ".config" / "viertelzeit"


def autostart_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    config_home = Path(base) if base else Path.home() / ".config"
    return config_home / "autostart" / "viertelzeit.desktop"


class Viertelzeit(Gtk.Application):
    def __init__(self, start_background: bool) -> None:
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.start_background = start_background
        self.first_activation = True
        self.window: Gtk.ApplicationWindow | None = None
        self.header: Gtk.HeaderBar | None = None
        self.clock_label: Gtk.Label | None = None
        self.next_time_label: Gtk.Label | None = None
        self.quarter_labels: list[Gtk.Label] = []
        self.feed_box: Gtk.Box | None = None
        self.voice_switch: Gtk.Switch | None = None
        self.autostart_switch: Gtk.Switch | None = None
        self.data_path = config_directory() / "data.json"
        self.autostart_path = autostart_file()
        self.settings = {"voice_enabled": True}
        self.history: list[dict[str, str]] = []
        self.scheduler: QuarterHourClock | None = None
        self.fullscreen = False
        self.speech_error_shown = False
        self.updating_switch = False
        self.connect("activate", self._on_activate)

    def _on_activate(self, _application: Gtk.Application) -> None:
        if self.window is None:
            try:
                self._load_state()
                self._build_window()
            except (OSError, ValueError, json.JSONDecodeError) as error:
                self._show_error("Viertelzeit konnte nicht gestartet werden", str(error))
                self.quit()
                return

        if self.first_activation:
            self.first_activation = False
            if self.start_background:
                self.window.hide()
                return
        self.window.present()

    def _load_state(self) -> None:
        if not self.data_path.exists():
            return
        data = json.loads(self.data_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"Ungültige Einstellungen in {self.data_path}")

        settings = data.get("settings", {})
        history = data.get("history", [])
        if not isinstance(settings, dict) or not isinstance(history, list):
            raise ValueError(f"Ungültige Einstellungen in {self.data_path}")
        voice_enabled = settings.get("voice_enabled", True)
        if not isinstance(voice_enabled, bool):
            raise ValueError(f"Ungültige Sprachansage-Einstellung in {self.data_path}")

        if any(
            not isinstance(item, dict)
            or not isinstance(item.get("time"), str)
            or not isinstance(item.get("text"), str)
            for item in history
        ):
            raise ValueError(f"Ungültiger Ansagenverlauf in {self.data_path}")
        self.settings = {"voice_enabled": voice_enabled}
        self.history = history[:20]

    def _save_state(self) -> None:
        self.data_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {"settings": self.settings, "history": self.history},
            ensure_ascii=False,
            indent=2,
        )
        temporary_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.data_path.parent,
                prefix=".viertelzeit-",
                delete=False,
            ) as temporary_file:
                temporary_path = temporary_file.name
                temporary_file.write(payload)
                temporary_file.write("\n")
                temporary_file.flush()
                os.fsync(temporary_file.fileno())
            os.replace(temporary_path, self.data_path)
        except OSError:
            if temporary_path is not None:
                try:
                    os.unlink(temporary_path)
                except FileNotFoundError:
                    pass
            raise

    def _build_window(self) -> None:
        settings = Gtk.Settings.get_default()
        if settings is not None:
            settings.set_property("gtk-application-prefer-dark-theme", True)

        css_provider = Gtk.CssProvider()
        css_provider.load_from_data(CSS.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

        window = Gtk.ApplicationWindow(application=self)
        window.set_title("Viertelzeit")
        window.set_icon_name("viertelzeit")
        window.set_default_size(850, 700)
        window.set_size_request(560, 560)
        window.set_position(Gtk.WindowPosition.CENTER)
        window.connect("delete-event", self._on_delete)
        window.connect("key-press-event", self._on_key_press)
        window.connect("window-state-event", self._on_window_state)
        self.window = window

        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_title("Viertelzeit")
        header.set_subtitle("Deine Zeit. Im richtigen Takt.")
        header.set_decoration_layout("menu:close")
        window.set_titlebar(header)
        self.header = header

        settings_button = Gtk.MenuButton()
        settings_button.set_image(
            Gtk.Image.new_from_icon_name("emblem-system-symbolic", Gtk.IconSize.BUTTON)
        )
        settings_button.set_tooltip_text("Einstellungen")
        header.pack_end(settings_button)

        fullscreen_button = Gtk.Button.new_from_icon_name(
            "view-fullscreen-symbolic", Gtk.IconSize.BUTTON
        )
        fullscreen_button.set_tooltip_text("Vollbild (F11)")
        fullscreen_button.connect("clicked", self._toggle_fullscreen)
        header.pack_end(fullscreen_button)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        content.set_margin_top(25)
        content.set_margin_bottom(28)
        content.set_margin_start(32)
        content.set_margin_end(32)
        window.add(content)

        clock_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=15)
        clock_panel.get_style_context().add_class("clock-panel")
        content.pack_start(clock_panel, False, False, 0)

        clock_heading = self._label("LOKALE UHRZEIT", "eyebrow")
        clock_panel.pack_start(clock_heading, False, False, 0)

        clock_label = self._label("00:00:00", "clock-time")
        clock_label.set_xalign(0)
        clock_panel.pack_start(clock_label, False, False, 0)
        self.clock_label = clock_label

        caption = self._label("24-Stunden-Format · Synchron mit deiner Systemuhr", "clock-caption")
        clock_panel.pack_start(caption, False, False, 0)

        next_panel = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        next_panel.get_style_context().add_class("next-panel")
        next_panel.set_margin_top(8)
        clock_panel.pack_start(next_panel, False, False, 0)

        next_details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        next_panel.pack_start(next_details, True, True, 0)
        next_details.pack_start(self._label("NÄCHSTE ANSAGE", "eyebrow"), False, False, 0)
        next_details.pack_start(
            self._label("Automatisch zur Viertelstunde", "clock-caption"), False, False, 0
        )
        next_time = self._label("--:--", "next-time")
        next_time.set_xalign(1)
        next_panel.pack_end(next_time, False, False, 0)
        self.next_time_label = next_time

        quarter_rail = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        quarter_rail.set_margin_top(3)
        clock_panel.pack_start(quarter_rail, False, False, 0)
        self.quarter_labels = []
        for quarter in ("00", "15", "30", "45"):
            marker = self._label(f"●  {quarter}", "quarter-label")
            marker.set_xalign(0)
            marker.set_hexpand(True)
            quarter_rail.pack_start(marker, True, True, 0)
            self.quarter_labels.append(marker)

        feed_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        feed_panel.get_style_context().add_class("feed-panel")
        content.pack_start(feed_panel, True, True, 0)

        feed_heading = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        feed_panel.pack_start(feed_heading, False, False, 0)
        feed_heading.pack_start(self._label("ANSAGEN", "eyebrow"), True, True, 0)
        recent_label = self._label("NEUESTE ZUERST", "eyebrow")
        recent_label.set_xalign(1)
        feed_heading.pack_end(recent_label, False, False, 0)

        self.feed_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        feed_panel.pack_start(self.feed_box, True, True, 0)
        self._render_history()

        settings_popover = self._build_settings_popover(settings_button)
        settings_button.set_popover(settings_popover)

        window.show_all()
        self.scheduler = QuarterHourClock.starting_at(datetime.now().astimezone())
        GLib.timeout_add(250, self._tick)

    def _build_settings_popover(self, relative_to: Gtk.Widget) -> Gtk.Popover:
        popover = Gtk.Popover.new(relative_to)
        popover.get_style_context().add_class("settings-popover")
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=17)
        panel.set_margin_top(19)
        panel.set_margin_bottom(18)
        panel.set_margin_start(20)
        panel.set_margin_end(20)
        popover.add(panel)
        panel.pack_start(self._label("EINSTELLUNGEN", "settings-heading"), False, False, 0)

        self.voice_switch = self._setting_row(
            panel,
            "Uhrzeit vorlesen",
            "Deutsche Sprachansage alle 15 Minuten",
            self.settings["voice_enabled"],
            self._on_voice_toggled,
        )
        self.autostart_switch = self._setting_row(
            panel,
            "Mit Linux Mint starten",
            "Im Hintergrund beim Anmelden öffnen",
            self.autostart_path.exists(),
            self._on_autostart_toggled,
        )

        quit_button = Gtk.Button(label="Viertelzeit beenden")
        quit_button.get_style_context().add_class("quit-button")
        quit_button.connect("clicked", lambda _button: self.quit())
        panel.pack_start(quit_button, False, False, 0)
        return popover

    def _setting_row(
        self,
        parent: Gtk.Box,
        title: str,
        description: str,
        active: bool,
        callback: Callable[..., None],
    ) -> Gtk.Switch:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=20)
        parent.pack_start(row, False, False, 0)
        labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        labels.set_hexpand(True)
        row.pack_start(labels, True, True, 0)
        labels.pack_start(self._label(title, "setting-title"), False, False, 0)
        labels.pack_start(self._label(description, "setting-description"), False, False, 0)
        switch = Gtk.Switch()
        switch.set_active(active)
        switch.set_valign(Gtk.Align.CENTER)
        switch.connect("notify::active", callback)
        row.pack_end(switch, False, False, 0)
        return switch

    @staticmethod
    def _label(text: str, style_class: str) -> Gtk.Label:
        label = Gtk.Label(label=text)
        label.set_xalign(0)
        label.get_style_context().add_class(style_class)
        return label

    def _tick(self) -> bool:
        if self.window is None or self.clock_label is None or self.next_time_label is None:
            return GLib.SOURCE_REMOVE
        now = datetime.now().astimezone()
        self.clock_label.set_text(format_clock(now))
        next_time = next_announcement(now)
        self.next_time_label.set_text(next_time.strftime("%H:%M"))
        next_quarter = next_time.minute // 15
        for index, label in enumerate(self.quarter_labels):
            style = label.get_style_context()
            if index == next_quarter:
                style.add_class("next")
            else:
                style.remove_class("next")

        if self.scheduler is not None and self.scheduler.update(now):
            self._announce(now)
        return GLib.SOURCE_CONTINUE

    def _announce(self, moment: datetime) -> None:
        message = format_announcement(moment)
        self.history.insert(0, {"time": moment.strftime("%H:%M"), "text": message})
        self.history = self.history[:20]
        self._render_history()
        try:
            self._save_state()
        except OSError as error:
            self._show_error("Ansage konnte nicht gespeichert werden", str(error))

        notification = Gio.Notification.new("Viertelzeit")
        notification.set_body(message)
        notification.set_icon(Gio.ThemedIcon.new("viertelzeit"))
        self.send_notification(f"ansage-{moment:%Y%m%d-%H%M}", notification)

        if self.settings["voice_enabled"]:
            self._speak(message)

    def _speak(self, message: str) -> None:
        executable = shutil.which("spd-say")
        if executable is None:
            self._report_speech_error(
                "Sprachansage nicht verfügbar",
                "Der Befehl spd-say fehlt. Installiere das Paket speech-dispatcher.",
            )
            return
        try:
            pid, _stdin, _stdout, _stderr = GLib.spawn_async(
                [executable, "-l", "de", message],
                flags=GLib.SpawnFlags.SEARCH_PATH | GLib.SpawnFlags.DO_NOT_REAP_CHILD,
            )
        except GLib.Error as error:
            self._report_speech_error("Sprachansage fehlgeschlagen", str(error))
            return
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, pid, self._on_speech_finished)

    def _on_speech_finished(self, pid: int, status: int) -> None:
        GLib.spawn_close_pid(pid)
        if os.waitstatus_to_exitcode(status) != 0:
            self._report_speech_error(
                "Sprachansage fehlgeschlagen",
                "Speech Dispatcher konnte die Uhrzeit nicht vorlesen.",
            )
        else:
            self.speech_error_shown = False

    def _report_speech_error(self, title: str, message: str) -> None:
        if self.speech_error_shown:
            return
        self.speech_error_shown = True
        self._show_error(title, message)

    def _render_history(self) -> None:
        if self.feed_box is None:
            return
        for child in self.feed_box.get_children():
            self.feed_box.remove(child)

        if not self.history:
            empty = self._label(
                "Deine nächste Ansage erscheint hier – immer zur vollen Viertelstunde.",
                "empty-message",
            )
            empty.set_line_wrap(True)
            self.feed_box.pack_start(empty, True, True, 0)
        else:
            for index, item in enumerate(self.history[:5]):
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=22)
                row.get_style_context().add_class("feed-row")
                time_label = self._label(item["time"], "feed-time")
                message_label = self._label(item["text"], "feed-message")
                if index == 0:
                    message_label.get_style_context().add_class("latest")
                row.pack_start(time_label, False, False, 0)
                row.pack_start(message_label, True, True, 0)
                self.feed_box.pack_start(row, False, False, 0)
        self.feed_box.show_all()

    def _on_voice_toggled(self, switch: Gtk.Switch, _property: object) -> None:
        if self.updating_switch:
            return
        active = switch.get_active()
        previous = self.settings["voice_enabled"]
        self.settings["voice_enabled"] = active
        try:
            self._save_state()
        except OSError as error:
            self.settings["voice_enabled"] = previous
            self.updating_switch = True
            try:
                switch.set_active(previous)
            finally:
                self.updating_switch = False
            self._show_error("Einstellung konnte nicht gespeichert werden", str(error))

    def _on_autostart_toggled(self, switch: Gtk.Switch, _property: object) -> None:
        if self.updating_switch:
            return
        active = switch.get_active()
        try:
            if active:
                self.autostart_path.parent.mkdir(parents=True, exist_ok=True)
                self.autostart_path.write_text(AUTOSTART_DESKTOP, encoding="utf-8")
            elif self.autostart_path.exists():
                self.autostart_path.unlink()
        except OSError as error:
            self.updating_switch = True
            try:
                switch.set_active(not active)
            finally:
                self.updating_switch = False
            self._show_error("Autostart konnte nicht geändert werden", str(error))

    def _toggle_fullscreen(self, _button: Gtk.Button) -> None:
        if self.window is None:
            return
        if self.fullscreen:
            self.window.unfullscreen()
        else:
            self.window.fullscreen()

    def _on_window_state(self, _window: Gtk.Window, event: Gdk.EventWindowState) -> None:
        self.fullscreen = bool(event.new_window_state & Gdk.WindowState.FULLSCREEN)
        if self.header is not None:
            if self.fullscreen:
                self.header.hide()
            else:
                self.header.show()

    def _on_key_press(self, _window: Gtk.Window, event: Gdk.EventKey) -> bool:
        if event.keyval == Gdk.KEY_Escape and self.fullscreen:
            self.window.unfullscreen()
            return True
        if event.keyval == Gdk.KEY_F11:
            self._toggle_fullscreen(None)
            return True
        if event.keyval == Gdk.KEY_q and event.state & Gdk.ModifierType.CONTROL_MASK:
            self.quit()
            return True
        return False

    def _on_delete(self, window: Gtk.Window, _event: Gdk.Event) -> bool:
        window.hide()
        return True

    def _show_error(self, title: str, message: str) -> None:
        dialog = Gtk.MessageDialog(
            transient_for=self.window,
            modal=True,
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.CLOSE,
            text=title,
        )
        dialog.format_secondary_text(message)
        dialog.run()
        dialog.destroy()


def main() -> int:
    application = Viertelzeit(start_background="--background" in sys.argv[1:])
    return application.run([sys.argv[0]])
