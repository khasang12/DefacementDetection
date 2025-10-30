#!/usr/bin/env python3
"""
redirect_server.py

Simple redirect server: respond 302 -> http://evil-site.com/ for all requests.
Usage:
  python redirect_server.py            # default port 8082
  python redirect_server.py 8081       # use port 8081
  PORT=8082 python redirect_server.py  # set via env
"""
import sys
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn

TARGET = "http://evil-site.com/"

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.getenv("PORT", "8081"))

class RedirectHandler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.send_response(302)
        self.send_header("Location", TARGET)
        self.end_headers()

    def do_GET(self):
        self.send_response(302)
        self.send_header("Location", TARGET)
        self.end_headers()
        try:
            self.wfile.write(b"Redirecting")
        except BrokenPipeError:
            pass

    def do_POST(self):
        self.do_GET()

    def log_message(self, format, *args):
        # minimal logging to stdout
        print("%s - - [%s] %s" % (self.client_address[0], self.log_date_time_string(), format%args))

class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True

if __name__ == "__main__":
    print(f"[INFO] Starting redirect server -> {TARGET} on 0.0.0.0:{PORT}")
    server = ThreadedHTTPServer(("0.0.0.0", PORT), RedirectHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[INFO] Stopping redirect server")
        server.shutdown()
        server.server_close()
