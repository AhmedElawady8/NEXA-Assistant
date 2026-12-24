import errno
import socket
import threading
import webbrowser

import uvicorn

HOST = "127.0.0.1"


def bind_local(sock):
    try:
        sock.bind((HOST, 8765))
    except OSError as exc:
        if exc.errno == errno.EADDRINUSE:
            raise SystemExit("Port 8765 is busy. Close the previous copy of NEXA and try again.") from exc
        if exc.errno != errno.EACCES:
            raise
        # Windows may reserve the normal port. Keep the replacement bound until shutdown.
        sock.bind((HOST, 0))
    return sock.getsockname()[1]


if __name__ == "__main__":
    with socket.socket() as sock:
        port = bind_local(sock)
        url = f"http://{HOST}:{port}"
        print("Open NEXA at", url, flush=True)
        server = uvicorn.Server(uvicorn.Config("server:app", host=HOST, port=port, access_log=False))

        def open_when_ready():
            while not server.started:
                if server.should_exit:
                    return
                threading.Event().wait(0.1)
            webbrowser.open(url)

        threading.Thread(target=open_when_ready, daemon=True).start()
        server.run(sockets=[sock])
