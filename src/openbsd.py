"""
openbsd.py - OpenBSD back end of the AnthurestaOS OpenBSD Edition installer.

The installer is a fork of GhostBSD's gbi. gbi asks FreeBSD tools for its
lists (pc-sysinstall, sysctl kern.disks, diskinfo, gpart). This module answers
the same questions the OpenBSD way and writes the answer file for OpenBSD's
own installer (autoinstall(8)), which does the real work.

Copyright (c) 2026, Thomas Meister, SysNode.ch. BSD 3-Clause, like gbi
(see LICENSE).
"""

import json
import os
import re
import subprocess
import time

GBI_TMP = '/tmp/.gbi/'
DMESG_BOOT = '/var/run/dmesg.boot'
ZONEINFO = '/usr/share/zoneinfo'
FUGUITA_CONF = '/etc/fuguita/global.conf'
XKB_RULES = ('/usr/X11R6/share/X11/xkb/rules/base.lst',   # OpenBSD
             '/usr/share/X11/xkb/rules/base.lst')         # elsewhere
ANSWER_FILE = GBI_TMP + 'install.conf'
DESKTOP_FILE = GBI_TMP + 'desktop'
# The engine of the live system (builder: config/engine/anthuresta-install)
ENGINE = '/usr/local/sbin/anthuresta-install'
LIVE_PKG_DB = '/var/db/pkg'
DESKTOPS = ('xfce', 'none')         # the first one is the default
# Disk layout for the desktop: a template for disklabel -T, which install.sub
# fetches (as _sndio) for the answer "URL to autopartitioning template".
# Builder: config/disklabel.desktop, installed by config/hooks/40-engine.sh.
DESKTOP_TEMPLATE = '/usr/local/share/anthuresta/disklabel.desktop'
# Room outside the template: EFI system partition (GPT: 260 MB) and alignment
BOOT_RESERVE = 300 * 1024 ** 2
MIRROR_HOST = 'cdn.openbsd.org'
MIN_DISK_BYTES = 4 * 1024 ** 3      # smaller disks are offered, but not usable

# The installed system's login names must pass install.sub's own check
# (user_setup): lower case, at most 31 characters, no system accounts.
LOGIN_RE = re.compile(r'^[a-z][-a-z0-9_]*$')
RESERVED_LOGINS = {'root', 'daemon', 'operator', 'bin', 'build', 'sshd',
                   'www', 'nobody', 'ftp'}
HOSTNAME_RE = re.compile(r'^[A-Za-z0-9]([-A-Za-z0-9]{0,61}[A-Za-z0-9])?$')

# Console keyboard layouts (wscons, see kbd(8)) with a readable name and the
# matching X layout for the live preview with setxkbmap.
LAYOUTS = {
    'us': ('English (US)', 'us', None),
    'uk': ('English (UK)', 'gb', None),
    'de': ('German', 'de', None),
    'sg': ('German (Switzerland)', 'ch', None),
    'sf': ('French (Switzerland)', 'ch', 'fr'),
    'fr': ('French', 'fr', None),
    'be': ('Belgian', 'be', None),
    'cf': ('French (Canada)', 'ca', None),
    'it': ('Italian', 'it', None),
    'es': ('Spanish', 'es', None),
    'la': ('Spanish (Latin America)', 'latam', None),
    'pt': ('Portuguese', 'pt', None),
    'br': ('Portuguese (Brazil)', 'br', None),
    'nl': ('Dutch', 'nl', None),
    'dk': ('Danish', 'dk', None),
    'no': ('Norwegian', 'no', None),
    'sv': ('Swedish', 'se', None),
    'fi': ('Finnish', 'fi', None),
    'is': ('Icelandic', 'is', None),
    'ee': ('Estonian', 'ee', None),
    'lt': ('Lithuanian', 'lt', None),
    'lv': ('Latvian', 'lv', None),
    'pl': ('Polish', 'pl', None),
    'cz': ('Czech', 'cz', None),
    'si': ('Slovenian', 'si', None),
    'hu': ('Hungarian', 'hu', None),
    'gr': ('Greek', 'gr', None),
    'ru': ('Russian', 'ru', None),
    'ua': ('Ukrainian', 'ua', None),
    'tr': ('Turkish', 'tr', None),
    'jp': ('Japanese', 'jp', None),
}
LAYOUT_SUFFIXES = {
    'nodead': ('no dead keys', 'nodeadkeys'),
    'dvorak': ('Dvorak', 'dvorak'),
    'swapctrlcaps': ('Ctrl and Caps Lock swapped', None),
}
CONTINENTS = ('Africa', 'America', 'Antarctica', 'Arctic', 'Asia',
              'Atlantic', 'Australia', 'Europe', 'Indian', 'Pacific')


