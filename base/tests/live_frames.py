"""What an open ``/api/live`` stream sends for one of its queries, run as the stream runs it, in the test's own thread
and transaction."""

from unittest import mock

from live import batch
from live.executor import Stream, Subscription


def live_frame(stream: Stream, sub: Subscription) -> bytes | None:
    """The frame ``stream`` sends for ``sub`` when its batch runs it; ``None`` when its result did not change."""
    stream.subs[sub.id] = sub
    frames: list[bytes | None] = []
    # A batch closes its thread's connections when it ends: here that thread is the test's, inside its transaction.
    with mock.patch.object(batch, "close_old_connections"):
        batch.run(stream, [sub], lambda _sub, frame: frames.append(frame))
    (frame,) = frames
    return frame
