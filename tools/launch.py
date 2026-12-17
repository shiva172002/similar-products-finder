"""Start the local app and open the browser after a successful health check."""

import json
import socket
import threading
import time
import webbrowser
from urllib.error import URLError
from urllib.request import urlopen

import uvicorn

HOST, PORT = "127.0.0.1", 8000
URL = f"http://{HOST}:{PORT}/"


def is_ready() -> bool:
    """An open port alone doesn't tell us whether the dataset has loaded."""
    try:
        with urlopen(URL + "health", timeout=1) as response:
            health = json.load(response)
            return isinstance(health, dict) and health.get("engine_status") == "ready"
    except (URLError, OSError, ValueError):
        return False


def open_when_ready() -> None:
    for _ in range(120):
        if is_ready():
            webbrowser.open(URL)
            return
        time.sleep(0.5)
    print("Check the server log and open", URL + "health")


def main() -> None:
    with socket.socket() as probe:
        if probe.connect_ex((HOST, PORT)) == 0:
            if is_ready():
                webbrowser.open(URL)
                return
            raise SystemExit(
                f"Port {PORT} is busy. Check {URL}health before restarting."
            )
    threading.Thread(target=open_when_ready, daemon=True).start()
    uvicorn.run("backend.main:app", host=HOST, port=PORT)


if __name__ == "__main__":
    main()
