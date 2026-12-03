"""Minimal offline HMI host for LinearSimulator (no Pixhawk / no real motion)."""
from __future__ import annotations

import json
import uuid
from pathlib import Path

from flask import Flask, Response, jsonify, request, send_from_directory

try:
    from .linear_simulator import LinearSimulator, TransitionError
except ImportError:
    from linear_simulator import LinearSimulator, TransitionError

HERE = Path(__file__).resolve().parent
FRONTEND = HERE / 'frontend'


def create_app(simulator: LinearSimulator | None = None) -> Flask:
    sim = simulator or LinearSimulator()
    app = Flask(__name__)

    @app.get('/')
    def index():
        html = (FRONTEND / 'demo_index.html').read_text(encoding='utf-8')
        return Response(html, mimetype='text/html')

    @app.get('/static/<path:name>')
    def static_files(name: str):
        return send_from_directory(FRONTEND, name)

    @app.get('/api/status')
    def status():
        return jsonify(sim.snapshot())

    @app.post('/api/command')
    def command():
        body = request.get_json(force=True, silent=True) or {}
        try:
            return jsonify(sim.command(body, actor={'id': 0, 'name': 'demo'}))
        except TransitionError as exc:
            return jsonify({'error': str(exc), 'status': sim.snapshot()}), 409

    @app.get('/api/session')
    def session():
        return jsonify({'ok': True, 'demo': True, 'csrf': str(uuid.uuid4())})

    return app


def main() -> None:
    app = create_app()
    # Local only.
    app.run(host='127.0.0.1', port=8765, debug=False)


if __name__ == '__main__':
    main()
