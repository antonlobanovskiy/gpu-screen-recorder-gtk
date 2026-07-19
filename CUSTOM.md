# GNOME Workflow Additions

This unofficial fork is based on GPU Screen Recorder GTK 5.8.0 at upstream
commit `9bb8e0e916a1434b87d2ad7822e3ed162c09790f`. Tony Lobanovskiy added the
changes described here in July 2026. The modifications are licensed under
`GPL-3.0-only`, matching the upstream application.

## Tray Workflow

- The AppIndicator menu exposes start, pause, resume, and stop for ordinary
  recordings before the recording page is opened.
- Starting from the tray uses the same capture checks and warnings as the main
  window. If the current settings are incomplete, the window is shown instead.
- Closing the window hides it. The tray menu's **Exit** action shuts down the
  frontend cleanly and stops an active recording.
- `--start-hidden` starts the frontend as a tray-only background process.
  `start-hidden` remains accepted for existing local autostart entries.

An AppIndicator-capable tray must be visible before relying on close-to-tray.
GNOME users typically need the AppIndicator and KStatusNotifierItem extension.

## Click Feedback

- A subtle ring expands from the pointer hotspot on left, middle, and right
  clicks while recording.
- An optional quiet click is played through the desktop output. It is recorded
  only when the desktop output is selected as an audio source.
- Feedback is removed while the recording is paused and after it stops.
- Button-down transitions within 120 ms of the previous click are ignored to
  suppress duplicate touchpad bursts. Very fast clicks can therefore be
  suppressed.

The GTK frontend writes private, per-process state files beneath
`$XDG_RUNTIME_DIR/gpu-screen-recorder-click-feedback`. Atomic updates and a
three-second heartbeat prevent stale feedback after an abnormal exit. The host
helper accepts only private, regular state files matching the expected name and
size constraints.

The helper reads button transitions from `/dev/input/mice` and renders a
click-through Xwayland overlay. Wayland intentionally prevents ordinary clients
from observing global clicks, so a separate host helper is required.

## Helper Installation

Install the helper, CC0 sound, and systemd user unit with:

```sh
./install-click-feedback.sh
```

Inspect its status with:

```sh
systemctl --user status gpu-screen-recorder-click-feedback.service
```

The service requires Python 3, PyGObject GTK 3, pycairo, PipeWire's `pw-play`,
and read access to `/dev/input/mice`. If the device is not readable, choose a
device-specific access policy where possible. A commonly suggested fallback is
adding the desktop user to the `input` group, but that normally grants read
access to keyboards and other input devices as well. Log out and back in after
changing group membership.

Uninstall the helper with:

```sh
./install-click-feedback.sh --uninstall
```

## Limitations

- Click feedback applies to ordinary recording, not replay or streaming.
- A window-only portal capture may exclude the overlay.
- The overlay needs Xwayland even when the desktop session uses Wayland.
- The helper remains active for the graphical session and keeps the aggregate
  mouse device open. It only renders feedback while fresh recording state is
  present.
- The frontend retains the upstream application ID and artwork. Do not install
  this fork beside the official package under the same Flatpak scope.

The per-user Flatpak host Wayland bridge fix is maintained in the related
[engine fork](https://github.com/antonlobanovskiy/gpu-screen-recorder), not in
this repository.
