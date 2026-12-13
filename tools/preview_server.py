#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
本地 HTTP 预览服务器：启动后可在浏览器中无同源限制地预览《堕天特区Ventangle规则书》。
用法：python tools/preview_server.py [port]
"""

import http.server
import os
import socketserver
import sys
import webbrowser

SITE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765


class UTF8Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=SITE_ROOT, **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


if __name__ == "__main__":
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", PORT), UTF8Handler) as httpd:
        url = f"http://127.0.0.1:{PORT}/index.htm"
        print(f"Serving {SITE_ROOT}")
        print(f"Open: {url}")
        if "--no-open" not in sys.argv:
            webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nServer stopped.")
