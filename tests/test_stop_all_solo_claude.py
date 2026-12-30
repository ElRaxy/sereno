#!/usr/bin/env python3
"""`--stop-all` cierra las sesiones de tmux que llevan un Claude dentro, y ninguna mas.

Contaba como sesion de Claude todo lo que hubiera en su socket: con un editor abierto ahi
—basta `SERENO_TMUX_SOCK=default`— se lo llevaba por delante, con todas sus ventanas y lo
que estuviera sin guardar. Una sesion de mas no se puede deshacer; una de menos se cierra
con `--stop <nombre>`. Por eso lo que no se sabe tampoco se cierra, y se dice.

Va contra un tmux de verdad, en un servidor propio, con procesos de pega que solo imitan
como sale cada Claude en `ps`: el nombre pelado, `node` con su script, la ruta de la
version y uno metido como hijo de una shell o en la segunda ventana. Y las ajenas llevan
"claude" escrito en la linea de ordenes, que es con lo que se confundiria un filtro flojo:
tambien la shell que abrio un Claude, lo vio terminar y sigue con lo siguiente.
"""
import json
import os
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

RAIZ = pathlib.Path(__file__).resolve().parent.parent
SOCK = "sereno-tests-stopall"


class Basta(Exception):
    """Una tanda ha fallado: la siguiente partiria de unas sesiones que no son las previstas."""


def como(nombre, *args):
    """Una orden que en `ps` sale con ese nombre y esos argumentos: un bash con el nombre
    cambiado. Con Python no vale, que en macOS se relanza a si mismo y lo pierde."""
    dentro = "exec -a %s %s %s" % (shlex.quote(nombre), shlex.quote(shutil.which("bash")),
                                   " ".join(shlex.quote(a) for a in args))
    return "exec bash -c %s" % shlex.quote(dentro)