# ------------------------------------------------------------ running tools
def _env():
    # A session started by xenodm may lack /sbin and /usr/sbin in PATH.
    env = dict(os.environ)
    env['PATH'] = env.get('PATH', '') + ':/bin:/sbin:/usr/bin:/usr/sbin'
    return env


def run(args, input_text=None, timeout=30):
    """Run a command (no shell) and return its output, '' on any failure."""
    try:
        p = subprocess.run(args, input=input_text, capture_output=True,
                           text=True, timeout=timeout, env=_env())
    except (OSError, subprocess.TimeoutExpired):
        return ''
    return p.stdout if p.returncode == 0 else ''


def run_root(args, input_text=None, timeout=30):
    """Like run(), as root via doas. -n: fail instead of asking a password."""
    return run(['doas', '-n'] + list(args), input_text, timeout)


def engine_command():
    """The installation: anthuresta-install as root, without its own
    question (-y; the installer has asked), with our answer file."""
    return ['doas', '-n', ENGINE, '-y', ANSWER_FILE]


def live_package_count():
    """Packages of the live system: about as many as the desktop brings
    (only for the progress bar)."""
    try:
        return len(os.listdir(LIVE_PKG_DB)) or 190
    except OSError:
        return 190


def shut_down():
    """Power off the live system. True if shutdown(8) accepted it."""
    try:
        p = subprocess.run(['doas', '-n', 'shutdown', '-p', 'now'],
                           capture_output=True, timeout=30, env=_env())
    except (OSError, subprocess.TimeoutExpired):
        return False
    return p.returncode == 0


