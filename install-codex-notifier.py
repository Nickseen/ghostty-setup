#!/usr/bin/env python3
"""Build and install a small macOS notification app with a stable bundle identifier."""
import hashlib
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
from setup_support import ROOT, atomic_write

IDENTIFIER = 'com.nickseen.ghostty-setup.notifications'

def install(home=None):
    home = Path.home() if home is None else Path(home)
    target = home / '.local/share/ghostty-setup/Codex Notifications.app'
    digest = hashlib.sha256((ROOT/'codex-notifier.swift').read_bytes()).hexdigest()
    stamp = target/'Contents/Resources/source.sha256'
    binary = target/'Contents/MacOS/codex-notify'
    if stamp.is_file() and stamp.read_text().strip() == digest and binary.is_file():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.notifier-', dir=target.parent) as tmp:
        staged = Path(tmp)/target.name
        executable = staged/'Contents/MacOS/codex-notify'
        executable.parent.mkdir(parents=True)
        subprocess.run(['swiftc', '-O', '-module-cache-path', str(ROOT/'.build/swift-module-cache'),
                        str(ROOT/'codex-notifier.swift'), '-o', str(executable)],check=True)
        info = {'CFBundleIdentifier':IDENTIFIER, 'CFBundleName':'Codex Notifications',
                'CFBundleDisplayName':'Codex Notifications', 'CFBundleExecutable':'codex-notify',
                'CFBundlePackageType':'APPL', 'CFBundleVersion':'1', 'CFBundleShortVersionString':'1.0',
                'LSUIElement':True, 'LSMinimumSystemVersion':'13.0'}
        (staged/'Contents/Info.plist').write_bytes(plistlib.dumps(info))
        atomic_write(staged/'Contents/Resources/source.sha256',digest+'\n')
        subprocess.run(['codesign','--force','--sign','-','--identifier',IDENTIFIER,str(staged)],check=True)
        if target.exists():
            backup=target.with_suffix('.app.previous')
            if backup.exists():shutil.rmtree(backup)
            os.replace(target,backup)
        os.replace(staged,target)
    subprocess.run(['/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister','-f',str(target)],check=True)
    return target

if __name__=='__main__': print(install())
