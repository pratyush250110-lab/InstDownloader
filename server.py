import json
import shutil
import secrets
import subprocess
import sys
import threading
import tempfile
import time
import urllib.request
import webbrowser
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse

RPC_PORT = 16800
WEB_PORT = 8765
TOKEN = secrets.token_hex(32)
proc = None
engine_log = None

def app_path(relative):
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative

def aria_path():
    bundled = app_path("aria2c.exe")
    return str(bundled) if bundled.is_file() else shutil.which("aria2c")

def rpc(method, params=None):
    payload = json.dumps({"jsonrpc":"2.0","id":"safetorrent","method":method,
                          "params":["token:" + TOKEN] + (params or [])}).encode("utf-8")
    request = urllib.request.Request(f"http://127.0.0.1:{RPC_PORT}/jsonrpc", data=payload,
                                     headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(request, timeout=5) as response:
        data = json.loads(response.read().decode("utf-8"))
    if "error" in data:
        raise RuntimeError(data["error"].get("message", "aria2 error"))
    return data.get("result")

def start_engine():
    global proc, engine_log
    executable = aria_path()
    if not executable:
        raise RuntimeError("aria2c.exe is missing. Use the packaged Windows build.")
    args = [executable, "--enable-rpc=true", "--rpc-listen-all=false",
            f"--rpc-listen-port={RPC_PORT}", f"--rpc-secret={TOKEN}",
            "--continue=true", "--max-concurrent-downloads=5",
            "--max-connection-per-server=16", "--split=16", "--min-split-size=1M",
            "--bt-max-peers=128", "--enable-dht=true", "--enable-peer-exchange=true",
            "--seed-ratio=0.0", "--summary-interval=0", "--console-log-level=warn"]
    engine_log = tempfile.TemporaryFile(mode="w+t", encoding="utf-8")
    proc = subprocess.Popen(args, stdout=engine_log, stderr=engine_log,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(50):
        if proc.poll() is not None:
            engine_log.seek(0)
            detail = engine_log.read().strip()
            reason = detail[-1800:] if detail else "aria2 exited without writing an error message."
            raise RuntimeError("aria2 exited during startup. Actual error: " + reason)
        try:
            rpc("aria2.getVersion")
            return
        except Exception:
            time.sleep(0.2)
    raise RuntimeError("aria2 did not respond within 10 seconds. Check the bundled aria2 executable and local RPC port 16800.")

def choose_folder():
    import tkinter as tk
    from tkinter import filedialog
    result = {"path": ""}
    def pick():
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        result["path"] = filedialog.askdirectory(title="Choose download destination")
        root.destroy()
    thread = threading.Thread(target=pick)
    thread.start()
    thread.join()
    return result["path"]

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(app_path("static")), **kwargs)

    def send_json(self, payload, code=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/status":
            try:
                fields = ["gid","status","totalLength","completedLength","downloadSpeed",
                          "uploadSpeed","files","errorMessage"]
                active = rpc("aria2.tellActive", [fields])
                waiting = rpc("aria2.tellWaiting", [0,100,fields])
                stopped = rpc("aria2.tellStopped", [0,100,fields])
                self.send_json({"ok":True,"tasks":active+waiting+stopped})
            except Exception as error:
                self.send_json({"ok":False,"error":str(error)}, 500)
        else:
            super().do_GET()

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > 65536:
                return self.send_json({"error":"Request too large."}, 413)
            data = json.loads(self.rfile.read(length) or b"{}")
            if self.path == "/api/pick-folder":
                return self.send_json({"path":choose_folder()})
            if self.path == "/api/add":
                uri = (data.get("uri") or "").strip()
                folder = (data.get("folder") or "").strip()
                if not folder:
                    return self.send_json({"error":"Choose a destination folder before starting."}, 400)
                parsed = urlparse(uri)
                if not (uri.startswith("magnet:?") or parsed.scheme in ("http","https")):
                    return self.send_json({"error":"Enter a magnet link or HTTP(S) URL."}, 400)
                destination = Path(folder).expanduser()
                destination.mkdir(parents=True, exist_ok=True)
                if not destination.is_dir():
                    return self.send_json({"error":"The destination is not a folder."}, 400)
                options = {"dir":str(destination.resolve()),"max-connection-per-server":"16",
                           "split":"16","min-split-size":"1M","bt-max-peers":"128",
                           "continue":"true","auto-file-renaming":"true"}
                gid = rpc("aria2.addUri", [[uri], options])
                return self.send_json({"ok":True,"gid":gid,"folder":str(destination.resolve())})
            if self.path == "/api/action":
                gid, action = data.get("gid"), data.get("action")
                if not isinstance(gid,str) or not gid.isalnum():
                    return self.send_json({"error":"Invalid download ID."}, 400)
                task = None
                lookups = [("aria2.tellActive",[["gid","status"]]),
                           ("aria2.tellWaiting",[0,100,["gid","status"]]),
                           ("aria2.tellStopped",[0,100,["gid","status"]])]
                for method, params in lookups:
                    task = next((x for x in rpc(method,params) if x["gid"] == gid),None)
                    if task: break
                if not task:
                    return self.send_json({"error":"Download not found."}, 404)
                status = task.get("status")
                if action == "pause" and status in ("active","waiting"):
                    rpc("aria2.pause",[gid])
                elif action == "resume" and status == "paused":
                    rpc("aria2.unpause",[gid])
                elif action == "resume" and status == "error":
                    rpc("aria2.retry",[gid])
                elif action == "remove":
                    rpc("aria2.forceRemove",[gid]) if status in ("active","waiting","paused") else rpc("aria2.removeDownloadResult",[gid])
                else:
                    return self.send_json({"error":"That action is not available for this task."}, 400)
                return self.send_json({"ok":True})
            return self.send_json({"error":"Not found."}, 404)
        except Exception as error:
            self.send_json({"error":str(error)}, 500)

    def log_message(self, *args):
        pass

def stop_engine():
    if proc and proc.poll() is None:
        proc.terminate()
        try: proc.wait(timeout=4)
        except subprocess.TimeoutExpired: proc.kill()

def main():
    start_engine()
    server = ThreadingHTTPServer(("127.0.0.1",WEB_PORT),Handler)
    print(f"SafeTorrent is running at http://127.0.0.1:{WEB_PORT}")
    print("Keep this window open while downloading. Press Ctrl+C to exit.")
    webbrowser.open(f"http://127.0.0.1:{WEB_PORT}")
    try:
        server.serve_forever()
    finally:
        server.server_close()
        stop_engine()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as error:
        print(f"SafeTorrent could not start: {error}")
        input("Press Enter to close...")
    finally:
        stop_engine()
