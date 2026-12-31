#!/usr/bin/env python3
"""Sin tmux, una sesion abierta sale en la lista de las vivas aunque lleve rato callada.

Es como llega cualquiera: Claude Code en cuatro pestañas y nada mas. El filtro por mtime
tiraba a los 90 segundos la que habia acabado y te esperaba, o sea la unica por la que
alguien abre este programa, y `--now` y el selector daban por historial ademas la que
llevaba minutos en una orden y la que pedia permiso.

Se lanza el programa de verdad, con una carpeta de usuario inventada y cuatro procesos que
se llaman claude y no hacen nada.
"""
import json, os, pathlib, signal, subprocess, sys, tempfile, time, uuid

RAIZ = pathlib.Path(__file__).resolve().parent.parent
# (titulo, segundos callada, lo que dice el CLI, con un tool_use abierto, estado esperado)
ABIERTAS = [
    ("te espera hace diez minutos", 600, "idle", False, "waiting"),
    ("pide permiso hace cinco", 300, "waiting", True, "waiting"),
    ("cuatro minutos en una orden", 240, "busy", True, "in_command"),
    ("estado que no conocemos", 500, "shell", False, "waiting"),
    ("acaba de contestar", 1, "idle", False, "waiting"),
]


def transcript(titulo, orden):
    msg = {"role": "assistant", "id": "m", "model": "claude-opus-5",
           "stop_reason": "tool_use" if orden else "end_turn",
           "content": [{"type": "tool_use", "id": "t", "name": "Bash", "input": {"command": "x"}}]
           if orden else [{"type": "text", "text": "Listo."}]}
    return "".join(json.dumps(x) + "\n" for x in (
        {"type": "user", "cwd": "/nada", "message": {"role": "user", "content": titulo}},
        {"type": "assistant", "cwd": "/nada", "message": msg},
        {"type": "ai-title", "aiTitle": titulo}))


