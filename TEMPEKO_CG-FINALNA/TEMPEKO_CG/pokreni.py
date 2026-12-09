"""Pokretanje lokalne aplikacije i collectora jednim klikom."""
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.request import urlopen
import socket

ROOT = Path(__file__).resolve().parent
URL = "http://127.0.0.1:5000"

def main():
    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", 5000)) == 0:
            print("Port 5000 je zauzet. Zatvorite prethodnu aplikaciju pa pokusajte ponovo.")
            return 1
    processes = []
    try:
        server = subprocess.Popen([sys.executable, "app.py"], cwd=ROOT)
        processes.append(server)
        for _ in range(60):
            if server.poll() is not None:
                raise RuntimeError("Flask server se nije pokrenuo.")
            try:
                with urlopen(URL, timeout=1) as response:
                    if response.status == 200:
                        break
            except OSError:
                time.sleep(0.5)
        else:
            raise RuntimeError("Aplikacija nije odgovorila na vrijeme.")
        collector = subprocess.Popen([sys.executable, "collector.py"], cwd=ROOT)
        processes.append(collector)
        print("TEMPEKO CG radi. Za zaustavljanje pritisnite Ctrl+C.", flush=True)
        webbrowser.open(URL)
        while server.poll() is None and collector.poll() is None:
            time.sleep(1)
        raise RuntimeError("Jedan od procesa je zaustavljen.")
    except KeyboardInterrupt:
        print("Zaustavljanje aplikacije...")
        return 0
    except Exception as exc:
        print(exc)
        return 1
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

if __name__ == "__main__":
    sys.exit(main())
