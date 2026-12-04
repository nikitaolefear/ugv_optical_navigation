"""Windows test-host shim: stub POSIX-only imports, then run the named unittest modules.

Not part of the payload. On the Pi run the test modules directly.
"""
import os
import sys
import types
import unittest

if sys.platform == 'win32':
    for name in ('termios', 'pty', 'tty', 'grp', 'pwd', 'fcntl'):
        sys.modules.setdefault(name, types.ModuleType(name))
simulator = sys.modules.setdefault('simulator', types.ModuleType('simulator'))
simulator.Simulator = type('Simulator', (), {})
simulator.TransitionError = type('TransitionError', (Exception,), {})
for name in ('O_NOFOLLOW', 'O_NONBLOCK', 'O_DIRECTORY'):
    if not hasattr(os, name):
        setattr(os, name, 0)
if sys.platform == 'win32':
    from pathlib import Path
    _read_text = Path.read_text

    def _host_read_text(path, *args, **kwargs):
        if path.as_posix() == '/proc/sys/kernel/random/boot_id':
            return '00000000-0000-4000-8000-000000000000\n'
        return _read_text(path, *args, **kwargs)

    Path.read_text = _host_read_text
if not hasattr(os, 'getuid'):
    os.getuid = lambda: 1000
    os.getgid = lambda: 1000

if __name__ == '__main__':
    unittest.main(module=None, argv=[sys.argv[0], '-v', *sys.argv[1:]])
