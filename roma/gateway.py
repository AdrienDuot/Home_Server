"""Passerelle Roma. Seul ce processus écoute sur le réseau privé."""
import base64
import hmac
import http.client
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

BRANCH = 'codex/mise-en-scene-estia'
REMOTE = 'git@github.com:AdrienDuot/webtoon.git'
STORE = 'roma/production/commentaires.json'
ROOT = Path('/data/repo')
LOCK = threading.Lock()
WAKE = threading.Event()
ERRORS = (OSError, subprocess.SubprocessError, ValueError, http.client.HTTPException)
status = 'pending'
child = None


def git(*args, cwd=None, timeout=60):
    return subprocess.run(['git', *args], cwd=cwd or ROOT, check=True,
                          stdout=subprocess.PIPE, text=True, timeout=timeout).stdout.strip()


def commit(action='actualisation'):
    global status
    if git('status', '--porcelain', '--', STORE):
        git('commit', '--only', '-m', '[Roma] Commentaires · ' + action, '--', STORE)
        status = 'pending'
        WAKE.set()


def sync():
    global status
    commit()
    git('fetch', 'origin', BRANCH, timeout=300)
    remote = git('rev-parse', 'FETCH_HEAD')
    ahead, behind = map(int, git('rev-list', '--left-right', '--count', 'HEAD...' + remote).split())
    if ahead and behind:
        status = 'conflict'
    elif ahead:
        git('push', 'origin', 'HEAD:refs/heads/' + BRANCH)
        status = 'synced'
        remote = git('rev-parse', 'HEAD')
    else:
        status = 'available' if behind else 'synced'
    return remote


def worker():
    global status
    while True:
        WAKE.wait(60)
        WAKE.clear()
        with LOCK:
            if child.poll() is not None:
                os._exit(1)  # Compose redémarre la passerelle et le serveur ensemble.
            if status in ('pending', 'conflict'):
                try:
                    sync()
                except ERRORS as exc:
                    status = 'pending'
                    print('Synchronisation en attente', exc)


def backend(path, body=None, port=8100, method='GET'):
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=60)
    try:
        conn.request(method, path, body, {'Content-Type': 'application/json'})
        resp = conn.getresponse()
        return resp.status, resp.getheader('Content-Type'), resp.read()
    finally:
        conn.close()


