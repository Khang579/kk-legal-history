"""本地预览：python server.py 8765，然后浏览器开 http://127.0.0.1:8765/"""
import http.server, socketserver, sys, webbrowser

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
HOST = '127.0.0.1'

if __name__ == '__main__':
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer((HOST, PORT),
                                 http.server.SimpleHTTPRequestHandler) as srv:
        print(f'唐律疏议·明律阁  http://{HOST}:{PORT}/   (Ctrl+C 停止)')
        webbrowser.open(f'http://{HOST}:{PORT}/')
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            print('\n已停止')