def read_text(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return ''


# ------------------------------------------------------------ system facts
def os_release():
    """('8.0', 'amd64') of the running system."""
    return run(['uname', '-r']).strip(), run(['uname', '-m']).strip()


def boot_is_uefi():
    # Same test as OpenBSD's installer (distrib/amd64/common/install.md).
    return re.search(r'^efi0 at bios0', read_text(DMESG_BOOT), re.M) is not None


def live_console_layout():
    """Console layout of the live system (FuguIta writes /etc/kbdtype)."""
    return read_text('/etc/kbdtype').strip() or None


def live_default_timezone():
    """Time zone set for the live system (patches/010 of the builder)."""
    m = re.search(r'^anthuresta_tz=(\S+)', read_text(FUGUITA_CONF), re.M)
    return m.group(1) if m else None


def default_interface():
    """Network interface of the default route, else the first real one."""
    m = re.search(r'interface: (\S+)', run(['route', '-n', 'get', 'default']))
    if m:
        return m.group(1)
    for name in run(['ifconfig', '-l']).split():
        if not re.match(r'^(lo|enc|pflog|pfsync|wg|tun|tap|vether|bridge)', name):
            return name
    return None


# ------------------------------------------------------------ disks
def _disk_facts_from_dmesg():
    """{disk: {'size': bytes, 'model': text}} from dmesg.boot."""
    facts = {}
    text = read_text(DMESG_BOOT)
    for m in re.finditer(r'^((?:sd|wd)\d+) at \S+.*?: <([^>]*)>', text, re.M):
        model = ' '.join(p.strip() for p in m.group(2).split(',') if p.strip())
        facts.setdefault(m.group(1), {})['model'] = model
    for m in re.finditer(r'^((?:sd|wd)\d+): .*?(\d+)MB, (?:(\d+) bytes/sector, )?'
                         r'(\d+) sectors', text, re.M):
        bps = int(m.group(3) or 512)
        facts.setdefault(m.group(1), {})['size'] = int(m.group(4)) * bps
    return facts


def _disk_size_from_disklabel(disk):
    out = run_root(['disklabel', disk])
    bps = re.search(r'^bytes/sector: (\d+)', out, re.M)
    total = re.search(r'^total sectors: (\d+)', out, re.M)
    if bps and total:
        return int(total.group(1)) * int(bps.group(1))
    return 0


def disks_in_use():
    """Disks with a mounted partition: the live medium (/sysmedia) etc."""
    used = set()
    for m in re.finditer(r'^/dev/((?:sd|wd)\d+)[a-p] on ', run(['mount']), re.M):
        used.add(m.group(1))
    return used


def disk_list():
    """All hard disks with size, model and whether they may be installed to."""
    names = []
    for item in run(['sysctl', '-n', 'hw.disknames']).strip().split(','):
        name = item.split(':')[0]
        if re.match(r'^(sd|wd)\d+$', name):
            names.append(name)
    facts = _disk_facts_from_dmesg()
    in_use = disks_in_use()
    disks = []
    for name in sorted(names, key=lambda n: (n[:2], int(n[2:]))):
        info = facts.get(name, {})
        size = info.get('size') or _disk_size_from_disklabel(name)
        note = ''
        if name in in_use:
            note = 'in use by the live system'
        elif size and size < MIN_DISK_BYTES:
            note = 'too small (at least 4 GB)'
        disks.append({'name': name, 'size': size, 'model': info.get('model', ''),
                      'usable': not note, 'note': note})
    return disks


def human_size(size):
    if not size:
        return 'unknown'
    gib = size / 1024 ** 3
    return '%.0f GB' % gib if gib >= 100 else '%.1f GB' % gib


def _size_bytes(text):
    """'5G' -> bytes, as disklabel reads sizes in a template (k, M, G, T)."""
    m = re.match(r'^([0-9.]+)([kKmMgGtT])$', text)
    if not m:
        return 0
    return int(float(m.group(1)) * 1024 ** ('kmgt'.index(m.group(2).lower()) + 1))


def template_minimums(path=None):
    """{mount point: smallest size in bytes} of a disklabel template, in
    its order; empty if there is no template."""
    sizes = {}
    for line in read_text(path or DESKTOP_TEMPLATE).splitlines():
        parts = line.split()
        if len(parts) >= 2:
            low = parts[1].split('-')[0]
            sizes[parts[0]] = 0 if low == '*' else _size_bytes(low)
    return sizes


def desktop_min_disk(path=None):
    """Smallest disk for the desktop layout, in bytes (0: no template).
    disklabel stops with an error when the minimums do not fit, and
    install.sub with it, so the summary page must not offer the desktop."""
    sizes = template_minimums(path)
    return sum(sizes.values()) + BOOT_RESERVE if sizes else 0


# ------------------------------------------------------------ keyboard
def console_layouts():
    """Console layouts known to kbd(8), with name and X preview layout."""
    out = run_root(['kbd', '-l']) or run(['kbd', '-l'])
    codes = sorted({t for t in out.split()
                    if re.match(r'^[a-z]{2}(\.[a-z0-9]+)*$', t)})
    if not codes:                       # not OpenBSD, or kbd not allowed
        codes = sorted(LAYOUTS)
    layouts = []
    for code in codes:
        base, _, suffix = code.partition('.')
        name, xkb, variant = LAYOUTS.get(base, (base.upper(), None, None))
        if suffix:
            text, xkb_variant = LAYOUT_SUFFIXES.get(suffix, (suffix, None))
            name = '%s (%s)' % (name, text)
            variant = xkb_variant or variant
        layouts.append((code, name, xkb, variant))
    if not any(c == 'us' for c, *_ in layouts):
        layouts.append(('us', 'English (US)', 'us', None))
    return layouts


def layout_name(code):
    """Readable name of a console layout code, e.g. 'German (Switzerland)'."""
    base, _, suffix = (code or 'us').partition('.')
    name = LAYOUTS.get(base, (base.upper(), None, None))[0]
    if suffix:
        name = '%s (%s)' % (name, LAYOUT_SUFFIXES.get(suffix, (suffix, None))[0])
    return name


def keyboard_dictionary():
    """{name: {'layout': X layout, 'variant': X variant, 'wscons': code}}"""
    return {name: {'layout': xkb or 'us', 'variant': variant, 'wscons': code}
            for code, name, xkb, variant in console_layouts()}


def keyboard_models():
    """{description: X model} from X's rules file (only for the live preview)."""
    models = {}
    for path in XKB_RULES:
        text = read_text(path)
        if not text:
            continue
        section = re.search(r'^! model\n(.*?)(?:^!|\Z)', text, re.M | re.S)
        if section:
            for line in section.group(1).splitlines():
                code, _, desc = line.strip().partition(' ')
                if code and desc:
                    models[desc.strip()] = code
        break
    return models or {'Generic 105-key PC': 'pc105'}


# ------------------------------------------------------------ time zones
def timezone_dictionary():
    """{continent: [city, ...]} from the zoneinfo files, sorted."""
    zones = {}
    for continent in CONTINENTS:
        top = os.path.join(ZONEINFO, continent)
        if not os.path.isdir(top):
            continue
        cities = []
        for root, _dirs, files in os.walk(top, followlinks=True):
            for f in files:
                path = os.path.join(root, f)
                if os.path.isfile(path):
                    cities.append(os.path.relpath(path, top))
        if cities:
            zones[continent] = sorted(cities)
    return zones


# ------------------------------------------------------------ passwords
def encrypt_password(password):
    """bcrypt hash via encrypt(1), the same tool OpenBSD's installer uses.
    The plain password goes through a pipe, never onto disk."""
    out = run(['encrypt', '-b', 'a'], input_text=password + '\n').strip()
    if not re.match(r'^\$2[abxy]?\$\d\d\$', out) or len(out) < 50:
        raise RuntimeError('encrypt(1) did not return a bcrypt hash')
    return out


# ------------------------------------------------------------ settings
def save_json(name, data):
    """Write a settings file in GBI_TMP, readable only by the owner."""
    os.makedirs(GBI_TMP, mode=0o700, exist_ok=True)
    path = GBI_TMP + name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(data, f)


def load_json(name):
    try:
        with open(GBI_TMP + name, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _first_lines(path, n):
    lines = read_text(path).splitlines()
    return (lines + [''] * n)[:n]


def desktop_choice():
    """'xfce' (the default) or 'none', as chosen on the summary page."""
    value = read_text(DESKTOP_FILE).strip()
    return value if value in DESKTOPS else DESKTOPS[0]


def save_desktop_choice(value):
    """Remember the choice, so that it survives Back and Next."""
    if value not in DESKTOPS:
        raise ValueError('unknown desktop: %r' % value)
    os.makedirs(GBI_TMP, mode=0o700, exist_ok=True)
    fd = os.open(DESKTOP_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(value + '\n')


def collect_settings():
    """Everything the pages saved, plus facts of the running system."""
    version, arch = os_release()
    kb_layout, kb_variant, kb_model, kb_wscons = _first_lines(GBI_TMP + 'keyboard', 4)
    disk = load_json('disk.json')
    user = load_json('user.json')
    # With the desktop the disk gets its own layout (more room for /usr). A
    # disk that is too small for it gets plain OpenBSD; the choice itself
    # stays saved for a larger disk (Back, Next).
    template = DESKTOP_TEMPLATE if os.path.isfile(DESKTOP_TEMPLATE) else ''
    desktop_min = desktop_min_disk() if template else 0
    disk_size = int(disk.get('size') or 0)
    fits = not (desktop_min and disk_size and disk_size < desktop_min)
    wanted = desktop_choice()
    return {
        'keyboard': kb_wscons or 'us',
        'keyboard_x': kb_layout + ('' if kb_variant in ('', 'None') else '(%s)' % kb_variant),
        'timezone': read_text(GBI_TMP + 'timezone').strip(),
        'utc_clock': read_text(GBI_TMP + 'utc_clock').strip() != 'no',
        'disk': disk.get('name', ''),
        'disk_text': disk.get('text', ''),
        'disk_size': disk_size,
        'scheme': disk.get('scheme', 'whole'),
        'hostname': user.get('hostname', ''),
        'user': user.get('user', ''),
        'fullname': user.get('fullname', ''),
        'user_hash': user.get('user_hash', ''),
        'root_hash': user.get('root_hash', ''),
        'root_same': user.get('root_same', True),
        'interface': default_interface(),
        'desktop': wanted if fits else 'none',
        'desktop_wanted': wanted,
        'desktop_fits': fits,
        'desktop_min': desktop_min,
        'template': template,
        'usr_min': template_minimums().get('/usr', 0) if template else 0,
        'version': version or '8.0',
        'arch': arch or 'amd64',
        'mirror': MIRROR_HOST,
    }


# ------------------------------------------------------------ answer file
def answer_file(s, hide_passwords=False):
    """Answer file for autoinstall(8).

    install.sub (_autorespond) looks for each answer's question text as a
    whole phrase in the question it asks, ignoring case, and uses every line
    only once. Questions without an answer here take OpenBSD's default.
    """
    def pw(h):
        return '<bcrypt hash>' if hide_passwords else h

    lines = [
        '# AnthurestaOS OpenBSD Edition - answer file for autoinstall(8)',
        '# written by anthuresta-openbsd-Installer, %s' % time.strftime('%Y-%m-%d %H:%M'),
        '# Read by anthuresta-install (the installer starts it; by hand: doas anthuresta-install).',
        'Choose your keyboard layout = %s' % s['keyboard'],
        'System hostname = %s' % s['hostname'],
    ]
    lines += [
        # OpenBSD's installer must not touch the network of the running live
        # system (it would drop and renew its addresses). anthuresta-install
        # copies the live system's /etc/hostname.* to the new system instead.
        '# Network: the settings of the live system are copied (anthuresta-install).',
        'Network interface to configure = done',
        'Password for root account = %s' % pw(s['root_hash']),
        'Public ssh key for root account = none',
        'Start sshd(8) by default = no',
        'Do you expect to run the X Window System = yes',
        'Do you want the X Window System to be started by xenodm(1) = yes',
        'Setup a user = %s' % s['user'],
        'Full name for user %s = %s' % (s['user'], s['fullname']),
        'Password for user %s = %s' % (s['user'], pw(s['user_hash'])),
        'Public ssh key for user %s = none' % s['user'],
        'What timezone are you in = %s' % s['timezone'],
        'Which disk is the root disk = %s' % s['disk'],
        'Encrypt the root disk = no',
        'Use (W)hole disk = %s' % s['scheme'],
        # With the desktop: a layout with room for it (8 GB disks: OpenBSD's
        # own gives /usr at most 3 GB, too little for the desktop).
        'URL to autopartitioning template for disklabel = %s'
        % ('file://' + s['template'] if s['desktop'] == 'xfce' and s.get('template')
           else 'none'),
        'Use (A)uto layout, (E)dit auto layout, or create (C)ustom layout = a',
        'Location of sets = http',
        'HTTP proxy URL = none',
        'HTTP Server = %s' % s['mirror'],
        'Server directory = pub/OpenBSD/%s/%s' % (s['version'], s['arch']),
        'Set name(s) = done',
        # Not a question of OpenBSD's installer: it never matches and stays
        # unused. anthuresta-install reads it and adds the desktop afterwards.
        '# Desktop for the new system (xfce or none), added by anthuresta-install.',
        'AnthurestaOS desktop = %s' % s['desktop'],
    ]
    if not s['utc_clock']:
        # Not offered in release candidate 1 (see timezone.py); only a
        # leftover setting gets here, and nothing acts on it.
        lines.append('# Hardware clock on local time: not supported yet, '
                     'OpenBSD expects UTC.')
    return '\n'.join(lines) + '\n'


def write_answer_file(s):
    text = answer_file(s)
    os.makedirs(GBI_TMP, mode=0o700, exist_ok=True)
    fd = os.open(ANSWER_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    # Always UTF-8, whatever LANG says (full names with umlauts)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(text)
    return ANSWER_FILE
