#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-only

import math
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import time

os.environ["GDK_BACKEND"] = "x11"

import cairo
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk


RUNTIME_DIRECTORY = os.environ.get("XDG_RUNTIME_DIR")
STATE_DIRECTORY = (
    os.path.join(RUNTIME_DIRECTORY, "gpu-screen-recorder-click-feedback")
    if RUNTIME_DIRECTORY and os.path.isabs(RUNTIME_DIRECTORY)
    else None
)
MOUSE_DEVICE_PATH = "/dev/input/mice"
CLICK_SOUND_PATH = os.path.expanduser(
    "~/.local/share/sounds/gpu-screen-recorder-soft-click.wav"
)
PW_PLAY_PATH = shutil.which("pw-play")
STATE_MAX_AGE_SECONDS = 3
STATE_MAX_SIZE_BYTES = 512
STATE_FILE_PATTERN = re.compile(r"[0-9]+-[0-9]+-[0-9]+")
MOUSE_PACKET_SIZE = 3
CLICK_DEBOUNCE_SECONDS = 0.12
PULSE_WINDOW_SIZE = 24
PULSE_START_SIZE = 15.3
PULSE_END_SIZE = 20.7
PULSE_DURATION_SECONDS = 0.17


class PulseWindow(Gtk.Window):
    def __init__(self, x, y, button):
        super().__init__(type=Gtk.WindowType.POPUP)
        self._started_at = time.monotonic()
        self._color = {
            2: (128 / 255, 203 / 255, 1.0),
            3: (1.0, 184 / 255, 108 / 255),
        }.get(button, (1.0, 1.0, 1.0))

        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.set_decorated(False)
        self.set_accept_focus(False)
        self.set_focus_on_map(False)
        self.set_keep_above(True)
        self.set_skip_pager_hint(True)
        self.set_skip_taskbar_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.NOTIFICATION)
        self.set_default_size(PULSE_WINDOW_SIZE, PULSE_WINDOW_SIZE)
        self.move(
            round(x - PULSE_WINDOW_SIZE / 2),
            round(y - PULSE_WINDOW_SIZE / 2),
        )
        self.connect("draw", self._draw)
        self.connect("realize", self._make_click_through)
        self.show_all()
        GLib.timeout_add(16, self._animate)

    def _make_click_through(self, _window):
        self.get_window().set_pass_through(True)

    def _draw(self, _window, context):
        progress = min(
            (time.monotonic() - self._started_at) / PULSE_DURATION_SECONDS,
            1.0,
        )
        eased = 1.0 - (1.0 - progress) ** 3
        diameter = PULSE_START_SIZE + (PULSE_END_SIZE - PULSE_START_SIZE) * eased
        fade = 1.0 - progress
        center = PULSE_WINDOW_SIZE / 2

        context.set_operator(cairo.OPERATOR_CLEAR)
        context.paint()
        context.set_operator(cairo.OPERATOR_OVER)
        context.arc(center, center, diameter / 2, 0, 2 * 3.141592653589793)
        context.set_source_rgba(*self._color, 0.08 * fade)
        context.fill_preserve()
        context.set_line_width(2)
        context.set_source_rgba(*self._color, 0.78 * fade)
        context.stroke()
        return False

    def _animate(self):
        if time.monotonic() - self._started_at >= PULSE_DURATION_SECONDS:
            self.destroy()
            return GLib.SOURCE_REMOVE
        self.queue_draw()
        return GLib.SOURCE_CONTINUE