def main():
    fallos, procesos = [], []
    with tempfile.TemporaryDirectory() as d:
        casa = pathlib.Path(d)
        proy, reg = casa / ".claude/projects/-nada", casa / ".claude/sessions"
        proy.mkdir(parents=True); reg.mkdir(parents=True)
        falso = casa / "claude"
        falso.write_text("#!/bin/sh\nsleep 60\n"); falso.chmod(0o755)
        esperado = {}
        try:
            for titulo, hace, estado, orden, sale in ABIERTAS:
                sid = str(uuid.uuid4()); f = proy / (sid + ".jsonl")
                f.write_text(transcript(titulo, orden))
                os.utime(f, (time.time() - hace,) * 2)
                p = subprocess.Popen([str(falso)], start_new_session=True)
                procesos.append(p); esperado[sid] = (titulo, sale)
                (reg / ("%d.json" % p.pid)).write_text(
                    json.dumps({"pid": p.pid, "sessionId": sid, "status": estado}))
            # Un corte deja el fichero del proceso muerto: el que vive manda, se lean en el orden
            # que se lean.
            muerto = subprocess.Popen(["true"]); muerto.wait()
            for sid, nombre in zip(esperado, ("0", "zz")):
                (reg / (nombre + ".json")).write_text(
                    json.dumps({"pid": muerto.pid, "sessionId": sid, "status": "busy"}))
            # Y mas historial reciente del que cabe en la lista: no puede echar a una abierta.
            for i in range(45):
                f = proy / (str(uuid.uuid4()) + ".jsonl")
                f.write_text(transcript("historial %d" % i, False)); os.utime(f, (time.time() - 5,) * 2)
            # Y una cerrada: su transcript esta igual de callado y NO tiene proceso.
            cerrada = str(uuid.uuid4()); f = proy / (cerrada + ".jsonl")
            f.write_text(transcript("cerrada", False)); os.utime(f, (time.time() - 600,) * 2)
            # De una cerrada con dos copias salen las dos: a lo mejor solo una tiene carpeta.
            otra, mudada = proy.parent / "-antes", str(uuid.uuid4()); otra.mkdir()
            for i in (0, 1):
                f = (proy, otra)[i] / (mudada + ".jsonl")
                f.write_text(transcript("mudada", False)); os.utime(f, (time.time() - 3 - i,) * 2)

            env = {"HOME": d, "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "SERENO_LANG": "en",
                   "SERENO_TMUX_SOCK": "sereno-prueba-sin-tmux", "TERM": "xterm"}

            def corre(*a):
                return subprocess.run([sys.executable, str(RAIZ / "sereno"), *a], env=env,
                                      capture_output=True, text=True, timeout=30).stdout

            # Un proyecto que se mudo: la misma sesion, con una copia mas vieja en otra carpeta.
            copia = otra / (next(iter(esperado)) + ".jsonl")
            copia.write_text(transcript("la copia vieja", False))
            os.utime(copia, (time.time() - 3600,) * 2)
            salen = json.loads(corre("--json"))["sessions"]
            filas = {s["session_id"]: s for s in salen}
            veces = [s["session_id"] for s in salen]
            if any(veces.count(sid) > 1 for sid in esperado):
                fallos.append("una abierta con dos copias de su transcript sale dos veces")
            if veces.count(mudada) != 2:
                fallos.append("de una cerrada con dos copias se pierde una")
            for sid, (titulo, sale) in esperado.items():
                if sid not in filas:
                    fallos.append("--json no enseña %r, que sigue abierta" % titulo)
                elif filas[sid]["state"] != sale:
                    fallos.append("%r sale como %r y se esperaba %r"
                                  % (titulo, filas[sid]["state"], sale))
                elif filas[sid]["source"] != "claude":
                    fallos.append("%r sale como %r y no como viva" % (titulo, filas[sid]["source"]))
            if cerrada in filas:
                fallos.append("--json enseña como viva una cerrada")
            # Las abiertas no le quitan sitio al historial, ni por delante ni por detras.
            if len(salen) != 40 + len(esperado):
                fallos.append("salen %d filas y se esperaban 40 y las %d abiertas"
                              % (len(salen), len(esperado)))
            # Y lo que le llega al selector, que es lo primero que ve quien lo abre.
            guion = ("import sys; ns = {'__name__': 'x'}; exec(open(sys.argv[1]).read(), ns);"
                     "ns['pick_ui'] = lambda filas, **k: print(*(f['name'] for f in filas));"
                     "sys.stdin = type('T', (), {'isatty': lambda s: True})();"
                     "sys.argv = ['sereno']; ns['main']()")
            en_lista = subprocess.run([sys.executable, "-c", guion, str(RAIZ / "sereno")], env=env,
                                      capture_output=True, text=True, timeout=30).stdout.split()
            if not set(esperado) <= set(en_lista) or cerrada in en_lista:
                fallos.append("al selector no le llegan las abiertas, o le llega la cerrada")
            # Y con la lista ya puesta sobre el puro historial, la que se abre fuera pasa a viva.
            for f in proy.parent.glob("*/*.jsonl"):
                if f.stem not in esperado:
                    os.utime(f, (time.time() - 200,) * 2)
            os.utime(proy / (sid + ".jsonl"), (time.time() - 700,) * 2)
            guion = ("import os, sys; ns = {'__name__': 'x'}; exec(open(sys.argv[1]).read(), ns);"
                     "reg = os.path.expanduser('~/.claude/sessions'); os.rename(reg, reg + '-no')\n"
                     "def sel(filas, recargar=None, **k):\n"
                     "    os.rename(reg + '-no', reg); ns['_CACHE_CC'].clear()\n"
                     "    print(*(f['name'] for f in recargar() if f['fuente'] == 'claude'))\n"
                     "ns['pick_ui'] = sel\n"
                     "sys.stdin = type('T', (), {'isatty': lambda s: True})()\n"
                     "sys.argv = ['sereno']; ns['main']()")
            refresco = subprocess.run([sys.executable, "-c", guion, str(RAIZ / "sereno")], env=env,
                                      capture_output=True, text=True, timeout=30)
            if not set(esperado) <= set(refresco.stdout.split()):
                fallos.append("con el historial delante, las que se abren fuera no pasan a vivas: "
                              + refresco.stderr[-200:])
            ahora = corre("--now")
            for titulo, _sale in esperado.values():
                if titulo not in ahora:
                    fallos.append("--now no nombra %r" % titulo)
            if "cerrada" in ahora:
                fallos.append("--now nombra la cerrada")
        finally:
            for p in procesos:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                p.wait()
    for m in fallos:
        print("FALLO:", m)
    print("%d fallo(s)" % len(fallos) if fallos
          else "ok: sin tmux, las abiertas salen aunque esten calladas, y la cerrada no")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
