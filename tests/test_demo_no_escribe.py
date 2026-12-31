#!/usr/bin/env python3
"""La demo no escribe nada: ni tu ultimo destino ni ningun otro fichero, por ningun camino.

`test_demo_aislado.py` vigila lo que la demo LEE. Lo que escribia no lo miraba nadie, y el
cuadro de `c` y el de `r` dejaban lo elegido en el `preferencias.json` de verdad: probabas
la demo y tu siguiente relevo salia hacia otro sitio.

Se hace una casa con sus ficheros puestos, se le saca una foto entera —rutas, contenido y
fecha— y se recorre la demo: cada orden, y el selector con cada tecla que hace algo. La foto
de despues tiene que ser la misma. Y no se lanza ningun programa.
"""
import contextlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from doble_curses import espia            # noqa: E402  (el path se fija arriba)

RAIZ = pathlib.Path(__file__).resolve().parent.parent
ESPACIO, TAB, ENTER, ESC = 32, 9, 10, 27
UUID = "11111111-2222-3333-4444-555555555555"
ORDENES = (["--list"], ["--json"], ["--json", "--all", "--usage"], ["--now"], ["--hook"], [],
           ["--yes"], ["--dismiss"], ["--stop-all"], ["--stop", "demo-infra-3"],
           ["--close-sel", "all"], ["--stop-sel", "1"], ["--add", UUID], ["--disk"],
           ["--hoy"], ["--find", "docker"], ["--restore"], ["--restore", "--notify"])
# Dos marcadas y la tecla; en los cuadros, el segundo de la lista, que no es el guardado.
TECLAS = {"c": [ESPACIO, ESPACIO, ord("c"), ord("2")],
          "c con conversacion y otro sitio": [ESPACIO, ord("c"), ord("k"), ord("w"), ord("1")],
          "r": [ESPACIO, ESPACIO, ord("r"), ord("2")],
          "x": [ESPACIO, ord("x"), ord("y")],
          "ENTER": [ENTER],
          "TAB y ENTER": [TAB, TAB, ENTER, ESPACIO, ord("r"), ord("2")],
          "y, n y s": [ord("y"), ord("n"), ESC, ord("s")]}


def foto(casa):
    return {str(p.relative_to(casa)): (p.stat().st_mtime_ns,
                                       p.read_bytes() if p.is_file() else None)
            for p in casa.rglob("*")}


class Procesos:
    """En vez de `subprocess`: apunta lo que se lanzaria y no lanza nada."""
    SubprocessError, TimeoutExpired = subprocess.SubprocessError, subprocess.TimeoutExpired
    lanzados = []

    @classmethod
    def run(cls, cmd, **_kw):
        cls.lanzados.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")


