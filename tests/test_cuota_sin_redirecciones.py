#!/usr/bin/env python3
"""`sereno-cuota` no sigue una redireccion con el token puesto.

`urllib` las sigue solo, y al hacerlo copia las cabeceras de la peticion: si quien contesta
dice "ahora estoy en otro sitio", el `Authorization` se va a ese otro sitio sin que nadie lo
haya decidido. Es el unico camino por el que la credencial de Claude Code podria salir hacia
alguien que no es quien se la pidio.

Aqui hay dos servidores locales de verdad y el programa corriendo entero. El primero redirige
con cada codigo que existe para eso, a si mismo y al segundo, y lo que se mira es lo que LLEGA:

  · a la direccion nueva no llega NINGUNA peticion, ni con token ni sin el;
  · el fallo se dice con su codigo, sale con 1 y no ensena ni el token ni la direccion nueva;
  · la ultima lectura buena se queda como estaba, con su fecha.

Y antes de eso, a quien se le pide: solo a una direccion `https://`. Por `http://` el token
iria sin cifrar, y con un proxy puesto lo leeria el proxy. La unica excepcion es esta misma
maquina, que es como corre esta prueba, y ahi tampoco pasa por el proxy.
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

RAIZ = pathlib.Path(__file__).resolve().parent.parent
CANARIO = "canario-de-mentira-que-no-abre-nada"
CODIGOS = (301, 302, 303, 307, 308)
BUENA = {"session_pct": 34, "weekly_pct": 12, "resets_at": None, "plan": "max",
         "fetched_at": 1788700000, "http_status": 200, "error": None}


class Servidor:
    """Apunta (ruta, Authorization) de todo lo que llega. `/usage` redirige si hay a donde;
    cualquier otra ruta contesta una cuota que cuela, para que seguirla se note."""

    def __init__(self):
        self.llegan, self.codigo, self.destino = [], None, None
        dueno = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                dueno.llegan.append((self.path, self.headers.get("Authorization")))
                if self.path == "/usage" and dueno.destino:
                    self.send_response(dueno.codigo)
                    self.send_header("Location", dueno.destino)
                    self.end_headers()
                    return
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(
                    {"limits": [{"kind": "session", "percent": 99}]}).encode())

            def log_message(self, *a):
                pass

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        self.base = "http://127.0.0.1:%d" % self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def para(self):
        self.srv.shutdown()
        self.srv.server_close()


def main():
    fallos = []
    primero, segundo = Servidor(), Servidor()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        llavero = tmp / "security"
        llavero.write_text("#!/bin/sh\ncat <<'FIN'\n%s\nFIN\n" % json.dumps(
            {"claudeAiOauth": {"accessToken": CANARIO, "expiresAt": 4_000_000_000_000,
                               "subscriptionType": "max"}}))
        llavero.chmod(0o755)
        entorno = dict(os.environ, HOME=str(tmp), SERENO_DIR=str(tmp),
                       SERENO_SECURITY_BIN=str(llavero),
                       SERENO_CUOTA_URL=primero.base + "/usage", no_proxy="127.0.0.1")

        def pasada(**mas):
            primero.llegan, segundo.llegan = [], []
            (tmp / "cuota.json").write_text(json.dumps(BUENA))
            r = subprocess.run([sys.executable, str(RAIZ / "sereno-cuota"), "--once"],
                               capture_output=True, text=True, env=dict(entorno, **mas),
                               timeout=60)
            return r, json.loads((tmp / "cuota.json").read_text())

        # Control: sin redireccion el token llega y la lectura entra. Sin esto, un programa
        # que no llamara a nadie pasaria todo lo de abajo.
        r, hechos = pasada()
        if primero.llegan != [("/usage", "Bearer " + CANARIO)] or r.returncode != 0 \
                or hechos["session_pct"] != 99:
            fallos.append("sin redireccion no se lee la cuota: rc %s, %r"
                          % (r.returncode, hechos))

        # A quien se le pide. El segundo servidor hace de proxy: lo que le llega, lo lee.
        proxy = dict(http_proxy=segundo.base, https_proxy=segundo.base, no_proxy="")
        for url in ("http://ejemplo.invalid/usage", "http://127.0.0.1@ejemplo.invalid/usage",
                    "http://localhost.ejemplo.invalid/usage", "ejemplo.invalid/usage",
                    "127.0.0.1:80/usage", "ftp://127.0.0.1/usage", "https:///usage", "http://[/"):
            r, hechos = pasada(SERENO_CUOTA_URL=url, **proxy)
            if primero.llegan or segundo.llegan:
                fallos.append("%s: se pide igual%s" % (url, ", CON EL TOKEN" if any(
                    CANARIO in (a or "") for _r, a in primero.llegan + segundo.llegan) else ""))
            if r.returncode != 1 or "Traceback" in r.stderr or "https" not in r.stdout \
                    or hechos["session_pct"] != 34 or hechos["http_status"] is not None:
                fallos.append("%s: no se niega diciendolo: rc %s, %r, %r"
                              % (url, r.returncode, r.stdout, r.stderr[-200:]))
            if CANARIO in r.stdout + r.stderr:
                fallos.append("%s: la salida ensena el token" % url)
        for url in (primero.base, primero.base.replace("127.0.0.1", "localhost")):
            r, hechos = pasada(SERENO_CUOTA_URL=url + "/usage", **proxy)
            if segundo.llegan or len(primero.llegan) != 1 or r.returncode != 0:
                fallos.append("%s: en esta maquina tiene que valer, y sin proxy: %r, %r"
                              % (url, r.stdout, segundo.llegan))

        for codigo in CODIGOS:
            for quien, destino in (("al mismo sitio", primero.base + "/nuevo"),
                                   ("a otro sitio", segundo.base + "/nuevo")):
                caso = "%d %s" % (codigo, quien)
                primero.codigo, primero.destino = codigo, destino
                r, hechos = pasada()
                siguen = [x for x in primero.llegan if x[0] != "/usage"] + segundo.llegan
                if siguen:
                    fallos.append("%s: se siguio la redireccion, %s" % (
                        caso, "CON EL TOKEN" if any(CANARIO in (a or "") for _r, a in siguen)
                        else "sin el token"))
                if hechos["http_status"] != codigo or "redirige" not in (hechos["error"] or ""):
                    fallos.append("%s: no se dice que redirige: %r" % (caso, hechos))
                if {k: hechos[k] for k in ("session_pct", "weekly_pct", "fetched_at")} != \
                        {k: BUENA[k] for k in ("session_pct", "weekly_pct", "fetched_at")}:
                    fallos.append("%s: se perdio la ultima lectura buena: %r" % (caso, hechos))
                if r.returncode != 1 or "redirige" not in r.stdout:
                    fallos.append("%s: sale con %s y dice %r" % (caso, r.returncode, r.stdout))
                todo = r.stdout + r.stderr + (tmp / "cuota.json").read_text()
                if CANARIO in todo or "/nuevo" in todo:
                    fallos.append("%s: la salida ensena el token o la direccion nueva" % caso)
    primero.para()
    segundo.para()

    for f in fallos:
        print("FALLO:", f)
    print("%d fallo(s)" % len(fallos) if fallos else
          "ok: ni una peticion a la direccion nueva con %s, y la ultima lectura buena se queda"
          % ", ".join(map(str, CODIGOS)))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
