"""Exercise the Windows release fetcher against a loopback HTTP server."""

from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile

SCRIPT = Path(__file__).resolve().parents[1] / "offline" / "fetch-release.ps1"
DATA = bytes(range(256)) * 4096


class InterruptedDownload(BaseHTTPRequestHandler):
    ranges = []

    def do_GET(self):
        requested = self.headers.get("Range")
        self.ranges.append(requested)
        data = self.server.payload
        cut = len(data) // 2
        if len(self.ranges) == 1:
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data[:cut])
            self.wfile.flush()
            self.connection.shutdown(socket.SHUT_WR)
        elif requested == f"bytes={cut}-":
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {cut}-{len(data)-1}/{len(data)}")
            self.send_header("Content-Length", str(len(data) - cut))
            self.end_headers()
            self.wfile.write(data[cut:])
        else:
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    def log_message(self, *args):
        pass


def run(archive=None):
    with ThreadingHTTPServer(("127.0.0.1", 0), InterruptedDownload) as server, TemporaryDirectory() as folder:
        script = SCRIPT
        data = DATA
        if archive:
            data = archive.read_bytes()
            expected = archive.with_suffix(".zip.sha256").read_text().split()[0]
            assert sha256(data).hexdigest() == expected, "Candidate SHA256 mismatch"
            with ZipFile(archive) as bundle:
                script = Path(bundle.extract("offline/fetch-release.ps1", folder))
        server.payload = data
        cut = len(data) // 2
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        dest = Path(folder) / "release.zip"
        command = [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
            "-Uri", f"http://127.0.0.1:{server.server_port}/relay.zip", "-Destination", str(dest),
            "-Sha256", sha256(data).hexdigest(),
        ]
        def fetch():
            return subprocess.run(command, capture_output=True, timeout=30)

        try:
            result = fetch()
            assert result.returncode and not dest.exists() and b"interrupted" in result.stderr, result.stderr
            partial, = Path(folder).glob("*.partial")
            assert partial.stat().st_size == cut, partial.stat().st_size
            result = fetch()
            assert not result.returncode, result.stderr
            assert InterruptedDownload.ranges == [None, f"bytes={cut}-"]
            assert dest.read_bytes() == data
            dest.unlink()
            command[-1] = "0" * 64
            result = fetch()
            assert result.returncode and b"SHA256 mismatch" in result.stderr and not dest.exists(), result.stderr
            assert not list(Path(folder).glob("*.partial"))
        finally:
            server.shutdown()
            thread.join()
    print("PASS download: interrupted transfer, byte range resume, SHA256 rejection")


if __name__ == "__main__":
    run(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
