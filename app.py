import json
import os
import shlex
import subprocess
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from socketserver import ThreadingMixIn

BASE_DIR = Path(__file__).resolve().parent
INDEX_FILE = BASE_DIR / "static" / "index.html"
SSH_TARGET = "DD2889FN@10.15.1.3"
SSH_KEY = "~/.ssh/dominique_private_key.dat"
SSH_TIMEOUT = 75
API_VERSIONS = ("1.0", "2.0")
CURL_ARGS = [
    "curl",
    "-k",
    "--tlsv1.2",
    "--cacert",
    "/var/tools/certificates/TESTONLYMASTERACPERSONNESCCMA.crt",
    "--cert",
    "/var/tools/certificates/Expert_2025_2027/expert_ccma_2025_2027.pem",
    "--key",
    "/var/tools/certificates/Expert_2025_2027/expert_ccma_2025_2027.key",
    "-m",
    "60",
    "-X",
    "GET",
]


def normalize_ip_address(value):
    if not isinstance(value, str):
        raise ValueError("L’IP LAN doit être une chaîne de caractères.")
    parts = value.split(".")
    if len(parts) != 4 or parts[0] != "192" or parts[1] != "168":
        raise ValueError("L’IP LAN doit commencer par 192.168.")
    if any(not part.isdigit() for part in parts):
        raise ValueError("Chaque octet de l’IP LAN doit être numérique.")
    octets = [int(part) for part in parts]
    if any(octet < 0 or octet > 255 for octet in octets):
        raise ValueError("Chaque octet de l’IP LAN doit être compris entre 0 et 255.")
    return ".".join(str(octet) for octet in octets)


def build_curl_args(ip_address, api_version):
    ip_address = normalize_ip_address(ip_address)
    if api_version not in API_VERSIONS:
        raise ValueError("La version d’API doit être 1.0 ou 2.0.")
    return CURL_ARGS + [
        "https://{}/iAPI/db/cfg?depth=99".format(ip_address),
        "-H",
        "X-ERDF-API-VERSION:{}".format(api_version),
        "--stderr",
        "-",
        "-vs",
        "-s",
        "-q",
    ]


def build_ssh_command(ip_address, api_version):
    remote_command = " ".join(
        shlex.quote(argument) for argument in build_curl_args(ip_address, api_version)
    )
    return [
        "ssh",
        "-T",
        "-i",
        os.path.expanduser(SSH_KEY),
        "-o",
        "ServerAliveInterval=60",
        SSH_TARGET,
        remote_command,
    ]


def extract_json(text):
    decoder = json.JSONDecoder()
    for index, character in enumerate(text):
        if character not in "{[":
            continue
        try:
            value, _ = decoder.raw_decode(text[index:])
        except json.JSONDecodeError:
            continue
        return value
    return None


def elapsed_ms(started):
    return round((time.monotonic() - started) * 1000)


def run_remote_curl(ip_address, api_version):
    command = build_ssh_command(ip_address, api_version)
    started = time.monotonic()
    try:
        completed = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            timeout=SSH_TIMEOUT,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "timedOut": True,
            "error": "La commande SSH a dépassé le délai de 75 secondes.",
            "durationMs": elapsed_ms(started),
        }
    except OSError as error:
        return {
            "ok": False,
            "error": f"Impossible de lancer SSH : {error}",
            "durationMs": elapsed_ms(started),
        }

    raw_output = completed.stdout or ""
    error_output = completed.stderr or ""
    data = extract_json(raw_output)
    result = {
        "ok": data is not None,
        "data": data,
        "rawOutput": raw_output,
        "errorOutput": error_output,
        "exitCode": completed.returncode,
        "durationMs": elapsed_ms(started),
    }
    if data is None:
        result["error"] = "La commande SSH n’a retourné aucun JSON exploitable."
    elif completed.returncode != 0:
        result["warning"] = "SSH/curl a retourné un code d’erreur, mais un JSON a été trouvé."
    return result


class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


class RequestHandler(BaseHTTPRequestHandler):
    server_version = "BIPViewer/1.0"

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            self.serve_index()
        elif path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
        else:
            self.send_error(404)

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path != "/api/ipsec":
            self.send_error(404)
            return
        try:
            payload = self.read_json_body()
            result = run_remote_curl(payload["ipAddress"], payload["apiVersion"])
        except KeyError:
            self.send_json(
                {"ok": False, "error": "Les champs ipAddress et apiVersion sont requis."},
                400,
            )
            return
        except ValueError as error:
            self.send_json({"ok": False, "error": str(error)}, 400)
            return
        if result["ok"]:
            status = 200
        elif result.get("timedOut"):
            status = 504
        else:
            status = 502
        self.send_json(result, status)

    def read_json_body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ValueError("Longueur de requête invalide.")
        if length <= 0 or length > 4096:
            raise ValueError("Corps de requête invalide.")
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("Corps JSON invalide.")
        if not isinstance(payload, dict):
            raise ValueError("Corps JSON invalide.")
        return payload

    def serve_index(self):
        try:
            content = INDEX_FILE.read_bytes()
        except OSError:
            self.send_error(500, "Interface introuvable")
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, payload, status):
        content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), RequestHandler)
    print(f"Application disponible sur http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
