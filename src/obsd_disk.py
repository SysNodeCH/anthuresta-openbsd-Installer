"""
obsd_disk.py - disk page: install OpenBSD on a whole disk.

Release candidate 1 offers one way only: the whole disk, with OpenBSD's
automatic partition layout. GPT on UEFI machines, MBR otherwise (the same
choice OpenBSD's installer makes on its own).

Copyright (c) 2026, Thomas Meister, SysNode.ch. BSD 3-Clause (see LICENSE).
"""

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk
import openbsd


class DiskPage:

    def __init__(self, button3):
        self.button3 = button3
        self.disks = openbsd.disk_list()
        self.uefi = openbsd.boot_is_uefi()
        self.selected = None

        self.vbox1 = Gtk.VBox(homogeneous=False, spacing=0)
        title = Gtk.Label(label='Installation Disk', name='Header')
        title.set_property('height-request', 50)
        self.vbox1.pack_start(title, False, False, 0)

        box = Gtk.VBox(homogeneous=False, spacing=10)
        box.set_border_width(10)
        self.vbox1.pack_start(box, True, True, 0)

        intro = Gtk.Label()
        intro.set_markup(
            'Select the disk for AnthurestaOS OpenBSD Edition. The whole disk '
            "is used with OpenBSD's automatic partition layout.\n"
            '<b>All data on the selected disk will be erased.</b>')
        intro.set_line_wrap(True)
        intro.set_xalign(0)
        box.pack_start(intro, False, False, 0)

        # name, size, model, note, usable
        self.store = Gtk.ListStore(str, str, str, str, bool)
        for d in self.disks:
            self.store.append([d['name'], openbsd.human_size(d['size']),
                               d['model'], d['note'], d['usable']])
        self.view = Gtk.TreeView(model=self.store)
        for i, head in enumerate(('Disk', 'Size', 'Model', 'Note')):
            cell = Gtk.CellRendererText()
            col = Gtk.TreeViewColumn(head, cell, text=i, sensitive=4)
            col.set_resizable(True)
            self.view.append_column(col)
        self.view.get_selection().connect('changed', self.on_select)
        sw = Gtk.ScrolledWindow()
        sw.set_shadow_type(Gtk.ShadowType.ETCHED_IN)
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.add(self.view)
        box.pack_start(sw, True, True, 0)

        if self.uefi:
            mode = ('Boot mode: <b>UEFI</b>. The disk gets a GPT partition '
                    'table.')
        else:
            mode = ('Boot mode: <b>BIOS (legacy)</b>. The disk gets an MBR '
                    'partition table.')
        self.mode_label = Gtk.Label()
        self.mode_label.set_markup(mode)
        self.mode_label.set_xalign(0)
        box.pack_start(self.mode_label, False, False, 0)

        self.message = Gtk.Label()
        self.message.set_xalign(0)
        self.message.set_line_wrap(True)
        box.pack_start(self.message, False, False, 0)
        if not any(d['usable'] for d in self.disks):
            self.message.set_markup('<b>No suitable disk found.</b> The disk '
                                    'of the live system cannot be used.')

    def on_select(self, selection):
        model, it = selection.get_selected()
        self.selected = None
        if it is not None and model[it][4]:
            self.selected = model[it][0]
            self.message.set_text('')
        elif it is not None:
            self.message.set_markup('<b>%s cannot be used:</b> %s'
                                    % (model[it][0], model[it][3]))
        self.button3.set_sensitive(self.selected is not None)

    def get_model(self):
        self.button3.set_sensitive(False)
        for i, d in enumerate(self.disks):
            if d['usable']:
                self.view.set_cursor(Gtk.TreePath(i))
                break
        return self.vbox1

    def save_selection(self):
        disk = next(d for d in self.disks if d['name'] == self.selected)
        text = '%s, %s' % (disk['name'], openbsd.human_size(disk['size']))
        if disk['model']:
            text += ', ' + disk['model']
        openbsd.save_json('disk.json', {
            'name': disk['name'],
            'text': text,
            'size': disk['size'] or 0,
            'scheme': 'gpt' if self.uefi else 'whole',
        })
