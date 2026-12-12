"""Test autonome avec un clone webtoon local et un dépôt distant temporaire."""
import http.client
import json
import os
import shutil
import tempfile
import threading
import unittest
from pathlib import Path

import gateway as g


class RomaTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        source = Path(os.environ['WEBTOON'])
        g.ROOT = folder / 'repo'
        g.ROOT.mkdir()
        for name in ('scripts/servir-atelier.py', 'scripts/atelier_production.py',
                     'scripts/atelier_montage.py', 'roma/index.html', 'roma/production.js'):
            target = g.ROOT / name
            target.parent.mkdir(exist_ok=True)
            shutil.copy(source / name, target)
        base = g.ROOT / 'roma/production'
        base.mkdir()
        (g.ROOT / g.STORE).write_text('{"version":1,"commentaires":[]}')
        # Jeu minimal de documents pour le catalogue des huit étapes.
        import runpy
        steps = runpy.run_path(str(g.ROOT / 'scripts/atelier_production.py'))['STEPS']
        for ident, _, _, docs, preview in steps:
            for name in docs + ([preview] if preview else []):
                (base / name).parent.mkdir(exist_ok=True, parents=True)
                (base / name).write_text('Test')
        for name in ('montage.json', 'cases.json'):
            (base / '05-montage-lecture/episode-01' / name).write_text('{}')
        g.git('init', '-b', g.BRANCH)
        g.git('config', 'user.name', 'Test')
        g.git('config', 'user.email', 'test@localhost')
        g.git('add', '.')
        g.git('commit', '-m', 'base')
        self.remote = folder / 'origin'
        g.git('clone', '--bare', '.', str(self.remote))
        g.git('remote', 'add', 'origin', str(self.remote))
        g.child = g.start(g.ROOT)
        self.addCleanup(lambda: g.stop(g.child))
        g.auth = b'Basic dGVzdA=='
        g.origins = {'http://test'}
        g.hosts = {'test'}
        server = g.ThreadingHTTPServer(('127.0.0.1', 0), g.Gateway)
        self.port = server.server_port
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def request(self, path, data=None, code=200, **headers):
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        conn.request('GET' if data is None else 'POST', path,
                     None if data is None else json.dumps(data),
                     {'Host': 'test', 'Authorization': g.auth, 'Origin': 'http://test',
                      'Content-Type': 'application/json', **headers})
        resp = conn.getresponse()
        body = resp.read()
        conn.close()
        self.assertEqual(resp.status, code, body[:100])
        return body

    def computer_push(self, name, content):
        old = g.git('rev-parse', 'HEAD')
        g.git('checkout', '--detach', 'FETCH_HEAD')
        (g.ROOT / name).write_text(content)
        g.git('commit', '-am', 'PC')
        g.git('push', 'origin', 'HEAD:refs/heads/' + g.BRANCH)
        g.git('checkout', '--detach', old)

    def test_full(self):
        self.request('/roma/', code=401, Authorization='')
        self.request('/api/git/pull', {}, 403, Origin='https://other')
        self.request('/roma/%2e%2e/.git/config', code=404)
        self.assertIn(b'id="git-panel" style', self.request('/roma/'))
        state = json.loads(self.request('/api/production'))
        path = '/api/production/commentaires'
        payload = dict(action='create', step='01', request_id='a', texte='Test',
                       source_hash=state['steps'][0]['hash'])
        self.request(path, payload)
        self.request(path, payload)
        self.assertEqual(g.git('rev-list', '--count', 'HEAD'), '2')
        self.assertEqual(g.git('diff', '--name-only', 'HEAD~'), g.STORE)
        g.git('remote', 'set-url', 'origin', str(self.remote)+'-offline')
        with self.assertRaises(g.subprocess.CalledProcessError):
            g.sync()
        self.assertEqual(g.status, 'pending')
        g.git('remote', 'set-url', 'origin', str(self.remote))
        g.sync()
        self.assertEqual(g.git('rev-parse', 'HEAD', cwd=self.remote), g.git('rev-parse', 'HEAD'))
        g.sync()
        self.computer_push('roma/index.html', '<script src="production.js"></script>V2')
        self.request(path, dict(payload, request_id='b'))
        self.request('/api/git/pull', {})
        self.assertIn(b'V2', self.request('/roma/'))
        g.sync()
        self.assertEqual(len(json.loads(self.request('/api/production'))['commentaires']), 2)
        g.sync()
        self.computer_push('scripts/servir-atelier.py', 'raise SystemExit(1)')
        self.request('/api/git/pull', {}, 409)
        self.assertIn(b'V2', self.request('/roma/'))
        self.computer_push(g.STORE, '{}')
        self.request(path, dict(payload, request_id='c'))
        self.request('/api/git/pull', {}, 409)
        self.assertEqual(g.status, 'conflict')
        self.assertEqual(len(json.loads(self.request('/api/production'))['commentaires']), 3)


if __name__ == '__main__':
    unittest.main()
