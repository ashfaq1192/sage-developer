from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return

        query = parse_qs(parsed.query)
        code = query.get("code", [""])[0]
        error = query.get("error", [""])[0]
        print("\nAUTHORIZATION CODE:", code)
        print("OAUTH ERROR:", error)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Authorized. You can return to VS Code.")

HTTPServer(("localhost", 8000), Handler).serve_forever()
