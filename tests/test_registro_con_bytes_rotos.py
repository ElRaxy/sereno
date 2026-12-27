#!/usr/bin/env python3
"""Una entrada del registro que no es UTF-8 valido no tumba la lista entera.

El lanzador escribe los flags con `printf '%q'`; con un locale que no es UTF-8, un emoji
del prompt sale medio escapado (`$'\xf0\237\223\236 ...'`: el primer byte crudo y el resto
en octal) y el fichero deja de ser UTF-8. `read_entry` hacia `read_text()` y el
UnicodeDecodeError subia hasta `main`: `claude-sessions` sin argumentos daba un traceback
al encender el Mac (2026-12-08, siete entradas asi).

El control positivo: el resto de claves de esa misma entrada se siguen leyendo.
"""
import os, pathlib, sys, tempfile

RAIZ = pathlib.Path(__file__).resolve().parent.parent


def main():
    os.environ["SERENO_TMUX_SOCK"] = "no-existe-este-socket"
    os.environ.pop("SERENO_DEMO", None)
    ns = {"__name__": "sereno_test"}
    exec(compile((RAIZ / "sereno").read_text(), "sereno", "exec"), ns)
    with tempfile.TemporaryDirectory() as d:
        f = pathlib.Path(d) / "1-1.env"
        f.write_bytes(b"id=abc\ntmux_session=claude-1\n"
                      b"resume_flags=--permission-mode bypassPermissions $'\xf0\\237\\223\\236 Llamada'\n")
        e = ns["read_entry"](f)
    fallos = []
    if not e:
        fallos.append("read_entry devolvio vacio")
    elif e.get("id") != "abc" or e.get("tmux_session") != "claude-1":
        fallos.append(f"claves perdidas: {e}")
    if fallos:
        print("FALLA:", *fallos, sep="\n  ")
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
