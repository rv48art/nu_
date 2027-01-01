# SPDX-License-Identifier: GPL-3.0-or-later
"""Read only local adapter state. NetworkManager handles user-requested Linux imports."""
import json
import os
from pathlib import Path
import re
import sys

UNKNOWN = 'VPN status unavailable'


def describe(data, windows):
    """No client, service, or route alone can confirm an authenticated handshake."""
    if not isinstance(data, dict):
        return UNKNOWN
    if windows:
        if data.get('wgUp') is True:
            if data.get('wgService') is not True:
                return 'WireGuard adapter up · Check service'
            v4, v6 = data.get('v4'), data.get('v6')
            if v4 is True and v6 is True:
                return 'WireGuard up · IPv4 and IPv6 default routes'
            if v4 is True or v6 is True:
                return 'WireGuard up · Review split routing'
            return 'WireGuard up · Check routes'
        if data.get('wgService') is True:
            return 'WireGuard service on · Check adapter'
        if data.get('nativeUp') is True:
            return 'Windows VPN connected'
        if not all(data.get(k) is False for k in ('wgUp','wgService','nativeUp')):
            return UNKNOWN
        return 'WireGuard and Windows VPN disconnected'
    if data.get('wireguard') is True:
        return 'WireGuard interface active · Check handshake'
    if data.get('vpn') is True:
        return 'NetworkManager VPN active'
    if data.get('transition') is True:
        return 'VPN changing state · Check again'
    if data.get('wireguard') is not False or data.get('vpn') is not False:
        return UNKNOWN
    if data.get('profile') is True:
        return 'WireGuard saved · Disconnected'
    return 'No active NetworkManager VPN'


def nm():
    import gi
    gi.require_version('NM', '1.0')
    from gi.repository import NM
    client = NM.Client.new(None)
    if not client or not client.get_nm_running():
        raise OSError('NetworkManager unavailable')
    return NM, client


def linux_status():
    NM, client = nm()
    info = dict(vpn=False, wireguard=False, transition=False, profile=False)
    for connection in client.get_active_connections():
        kind = connection.get_connection_type()
        if kind in ('wireguard', 'vpn'):
            if connection.get_state() == NM.ActiveConnectionState.ACTIVATED:
                info[kind] = True
            elif connection.get_state() != NM.ActiveConnectionState.DEACTIVATED:
                info['transition'] = True
    info['profile'] = any(c.get_connection_type() == 'wireguard' for c in client.get_connections())
    return info


def provider_file(filename):
    """Open once. No shell, external helper, remote URL, FIFO or symlink."""
    import stat
    if not filename.is_absolute() or filename.suffix.lower() != '.conf':
        raise ValueError('Select a local WireGuard .conf file.')
    fd = os.open(filename, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as src:
        status = os.fstat(fd)
        if not stat.S_ISREG(status.st_mode) or status.st_uid != os.getuid() or status.st_mode & 0o022:
            raise ValueError('Use a regular file owned by you and protected from changes by others.')
        data = src.read(131073)
    if len(data) > 131072 or b'\x00' in data or b'[Interface]' not in data or b'[Peer]' not in data:
        raise ValueError('Invalid WireGuard file.')
    if re.search(rb'(?im)^\s*(PreUp|PostUp|PreDown|PostDown|SaveConfig)\s*=', data):
        raise ValueError('Hooks and rewrites are unsupported.')
    return data


def prepare(NM, client, filename):
    # The import API takes a filename and uses its basename as the interface.
    # A private copy in the current user's runtime tmpfs avoids a second open
    # of untrusted input. NetworkManager stores the resulting restricted profile.
    import pwd
    import socket
    import stat
    import tempfile
    runtime = Path('/run/user') / str(os.getuid())
    attr = runtime.lstat()
    if not stat.S_ISDIR(attr.st_mode) or attr.st_uid != os.getuid() or attr.st_mode & 0o077:
        raise OSError('Private runtime directory unavailable')
    taken = {f for _, f in socket.if_nameindex()}
    for c in client.get_connections():
        taken.update((c.get_id(), c.get_interface_name()))
    ident = next(('nu-wg'+str(i) for i in range(1000) if 'nu-wg'+str(i) not in taken), None)
    if not ident:
        raise OSError('No free interface slot')
    owner = pwd.getpwuid(os.getuid()).pw_name
    data = provider_file(filename)
    with tempfile.TemporaryDirectory(dir=runtime, prefix='nu-import-') as d:
        path = Path(d) / (ident+'.conf')
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as f:
            f.write(data)
        conn = NM.conn_wireguard_import(str(path))
    setting = conn.get_setting_connection()
    wg = conn.get_setting_by_name('wireguard')
    if not setting or not wg or not wg.get_private_key() or not wg.get_peers_len():
        raise ValueError('Incomplete WireGuard configuration')
    setting.props.id = ident
    setting.props.interface_name = ident
    setting.props.autoconnect = False
    if not setting.add_permission('user', owner, None):
        raise ValueError('Could not restrict this profile to its owner')
    if not conn.verify() or setting.get_autoconnect() or setting.get_num_permissions() != 1:
        raise ValueError('Invalid network profile')
    return conn


def save_profile(filename):
    # This operation is reachable only from the explicit file chooser and
    # confirmation dialog. There is deliberately no activation call.
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    NM, client = nm()
    from gi.repository import GLib
    profile = prepare(NM, client, filename)
    loop = GLib.MainLoop()
    saved = []
    def finish(source, result, *_):
        try:
            actual = source.add_connection_finish(result)
            setting = actual.get_setting_connection()
            if (actual.get_uuid() == profile.get_uuid() and actual.get_connection_type() == 'wireguard'
                    and not setting.get_autoconnect() and setting.get_num_permissions() == 1):
                saved.append(actual.get_id())
        except Exception:
            pass
        finally:
            loop.quit()
    client.add_connection_async(profile, True, None, finish, None)
    loop.run()
    if not saved or not re.fullmatch('nu-wg[0-9]{1,3}', saved[0]):
        raise OSError('Check NetworkManager')
    return saved[0]


if __name__ == '__main__' and sys.platform.startswith('linux'):
    try:
        if sys.argv[1:] == ['--import']:
            raw = sys.stdin.buffer.read(8193)
            if not raw or len(raw)>8192:
                raise ValueError('Invalid location')
            result = {'saved': save_profile(Path(os.fsdecode(raw)))}
        elif sys.argv[1:] == ['--status']:
            result = linux_status()
        else:
            raise ValueError('Invalid operation')
        print(json.dumps(result))
    except Exception:
        # Never echo libnm parser errors, input, names or file locations.
        print('{}')
        raise SystemExit(2)
