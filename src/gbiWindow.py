#!/usr/bin/env python
"""
Copyright (c) 2010-2013, GhostBSD. All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions
are met:

1. Redistribution's of source code must retain the above copyright
   notice, this list of conditions and the following disclaimer.

2. Redistribution's in binary form must reproduce the above
   copyright notice,this list of conditions and the following
   disclaimer in the documentation and/or other materials provided
   with the distribution.

3. Neither then name of GhostBSD Project nor the names of its
   contributors maybe used to endorse or promote products derived
   from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
"AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS
FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE
COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT,
INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES(INCLUDING,
BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT
LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN
ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
POSSIBILITY OF SUCH DAMAGE.
"""

import sys
import os
import shutil
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk
installer = "/usr/local/lib/gbi/"
sys.path.append(installer)
# AnthurestaOS OpenBSD Edition: the pages of release candidate 1. gbi's
# FreeBSD pages (language, installation type, UFS/ZFS, partition editor,
# boot manager, pc-sysinstall progress) stay in the repository, unused.
from keyboard import Keyboard
from timezone import TimeZone
from obsd_disk import DiskPage
from obsd_user import UserPage
from obsd_summary import SummaryPage
import openbsd
tmp = "/tmp/.gbi/"
if not os.path.exists(tmp):
    os.makedirs(tmp, mode=0o700)

TITLE = "AnthurestaOS OpenBSD Edition \u2013 Installer"
# page index -> (label, class); page 0 (keyboard) is created at start
PAGES = [
    ("Keyboard", Keyboard),
    ("TimeZone", TimeZone),
    ("Disk", DiskPage),
    ("User", UserPage),
    ("Summary", SummaryPage),
]


class MainWindow():
    """Main window class."""

    def delete(self, widget, event=None):
        """Cancel or close the window: remove everything that was entered,
        password hashes included."""
        if os.path.exists(tmp):
            shutil.rmtree(tmp)
        Gtk.main_quit()
        return False

    def finish(self, widget):
        """Finish on the summary page: keep only the answer file, so it can be
        checked and handed to OpenBSD's installer (dry run, step R4); remove
        the settings of the single pages."""
        keep = os.path.basename(openbsd.ANSWER_FILE)
        for name in os.listdir(tmp):
            if name == keep:
                continue
            path = os.path.join(tmp, name)
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
        Gtk.main_quit()

    def show_page(self, index):
        """Create page `index`, drop pages after it, and switch to it."""
        while self.notebook.get_n_pages() > index:
            self.notebook.remove_page(-1)
        label, cls = PAGES[index]
        page = cls() if cls is SummaryPage else cls(self.button3)
        self.pages[index] = page
        box = Gtk.VBox(homogeneous=False, spacing=0)
        box.pack_start(page.get_model(), True, True, 0)
        self.notebook.append_page(box, Gtk.Label(label=label))
        self.window.show_all()
        self.notebook.set_current_page(index)
        self.button1.set_sensitive(index > 0)
        if index == len(PAGES) - 1:
            self.button3.set_label("Finish")
            self.button3.set_sensitive(True)
        else:
            self.button3.set_label("Next")

    def next_page(self, widget, notebook):
        """Save the current page and go to the next one."""
        page = self.notebook.get_current_page()
        if page == len(PAGES) - 1:
            self.finish(widget)
            return
        try:
            self.pages[page].save_selection()
        except RuntimeError as e:
            dialog = Gtk.MessageDialog(
                transient_for=self.window, modal=True,
                message_type=Gtk.MessageType.ERROR,
                buttons=Gtk.ButtonsType.CLOSE, text=str(e))
            dialog.run()
            dialog.destroy()
            return
        self.show_page(page + 1)

    def back_page(self, widget):
        """Go back to the previous page (it keeps what was entered)."""
        page = self.notebook.get_current_page()
        if page > 0:
            self.notebook.set_current_page(page - 1)
            self.button1.set_sensitive(page - 1 > 0)
            self.button3.set_label("Next")
            self.button3.set_sensitive(True)

    def __init__(self):
        """Where the main window starts."""
        self.window = Gtk.Window()
        self.window.connect("delete_event", self.delete)
        self.window.set_border_width(0)
        self.window.set_default_size(800, 500)
        self.window.set_size_request(800, 500)
        self.window.set_title(TITLE)
        # Own icon (installed by the live system to the hicolor theme)
        icon = "anthuresta-installer"
        if not Gtk.IconTheme.get_default().has_icon(icon):
            icon = "system-software-install"
        self.window.set_icon_name(icon)
        mainHBox = Gtk.HBox(homogeneous=False, spacing=0)
        mainVbox = Gtk.VBox(homogeneous=False, spacing=0)
        self.window.add(mainHBox)
        mainHBox.pack_start(mainVbox, True, True, 0)
        self.notebook = Gtk.Notebook()
        mainVbox.pack_start(self.notebook, True, True, 0)
        self.notebook.set_show_tabs(False)
        self.notebook.set_show_border(False)

        # Buttons first: the pages switch "Next" on and off.
        self.table = Gtk.Table(n_rows=1, n_columns=6, homogeneous=True)
        self.button1 = Gtk.Button(label='Back')
        self.button1.connect("clicked", self.back_page)
        self.table.attach(self.button1, 3, 4, 0, 1)
        self.button1.set_sensitive(False)
        self.button2 = Gtk.Button(label='Cancel')
        self.button2.connect("clicked", self.delete)
        self.table.attach(self.button2, 4, 5, 0, 1)
        self.button3 = Gtk.Button(label='Next')
        self.button3.connect("clicked", self.next_page, self.notebook)
        self.table.attach(self.button3, 5, 6, 0, 1)
        self.table.set_col_spacings(5)
        self.nbButton = Gtk.Notebook()
        mainVbox.pack_end(self.nbButton, False, False, 5)
        self.nbButton.set_show_tabs(False)
        self.nbButton.set_show_border(False)
        self.nbButton.insert_page(self.table, Gtk.Label(label="Button"), 0)

        self.pages = {}
        self.show_page(0)
