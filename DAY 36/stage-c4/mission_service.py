"""Isolated mission desk for the tablet panel.

Live launch stays blocked. START drives MockMotionSink only after a fresh
server confirmation. Test admission is not a production permit.
"""
from __future__ import annotations

import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-c1'))

from mission_backend import (  # noqa: E402
    ADMISSION,
    MissionBackend,
    MissionRejected,
    MissionState,
    home_target_route,
)
from mission_view import operator_view  # noqa: E402

CONFIRM_S = 15.0
STALE_S = 1.5


class DeskOwner:
    def __init__(self) -> None:
        self.stop_latch = False
        self.movement_allowed = False
        self.stop_requests = 0

    def stop(self) -> None:
        self.stop_latch = True
        self.stop_requests += 1


class MissionDesk:
    def __init__(self, clock) -> None:
        self.clock = clock
        self.owner = DeskOwner()
        self.backend = MissionBackend(self.owner)
        self.backend.attach_owner(self.owner)
        self.link_up = True
        self.owner_up = True
        self.optical_fresh = None
        self._sessions: set[str] = set()
        self._csrf: dict[str, str] = {}
        self._confirm: tuple[str, float, str] | None = None
        self._revoked = False
        self._stop_sent = False
        self._last_poll: float | None = None
        self._reconnect_blocks = False
        self._uncertain = False

    def open_session(self) -> tuple[str, str]:
        token = secrets.token_urlsafe(18)
        csrf = secrets.token_urlsafe(18)
        self._sessions.add(token)
        self._csrf[token] = csrf
        return token, csrf

    def close_session(self, token: str) -> None:
        self._sessions.discard(token)
        self._csrf.pop(token, None)

    def prepare(self, token: str, csrf: str) -> dict:
        self._auth(token, csrf)
        self._require_fresh()
        if self.backend.state in (MissionState.PREPARED, MissionState.ADMITTED, MissionState.RUNNING):
            raise MissionRejected('Місія вже відкрита')
        self.backend.activate_isolated_test()
        self.backend.prepare(home_target_route())
        self._confirm = None
        self._revoked = False
        self._stop_sent = False
        return self.view()

    def confirm(self, token: str, csrf: str) -> dict:
        self._auth(token, csrf)
        self._require_fresh()
        if self.backend.state is not MissionState.PREPARED:
            raise MissionRejected('Немає підготовленої місії')
        if self.owner.stop_latch or self._revoked:
            raise MissionRejected('Допуск відкликано')
        stamp = self.backend.mission_id or ''
        self._confirm = (secrets.token_urlsafe(18), self.clock() + CONFIRM_S, stamp)
        return self.view()

    def start(self, token: str, csrf: str, confirm_token: str) -> dict:
        self._auth(token, csrf)
        self._require_fresh()
        if self._reconnect_blocks:
            raise MissionRejected('Після відновлення зв’язку потрібна нова підготовка')
        if self.backend.state is MissionState.RUNNING:
            raise MissionRejected('Повторний START відхилено')
        if self.backend.state is not MissionState.PREPARED:
            raise MissionRejected('START потребує підготовлену місію')
        if self.owner.stop_latch or self._revoked or not self.owner_up:
            raise MissionRejected('Допуск відкликано')
        pending = self._confirm
        now = self.clock()
        if pending is None or pending[0] != confirm_token or now > pending[1]:
            self._confirm = None
            raise MissionRejected('Підтвердження прострочене')
        if pending[2] != self.backend.mission_id:
            raise MissionRejected('Підтвердження не для цієї місії')
        self.backend.admit(ADMISSION)
        self.backend.start()
        self._confirm = None
        self._uncertain = False
        return self.view()

    def cancel(self, token: str, csrf: str) -> dict:
        self._auth(token, csrf)
        self._confirm = None
        if self.backend.state in (MissionState.PREPARED, MissionState.ADMITTED):
            self.backend.cancel()
        self._reconnect_blocks = False
        return self.view()

    def stop(self, token: str, csrf: str) -> dict:
        self._auth(token, csrf)
        if not (self.link_up and self.owner_up):
            raise MissionRejected('STOP з планшета недоступний')
        self._confirm = None
        self.owner.stop()
        self.backend.stop()
        self._stop_sent = True
        return self.view()

    def revoke(self) -> None:
        self._revoked = True
        self._confirm = None

    def note_ack(self) -> None:
        """An ACK is recorded and is not a physical stop."""
        self.backend.ack_accepted = True

    def mark_poll(self) -> None:
        self._last_poll = self.clock()

    def set_link(self, up: bool) -> None:
        if self.link_up and not up:
            self._reconnect_blocks = True
        self.link_up = up
        if not up:
            self._uncertain = True

    def reset_isolated(self) -> None:
        self.owner.stop_latch = False
        self.owner.stop_requests = 0
        self.owner.mission_backend = None
        self.backend = MissionBackend(self.owner)
        self.backend.attach_owner(self.owner)
        self._confirm = None
        self._revoked = False
        self._stop_sent = False
        self._reconnect_blocks = False
        self.link_up = True
        self.owner_up = True
        self.optical_fresh = None

    def tick(self, pose: dict) -> dict:
        if self.backend.state is MissionState.RUNNING:
            self.backend.tick(pose)
            self.optical_fresh = pose.get('fresh') is True or pose.get('pose_fresh') is True
        return self.view()

    def view(self) -> dict:
        self.mark_poll()
        status = self.backend.status()
        return operator_view(status, self._facts(status))

    def stamp(self) -> str | None:
        return self.backend.mission_id

    def _facts(self, status: dict) -> dict:
        fresh = self._fresh()
        block = self._start_block(fresh)
        confirm = self._confirm
        prepared = self.backend.state is MissionState.PREPARED
        pending = confirm is not None and prepared
        allowed = (
            prepared and fresh and self.link_up and self.owner_up
            and not self.owner.stop_latch and not self._revoked
            and not self._reconnect_blocks
        )
        return {
            'confirm_pending': pending,
            'confirm_token': confirm[0] if pending else '',
            'link_up': self.link_up,
            'owner_up': self.owner_up,
            'telemetry_fresh': fresh,
            'optical_fresh': self.optical_fresh,
            'stop_sent': self._stop_sent,
            'start_block': block,
            'start_allowed': allowed,
        }

    def _start_block(self, fresh: bool) -> str:
        if not self.link_up:
            return 'Зв’язок втрачено'
        if not self.owner_up:
            return 'Owner недоступний'
        if not fresh:
            return 'Дані застарілі'
        if self.owner.stop_latch or self._stop_sent:
            return 'STOP активний'
        if self._revoked:
            return 'Допуск відкликано'
        if self._reconnect_blocks:
            return 'Після відновлення зв’язку потрібна нова підготовка'
        if self.backend.state is MissionState.RUNNING:
            return 'Місія вже виконується'
        return 'Реальний запуск заблоковано'

    def _fresh(self) -> bool:
        if self._last_poll is None:
            return False
        return self.clock() - self._last_poll <= STALE_S

    def _require_fresh(self) -> None:
        if not self.link_up:
            raise MissionRejected('Зв’язок втрачено')
        if not self.owner_up:
            raise MissionRejected('Owner недоступний')
        if not self._fresh():
            raise MissionRejected('Дані застарілі')

    def _auth(self, token: str, csrf: str) -> None:
        if token not in self._sessions or self._csrf.get(token) != csrf:
            raise MissionRejected('Потрібна авторизація')
