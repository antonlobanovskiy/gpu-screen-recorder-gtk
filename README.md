# GPU Screen Recorder GTK: GNOME Workflow Fork

> [!IMPORTANT]
> This is an unofficial, independently maintained fork. It is not affiliated
> with or endorsed by GPU Screen Recorder's original author. For the official
> project, visit [git.dec05eba.com](https://git.dec05eba.com/gpu-screen-recorder-gtk/).

This fork preserves the complete upstream history and extends GPU Screen
Recorder GTK 5.8.0 with a persistent GNOME tray workflow and optional click
feedback for ordinary recordings.

## Fork Additions

- Start, pause, resume, and stop recording from the AppIndicator menu.
- Close the window to the tray and use the tray's **Exit** action to quit.
- Start in the tray with `--start-hidden`.
- Show an optional click-through pulse at the pointer while recording.
- Play an optional quiet physical mouse-click sample when desktop audio is
  recorded.
- Stop click feedback while recording is paused or stopped.
- Persist click pulse and sound settings in the existing application config.

See [CUSTOM.md](CUSTOM.md) for behavior, limitations, helper installation, and
security implications.

## Requirements

The frontend requires:

- GTK 3
- X11 libraries
- Ayatana AppIndicator 3
- [GPU Screen Recorder](https://github.com/antonlobanovskiy/gpu-screen-recorder)

GNOME also needs an AppIndicator extension for the tray icon. The click overlay
is implemented as a click-through Xwayland window and is intended for
full-monitor recording.

## Build

```sh
meson setup build --prefix=/usr --buildtype=release -Dstrip=true
meson compile -C build
sudo meson install -C build
```

The deprecated upstream `sudo ./install.sh` flow remains available. Install the
optional host click-feedback helper separately:

```sh
./install-click-feedback.sh
```

Uninstall the helper with:

```sh
./install-click-feedback.sh --uninstall
```

The helper needs Python 3, PyGObject GTK 3, pycairo, PipeWire's `pw-play`, an
Xwayland display, and read access to `/dev/input/mice`.

## Security

The helper opens `/dev/input/mice` read-only for the graphical session. Many
distributions grant this through membership in the `input` group, but that group
usually permits reading keyboard devices too. This increases the impact of any
process running as your user and must be an explicit local decision. Prefer a
device-specific ACL or udev/logind policy if your distribution supports one.

The helper reads only the aggregate mouse device, ignores movement, and does not
open keyboard event devices. See [SECURITY.md](SECURITY.md) for reporting and
the full trust boundary.

## Scope

Click feedback applies to ordinary recordings only, not replay or streaming.
The sound is captured only when the selected audio inputs include the desktop
output. A window-only portal capture may omit the pulse overlay.

The related source and packaging repositories are:

- [Recorder engine fork](https://github.com/antonlobanovskiy/gpu-screen-recorder)
- [Flatpak packaging fork](https://github.com/antonlobanovskiy/com.dec05eba.gpu_screen_recorder)

Report fork-specific issues in this repository, not to the upstream author.

## Attribution And License

GPU Screen Recorder GTK was created by
[dec05eba](https://git.dec05eba.com/?p=about). This fork is based on upstream
commit `9bb8e0e916a1434b87d2ad7822e3ed162c09790f` and was modified by Tony
Lobanovskiy in 2026. The original project and fork modifications are distributed
under `GPL-3.0-only`; see [LICENSE](LICENSE).

The click sample is a processed CC0 recording by Mediasaur. Its provenance and
license are documented in [click-feedback-source.txt](click-feedback-source.txt).
