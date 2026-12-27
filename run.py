"""Local launcher for YT Outreach Studio.

Initializes the database, starts the FastAPI server on localhost,
and opens the web UI in the user's default browser.
"""

import socket
import threading
import webbrowser

import uvicorn

from app.database import init_db

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765


def find_available_port(host: str, start_port: int) -> int:
    """Find the first free TCP port starting at start_port."""
    port = start_port
    while port < start_port + 50:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex((host, port)) != 0:
                return port
        port += 1
    return start_port


def open_browser_later(url: str) -> None:
    """Open the browser slightly after Uvicorn binds the port."""
    threading.Timer(1.2, lambda: webbrowser.open(url)).start()


def main() -> None:
    """Initialize SQLite storage and launch the local web server."""
    init_db()
    port = find_available_port(DEFAULT_HOST, DEFAULT_PORT)
    url = f"http://{DEFAULT_HOST}:{port}"
    print(f"\n  YT Outreach Studio is running at: {url}")
    print("  Press CTRL+C to stop the server.\n")
    open_browser_later(url)
    uvicorn.run("app.main:app", host=DEFAULT_HOST, port=port, reload=False)


if __name__ == "__main__":
    main()
