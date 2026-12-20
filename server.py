"""Aphelion local server.

Serves the site from disk, proxies anything missing (live API feeds, weather
tiles, subdomain assets) to the upstream hosts so the dashboard keeps working
online, and caches proxied static files so offline mode improves over time.

Upgrades over a plain file server:
  - gzip/brotli-style compression (gzip) for text assets -> 3-10x smaller
    transfers for the multi-MB JS data bundles
  - immutable caching for hashed /assets + long caching for libs & tiles
  - correct MIME types for .mjs/.json/.webmanifest on Windows Python
"""
import gzip, io, os, re, urllib.request, urllib.error
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

DEFAULT_REMOTE = "https://stardash.live"

COMPRESSIBLE = (".html", ".js", ".mjs", ".css", ".json", ".svg", ".csv", ".txt", ".xml", ".webmanifest")
HASHED_ASSET = re.compile(r"/assets/.*-[A-Za-z0-9_-]{8,}(\.|-r2\.)[a-z0-9]+$")

MIME_FIX = {
    ".json": "application/json",
    ".mjs": "text/javascript",
    ".js": "text/javascript",
    ".css": "text/css",
    ".webmanifest": "application/manifest+json",
}


class ProxyFallbackHandler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # keep-alive: fewer handshakes per page load

    def guess_type(self, path):
        ext = os.path.splitext(path)[1].lower()
        return MIME_FIX.get(ext) or super().guess_type(path)

    def end_headers(self):
        # caching: hashed bundles never change; everything else revalidates
        p = self.path.split("?")[0]
        self.send_header("Access-Control-Allow-Origin", "*")
        if HASHED_ASSET.search(p) or p.startswith("/lib/"):
            self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        else:
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def do_GET(self):
        clean_path = self.path.split("?")[0]
        local_file = os.path.join(os.getcwd(), clean_path.lstrip("/"))

        # 1. Serve locally if the file already exists on disk
        if os.path.isfile(local_file):
            return self._serve_local(local_file)
        if os.path.isdir(local_file) and os.path.isfile(os.path.join(local_file, "index.html")):
            return self._serve_local(os.path.join(local_file, "index.html"))

        # 2. Detect HTTrack-rewritten subdomains (e.g. /clouds.stardash.live/wx/v1/roads.json)
        sub_match = re.match(r"^/([a-zA-Z0-9-]+\.stardash\.live)(/.*)$", self.path)
        if sub_match:
            remote_url = f"https://{sub_match.group(1)}{sub_match.group(2)}"
        else:
            remote_url = DEFAULT_REMOTE + self.path

        try:
            req = urllib.request.Request(remote_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = resp.read()
                content_type = resp.headers.get("Content-Type", "application/octet-stream")

                # Cache static files locally so offline mode improves over time
                if any(clean_path.endswith(ext) for ext in (".js", ".css", ".json", ".wasm", ".png", ".svg", ".woff2", ".csv")):
                    os.makedirs(os.path.dirname(local_file), exist_ok=True)
                    with open(local_file, "wb") as f:
                        f.write(data)
                    print(f"[CACHED] {remote_url}")
                else:
                    print(f"[PROXIED API] {remote_url}")

                self._send_gzip(data, content_type, cache=True)
        except urllib.error.HTTPError as e:
            self.send_error(e.code, str(e))
        except Exception as e:
            self.send_error(502, str(e))

    # ---- local files with compression ------------------------------------
    def _serve_local(self, path):
        try:
            with open(path, "rb") as fh:
                data = fh.read()
        except OSError:
            return self.send_error(404, "File not found")
        ctype = self.guess_type(path)
        if ctype.startswith("text/") or ctype in ("application/json", "application/manifest+json", "image/svg+xml") or path.endswith(COMPRESSIBLE):
            self._send_gzip(data, ctype)
        else:
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    def _send_gzip(self, data, ctype, cache=False):
        accepts = self.headers.get("Accept-Encoding", "")
        if "gzip" in accepts and len(data) > 1024:
            buf = io.BytesIO()
            with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=6) as gz:
                gz.write(data)
            payload = buf.getvalue()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Vary", "Accept-Encoding")
            self.end_headers()
            self.wfile.write(payload)
        else:
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    def log_message(self, fmt, *args):
        pass  # quiet console: printing every request slows the server down


print("Serving Aphelion at http://localhost:8080")
ThreadingHTTPServer(("127.0.0.1", 8080), ProxyFallbackHandler).serve_forever()
