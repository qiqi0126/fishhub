#!/usr/bin/env python3
"""Smoke test for FishHub: starts the server in a temp copy on a random port."""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p

def fetch(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=5) as r:
        return r.status, r.read()

def main():
    with tempfile.TemporaryDirectory() as td:
        work = Path(td) / "app"
        shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "__pycache__", "tests"))
        port = free_port()
        env = os.environ.copy()
        env.update({
            "FISHHUB_PORT": str(port),
            "FISHHUB_ADMIN_PASSWORD": "TestPass-9f3a7c",
            "FISHHUB_MASTER_TOKEN": "test-master-token-9f3a7c",
        })
        proc = subprocess.Popen([sys.executable, "hub_server.py"], cwd=work, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            base = f"http://127.0.0.1:{port}"
            for _ in range(50):
                if proc.poll() is not None:
                    raise RuntimeError("server exited: " + (proc.stderr.read() or ""))
                try:
                    status, _ = fetch(base + "/")
                    break
                except Exception:
                    time.sleep(0.2)
            else:
                raise RuntimeError("server did not start")
            for path in ("/", "/get", "/manifest.json", "/sw.js", "/static/icons/icon-192.png"):
                status, body = fetch(base + path)
                assert status == 200 and body, f"{path} -> {status}"
            payload = json.dumps({"password": "TestPass-9f3a7c"}).encode()
            status, body = fetch(base + "/api/login", data=payload,
                                 headers={"Content-Type": "application/json"})
            assert status == 200 and body
            token = json.loads(body).get("token") or json.loads(body).get("access_token")
            assert token, "no token in login response"
            status, body = fetch(base + "/api/status", headers={"X-Token": token})
            assert status == 200 and json.loads(body) is not None
            print("fishhub smoke test: OK")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

if __name__ == "__main__":
    main()
