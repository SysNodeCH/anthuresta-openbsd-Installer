"""
obsd_progress.py - progress of an installation, read from the output of
anthuresta-install (release candidate 1, step R5).

anthuresta-install runs OpenBSD's own installer (install.sub) and then, if
chosen, adds the desktop with pkg_add. This module turns their output, line
by line, into a fraction for the progress bar and a short status text. It
knows these lines (all printed by install.sub, ftp(1), pkg_add(1) or
anthuresta-install itself):

    Configuring the root disk sd0...              disk
    Let's install the sets!                       sets; "[X] base80.tgz" lists them
    Get/Verify base80.tgz   45% |***   | ...      download (ftp progress meter)
    Installing base80.tgz   45% |***   | ...      extract
    Making all device nodes... / Relinking ...    finishing
    Network: hostname.vio0 copied ...             network (anthuresta-install)
    Desktop: installing xfce from ...             desktop (anthuresta-install)
    Adding xfce-4.20.0p0:libxfce4util-4.20.0      one package done (pkg_add -v)
    Warning: desktop not installed, not enough space: ...   disk too small (before)
    Warning: /usr is full, the desktop did not fit ...       disk full (during)
    anthuresta-install: <message>                 error (anthuresta-install)

No GTK in here, so that it can be tested anywhere.

Copyright (c) 2026, Thomas Meister, SysNode.ch. BSD 3-Clause (see LICENSE).
"""

import re

# Rough size of each set in MB (OpenBSD 8.0 amd64, index.txt of the mirror),
# only to make the bar move evenly: base is two thirds of all.
SET_MB = {'base': 556, 'comp': 104, 'xbase': 49, 'bsd': 33, 'bsd.mp': 33,
          'xfont': 24, 'xserv': 12, 'man': 9, 'bsd.rd': 5, 'xshare': 5,
          'game': 3}
OTHER_SET_MB = 10

# Where each part of the work ends on the bar, with and without desktop.
# The desktop (about 190 packages) takes about as long as all the sets.
STAGES = {
    True: {'start': 0.01, 'disk': 0.04, 'download': 0.34, 'extract': 0.56,
           'finish': 0.62, 'desktop': 0.98},
    False: {'start': 0.01, 'disk': 0.04, 'download': 0.50, 'extract': 0.88,
            'finish': 0.97, 'desktop': 0.97},
}
ORDER = ('start', 'disk', 'download', 'extract', 'finish', 'desktop')

RE_DISK = re.compile(r'^Configuring the root disk (\w+)')
RE_SETS = re.compile(r"^Let's install the sets")
RE_SELECTED = re.compile(r'\[X\]\s+(\S+)')
RE_METER = re.compile(r'^(Get/Verify|Verifying|Installing|Extracting)\s+(\S+?)'
                      r'(?:\.\.\.)?\s+(\d{1,3})%')
RE_FINISH = re.compile(r'^(Saving configuration files|Making all device nodes'
                       r'|Multiprocessor machine|fw_update|Relinking)')
RE_DONE_SUB = re.compile(r'^CONGRATULATIONS!')
RE_NETWORK = re.compile(r'^Network: ')
RE_DESKTOP = re.compile(r'^Desktop: installing ')
RE_ADDING = re.compile(r'^Adding (\S+)')
RE_DESKTOP_OK = re.compile(r'^Desktop: Xfce installed')
RE_DESKTOP_MISSING = re.compile(r'^Warning: desktop packages missing')
RE_DESKTOP_SHORT = re.compile(r'^Warning: desktop not installed, not enough '
                              r'space: (.+)')
RE_DESKTOP_FULL = re.compile(r'^Warning: /usr is full')
RE_ERROR = re.compile(r'^anthuresta-install: (.+)')

FINISH_TEXT = {
    'Saving configuration files': 'Saving the configuration',
    'Making all device nodes': 'Making the device nodes',
    'Multiprocessor machine': 'Choosing the kernel',
    'fw_update': 'Installing firmware',
    'Relinking': 'Linking a unique kernel',
}


def set_weight(name):
    """Weight of a set file for the bar: base80.tgz -> base -> 556."""
    if name in ('SHA256.sig', 'SHA256', 'BUILDINFO'):
        return 0
    key = re.sub(r'\d*\.tgz$', '', name)
    return SET_MB.get(key, OTHER_SET_MB)


