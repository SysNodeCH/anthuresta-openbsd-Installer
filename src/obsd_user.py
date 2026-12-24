"""
obsd_user.py - user page: first user, computer name and root password.

As in OpenBSD's own installer the system gets a root password and one user
(who is put in the group wheel). The root password is optional: by default
it is the same as the user's password, or a separate one.

Passwords are hashed with encrypt(1) when the page is left; only the
hashes are kept (in /tmp/.gbi/user.json, mode 600).

Copyright (c) 2026, Thomas Meister, SysNode.ch. BSD 3-Clause (see LICENSE).
"""

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk
from gbi_common import password_strength
import openbsd


def _entry(secret=False):
    e = Gtk.Entry()
    e.set_visibility(not secret)
    e.set_hexpand(True)
    return e


class UserPage:

    def __init__(self, button3):
        self.button3 = button3
        self.user_edited = False

        self.vbox1 = Gtk.VBox(homogeneous=False, spacing=0)
        title = Gtk.Label(label='User Account', name='Header')
        title.set_property('height-request', 50)
        self.vbox1.pack_start(title, False, False, 0)

        grid = Gtk.Grid(column_spacing=10, row_spacing=8)
        grid.set_border_width(10)
        self.vbox1.pack_start(grid, False, False, 0)

        self.name = _entry()
        self.user = _entry()
        self.password = _entry(True)
        self.repassword = _entry(True)
        self.strength = Gtk.Label(xalign=0)
        self.host = _entry()
        self.host.set_text('anthuresta')
        self.root_same = Gtk.CheckButton(
            label='Use the same password for the root account')
        self.root_same.set_active(True)
        self.root_pw = _entry(True)
        self.root_repw = _entry(True)
        self.message = Gtk.Label(xalign=0)
        self.message.set_line_wrap(True)

        rows = [
            ('Full name', self.name),
            ('User name', self.user),
            ('Password', self.password),
            ('Verify password', self.repassword),
            (None, self.strength),
            ('Computer name', self.host),
            (None, self.root_same),
            ('Root password', self.root_pw),
            ('Verify root password', self.root_repw),
        ]
        for row, (text, widget) in enumerate(rows):
            if text:
                label = Gtk.Label(label=text, xalign=1)
                grid.attach(label, 0, row, 1, 1)
            grid.attach(widget, 1, row, 1, 1)
        grid.attach(self.message, 1, len(rows), 1, 1)
        hint = Gtk.Label(xalign=0)
        hint.set_markup('<small>The user is added to the group <i>wheel</i>. '
                        'The login shell is ksh, the OpenBSD default.</small>')
        grid.attach(hint, 1, len(rows) + 1, 1, 1)

        self.name.connect('changed', self.on_name)
        self.user.connect('changed', self.on_user)
        self.host.connect('changed', self.validate)
        for w in (self.password, self.repassword, self.root_pw, self.root_repw):
            w.connect('changed', self.validate)
        self.root_same.connect('toggled', self.on_root_same)
        self.on_root_same(self.root_same)

    # Fill in the user name from the full name, as long as nobody typed one.
    def on_name(self, widget):
        if not self.user_edited:
            first = (self.name.get_text().split() or [''])[0].lower()
            first = ''.join(c for c in first if c.isalnum() or c in '-_')
            self._set_quietly(self.user, first)
        self.validate()

    def on_user(self, widget):
        self.user_edited = True
        self.validate()

    def _set_quietly(self, entry, text):
        entry.handler_block_by_func(self.on_user)
        entry.set_text(text)
        entry.handler_unblock_by_func(self.on_user)

    def on_root_same(self, widget):
        separate = not self.root_same.get_active()
        self.root_pw.set_sensitive(separate)
        self.root_repw.set_sensitive(separate)
        self.validate()

    def problem(self):
        """First thing that is not right yet, or None."""
        name = self.name.get_text()
        user = self.user.get_text()
        if not name.strip():
            return 'Please enter your full name.'
        if any(c in name for c in ':&,') or len(name) > 100:
            return "The full name must not contain ':', '&' or ','."
        if not openbsd.LOGIN_RE.match(user) or len(user) > 31:
            return ('The user name must start with a lower-case letter and '
                    "contain only a-z, 0-9, '-' and '_' (at most 31).")
        if user in openbsd.RESERVED_LOGINS:
            return "'%s' is a system account, please choose another." % user
        if not self.password.get_text():
            return 'Please enter a password.'
        if self.password.get_text() != self.repassword.get_text():
            return 'The passwords do not match.'
        if not openbsd.HOSTNAME_RE.match(self.host.get_text()):
            return ('The computer name may contain letters, digits and '
                    "'-' (no dots, at most 63).")
        if not self.root_same.get_active():
            if not self.root_pw.get_text():
                return 'Please enter a root password.'
            if self.root_pw.get_text() != self.root_repw.get_text():
                return 'The root passwords do not match.'
        return None

    def validate(self, *args):
        password_strength(self.password.get_text(), self.strength)
        if not self.password.get_text():
            self.strength.set_text('')
        p = self.problem()
        self.message.set_text(p or '')
        self.button3.set_sensitive(p is None)

    def get_model(self):
        self.validate()
        return self.vbox1

    def save_selection(self):
        """Hash the passwords and keep only the hashes."""
        user_hash = openbsd.encrypt_password(self.password.get_text())
        if self.root_same.get_active():
            root_hash = user_hash
        else:
            root_hash = openbsd.encrypt_password(self.root_pw.get_text())
        openbsd.save_json('user.json', {
            'fullname': self.name.get_text().strip(),
            'user': self.user.get_text(),
            'hostname': self.host.get_text(),
            'user_hash': user_hash,
            'root_hash': root_hash,
            'root_same': self.root_same.get_active(),
        })
