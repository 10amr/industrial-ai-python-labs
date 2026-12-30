"""Opt-in output publication: never replace an existing destination."""
import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path


def _cleanup_warning(operation, temporary, exc):
    # A secondary cleanup failure cannot be allowed to mask a primary error
    # or report a successfully published file as a failed publication.
    try:
        print(f"Warning: could not {operation} temporary output {temporary}: {exc}",
              file=sys.stderr)
    except (OSError, ValueError):
        pass


@contextmanager
def new_output(path):
    destination = Path(path)
    if os.path.lexists(destination):
        raise FileExistsError(f"Output already exists: {destination}")
    stream = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         prefix=".industrial-ai-", dir=destination.parent,
                                         delete=False)
    temporary = Path(stream.name)
    try:
        yield stream
        stream.flush()
        stream.close()
        # Atomic new-file publication; fail closed if links are unavailable.
        os.link(temporary, destination)
    finally:
        # A complete destination (if published) is not reverted by cleanup.
        try:
            stream.close()
        except OSError as exc:
            _cleanup_warning("close", temporary, exc)
        try:
            temporary.unlink(missing_ok=True)
        except OSError as exc:
            _cleanup_warning("remove", temporary, exc)
