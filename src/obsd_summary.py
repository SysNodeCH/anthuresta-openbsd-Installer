"""
obsd_summary.py - last page: what will be installed, and the answer file.

Release candidate 1, step R3 is a dry run: the answer file for OpenBSD's
installer is written to /tmp/.gbi/install.conf (mode 600) and shown here
with the password hashes hidden, but nothing is installed yet.

Copyright (c) 2026, Thomas Meister, SysNode.ch. BSD 3-Clause (see LICENSE).
"""

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib
import openbsd


class SummaryPage:

    def __init__(self):
        s = openbsd.collect_settings()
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
            '<b>Dry run: nothing has been installed.</b> The answer file for '
            "OpenBSD's installer has been written to <tt>%s</tt>. <b>Finish</b> "
            'keeps it there, <b>Cancel</b> deletes it. The actual installation '
            'follows in the next development step.' % path)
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
            ('Network', '%s, automatic (DHCP, IPv6 autoconf)' % s['interface']
             if s['interface'] else 'not configured'),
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
        box.pack_start(grid, False, False, 0)

        expander = Gtk.Expander(label='Answer file (passwords hidden)')
        text = Gtk.TextView()
        text.set_editable(False)
        text.set_monospace(True)
        text.set_wrap_mode(Gtk.WrapMode.NONE)
        text.get_buffer().set_text(openbsd.answer_file(s, hide_passwords=True))
        sw = Gtk.ScrolledWindow()
        sw.set_min_content_height(160)
        # GTK 3.24 gives the child of an expander the free space only when it
        # asks for it; without this the box stays 160 px high in a big window.
        sw.set_vexpand(True)
        sw.set_shadow_type(Gtk.ShadowType.ETCHED_IN)
        sw.add(text)
        expander.add(sw)
        expander.set_expanded(True)
        box.pack_start(expander, True, True, 0)

    def get_model(self):
        return self.vbox1
