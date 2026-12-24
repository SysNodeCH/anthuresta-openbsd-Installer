anthuresta-openbsd-Installer
============================

Graphical installer of **AnthurestaOS OpenBSD Edition**, a live system with
Xfce that installs a regular OpenBSD. It is a fork of
[GhostBSD's gbi](https://github.com/ghostbsd/gbi) (Python 3, GTK 3).

The GTK pages come from gbi. Where gbi asks FreeBSD tools (pc-sysinstall,
`sysctl kern.disks`, `diskinfo`, `gpart`), this fork asks OpenBSD, and instead
of pc-sysinstall it hands an answer file to **OpenBSD's own installer**
(`autoinstall(8)`), so the installed system is built from the signed sets
exactly as with the official install media.

Status: release candidate 1, step R3 (dry run)
----------------------------------------------

The installer runs in the live system and walks through all pages, but it
does **not install yet**: at the end it writes and shows the answer file
(`/tmp/.gbi/install.conf`). Running OpenBSD's installer with it is the next
step.

Pages: Keyboard, Time zone, Disk (whole disk only), User, Summary.

Release candidate 1 installs to a whole disk with OpenBSD's automatic layout
(GPT on UEFI, MBR otherwise), without disk encryption, with all sets from
the network.

Files
-----

| File | |
|---|---|
| `src/openbsd.py` | OpenBSD back end: disks, keyboard layouts, time zones, password hashes (`encrypt(1)`), answer file |
| `src/obsd_disk.py`, `src/obsd_user.py`, `src/obsd_summary.py` | new pages |
| `src/gbiWindow.py` | page order of the OpenBSD edition |
| `src/keyboard.py`, `src/timezone.py`, `src/sys_handler.py` | gbi's pages and helpers, adapted (marked "AnthurestaOS OpenBSD Edition") |
| other files | from gbi, not used by the OpenBSD edition (kept to make merging gbi updates easier) |

The live system of AnthurestaOS OpenBSD Edition installs these files to
`/usr/local/lib/gbi/` and starts them as `anthuresta-installer`
(builder: [SysNodeCH/Custom_OpenBSD_Project](https://github.com/SysNodeCH/Custom_OpenBSD_Project)).

Passwords never touch the disk in clear text: they are hashed with
`encrypt(1)` (bcrypt, as OpenBSD's installer does) when the user page is
left, and only the hashes are kept (mode 600).

License
-------

BSD 3-Clause, see `LICENSE` (Copyright GhostBSD). The OpenBSD additions are
Copyright (c) 2026 Thomas Meister, SysNode.ch, under the same license.
