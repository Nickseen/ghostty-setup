#!/usr/bin/env python3
"""Persistent completion-notification switch shared by every Codex pane."""
import argparse
import fcntl
import os
from pathlib import Path
import subprocess
import tempfile


def state_path(home=None):
    return (Path.home() if home is None else Path(home)) / '.config/ghostty-setup/notifications'


def enabled(path):
    try:
        return path.read_text().strip() == 'on'
    except FileNotFoundError:
        return True


def change(path, action):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        value = not enabled(path) if action == 'toggle' else action == 'on'
        fd, pending = tempfile.mkstemp(dir=path.parent, prefix='.notifications-')
        try:
            with os.fdopen(fd, 'w') as stream:
                stream.write('on\n' if value else 'off\n')
            os.replace(pending, path)
        finally:
            Path(pending).unlink(missing_ok=True)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['status', 'toggle', 'on', 'off'], nargs='?', default='status')
    args = parser.parse_args()
    path = state_path()
    if args.action == 'status':
        print('🔔' if enabled(path) else '🔕')
        return
    change(path, args.action)
    # Refresh all attached clients on all this user's tmux sockets, without
    # changing layouts, selecting panes or sending anything to running programs.
    tmux = Path.home() / '.local/opt/tmux-balanced/3.8/bin/tmux'
    if tmux.is_file():
        for socket in (Path('/private/tmp') / ('tmux-' + str(os.getuid()))).glob('*'):
            if not socket.is_socket():
                continue
            try:
                clients = subprocess.run([str(tmux), '-S', str(socket), 'list-clients', '-F', '#{client_name}'],
                                         capture_output=True, text=True, timeout=2)
                for client in clients.stdout.splitlines():
                    subprocess.run([str(tmux), '-S', str(socket), 'refresh-client', '-t', client, '-S'],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
            except (OSError, subprocess.TimeoutExpired):
                continue


if __name__ == '__main__':
    main()
