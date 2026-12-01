"""Use real HMI login, RBAC and CSRF. No physical commands or real IPC."""
import re
import sqlite3
import unittest
import uuid
from unittest.mock import Mock, patch

from web_hmi.app import create_app
from web_hmi.test_support import CONFIG, PASSWORD, TestEnvironment


class DirectWebHmiTests(unittest.TestCase):
    def setUp(self):
        self.env = TestEnvironment()
        self.addCleanup(self.env.close)
        self.env.store.add_user('viewer', PASSWORD, 'observer')
        with sqlite3.connect(self.env.store.db_path) as db:
            db.execute("INSERT INTO role_permissions VALUES ('admin', 'pixhawk.brakes')")
        self.gateway = Mock()
        self.gateway.call.side_effect = lambda op, user, request: {
            'ok': True, 'command': dict(id=request, actor_id=user['id'], state='REQUESTED'),
        }
        self.app = create_app(config=CONFIG, auth_store=self.env.store, disarm_client=self.gateway)
        patcher = patch('web_hmi.telemetry_bridge.TelemetryBridge.brakes',
                        return_value=dict(service_mode='WEB', release_blocker=None))
        patcher.start()
        self.addCleanup(patcher.stop)

    def login(self, name):
        client = self.app.test_client()
        page = client.get('/login')
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', page.text)[1]
        self.assertEqual(client.post('/login', data=dict(
            username=name, password=PASSWORD, csrf_token=csrf)).status_code, 303)
        csrf = re.search(r'<meta name="csrf-token" content="([^"]+)"', client.get('/').text)[1]
        return client, {'X-CSRF-Token': csrf}

    def test_keep_is_bound_to_originating_authenticated_session(self):
        release = '/api/pixhawk/brakes/release'
        keep = '/api/pixhawk/brakes/keep'
        first, first_token = self.login('testadmin')
        second, second_token = self.login('testadmin')
        request = dict(request_id=str(uuid.uuid4()))
        response = first.post(release, json=dict(request, confirmed=True), headers=first_token)
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json['mode'], 'WEB')
        self.assertEqual(first.post(keep, json=request, headers=first_token).status_code, 202)
        second.post(keep, json=request, headers=second_token)
        ids = [call.args[2] for call in self.gateway.call.call_args_list]
        self.assertEqual(ids[0], ids[1])
        self.assertNotEqual(ids[0], ids[2])

    def test_keep_requires_session_permission_and_csrf(self):
        keep = '/api/pixhawk/brakes/keep'
        request = dict(request_id=str(uuid.uuid4()))
        self.assertEqual(self.app.test_client().post(keep, json=request).status_code, 401)
        viewer, viewer_token = self.login('viewer')
        self.assertEqual(viewer.post(keep, json=request, headers=viewer_token).status_code, 403)
        admin, admin_token = self.login('testadmin')
        self.assertEqual(admin.post(keep, json=request).status_code, 403)
        self.assertEqual(admin.post(keep, json=request, headers=dict(
            admin_token, Origin='https://other.invalid')).status_code, 403)
        self.gateway.call.assert_not_called()
