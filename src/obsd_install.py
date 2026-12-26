"""
obsd_install.py - the page that installs (release candidate 1, step R5).

Runs the engine of the live system, anthuresta-install, as root (doas -n,
the live user needs no password) with the answer file of the summary page:
OpenBSD's own installer (install.sub), then the desktop if it was chosen.
The engine asks nothing here (-y); the main window has asked before.

Its output is read in a thread, line by line, and shown as a progress bar
(obsd_progress.py) and in "Details". Progress meters end with a carriage
return and overwrite themselves; only finished lines go into the details.

Copyright (c) 2026, Thomas Meister, SysNode.ch. BSD 3-Clause (see LICENSE).
"""

import os
import re
import subprocess
import threading

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Pango', '1.0')
from gi.repository import Gtk, GLib, Pango
import openbsd
from obsd_progress import Progress


class InstallPage:

    def __init__(self, settings):
        self.settings = settings
        self.proc = None
        self.on_done = None
        self.outcome = None        # 'ok', 'no-desktop' or 'failed' at the end
        self.current = ''          # progress meter line not yet finished
        self.lines = []            # finished lines (also in the details)
        self.progress = Progress(desktop=settings['desktop'] == 'xfce',
                                 expected_packages=openbsd.live_package_count())

        self.vbox1 = Gtk.VBox(homogeneous=False, spacing=0)
        title = Gtk.Label(label='Installing', name='Header')
        title.set_property('height-request', 50)
        self.vbox1.pack_start(title, False, False, 0)

        box = Gtk.VBox(homogeneous=False, spacing=10)
        box.set_border_width(10)
        self.vbox1.pack_start(box, True, True, 0)

        what = 'AnthurestaOS OpenBSD Edition'
        if settings['desktop'] == 'xfce':
            what += ' with the desktop (Xfce)'
        head = Gtk.Label(xalign=0)
        head.set_line_wrap(True)
        head.set_markup(
            '%s is being installed on <b>%s</b>. This takes a while; '
            'keep the computer switched on and connected to the network.'
            % (GLib.markup_escape_text(what),
               GLib.markup_escape_text(settings['disk_text'] or settings['disk'])))
        box.pack_start(head, False, False, 0)

        self.bar = Gtk.ProgressBar()
        self.bar.set_show_text(True)
        box.pack_start(self.bar, False, False, 0)
        self.status = Gtk.Label(xalign=0)
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        box.pack_start(self.status, False, False, 0)

        self.result = Gtk.Label(xalign=0)
        self.result.set_line_wrap(True)
        box.pack_start(self.result, False, False, 0)

        self.expander = Gtk.Expander(label='Details')
        self.text = Gtk.TextView()
        self.text.set_editable(False)
        self.text.set_cursor_visible(False)
        self.text.set_monospace(True)
        self.text.set_wrap_mode(Gtk.WrapMode.NONE)
        sw = Gtk.ScrolledWindow()
        sw.set_min_content_height(160)
        sw.set_vexpand(True)                       # see obsd_summary.py
        sw.set_shadow_type(Gtk.ShadowType.ETCHED_IN)
        sw.add(self.text)
        buf = self.text.get_buffer()
        self.end = buf.create_mark('end', buf.get_end_iter(), False)
        self.expander.add(sw)
        box.pack_start(self.expander, True, True, 0)
        self.show_progress()

    def get_model(self):
        return self.vbox1

    # ------------------------------------------------------------ engine
    def start(self, on_done):
        """Start the engine; on_done(returncode) when it has ended."""
        self.on_done = on_done
        try:
            self.proc = subprocess.Popen(
                openbsd.engine_command(), stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                env=openbsd._env())
        except OSError as e:
            self.add_line('anthuresta-install: %s' % e)
            self.ended(127)
            return
        threading.Thread(target=self.read_output, daemon=True).start()

    def read_output(self):
        """Thread: read the engine's output and hand every piece to the
        main loop. A piece ends with a newline (finished line) or with a
        carriage return (progress meter, overwritten by the next piece)."""
        fd = self.proc.stdout.fileno()
        rest = b''
        while True:
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            rest += chunk
            pieces = re.split(rb'(\r|\n)', rest)
            rest = pieces.pop()
            for piece, end in zip(pieces[0::2], pieces[1::2]):
                GLib.idle_add(self.piece, piece.decode('utf-8', 'replace'),
                              end == b'\n')
        if rest:
            GLib.idle_add(self.piece, rest.decode('utf-8', 'replace'), True)
        code = self.proc.wait()
        GLib.idle_add(self.ended, code)

    def piece(self, text, finished):
        """Main loop: one piece of output."""
        if finished:
            # an empty piece before the newline finishes the meter line
            line = text if text.strip() else self.current
            self.current = ''
            if line.strip():
                self.add_line(line)
        else:
            self.current = text
            self.progress.feed(text, final=False)
            self.show_progress()
        return False

    def add_line(self, line):
        line = line.rstrip()
        self.lines.append(line)
        self.progress.feed(line, final=True)
        buf = self.text.get_buffer()
        buf.insert(buf.get_end_iter(), line + '\n')
        self.text.scroll_to_mark(self.end, 0.0, False, 0.0, 1.0)
        self.show_progress()

    def show_progress(self):
        p = self.progress
        self.bar.set_fraction(p.fraction)
        self.bar.set_text('%d%%' % round(p.fraction * 100))
        self.status.set_text(p.status)

    # ------------------------------------------------------------ end
    def reason(self, code):
        """Why it failed, in one line. When OpenBSD's installer stopped,
        anthuresta-install only says so; its own last line says why."""
        error = self.progress.error
        if error and error.startswith('the installation did not finish'):
            for line in reversed(self.lines):
                if line.strip() and not line.startswith('anthuresta-install:'):
                    return line.strip()
        if error:
            return error
        return self.lines[-1].strip() if self.lines else 'exit code %d' % code

    def ended(self, code):
        """Main loop: the engine has ended with `code`."""
        if self.current.strip():
            self.add_line(self.current)
            self.current = ''
        outcome = self.outcome = self.progress.finish(code)
        self.show_progress()
        disk = self.settings['disk']
        if outcome == 'ok':
            msg = ('<b>AnthurestaOS OpenBSD Edition is installed on %s.</b> '
                   '<b>Shut down</b>, remove the live medium (USB stick or '
                   'DVD) and start the computer again.' % disk)
        elif outcome == 'no-desktop' and self.progress.no_space == 'short':
            msg = ('<b>OpenBSD is installed on %s, but without the desktop:</b> '
                   'the disk is too small for it (%s). The new system starts '
                   'with OpenBSD\'s simple default session. To get the desktop, '
                   'install again on a larger disk.'
                   % (disk, GLib.markup_escape_text(self.progress.space_text)))
            self.expander.set_expanded(True)
        elif outcome == 'no-desktop' and self.progress.no_space == 'full':
            msg = ('<b>OpenBSD is installed on %s, but without the desktop:</b> '
                   '/usr ran out of space, some packages are only partly '
                   'installed. Install again on a larger disk, with or without '
                   'the desktop.' % disk)
            self.expander.set_expanded(True)
        elif outcome == 'no-desktop':
            msg = ('<b>OpenBSD is installed on %s, but without the desktop.</b> '
                   'The packages could not be installed (see Details). The '
                   'new system starts with OpenBSD\'s simple default session; '
                   'Details shows how to add the desktop later.' % disk)
            self.expander.set_expanded(True)
        else:
            msg = ('<b>Reason:</b> %s\nDetails are below and in '
                   '<tt>/tmp/anthuresta-install.log</tt>. <b>Back</b> returns '
                   'to the summary to try again; <b>Close</b> keeps the answer '
                   'file, to try again in a terminal: '
                   '<tt>doas anthuresta-install</tt>'
                   % GLib.markup_escape_text(self.reason(code)))
            self.expander.set_expanded(True)
        self.result.set_markup(msg)
        if self.on_done:
            self.on_done(code)
        return False
