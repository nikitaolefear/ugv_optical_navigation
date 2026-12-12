"""Locate the Stage B dependency bytes named by the independent report."""
from __future__ import annotations

import hashlib
from pathlib import Path

PINS = {
    'frontend/auth/web_hmi/telemetry_bridge.py': 'c0d42266fb63ba1684b0bf780b70da4803a4c546be5e150882e43934ccffce12',
    'frontend/disarm_control/gateway.py': 'acda624468bc5f3f72362f2e7fa3f818a849e5097a66940842cb080310de13fc',
    'frontend/disarm_control/ipc.py': '3512fd0a81a2952396f60433737c4cdc3eb4d74a9ffa9f039d58106bcfad3e25',
    'owner/disarm_control/ipc.py': 'c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf',
    'owner/owner/web_hmi/fc_boot_guard.py': 'f6630fcbd5d150acd7b1a38a29ad5634b0fb7d1d2d757933b52861f1b691acf2',
    'owner/owner/web_hmi/pixhawk_telemetry.py': '4466012cde00d879b486e522b21045380541d75b4151067796b431fb8eec5b71',
    'owner/production_stop/bench_brake_link.py': '1b84d71e4766c57aa8ca95534930199001e7db1674ff0ab5f199ebe8047600af',
    'owner/production_stop/brake_link.py': '19dc0a538a50dccbf2c6b00dfc36f967fcb983efa0e41d0ae51c42636af2a1ae',
    'owner/production_stop/control_authority.py': '22ab653978888c99bc0286fabec801f4ff3a581bebcb92a775b8e794d03139bb',
    'owner/production_stop/owner_bridge.py': 'b9135d9d6448feb079bd8179de6c3a6aa48a6953c4875cfb766de4860c6accdd',
    'owner/production_stop/web_manual_link.py': '329f8e4d842b1906e22f4cd3a66bdc6ee89ef726a026eec81300b6029955b9b1',
}
ROOTS = [
    Path(r'C:\Users\user\UGV-Day30\day41-stage-d613'),
    Path(r'C:\Users\user\UGV-Day30\d63-isolated'),
    Path(r'C:\Users\user\Documents\UGV-Day36-secure-20261207\pi-baseline'),
    Path(r'C:\Users\user\UGV-Day30\work'),
]
WANTED = set(PINS.values())


def main():
    found = {digest: [] for digest in WANTED}
    for root in ROOTS:
        if not root.exists():
            continue
        for path in root.rglob('*'):
            if not path.is_file() or path.suffix not in {'.py', '.js'}:
                continue
            if any(part in {'.git', '__pycache__', 'node_modules'} for part in path.parts):
                continue
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest in found and len(found[digest]) < 3:
                found[digest].append(str(path))
    for name, digest in PINS.items():
        print(name, digest, 'FOUND' if found[digest] else 'MISSING')
        for path in found[digest]:
            print(' ', path)


if __name__ == '__main__':
    main()
