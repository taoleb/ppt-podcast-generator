"""
启动前端静态文件服务器
"""
import http.server
import socketserver
import os

PORT = 3000
DIRECTORY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

print(f"前端服务启动在 http://localhost:{PORT}")
print(f"服务目录: {DIRECTORY}")

with socketserver.TCPServer(("", PORT), Handler) as httpd:
    httpd.serve_forever()