class Progress:
    """Feed it the output of anthuresta-install, line by line."""

    def __init__(self, desktop=True, expected_packages=190):
        self.desktop = desktop
        self.stages = STAGES[bool(desktop)]
        self.expected = max(int(expected_packages or 0), 1)
        self.stage = 'start'
        self.fraction = 0.0
        self.status = "Starting OpenBSD's installer"
        self.sets = []              # selected sets, in the order of the list
        self.listed = False         # list of selected sets seen?
        self.done = {}              # (kind, set) -> fraction 0..1 of that set
        self.packages = set()
        self.error = None           # last message of anthuresta-install
        self.desktop_failed = False
        self.no_space = None        # 'short' (checked before) or 'full' (ran out)
        self.space_text = ''        # "about N MB needed on /usr, M MB free"
        self.disk = None

    # ------------------------------------------------------------ helpers
    def _range(self, stage):
        """(start, end) of a stage on the bar."""
        i = ORDER.index(stage)
        start = self.stages[ORDER[i - 1]] if i else 0.0
        return start, self.stages[stage]

    def _enter(self, stage):
        # Never go back: a line of an earlier stage (say a late "Extracting")
        # does not move the bar backwards.
        if ORDER.index(stage) > ORDER.index(self.stage):
            self.stage = stage
            self._move(self._range(stage)[0])

    def _move(self, fraction):
        self.fraction = max(self.fraction, min(fraction, 1.0))

    def _sets_fraction(self, kind):
        # Without the list (not seen), assume all the usual sets.
        if self.listed:
            total = sum(set_weight(s) for s in self.sets) or 1
        else:
            total = sum(SET_MB.values())
        done = sum(set_weight(s) * self.done.get((kind, s), 0.0)
                   for s in self.sets)
        return min(done / total, 1.0)

    # ------------------------------------------------------------ input
    def feed(self, line, final=True):
        """One line of output. final=False: a progress meter that will be
        overwritten (it ended with a carriage return)."""
        line = line.strip()
        if not line:
            return
        m = RE_METER.match(line)
        if m:
            self._meter(m.group(1), m.group(2), int(m.group(3)))
            return
        if not final:
            return
        m = RE_DISK.match(line)
        if m:
            self.disk = m.group(1)
            self._enter('disk')
            self.status = 'Preparing the disk %s' % self.disk
            return
        if RE_SETS.match(line):
            self._enter('disk')
            self.status = 'Choosing the sets'
            return
        if self.stage in ('start', 'disk') and RE_SELECTED.search(line):
            self.listed = True
            for name in RE_SELECTED.findall(line):
                if name not in self.sets:
                    self.sets.append(name)
            return
        m = RE_FINISH.match(line)
        if m:
            self._enter('finish')
            self.status = FINISH_TEXT[m.group(1)]
            # each of these steps is a little further on
            start, end = self._range('finish')
            steps = list(FINISH_TEXT)
            self._move(start + (end - start) * (steps.index(m.group(1)) + 1)
                       / (len(steps) + 1))
            return
        if RE_DONE_SUB.match(line):
            self._enter('finish')
            self._move(self.stages['finish'])
            self.status = 'OpenBSD is installed'
            return
        if RE_NETWORK.match(line):
            self.status = 'Copying the network settings'
            return
        if RE_DESKTOP.match(line):
            self._enter('desktop')
            self.status = 'Installing the desktop'
            return
        m = RE_ADDING.match(line)
        if m and self.stage == 'desktop':
            name = m.group(1).split(':')[-1]
            self.packages.add(name)
            start, end = self._range('desktop')
            self._move(start + (end - start)
                       * min(len(self.packages) / self.expected, 1.0))
            self.status = 'Installing the desktop: %s (%d)' % (
                name, len(self.packages))
            return
        if RE_DESKTOP_OK.match(line):
            self._move(self.stages['desktop'])
            self.status = 'Desktop installed'
            return
        m = RE_DESKTOP_SHORT.match(line)
        if m:
            self.desktop_failed = True
            self.no_space = 'short'
            self.space_text = m.group(1).strip()
            self.status = 'Not enough space for the desktop'
            return
        if RE_DESKTOP_FULL.match(line):
            self.desktop_failed = True
            self.no_space = 'full'
            self.status = 'The disk ran out of space'
            return
        if RE_DESKTOP_MISSING.match(line):
            self.desktop_failed = True
            self.status = 'The desktop could not be installed'
            return
        m = RE_ERROR.match(line)
        if m:
            self.error = m.group(1)
            return

    def _meter(self, kind, name, percent):
        weight = set_weight(name)
        if kind == 'Extracting':          # etc.tgz of base: part of base
            self.status = 'Installing %s' % name
            return
        if not weight:                     # SHA256.sig
            self.status = 'Checking the signature of the sets'
            return
        if name not in self.sets:
            self.sets.append(name)
        stage = 'extract' if kind == 'Installing' else 'download'
        self._enter(stage)
        if self.stage != stage:
            return
        key = 'extract' if stage == 'extract' else 'download'
        self.done[(key, name)] = max(self.done.get((key, name), 0.0),
                                     percent / 100.0)
        start, end = self._range(stage)
        self._move(start + (end - start) * self._sets_fraction(key))
        verb = 'Installing' if stage == 'extract' else 'Downloading'
        self.status = '%s %s: %d%%' % (verb, name, percent)

    def finish(self, returncode):
        """The engine has ended. Returns 'ok', 'no-desktop' or 'failed'."""
        if returncode == 0:
            self.fraction = 1.0
            self.status = 'Done'
            return 'ok'
        if returncode == 3:
            self.fraction = 1.0
            self.status = 'Done, without the desktop'
            return 'no-desktop'
        self.status = 'The installation did not finish'
        return 'failed'
