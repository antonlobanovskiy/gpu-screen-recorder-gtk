# Security Policy

## Reporting

Report vulnerabilities in this fork through GitHub's private vulnerability
reporting for `antonlobanovskiy/gpu-screen-recorder-gtk`. Do not send
fork-specific reports to the upstream author.

Issues inherited unchanged from upstream should be reported using the upstream
contact information at <https://git.dec05eba.com/?p=about>.

## Click Helper Trust Boundary

The optional helper runs as the desktop user, outside the Flatpak sandbox. It
reads `/dev/input/mice`, which contains aggregate mouse buttons and movement,
but it discards movement and never opens keyboard event devices.

Access is the important risk: membership in the Linux `input` group generally
allows any process running as that user to read keyboard devices too. Installing
the helper does not add group membership or modify device permissions. Users
must make that decision separately and should prefer access limited to the
aggregate mouse device.

Frontend state is exchanged only through a private directory under
`$XDG_RUNTIME_DIR`. The helper rejects symlinks, non-regular files, unexpected
names, oversized files, stale heartbeats, files owned by another user, and
directories accessible to group or other users.
