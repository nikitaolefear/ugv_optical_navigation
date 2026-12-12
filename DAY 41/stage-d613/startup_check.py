"""Clean HMI startup and authorized mission status. No mission start."""
from __future__ import annotations

import os
import re
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRONTEND = HERE / 'startup' / 'frontend'
sys.path[:0] = [str(HERE / 'runtime'), str(FRONTEND), str(FRONTEND / 'auth' / 'web_hmi')]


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


class Engine:
    def request(self, actor_id, actor, request_id):
        raise AssertionError('DISARM is not part of this check')

    def status(self, actor_id, request_id):
        raise AssertionError('DISARM status is not part of this check')


def main():
    from disarm_control.gateway import CommandGateway
    from disarm_control.ipc import OwnerClient as FrontendClient
    from disarm_control.ipc import OwnerServer as FrontendServer
    from owner_ipc.ipc import OwnerServer as OwnerBackend
    import app

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        owner_dir = root / 'owner'
        gateway_dir = root / 'gateway'
        owner_dir.mkdir(mode=0o700)
        gateway_dir.mkdir(mode=0o700)
        owner_socket = owner_dir / 'backend.sock'
        gateway_socket = gateway_dir / 'ingress.sock'
        owner = OwnerBackend(Engine(), owner_socket, allowed_uid=os.getuid(),
                             mission_operations={'MISSION_STATUS': owner_status})
        owner.start()
        gateway = CommandGateway(FrontendClient(owner_socket))
        ingress = FrontendServer(gateway, gateway_socket, allowed_uid=os.getuid(),
                                 mission_operations={'MISSION_STATUS': gateway.mission_status})
        ingress.start()
        try:
            time.sleep(0.05)
            os.environ['UGV_HMI_STATE_DIR'] = str(root / 'state')
            os.environ['UGV_DISARM_GATEWAY_SOCKET'] = str(gateway_socket)
            created = app.create_app(config={
                'PUBLIC_ORIGIN': 'http://127.0.0.1',
                'COOKIE_SECURE': False,
                'AUTH_STATE_DIR': str(root / 'state'),
                'DISARM_GATEWAY_SOCKET': str(gateway_socket),
            })
            rules = {rule.rule for rule in created.url_map.iter_rules()}
            print('CREATE_APP', 'ok')
            print('MISSION_ROUTE', '/api/mission/status' in rules)
            client = created.test_client()
            anonymous = client.get('/api/mission/status', headers={'Host': '127.0.0.1'})
            print('ANONYMOUS', anonymous.status_code, anonymous.get_json(silent=True))
            store = created.extensions['auth_store']
            store.add_user('admin', 'admin-password-12', 'admin', first=True)
            store.add_user('operator', 'operator-password-1', 'operator')
            login_page = client.get('/login', headers={'Host': '127.0.0.1'})
            print('LOGIN_PAGE', login_page.status_code)
            match = re.search(r'name="csrf_token" value="([^"]+)"', login_page.get_data(as_text=True))
            csrf = match.group(1) if match else ''
            login = client.post('/login', data={
                'username': 'operator', 'password': 'operator-password-1', 'csrf_token': csrf,
            }, headers={'Host': '127.0.0.1', 'Origin': 'http://127.0.0.1'})
            print('LOGIN', login.status_code)
            status = client.get('/api/mission/status', headers={'Host': '127.0.0.1'})
            body = status.get_json(silent=True)
            print('STATUS', status.status_code, body)
            if status.status_code != 200 or not isinstance(body, dict):
                raise SystemExit('authorized mission status failed')
            if body.get('runtime') != 'owner' or body.get('start_allowed') is not False:
                raise SystemExit('mission desk did not confirm the blocked owner runtime')
            if body.get('auto_resume') is not False or body.get('real_launch') is not False:
                raise SystemExit('mission desk did not keep the start block')
        finally:
            ingress.close()
            owner.close()


if __name__ == '__main__':
    main()
