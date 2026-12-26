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

Status: release candidate 1, step R5
------------------------------------

The installer runs in the live system and walks through all pages. The
summary page writes and shows the answer file (`/tmp/.gbi/install.conf`).
**Install** asks once more ("Erase sd0 and install?") and then installs: it
runs the engine of the live system, `anthuresta-install`, as root
(`doas -n anthuresta-install -y /tmp/.gbi/install.conf`). The engine runs
OpenBSD's own installer with this answer file and then adds the desktop if
it was chosen (part of the live system, see the builder repository).

The page **Installing** turns the engine's output into a progress bar and a
short status (`src/obsd_progress.py`) and shows all of it under **Details**.
While it runs, the buttons are off and the window cannot be closed. At the
end: **Shut down** (powers off the live system) or **Close**. After an
error the page shows the reason (the last message of OpenBSD's installer);
**Back** returns to the summary to try again, and **Close** keeps the answer
file for a try by hand in a terminal (`doas anthuresta-install`).
**Cancel**, and Close or Shut down after an installation, remove everything
that was entered, password hashes included.

OpenBSD's installer does not touch the network of the running live system
(the answer file says `done` for the interfaces); `anthuresta-install`
copies the live system's network settings (`/etc/hostname.*`) to the new
system instead.

The desktop is chosen on the summary page: with the tick (the default) the
new system gets the AnthurestaOS desktop (Xfce, the same packages as the live
system, downloaded after OpenBSD is installed); without it, plain OpenBSD.
The choice is the line `AnthurestaOS desktop = xfce` (or `none`) at the end
of the answer file. OpenBSD's installer never asks for it and leaves it
unused; `anthuresta-install` reads it.

With the desktop, the disk gets its own layout: the answer
`URL to autopartitioning template for disklabel` points to the template
`/usr/local/share/anthuresta/disklabel.desktop` of the live system
(`/` 1-2 GB, swap, `/usr` 5-20 GB, `/home` the rest; builder:
`config/disklabel.desktop`). OpenBSD's own layout gives an 8 GB disk a `/usr`
of at most 3 GB, too little for the sets and the desktop (about 1.7 GB of
packages). A disk smaller than the template's minimums (7.5 GB) gets plain
OpenBSD: the tick is greyed out, with a hint. `anthuresta-install` checks
the free space on `/usr` again before it adds the packages and says why when
the desktop does not fit.

First test in the real live system: 24 December 2026 (QEMU, UEFI, VirtIO
disk), all pages and the answer file as expected. First complete
installation with `anthuresta-install` the same day, still started by hand
in a terminal; the installed system starts (without a desktop then). First
installation from the installer itself (step R5) on 26 December 2026: it ran
through, but the desktop did not fit on the 8 GB test disk (`/usr` full);
hence the layout above, tested in a sandbox, not yet in the live system.

Pages: Keyboard, Time zone, Disk (whole disk only), User, Summary (with the
choice of the desktop), Installing.

The hardware clock is taken to run in UTC, as OpenBSD expects. gbi's choice
"hardware clock on local time" (for a Windows dual boot) is hidden in release
candidate 1: nothing in the new system would act on it yet (it needs
`kern.utc_offset`, and a fixed offset cannot follow daylight saving time).
For a dual boot, set Windows to UTC instead.

Release candidate 1 installs to a whole disk with OpenBSD's automatic layout
(GPT on UEFI, MBR otherwise), without disk encryption, with all sets from
the network.

Files
-----

| File | |
|---|---|
| `src/openbsd.py` | OpenBSD back end: disks, keyboard layouts, time zones, password hashes (`encrypt(1)`), answer file |
| `src/obsd_disk.py`, `src/obsd_user.py`, `src/obsd_summary.py` | new pages |
| `src/obsd_install.py` | the page Installing: runs `anthuresta-install`, reads its output in a thread |
| `src/obsd_progress.py` | turns that output into progress (formats of `install.sub`, `ftp` and `pkg_add`); no GTK, testable anywhere |
| `src/gbiWindow.py` | page order of the OpenBSD edition, the last question before erasing, buttons during and after the installation |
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
