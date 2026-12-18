"""Локальный запуск двух сервисов; --check выполняет проверки и останавливает их."""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

import grpc
import requests

ROOT = Path(__file__).resolve().parent


def wait_http(url, process, timeout=20):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Сервис завершился: {process.returncode}")
        try:
            response = requests.get(url + "/openapi.json", timeout=1)
            if response.status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(0.2)
    raise TimeoutError(url)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--grpc-port", type=int, default=50051)
    parser.add_argument("--http-port", type=int, default=8000)
    parser.add_argument("--legacy-port", type=int, default=8001)
    args = parser.parse_args()
    # Не подключаемся случайно к чужому сервису на занятом порту.
    import socket
    for port in (args.grpc_port, args.http_port, args.legacy_port):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", port))
    env = {**os.environ, "PORT": str(args.grpc_port),
           "RECOMMENDATIONS_HOST": "127.0.0.1",
           "RECOMMENDATIONS_PORT": str(args.grpc_port), "PYTHONUNBUFFERED": "1"}
    processes = []
    try:
        backend = subprocess.Popen([sys.executable, "recommendations.py"],
                                   cwd=ROOT / "microservices/recommendations", env=env)
        processes.append(backend)
        with grpc.insecure_channel(f"127.0.0.1:{args.grpc_port}") as channel:
            grpc.channel_ready_future(channel).result(timeout=15)
        web = subprocess.Popen([sys.executable, "-m", "uvicorn", "marketplace:app",
                                "--host", "127.0.0.1", "--port", str(args.http_port)],
                               cwd=ROOT / "microservices/marketplace", env=env)
        processes.append(web)
        url = f"http://127.0.0.1:{args.http_port}"
        wait_http(url, web)
        print(f"Marketplace: {url}/\nOpenAPI: {url}/docs", flush=True)
        if not args.check:
            while all(p.poll() is None for p in processes):
                time.sleep(0.5)
            raise RuntimeError("Один из сервисов неожиданно остановлен")
        response = requests.get(url + "/api/v1/recommendations", params={
            "user_id": 1, "category": "science_fiction", "max_results": 2}, timeout=5)
        assert response.status_code == 200 and len(response.json()) == 2
        print("REST:", response.status_code, response.json(), flush=True)
        response = requests.get(url + "/api/v1/recommendations",
                                params={"user_id": 1, "max_results": 50}, timeout=5)
        assert response.status_code == 422
        print("Validation:", response.status_code, flush=True)
        subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT, env={
            **env, "MARKETPLACE_URL": url}, check=True)
        legacy = subprocess.Popen([sys.executable, "old_marketplace.py", str(args.legacy_port)],
                                  cwd=ROOT / "compatibility", env=env)
        processes.append(legacy)
        legacy_url = f"http://127.0.0.1:{args.legacy_port}"
        wait_http(legacy_url, legacy)
        response = requests.get(legacy_url + "/api/v1/recommendations",
                                params={"user_id": 1}, timeout=5)
        assert response.status_code == 200 and len(response.json()) == 3
        print("Old Marketplace → new Recommendations:", response.status_code,
              response.json(), flush=True)
        backend.terminate()
        backend.wait(timeout=5)
        response = requests.get(url + "/api/v1/recommendations",
                                params={"user_id": 1}, timeout=10)
        assert response.status_code == 503
        print("Stopped Recommendations:", response.status_code, response.json(), flush=True)
        assert requests.get(url + "/openapi.json", timeout=5).status_code == 200
        print("CHECK PASSED", flush=True)
    except KeyboardInterrupt:
        print("\nОстановка сервисов", flush=True)
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


if __name__ == "__main__":
    main()
