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

About AnthurestaOS
------------------

**A new galaxy for your computer. How far you go is up to you.**

AnthurestaOS is a mixtape, not a new band. We take Debian and OpenBSD, add a
friendly desktop and an easy installer, and help older computers stay useful
and up to date. We get you off the ground safely; where you go from there is
your choice.

All credit for the music goes to the original projects:
[OpenBSD](https://www.openbsd.org/), [Debian](https://www.debian.org/),
[FuguIta](https://fuguita.org/) (the base of the live system) and
[GhostBSD](https://www.ghostbsd.org/) (the installer this one is forked from).

AnthurestaOS is an independent project. It is not affiliated with or endorsed
by any of them. Please report problems with AnthurestaOS here, not to the
original projects.

Status: release candidate 1, step R4
------------------------------------

The installer runs in the live system and walks through all pages. At the
end it writes and shows the answer file (`/tmp/.gbi/install.conf`).
**Finish** keeps that file and removes the other settings; **Cancel** or
closing the window removes everything.

The installation itself is still started by hand in a terminal of the live
system: `doas anthuresta-install` runs OpenBSD's own installer with this
answer file (part of the live system, see the builder repository). In step
R5 the summary page will start it and show its progress.

OpenBSD's installer does not touch the network of the running live system
(the answer file says `done` for the interfaces); `anthuresta-install`
copies the live system's network settings (`/etc/hostname.*`) to the new
system instead.

First test in the real live system: 24 December 2026 (QEMU, UEFI, VirtIO
disk), all pages and the answer file as expected.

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
| `src/anthuresta-installer.svg`, `src/anthuresta-installer.desktop` | icon and launcher (installed by the live system to the hicolor icon theme, the menu and the desktop) |
| `src/keyboard.py`, `src/timezone.py`, `src/sys_handler.py` | gbi's pages and helpers, adapted (marked "AnthurestaOS OpenBSD Edition") |
| other files | from gbi, not used by the OpenBSD edition (kept to make merging gbi updates easier) |

The live system of AnthurestaOS OpenBSD Edition installs these files to
`/usr/local/lib/gbi/` and starts them as `anthuresta-installer`
(builder: [SysNodeCH/Custom_OpenBSD_Project](https://github.com/SysNodeCH/Custom_OpenBSD_Project)).

Passwords never touch the disk in clear text: they are hashed with
`encrypt(1)` (bcrypt, as OpenBSD's installer does) when the user page is
left, and only the hashes are kept (mode 600, folder `/tmp/.gbi` mode 700).

License
-------

BSD 3-Clause, see `LICENSE` (Copyright GhostBSD). The OpenBSD additions are
Copyright (c) 2026 Thomas Meister, SysNode.ch, under the same license.