def main():
    if not shutil.which("tmux") or not shutil.which("bash"):
        print("FALLO: hacen falta tmux y bash, y este test no se salta")
        return 1
    fallos = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp).resolve()
        vivas = tmp / "registro/live"
        cli = tmp / ".claude/sessions"
        falsos = tmp / "bin"
        paquete = tmp / "lib/node_modules/@anthropic-ai/claude-code"
        for d in (vivas, cli, falsos, paquete):
            d.mkdir(parents=True)
        for f in (tmp / "duerme.sh", paquete / "cli.js", falsos / "claude",
                  tmp / "claude-notas.py"):
            # El `:` del final es para que bash no se convierta en el `sleep`.
            f.write_text("sleep 120\n:\n")
        acaba = tmp / "acaba/claude"               # un Claude que termina al momento
        acaba.parent.mkdir()
        acaba.write_text("#!/bin/sh\nexit 0\n")
        acaba.chmod(0o755)
        entorno = dict(os.environ, HOME=str(tmp), TMUX_TMPDIR=str(tmp), SHELL="/bin/sh",
                       SERENO_REGISTRY=str(tmp / "registro"), SERENO_TMUX_SOCK=SOCK,
                       SERENO_CLAUDE_SESSIONS_DIR=str(cli), SERENO_LANG="en")
        for v in ("TMUX", "TMUX_PANE", "SERENO_DEMO", "CLAUDE_DEMO", "SERENO_TMUX_AUTO"):
            entorno.pop(v, None)

        def tmux(*args):
            return subprocess.run(["tmux", "-L", SOCK, "-f", "/dev/null", *args],
                                  capture_output=True, text=True, env=entorno, timeout=30)

        def quedan():
            return set(tmux("list-sessions", "-F", "#{session_name}").stdout.split())

        def sereno(*args, **mas):
            r = subprocess.run([sys.executable, str(RAIZ / "sereno"), *args], text=True,
                               capture_output=True, env=dict(entorno, **mas), timeout=60)
            return r.returncode, r.stdout + r.stderr

        def asienta():
            """Espera a que cada panel sea ya lo que va a ser, sin `exec` pendientes."""
            for _ in range(100):
                time.sleep(0.1)
                pids = tmux("list-panes", "-a", "-F", "#{pane_pid}").stdout.split()
                r = subprocess.run(["ps", "-eo", "pid=,command="], capture_output=True,
                                   text=True, errors="replace", timeout=30)
                ordenes = dict((l.split(None, 1) + [""])[:2] for l in r.stdout.splitlines())
                if all(ordenes.get(p, "tmux").split()[0] != "tmux" for p in pids) and not any(
                        (o.split()[:3] == ["bash", "-c", "exec"] and str(tmp) in o)
                        or o.split()[1:2] == [str(acaba)] for o in ordenes.values()):
                    return

        def abre(sesiones):
            for nombre, orden in sesiones.items():
                tmux("new-session", "-d", "-s", nombre, orden)
            if sesiones:
                asienta()

        def tanda():
            if fallos:
                raise Basta

        def registra():
            (vivas / "a.env").write_text("id=a\ncwd=/\npid=1\ntmux_session=en-el-registro\n")
            # Dos que se quedaron de antes de un corte, con el nombre que hoy usa otra cosa.
            for n, epoca in (("viejo", "started_epoch=1700000000\n"), ("viejo-sin-fecha", "")):
                f = vivas / (n + ".env")
                f.write_text("id=%s\ncwd=/\npid=1\n%stmux_session=registro-%s\n" % (n, epoca, n))
                if not epoca:
                    os.utime(f, (1700000000, 1700000000))

        duerme = str(tmp / "duerme.sh")
        de_claude = {
            "por-nombre": como("claude", duerme),
            "por-node": como("node", str(paquete / "cli.js")),
            "por-node-y-enlace": como("node", str(falsos / "claude")),
            "por-version": como("/opt/x/.local/share/claude/versions/2.1.261", duerme),
            "en-una-shell": como("claude", duerme).replace("exec ", "", 1) + "; sleep 1",
            "en-la-otra-ventana": "sleep 120",
            "en-el-registro": "sleep 120",
            # La ruta con espacios se parte en `ps`: a esta la salva el registro del CLI.
            "en-el-registro-del-cli": como("/opt/Mi Mac/claude/versions/2.1.261", duerme),
        }
        ajenas = {
            "notas": "sleep 120",
            "sigue-un-log": "exec tail -f %s" % shlex.quote(str(falsos / "claude")),
            "otro-programa": como("python3", str(tmp / "claude-notas.py")),
            "un-codex": como("codex", duerme),
            "editor-tras-claude": "%s --continue; sleep 120; :" % shlex.quote(str(acaba)),
            "registro-viejo": "sleep 120",
            "registro-viejo-sin-fecha": "sleep 120",
        }
        try:
            registra()
            abre(dict(de_claude, **ajenas))
            tmux("new-window", "-d", "-t", "en-la-otra-ventana", como("claude", duerme))
            pid = tmux("display-message", "-p", "-t", "en-el-registro-del-cli",
                       "#{pane_pid}").stdout.strip()
            (cli / (pid + ".json")).write_text(json.dumps(
                {"pid": int(pid or 0), "sessionId": "b", "status": "idle"}))
            asienta()
            if quedan() != set(de_claude) | set(ajenas):
                fallos.append("no se abrieron todas: %s" % sorted(quedan()))

            # El aviso de abrir terminal y la cabecera de `--list` dicen "de Claude".
            _rc, dice = sereno("--hook")
            if "%d Claude session" % len(de_claude) not in dice:
                fallos.append("--hook cuenta las ajenas: %r" % dice)
            _rc, dice = sereno("--list")
            if "%d Claude session" % len(de_claude) not in dice or "notas" not in dice \
                    or dice.count("no Claude inside") != len(ajenas):
                fallos.append("--list no separa las ajenas: %r" % dice[:300])

            tanda()
            # Sin `ps` no se sabe que corre dentro: solo se cierra la que consta en el
            # registro, y las demas se quedan y se dice.
            ciego = tmp / "ciego"
            ciego.mkdir()
            (ciego / "ps").write_text("#!/bin/sh\nexit 1\n")
            (ciego / "ps").chmod(0o755)
            rc, dice = sereno("--stop-all", PATH="%s:%s" % (ciego, entorno["PATH"]))
            if quedan() != (set(de_claude) | set(ajenas)) - {"en-el-registro"}:
                fallos.append("sin saber que corre dentro cerro de mas o de menos: quedan %s"
                              % sorted(quedan()))
            n = len(de_claude) + len(ajenas) - 1
            if rc != 1 or "%d left open" % n not in dice or "could not tell" not in dice:
                fallos.append("no dice que no lo sabe: rc %s, %r" % (rc, dice))

            tanda()
            registra()
            abre({s: o for s, o in dict(de_claude, **ajenas).items()
                  if s not in quedan() and not s.startswith("en-")})
            tmux("new-session", "-d", "-s", "en-el-registro", "sleep 120")
            rc, dice = sereno("--stop-all")
            if quedan() & set(de_claude):
                fallos.append("siguen abiertas con un Claude dentro: %s"
                              % sorted(quedan() & set(de_claude)))
            if set(ajenas) - quedan():
                fallos.append("--stop-all cerro sesiones que no son de Claude: %s"
                              % sorted(set(ajenas) - quedan()))
            if rc != 0 or "Stopped %d sessions" % len(de_claude) not in dice \
                    or "%d left open" % len(ajenas) not in dice or "notas" not in dice:
                fallos.append("no dice cuantas cerro y cuantas dejo: rc %s, %r" % (rc, dice))

            tanda()
            # Los atajos de `--close-sel` son la misma orden con otro nombre.
            abre({s: de_claude[s] for s in ("por-nombre", "por-node")})
            abre({s: ajenas[s] for s in ajenas if s not in quedan()})
            rc, dice = sereno("--close-sel", "all")
            if quedan() != set(ajenas) or rc != 0 or "%d left open" % len(ajenas) not in dice:
                fallos.append("--close-sel all: quedan %s, rc %s, %r"
                              % (sorted(quedan()), rc, dice))

            tanda()
            # Solo ajenas: ni una que cerrar, y el aviso de la terminal se calla.
            abre({s: ajenas[s] for s in ajenas if s not in quedan()})
            rc, dice = sereno("--stop-all")
            if quedan() != set(ajenas) or rc != 0:
                fallos.append("solo con ajenas: quedan %s, rc %s" % (sorted(quedan()), rc))
            abre({s: ajenas[s] for s in ajenas if s not in quedan()})
            _rc, dice = sereno("--hook")
            if "session(s) open" in dice:      # las dos entradas viejas si se ofrecen
                fallos.append("--hook cuenta alguna sin ningun Claude: %r" % dice)

            tanda()
            # Una shell que va a abrir un Claude y aun no ha abierto nada: no se sabe.
            tmux("new-session", "-d", "-s", "arrancando", "read x; %s" % shlex.quote(str(acaba)))
            asienta()
            rc, dice = sereno("--stop-all")
            if "arrancando" not in quedan() or rc != 1 or not any(
                    "could not tell" in l and l.endswith(": arrancando") for l in dice.splitlines()):
                fallos.append("la que esta arrancando no sale como dudosa: rc %s, %r" % (rc, dice))
            tmux("kill-session", "-t", "=arrancando")

            tanda()
            # Entre mirar y cerrar, la de Claude acaba y un editor ocupa su nombre.
            def finge_ps(cuerpo):
                (ciego / "ps").write_text("#!/bin/sh\n'%s' \"$@\"\ncase \"$*\" in -eo*command=)\n"
                                          "echo x >> '%s/veces'\n%s\nesac\n"
                                          % (shutil.which("ps"), ciego, cuerpo))
                (ciego / "veces").write_text("")
                return {"PATH": "%s:%s" % (ciego, entorno["PATH"])}

            abre({"por-nombre": de_claude["por-nombre"]})
            sereno("--stop-all", **finge_ps(
                "if [ \"$(wc -l < '%s/veces')\" -eq 2 ]; then\n"
                "tmux -L %s kill-session -t =por-nombre\n"
                "tmux -L %s new-session -d -s por-nombre 'sleep 120'\nfi" % (ciego, SOCK, SOCK)))
            if (ciego / "veces").read_text().count("x") != 2:
                fallos.append("la carrera no se ha probado: `ps` se llamo %r veces"
                              % (ciego / "veces").read_text().count("x"))
            if "por-nombre" not in quedan():
                fallos.append("cerro la sesion que ocupo el nombre de la que habia mirado")
            tmux("kill-session", "-t", "=por-nombre")

            tanda()
            # Un proceso con bytes que no son UTF-8 no tumba el programa. Y el aviso de cada
            # terminal no paga dos veces la foto de todos los procesos.
            rc, dice = sereno("--hook", **finge_ps("printf ' 99999 1 00:01 x\\377\\376\\n'"))
            if rc != 0 or "Traceback" in dice:
                fallos.append("unos bytes raros en `ps` tumban --hook: rc %s, %r" % (rc, dice[-200:]))
            if (ciego / "veces").read_text().count("x") != 1:
                fallos.append("--hook pide a `ps` todos los procesos %d veces"
                              % (ciego / "veces").read_text().count("x"))
            rc, dice = sereno("--stop-all", **finge_ps("printf ' 99999 1 00:01 x\\377\\376\\n'"))
            if rc != 0 or "Traceback" in dice:
                fallos.append("unos bytes raros en `ps` tumban --stop-all: rc %s, %r"
                              % (rc, dice[-200:]))

            tanda()
            # Y lo que se nombra o se elige por su numero se cierra, sea lo que sea.
            rc, dice = sereno("--stop", "notas")
            if "notas" in quedan() or rc != 0:
                fallos.append("--stop notas no cerro lo que se nombro: %r" % dice)
            antes = len(quedan())
            rc, dice = sereno("--close-sel", "1")
            if len(quedan()) != antes - 1 or rc != 0:
                fallos.append("--close-sel 1 no cerro la elegida: %r" % dice)
        except Basta:
            print("(se para en la primera tanda que falla)")
        finally:
            tmux("kill-server")

    for f in fallos:
        print("FALLO:", f)
    print("%d fallo(s)" % len(fallos) if fallos else
          "ok: se cierran las %d formas de tener un Claude dentro, las %d ajenas siguen, y "
          "lo que no se sabe no se toca" % (len(de_claude), len(ajenas)))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
