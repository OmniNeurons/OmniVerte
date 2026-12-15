"""Socket helpers shared by the live dictation engines (no Qt, no network)."""

import logging
import socket

logger = logging.getLogger(__name__)

# A live session's sends must not block forever. After setup the engines put
# the socket in blocking mode (recv waits for the server indefinitely, which
# is normal: it may say nothing for a long while), and websocket-client has a
# single timeout for both directions — so a stalled uplink (Wi-Fi drop, VPN
# reconnect, a dead NAT entry) blocked ws.send() with no end, holding the
# session lock: the audio worker never saw the stop, finish() never ran, and
# the take sat on "processing" until stop_recording's 60 s join gave up.
# Normal sends take ~0-30 ms; 5 s of a full send buffer means the link is gone.
SEND_TIMEOUT = 5.0


def bound_sends(ws, seconds: float = SEND_TIMEOUT) -> None:
    """Cap how long one send on ``ws`` may block (receives stay unbounded).

    Sets SO_SNDTIMEO on the OS socket (Windows takes milliseconds as a DWORD):
    a send stuck past it raises TimeoutError, which the engines record as a
    network failure, and the take is replayed through the batch chain.
    Best-effort: a socket without the option (test fakes) is left as is.
    """
    sock = getattr(ws, "sock", None)
    if sock is None:
        return
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDTIMEO, int(seconds * 1000))
    except (OSError, TypeError, AttributeError) as e:
        logger.debug(f"send timeout not set: {e}")
