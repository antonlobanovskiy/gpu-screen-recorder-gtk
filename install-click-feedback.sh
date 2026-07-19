#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only

set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
service_name=gpu-screen-recorder-click-feedback.service

uninstall() {
    systemctl --user disable --now "$service_name" 2>/dev/null || true
    rm -f "$HOME/.local/libexec/gpu-screen-recorder-click-feedback"
    rm -f "$HOME/.local/share/sounds/gpu-screen-recorder-soft-click.wav"
    rm -f "$HOME/.config/systemd/user/$service_name"
    systemctl --user daemon-reload
    printf '%s\n' "Click feedback helper uninstalled."
}

if [ "${1:-}" = "--uninstall" ]; then
    uninstall
    exit 0
fi

if [ "$#" -ne 0 ]; then
    printf '%s\n' "Usage: $0 [--uninstall]" >&2
    exit 2
fi

for command in install python3 pw-play systemctl; do
    if ! command -v "$command" >/dev/null 2>&1; then
        printf '%s\n' "Required command not found: $command" >&2
        exit 1
    fi
done

if ! python3 -c 'import cairo, gi; gi.require_version("Gdk", "3.0"); gi.require_version("Gtk", "3.0")'; then
    printf '%s\n' "Python GTK 3 or pycairo is unavailable." >&2
    exit 1
fi

if [ ! -r /dev/input/mice ]; then
    printf '%s\n' \
        "/dev/input/mice is not readable. Review CUSTOM.md before granting input access." >&2
    exit 1
fi

install -Dm755 "$script_dir/click-feedback.py" \
    "$HOME/.local/libexec/gpu-screen-recorder-click-feedback"
install -Dm644 "$script_dir/click-feedback.wav" \
    "$HOME/.local/share/sounds/gpu-screen-recorder-soft-click.wav"
install -Dm644 "$script_dir/$service_name" \
    "$HOME/.config/systemd/user/$service_name"

systemctl --user daemon-reload
systemctl --user enable "$service_name"
systemctl --user restart "$service_name"
sleep 1
if ! systemctl --user is-active --quiet "$service_name"; then
    printf '%s\n' "Click feedback helper failed to start." >&2
    exit 1
fi

printf '%s\n' "Click feedback helper installed and started."