def main():
    fallos = []
    with tempfile.TemporaryDirectory() as tmp:
        casa = pathlib.Path(tmp).resolve() / "casa"
        reg = casa / ".claude/warp-sessions"
        for d in (reg / "live", casa / ".warp/launch_configurations",
                  casa / ".claude/projects/-x", casa / ".sereno"):
            d.mkdir(parents=True)
        (reg / "preferencias.json").write_text(json.dumps(
            {"relevo_arnes": "claude", "relevo_donde": "kitty", "abrir_donde": "kitty"}))
        (reg / "live/a.env").write_text("id=%s\ncwd=/\npid=\ntitle=a\n" % UUID)
        (casa / ".claude/projects/-x" / (UUID + ".jsonl")).write_text("{}\n")
        for v in ("SERENO_DEMO", "CLAUDE_DEMO", "SERENO_REGISTRY", "CLAUDE_REGISTRY",
                  "SERENO_WARP_REG", "CLAUDE_WARP_REG", "SERENO_DIR", "SERENO_TMUX_AUTO",
                  "SERENO_LANZADOR", "SERENO_DEBUG", "CLAUDE_DEBUG", "SERENO_RELEVO", "TMUX"):
            os.environ.pop(v, None)
        os.environ.update(HOME=str(casa), SERENO_LANG="en", PYTHONDONTWRITEBYTECODE="1",
                          SERENO_TMUX_SOCK="no-existe-este-socket")
        antes = foto(casa)

        def cambios():
            """Lo que ha cambiado desde la ultima vez que se miro."""
            nonlocal antes
            ahora, previa = foto(casa), antes
            antes = ahora
            return sorted(k for k in set(previa) | set(ahora) if previa.get(k) != ahora.get(k))

        for orden in ORDENES:
            subprocess.run([sys.executable, str(RAIZ / "sereno"), "--demo", *orden],
                           capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
            tocados = cambios()
            if tocados:
                fallos.append("--demo %s escribe: %s" % (" ".join(orden), tocados))

        # El selector, con `main()` entero y un terminal de mentira. Con todo a favor: los
        # CLI instalados, sitios donde abrir y directorios que existen.
        import curses as real
        ns = {"__name__": "sereno_test"}
        exec(compile((RAIZ / "sereno").read_text(), "sereno", "exec"), ns)
        ns.update(subprocess=Procesos, hay_warp=lambda: True, _dir_util=lambda _c: True,
                  arneses_disponibles=lambda: ["codex", "claude", "gemini"],
                  lanzadores_disponibles=lambda: ["warp", "tmux", "kitty"])
        entrada, args = sys.stdin, sys.argv
        sys.stdin = type("Tty", (), {"isatty": lambda s: True})()
        sys.argv = ["sereno", "--demo"]

        def pulsa(teclas, columnas=160):
            cajon, fuera = [], io.StringIO()
            sys.modules["curses"] = espia(real, 40, columnas, teclas + [ord("q")], cajon,
                                          ns["ancho"])
            try:
                with contextlib.redirect_stdout(fuera), contextlib.redirect_stderr(fuera):
                    ns["main"]()
            finally:
                sys.modules["curses"] = real
            return cajon, fuera.getvalue()

        for caso, teclas in TECLAS.items():
            cajon, _dice = pulsa(teclas)
            if not cajon or cajon[0].teclas:
                fallos.append("%s: el selector no llego a leer las teclas" % caso)
            tocados = cambios()
            if tocados:
                fallos.append("la demo escribe con %s: %s" % (caso, tocados))
            if Procesos.lanzados:
                fallos.append("la demo lanza programas con %s: %r" % (caso, Procesos.lanzados))
                Procesos.lanzados.clear()

        # ENTER no tiene nada que abrir, y lo dice sin echarte. Sin Warp, que es lo normal, el
        # selector se cerraba callado: es la primera tecla que pulsa quien prueba la demo.
        for warp in (False, True):
            ns["hay_warp"] = lambda warp=warp: warp
            for columnas in (160, 40):
                for teclas in ([ENTER], [TAB, ENTER]):
                    cajon, dice = pulsa(teclas, columnas)
                    donde = "%r, %s Warp y %d columnas" % (teclas, "con" if warp else "sin", columnas)
                    if not cajon or cajon[0].teclas:
                        fallos.append("en la demo, ENTER cierra el selector: " + donde)
                        continue
                    celdas = cajon[0].celdas
                    pinta = "\n".join("".join(celdas.get((y, x), " ") for x in range(columnas))
                                      for y in range(40))
                    if "Nothing opens in the demo." not in pinta:
                        fallos.append("en la demo, ENTER no dice que no se abre nada: " + donde)

        # Y si la interfaz se rompe, la traza se ve pero no se guarda.
        ns["live_sessions"] = ns["sesiones_demo"]
        ns["ordena"] = lambda *a, **k: 1 / 0
        _cajon, dice = pulsa([])
        if "ZeroDivisionError" not in dice:
            fallos.append("un fallo de la interfaz en la demo no se ve por ningun lado")
        tocados = cambios()
        if tocados:
            fallos.append("un fallo de la interfaz en la demo escribe: %s" % tocados)
        sys.stdin, sys.argv = entrada, args

    for f in fallos:
        print("FALLO:", f)
    print("%d fallo(s)" % len(fallos) if fallos else
          "ok: %d ordenes y %d recorridos del selector, y ni un fichero tocado"
          % (len(ORDENES), len(TECLAS) + 1))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