class ClickFeedback:
    def __init__(self, test_mode=False):
        self.exit_code = 0
        self._state = {"active": False, "paused": True, "pulse": False, "sound": False}
        self._pressed_buttons = 0
        self._last_click_at = 0.0
        self._mouse_buffer = bytearray()
        self._sound_processes = []

        if test_mode:
            for delay, button in ((300, 1), (900, 2), (1500, 3)):
                GLib.timeout_add(delay, self._test_click, button)
            GLib.timeout_add(2300, self._quit)
            return

        self._mouse_fd = os.open(
            MOUSE_DEVICE_PATH,
            os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC | os.O_NOFOLLOW,
        )
        GLib.io_add_watch(
            self._mouse_fd,
            GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR,
            self._read_mouse,
        )
        GLib.timeout_add(200, self._load_state)
        self._load_state()

    def _load_state(self):
        state = {"active": False, "paused": True, "pulse": False, "sound": False}
        now = time.time()
        directory_fd = None
        try:
            if STATE_DIRECTORY is None:
                raise OSError("XDG_RUNTIME_DIR is unavailable")
            directory_fd = os.open(
                STATE_DIRECTORY,
                os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW,
            )
            directory_stat = os.fstat(directory_fd)
            if (
                directory_stat.st_uid != os.getuid()
                or stat.S_IMODE(directory_stat.st_mode) & 0o077
            ):
                raise OSError("click feedback state directory is not private")
            entries = os.listdir(directory_fd)
        except OSError:
            entries = ()

        for entry_name in entries:
            if not STATE_FILE_PATTERN.fullmatch(entry_name):
                continue
            state_fd = None
            try:
                state_fd = os.open(
                    entry_name,
                    os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
                    dir_fd=directory_fd,
                )
                state_stat = os.fstat(state_fd)
                if (
                    not stat.S_ISREG(state_stat.st_mode)
                    or state_stat.st_uid != os.getuid()
                    or state_stat.st_size > STATE_MAX_SIZE_BYTES
                ):
                    os.close(state_fd)
                    state_fd = None
                    continue
                with os.fdopen(state_fd, encoding="utf-8") as state_file:
                    state_fd = None
                    values = dict(
                        line.rstrip("\n").split("=", 1)
                        for line in state_file
                        if "=" in line
                    )
                heartbeat = float(values.get("heartbeat", "nan"))
            except (OSError, ValueError):
                continue
            finally:
                if state_fd is not None:
                    os.close(state_fd)

            if (
                not math.isfinite(heartbeat)
                or abs(now - heartbeat) > STATE_MAX_AGE_SECONDS
                or values.get("active") != "true"
            ):
                continue
            state["active"] = True
            if values.get("paused") != "true":
                state["paused"] = False
                state["pulse"] |= values.get("pulse") == "true"
                state["sound"] |= values.get("sound") == "true"

        if directory_fd is not None:
            os.close(directory_fd)

        self._state = state
        self._sound_processes = [
            process for process in self._sound_processes if process.poll() is None
        ]
        return GLib.SOURCE_CONTINUE

    def _read_mouse(self, _fd, condition):
        if condition & (GLib.IO_HUP | GLib.IO_ERR):
            return self._mouse_failed("mouse device became unavailable")

        try:
            self._mouse_buffer.extend(os.read(self._mouse_fd, 96))
        except BlockingIOError:
            return GLib.SOURCE_CONTINUE
        except OSError as error:
            return self._mouse_failed(f"unable to read mouse device: {error}")

        while len(self._mouse_buffer) >= MOUSE_PACKET_SIZE:
            if not self._mouse_buffer[0] & 0x08:
                del self._mouse_buffer[0]
                continue
            pressed_buttons = self._mouse_buffer[0] & 0x07
            del self._mouse_buffer[:MOUSE_PACKET_SIZE]
            new_presses = pressed_buttons & ~self._pressed_buttons
            self._pressed_buttons = pressed_buttons
            if new_presses:
                button = 1 if new_presses & 0x01 else 2 if new_presses & 0x04 else 3
                self._handle_click(button)

        return GLib.SOURCE_CONTINUE

    def _mouse_failed(self, message):
        print(message, file=sys.stderr)
        os.close(self._mouse_fd)
        self.exit_code = 1
        Gtk.main_quit()
        return GLib.SOURCE_REMOVE

    def _handle_click(self, button, force=False):
        if not force and (not self._state["active"] or self._state["paused"]):
            return
        if not force:
            now = time.monotonic()
            if now - self._last_click_at < CLICK_DEBOUNCE_SECONDS:
                return
            self._last_click_at = now

        display = Gdk.Display.get_default()
        if display is None:
            return
        pointer = display.get_default_seat().get_pointer()
        if pointer is None:
            return
        _screen, x, y = pointer.get_position()
        if force or self._state["pulse"]:
            PulseWindow(x, y, button)
        if (force or self._state["sound"]) and PW_PLAY_PATH:
            try:
                self._sound_processes.append(subprocess.Popen(
                    [
                        PW_PLAY_PATH,
                        "--volume", "0.04",
                        "--latency", "20ms",
                        "--media-role", "Notification",
                        CLICK_SOUND_PATH,
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                ))
            except OSError as error:
                print(f"Unable to play click sound: {error}", file=sys.stderr)

    def _test_click(self, button):
        self._handle_click(button, force=True)
        return GLib.SOURCE_REMOVE

    def _quit(self):
        Gtk.main_quit()
        return GLib.SOURCE_REMOVE


def main():
    feedback = ClickFeedback(test_mode="--test" in sys.argv)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, Gtk.main_quit)
    Gtk.main()
    return feedback.exit_code


if __name__ == "__main__":
    sys.exit(main())
