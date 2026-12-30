#!/usr/bin/env python3
"""`r` abre las marcadas tambien cuando no hay ninguna sesion viva, y en lo que saca `--find`.

Es justo despues de un reinicio cuando mas falta hace: no queda nada corriendo y quieres
de vuelta las tres de ayer. Ahi el selector se abria sin nadie que ejecutara la accion, asi
que marcabas, pulsabas `r` y el programa se cerraba sin abrir nada ni decirlo. Con una sola
viva funcionaba, y por eso no se vio.

Se corre `main()` entero, con un terminal de mentira y el abridor pinchado. Lo que se mira:

  · llegan las marcadas, todas, con su `--resume` y en el sitio elegido en el cuadro;
  · el cuadro de donde abrir sale, y cancelarlo no abre nada;
  · abrirlas no te echa del selector, y si no se abre ninguna se dice;
  · una cuya carpeta ya no existe no se abre ni se cuenta, y se dice: `claude --resume` solo
    la encuentra desde su carpeta.
"""
import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from doble_curses import espia            # noqa: E402  (el path se fija arriba)

RAIZ = pathlib.Path(__file__).resolve().parent.parent
ESPACIO, R, UNO, DOS, ESC, Q = 32, ord("r"), ord("1"), ord("2"), 27, ord("q")
IDS = ["%08d-2222-3333-4444-555555555555" % n for n in (1, 2, 3)]


def corre(ns, argv, teclas, abiertas=None):
    """(lo que se pidio abrir, pantallas pintadas, codigo de salida) de un `sereno` entero."""
    import curses as real
    pedidas, cajon = [], []

    def abre(pestanas, _config, cual=None):
        pedidas.append((cual, sorted(cmd.split("--resume ")[1] for _t, cmd, _c in pestanas)))
        n = len(pestanas) if abiertas is None else abiertas
        return (cual, n) if n else (None, 0)

    # El ultimo sitio elegido sale el primero: sin esto el `2` de una vuelta es otro en la
    # siguiente.
    with contextlib.suppress(OSError):
        ns["PREFS"].unlink()
    ns["abre_varias"] = abre
    ns["lanzadores_disponibles"] = lambda: ["warp", "tmux"]
    entrada, args = sys.stdin, sys.argv
    sys.modules["curses"] = espia(real, 40, 160, teclas, cajon, ns["ancho"])
    sys.stdin = type("Tty", (), {"isatty": lambda s: True})()
    sys.argv = ["sereno"] + argv
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            rc = ns["main"]()
    finally:
        sys.modules["curses"], sys.stdin, sys.argv = real, entrada, args
    pintado = []
    for p in cajon:
        for celdas in p.fotogramas + [p.celdas]:
            filas = {}
            for (y, x), ch in sorted(celdas.items()):
                filas.setdefault(y, []).append(ch)
            pintado.append("\n".join("".join(f) for _y, f in sorted(filas.items())))
    return pedidas, pintado, rc


def main():
    fallos = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp).resolve()
        tienda = tmp / "tienda"
        proy = tmp / ".claude/projects/-tienda"
        for d in (tienda, proy):
            d.mkdir(parents=True)
        for n, sid in enumerate(IDS):
            f = proy / (sid + ".jsonl")
            f.write_text("\n".join(json.dumps(x) for x in (
                {"type": "user", "cwd": str(tienda), "message": {
                    "role": "user", "content": "Cambia la cabecera de la tienda, por favor"}},
                {"type": "ai-title", "aiTitle": "Encargo %d" % n})) + "\n")
            hace = time.time() - 7200 - n
            os.utime(f, (hace, hace))
        os.environ.update(HOME=str(tmp), SERENO_REGISTRY=str(tmp / "registro"),
                          SERENO_DIR=str(tmp), SERENO_TMUX_SOCK="no-existe-este-socket",
                          SERENO_CLAUDE_SESSIONS_DIR=str(tmp / "nada"),
                          SERENO_LANG="en", SERENO_DEBUG="1")
        for v in ("SERENO_DEMO", "CLAUDE_DEMO", "SERENO_TMUX_AUTO", "SERENO_LANZADOR"):
            os.environ.pop(v, None)
        ns = {"__name__": "sereno_test"}
        exec(compile((RAIZ / "sereno").read_text(), "sereno", "exec"), ns)

        for caso, argv in (("sin ninguna viva", []), ("--find", ["--find", "cabecera"])):
            # ESPACIO marca y baja: dos veces son las dos primeras.
            pedidas, pintado, rc = corre(ns, argv, [ESPACIO, ESPACIO, R, DOS, Q])
            if pedidas != [("tmux", IDS[:2])]:
                fallos.append("%s: se marcaron dos y se pidio en tmux, y se abrio %r"
                              % (caso, pedidas))
            if not any("2 reattached with tmux" in p for p in pintado):
                fallos.append("%s: no dice cuantas ha abierto, o se sale al abrirlas" % caso)
            if rc != 0:
                fallos.append("%s: sale con %s" % (caso, rc))

            pedidas, pintado, _rc = corre(ns, argv, [ESPACIO, R, ESC, Q])
            if pedidas or not any("nothing was opened" in p for p in pintado):
                fallos.append("%s: cancelar el cuadro no deja las cosas como estaban: %r"
                              % (caso, pedidas))

            _p, pintado, _rc = corre(ns, argv, [ESPACIO, R, UNO, Q], abiertas=0)
            if not any("Nothing here can open several" in p for p in pintado):
                fallos.append("%s: no se abre ninguna y no lo dice" % caso)

            # La primera pierde su carpeta, y con eso cae al fondo de la lista. Marcadas todas,
            # se abren las otras y se cuentan bien. Marcada sola, no se abre nada.
            f = proy / (IDS[0] + ".jsonl")
            texto, fecha = f.read_text(), f.stat().st_mtime
            f.write_text(texto.replace(str(tienda), str(tmp / "borrada")))
            os.utime(f, (fecha + 0.5, fecha + 0.5))
            pedidas, pintado, _rc = corre(ns, argv, [ord("a"), R, DOS, Q])
            if pedidas != [("tmux", IDS[1:])]:
                fallos.append("%s: con una sin carpeta se abrio %r" % (caso, pedidas))
            if not any("2 reattached with tmux" in p and "1 have nowhere to go back to" in p
                       for p in pintado):
                fallos.append("%s: no dice que una se queda sin abrir" % caso)
            pedidas, pintado, _rc = corre(ns, argv, [ord("G"), ESPACIO, R, DOS, Q])
            if pedidas or not any("1 have nowhere to go back to" in p for p in pintado):
                fallos.append("%s: la unica marcada no tiene carpeta y se abrio %r"
                              % (caso, pedidas))
            f.write_text(texto)
            os.utime(f, (fecha, fecha))

    for f in fallos:
        print("FALLO:", f)
    print("%d fallo(s)" % len(fallos) if fallos else
          "ok: `r` abre las marcadas sin sesiones vivas y desde --find, y lo dice")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
