"""
obsd_summary.py - last page: what will be installed, and the answer file.

Release candidate 1, step R5: the answer file for OpenBSD's installer is
written to /tmp/.gbi/install.conf (mode 600) and shown here with the password
hashes hidden. Install (main window) asks once more and then runs the engine
anthuresta-install on the next page (obsd_install.py).

The desktop is chosen here: with the tick (default) anthuresta-install adds
the AnthurestaOS desktop (Xfce) after OpenBSD, without it the new system is
plain OpenBSD. Every change rewrites the answer file. With the desktop, the
disk gets a layout with room for it (template disklabel.desktop); a disk too
small for that layout gets plain OpenBSD, and the tick is greyed out.

Copyright (c) 2026, Thomas Meister, SysNode.ch. BSD 3-Clause (see LICENSE).
"""

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib
import openbsd


class SummaryPage:

    def __init__(self):
        s = self.settings = openbsd.collect_settings()
        path = openbsd.write_answer_file(s)

        self.vbox1 = Gtk.VBox(homogeneous=False, spacing=0)
        title = Gtk.Label(label='Summary', name='Header')
        title.set_property('height-request', 50)
        self.vbox1.pack_start(title, False, False, 0)

        box = Gtk.VBox(homogeneous=False, spacing=8)
        box.set_border_width(10)
        self.vbox1.pack_start(box, True, True, 0)

        banner = Gtk.Label(xalign=0)
        banner.set_line_wrap(True)
        banner.set_markup(
            '<b>Nothing has been installed yet.</b> <b>Install</b> erases the '
            'disk below and installs AnthurestaOS OpenBSD Edition; it asks '
            'once more before. <b>Cancel</b> deletes everything you entered.')
        box.pack_start(banner, False, False, 0)

        rows = [
            ('Keyboard', '%s (%s)' % (openbsd.layout_name(s['keyboard']),
                                      s['keyboard'])),
            ('Time zone', s['timezone'] + ('' if s['utc_clock']
                                           else ' (hardware clock: local time)')),
            ('Disk', s['disk_text'], 'will be erased'),
            ('Partition table', 'GPT (UEFI)' if s['scheme'] == 'gpt' else 'MBR (BIOS)'),
            ('Computer name', s['hostname']),
            ('User', '%s (%s), group wheel' % (s['fullname'], s['user'])),
            ('Root password', 'same as the user' if s['root_same'] else 'separate'),
            ('Network', 'as in the live system (%s, automatic)' % s['interface']
             if s['interface'] else 'as in the live system (none found)'),
            ('System', 'OpenBSD %s %s, all sets from %s'
             % (s['version'], s['arch'], s['mirror'])),
        ]
        grid = Gtk.Grid(column_spacing=12, row_spacing=4)
        for i, (k, v, *bold) in enumerate(rows):
            grid.attach(Gtk.Label(label=k, xalign=1), 0, i, 1, 1)
            value = Gtk.Label(xalign=0)
            markup = GLib.markup_escape_text(v)
            if bold:
                markup += ', <b>%s</b>' % GLib.markup_escape_text(bold[0])
            value.set_markup(markup)
            grid.attach(value, 1, i, 1, 1)

        # The desktop is a choice, not only a fact: a tick with a hint below.
        i = len(rows)
        grid.attach(Gtk.Label(label='Desktop', xalign=1), 0, i, 1, 1)
        self.desktop = Gtk.CheckButton(
            label='Install the AnthurestaOS desktop (Xfce)')
        self.desktop.set_active(s['desktop'] == 'xfce')
        self.desktop.set_sensitive(s['desktop_fits'])
        grid.attach(self.desktop, 1, i, 1, 1)
        self.desktop_hint = Gtk.Label(xalign=0)
        self.desktop_hint.set_line_wrap(True)
        grid.attach(self.desktop_hint, 1, i + 1, 1, 1)
        box.pack_start(grid, False, False, 0)

        expander = Gtk.Expander(
            label='Answer file %s (passwords hidden)' % path)
        self.text = Gtk.TextView()
        self.text.set_editable(False)
        self.text.set_monospace(True)
        self.text.set_wrap_mode(Gtk.WrapMode.NONE)
        sw = Gtk.ScrolledWindow()
        sw.set_min_content_height(160)
        # GTK 3.24 gives the child of an expander the free space only when it
        # asks for it; without this the box stays 160 px high in a big window.
        sw.set_vexpand(True)
        sw.set_shadow_type(Gtk.ShadowType.ETCHED_IN)
        sw.add(self.text)
        expander.add(sw)
        expander.set_expanded(True)
        box.pack_start(expander, True, True, 0)

        self.show_desktop()
        self.desktop.connect('toggled', self.desktop_toggled)

    def show_desktop(self):
        """Hint below the tick and the answer file as shown."""
        s = self.settings
        plain = ('Plain OpenBSD: after the login at xenodm, the simple '
                 'window manager fvwm with a terminal.')
        if not s['desktop_fits']:
            hint = ('This disk is too small for the desktop: it needs at '
                    'least %s, %s has %s. ' % (
                        openbsd.human_size(s['desktop_min']), s['disk'],
                        openbsd.human_size(s['disk_size']))) + plain
        elif s['desktop'] == 'xfce':
            hint = ('Xfce is downloaded from %s after OpenBSD is installed; '
                    'this takes a few minutes more.' % s['mirror'])
            if s['template'] and s['usr_min']:
                hint += (' The disk gets a layout with room for it: /usr at '
                         'least %s.' % openbsd.human_size(s['usr_min']))
        else:
            hint = plain
        self.desktop_hint.set_markup(
            '<small>%s</small>' % GLib.markup_escape_text(hint))
        self.text.get_buffer().set_text(
            openbsd.answer_file(s, hide_passwords=True))

    def desktop_toggled(self, button):
        """Remember the choice and rewrite the answer file at once."""
        value = 'xfce' if button.get_active() else 'none'
        self.settings['desktop'] = value
        openbsd.save_desktop_choice(value)
        openbsd.write_answer_file(self.settings)
        self.show_desktop()

    def get_model(self):
        return self.vbox1