def stop(proc):
    proc.terminate()
    try:
        proc.wait(5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def start(root, port=8100):
    proc = subprocess.Popen([sys.executable, 'scripts/servir-atelier.py', '--port', str(port)],
                            cwd=root, env={'PYTHONDONTWRITEBYTECODE': '1', 'PATH': os.defpath})
    try:
        for _ in range(100):
            if proc.poll() is not None:
                break
            try:
                code, _, html = backend('/roma/', port=port)
                if code != 200 or b'production.js' not in html:
                    break
                code, _, data = backend('/api/production', port=port)
                if code == 200 and 'commentaires' in json.loads(data):
                    return proc
                break
            except ConnectionRefusedError:
                time.sleep(.1)
        raise ValueError('Roma indisponible')
    except Exception:
        stop(proc)
        raise


def deploy():
    global child, status
    remote = sync()
    old = git('rev-parse', 'HEAD')
    if old == remote:
        return
    if git('status', '--porcelain', '--untracked-files=no'):
        raise ValueError('Modifications locales')
    stage = ROOT.parent / 'candidate'
    git('worktree', 'prune', '--expire', 'now')
    if stage.exists():
        git('worktree', 'remove', '--force', str(stage))
    git('worktree', 'add', '--detach', str(stage), remote, timeout=300)
    try:
        if status == 'conflict':
            # Rejouer uniquement les commentaires si le PC a changé le code entre-temps.
            base = git('merge-base', old, remote)
            if (git('diff', '--name-only', base, remote, '--', STORE)
                    or git('diff', '--name-only', base, old) != STORE):
                raise ValueError('Conflit Git')
            git('cherry-pick', base + '..' + old, cwd=stage)
        stop(start(stage, 8101))
        target = git('rev-parse', 'HEAD', cwd=stage)
    finally:
        git('worktree', 'remove', '--force', str(stage), timeout=300)
    stop(child)
    try:
        git('checkout', '--detach', target, timeout=300)
        child = start(ROOT)
    except Exception:
        git('checkout', '--force', '--detach', old, timeout=300)
        child = start(ROOT)
        raise
    status = 'pending'
    WAKE.set()


class Gateway(BaseHTTPRequestHandler):
    def send(self, code, data, mime='application/json'):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(code)
        if code == 401:
            self.send_header('WWW-Authenticate', 'Basic realm="Roma"')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'SAMEORIGIN')
        self.send_header('Content-Type', mime or 'application/octet-stream')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(data)

    def handle_request(self):
        host = self.headers.get('Host')
        if host not in hosts or len(self.headers.get_all('Host', [])) != 1:
            return self.send(403, {})
        if not hmac.compare_digest(self.headers.get('Authorization', '').encode(), auth):
            return self.send(401, {})
        path = urlsplit(self.path).path
        body = None
        if self.command == 'POST':
            origin = self.headers.get('Origin')
            if (origin not in origins or urlsplit(origin).netloc != host
                    or self.headers.get_content_type() != 'application/json'):
                return self.send(403, {})
            if path not in ('/api/git/pull', '/api/production/commentaires'):
                return self.send(404, {})
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 100000:
                return self.send(413, {})
            body = self.rfile.read(size)
            if not isinstance(json.loads(body), dict):
                return self.send(400, {})
        with LOCK:
            self.route(path, body)

    def route(self, path, body):
        if path in ('/', '/roma'):
            path = '/roma/'
        if path.startswith(('/roma/', '/docs/webtoon/')):
            file = ROOT / unquote(path).lstrip('/')
            if any(p.startswith('.') for p in file.parts) or not file.resolve().is_relative_to(ROOT):
                return self.send(404, {})
            if any(p.is_symlink() for p in (file, *file.parents)):
                return self.send(404, {})
            if file.is_dir() and (not path.endswith('/') or not (file / 'index.html').is_file()):
                return self.send(404, {})
            return self.send_backend(path)
        if path == '/api/git/status' or (path == '/api/git/pull' and body):
            if body:
                deploy()
            return self.send(200, dict(branch=BRANCH, version=git('rev-parse', '--short', 'HEAD'),
                                       status=status))
        if path in ('/api/production', '/api/production/commentaires', '/api/montage'):
            return self.send_backend(path, body)
        self.send(404, {})

    def send_backend(self, path, body=None):
        code, mime, data = backend(path, body, method=self.command)
        if path in ("/roma/", "/roma/index.html"):
            data = data.replace(b'id="git-panel" hidden', b'id="git-panel"', 1)
        if path.startswith('/api/production'):
            action = json.loads(body).get('action') if body else None
            commit({'create': 'ajout', 'edit': 'modification', 'delete': 'suppression',
                    'reply': 'réponse'}.get(action, 'actualisation'))
        self.send(code, data, mime)

    def do_GET(self):
        global status
        self.connection.settimeout(30)
        try:
            self.handle_request()
        except (BrokenPipeError, ConnectionResetError):
            return
        except ERRORS as exc:
            print('Erreur Roma', exc)
            if status == 'conflict':
                message = 'Conflit Git. Commentaires conservés sur le serveur. Vérifiez les deux versions.'
            else:
                message = 'Opération interrompue. Vérifiez la connexion et les journaux de Roma.'
                status = 'pending'
            self.send(409, {'error': message})

    do_POST = do_HEAD = do_GET


if __name__ == '__main__':
    origins = set(os.environ['ROMA_ORIGINS'].split(','))
    hosts = {urlsplit(o).netloc for o in origins}
    password = Path('/keys/password').read_bytes().strip()
    if not password:
        sys.exit('Mot de passe manquant')
    auth = b'Basic ' + base64.b64encode(b'roma:' + password)
    if not ROOT.exists():
        git('clone', '--single-branch', '--branch', BRANCH, REMOTE, str(ROOT),
            cwd=ROOT.parent, timeout=3600)
    git('config', 'user.name', 'Roma Home Server')
    git('config', 'user.email', 'roma@localhost')
    child = start(ROOT)
    WAKE.set()
    threading.Thread(target=worker, daemon=True).start()
    ThreadingHTTPServer(('0.0.0.0', 8000), Gateway).serve_forever()
