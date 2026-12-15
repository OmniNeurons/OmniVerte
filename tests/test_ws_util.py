"""bound_sends: a live session's send on a dead uplink must fail, not hang."""

import socket
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from services.ws_util import bound_sends


@pytest.mark.skipif(sys.platform != "win32", reason="SO_SNDTIMEO as ms is the Windows form")
def test_send_into_a_peer_that_never_reads_times_out():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    accepted = []
    threading.Thread(target=lambda: accepted.append(srv.accept()), daemon=True).start()
    client = socket.create_connection(srv.getsockname(), timeout=4)
    try:
        client.settimeout(None)          # blocking, as the engines run after setup
        client.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4096)
        bound_sends(SimpleNamespace(sock=client), seconds=0.5)
        started = time.monotonic()
        with pytest.raises(OSError):
            while time.monotonic() - started < 10:
                client.send(b"x" * 65536)
        assert time.monotonic() - started < 5
    finally:
        client.close()
        srv.close()


def test_a_fake_socket_is_left_alone():
    bound_sends(SimpleNamespace())                       # no .sock
    bound_sends(SimpleNamespace(sock=None))
    bound_sends(SimpleNamespace(sock=SimpleNamespace()))  # no setsockopt
