"""Mission desk IPC check using the production IPC classes. No Pi, no mission start."""
from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE / 'runtime'))

from disarm_control.ipc import OwnerClient as FrontendClient  # noqa: E402
from disarm_control.ipc import OwnerServer as FrontendServer  # noqa: E402
from owner_ipc.ipc import OwnerServer as OwnerBackend  # noqa: E402


class Gateway:
    def __init__(self, backend):
        self.backend = backend

    def request(self, actor_id, actor, request_id):
        raise AssertionError('DISARM is not part of this check')

    def status(self, actor_id, request_id):
        raise AssertionError('DISARM status is not part of this check')

    def mission_status(self, actor_id, actor, request_id, payload):
        reply = self.backend.call('MISSION_STATUS', {'id': actor_id, 'username': actor},
                                  request_id, payload=payload)
        if reply.get('ok') is not True:
            raise RuntimeError(reply.get('error') or 'OWNER_UNAVAILABLE')
        return reply['command']


def owner_status(actor_id, actor, request_id, payload):
    del actor, payload
    return {
        'id': request_id,
        'actor_id': actor_id,
        'runtime': 'owner',
        'closed': False,
        'generation': 1,
        'state': 'inactive',
        'mission_id': '',
        'real_hardware': False,
        'auto_resume': False,
        'physical_stop': 'UNKNOWN',
    }


class MissionDeskIpcTests(unittest.TestCase):
    def test_authorized_status_crosses_gateway_to_owner_runtime(self):
        if os.name != 'posix':
            self.skipTest('Unix IPC requires Linux')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            owner_dir = root / 'owner'
            gateway_dir = root / 'gateway'
            owner_dir.mkdir(mode=0o700)
            gateway_dir.mkdir(mode=0o700)
            owner_socket = owner_dir / 'backend.sock'
            gateway_socket = gateway_dir / 'ingress.sock'
            class Engine:
                def request(self, actor_id, actor, request_id):
                    raise AssertionError('DISARM is not part of this check')

                def status(self, actor_id, request_id):
                    raise AssertionError('DISARM status is not part of this check')

            owner = OwnerBackend(Engine(), owner_socket, allowed_uid=os.getuid(),
                                 mission_operations={'MISSION_STATUS': owner_status})
            owner.start()
            backend = FrontendClient(owner_socket)
            gateway = Gateway(backend)
            ingress = FrontendServer(gateway, gateway_socket, allowed_uid=os.getuid(),
                                     mission_operations={'MISSION_STATUS': gateway.mission_status})
            ingress.start()
            try:
                time.sleep(0.05)
                client = FrontendClient(gateway_socket)
                request_id = str(uuid.uuid4())
                reply = client.call('MISSION_STATUS', {'id': 7, 'username': 'operator'},
                                    request_id, payload={})
                self.assertTrue(reply['ok'])
                self.assertEqual(reply['command']['runtime'], 'owner')
                self.assertEqual(reply['command']['state'], 'inactive')
                self.assertFalse(reply['command']['auto_resume'])
                self.assertEqual(reply['command']['physical_stop'], 'UNKNOWN')
            finally:
                ingress.close()
                owner.close()


if __name__ == '__main__':
    unittest.main()
