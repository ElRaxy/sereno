#!/usr/bin/env python3
"""Sin tmux, abrir una sesion que sigue abierta en otra terminal no arranca una segunda copia.

`claude --resume` sobre una sesion viva son dos procesos escribiendo un solo transcript, y la
documentacion de Claude Code avisa de que asi se pierden mensajes. Con tmux no pasa: el
`attach -d` muda la sesion. Se vigilan las dos puertas, ENTER y `r`, y que no se cierren de mas:
una sesion cerrada, una de tmux y una que se reabre con otro modelo (va con `--fork-session`)
se siguen abriendo.
"""
import contextlib, io, os, pathlib, sys, tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from doble_curses import espia            # noqa: E402  (el path se fija arriba)

os.environ["SERENO_DEMO"] = "1"
os.environ["SERENO_DEBUG"] = "1"
os.environ["SERENO_LANG"] = "en"
os.environ.pop("SERENO_LANZADOR", None)
RAIZ = pathlib.Path(__file__).resolve().parent.parent
ns = {"__name__": "sereno_test"}
exec(compile((RAIZ / "sereno").read_text(), "sereno", "exec"), ns)
NADA, TAB, ESPACIO, ENTER, R, UNO, Q = -1, 9, 32, 10, ord("r"), ord("1"), ord("q")
AVISO = "Still open in "


class SubprocesoConTty:
    """El `ps` que pregunta la terminal contesta `pts/8`; todo lo demas, como siempre."""

    def __init__(self, real):
        self.real = real

    def __getattr__(self, n):
        return getattr(self.real, n)

    def run(self, orden, *a, **k):
        if "tty=" in orden:
            return self.real.CompletedProcess(orden, 0, stdout="pts/8\n", stderr="")
        return self.real.run(orden, *a, **k)


def fila(nombre, sid):
    f = dict(ns["sesiones_demo"]()[2])        # una sin Codex colgando
    f.update(name=nombre, attached=False, abrir=None, fuente="claude", meta={"id": sid, "cwd": "/"},
             _demo=False)                          # hace de una de verdad: ENTER la abre
    return f


def pulsa(filas, *teclas, ancho=160, luego=None):
    """Lo que pinta el selector y lo que manda abrir al pulsar `teclas` con esas filas.

    `luego` es la lista que devuelve el refresco, que salta con la tecla NADA. El `ejecutar` de
    aqui no mira nada: lo que le llega se abre, como hace el de las huerfanas.
    """
    import curses as real
    ns["PREFS"] = pathlib.Path(tempfile.mkdtemp()) / "prefs.json"
    ns["lanzadores_disponibles"] = lambda: ["warp", "terminal"]
    abiertas, cajon = [], []
    ns["hay_warp"] = lambda: True
    ns["abrir_sesion"] = lambda r, callado=False: abiertas.append(r["name"]) or "x"

    def ejecutar(verbo, sel, donde=None, modelo=None):
        abiertas.extend(o[0] for o in (ns["_comando_de"](r, modelo) for r in sel) if o)
        return "4 reattached with Terminal.app \u00b7 1 have nowhere to go back to", filas
    sys.modules["curses"] = espia(real, 40, ancho, [*teclas, Q], cajon, ns["ancho"])
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            ns["pick_ui"](filas, ejecutar=ejecutar, recargar=lambda: luego or filas)
    finally:
        sys.modules["curses"] = real
    p = cajon[0]
    marcos = [*p.fotogramas, p.celdas]
    return abiertas, "\n".join("".join(m[k] for k in sorted(m)) for m in marcos)


def main():
    fallos = []
    ns["subprocess"] = SubprocesoConTty(ns["subprocess"])
    ns["registro_cc"] = lambda ahora=None: {"abierta": {"pid": os.getpid(), "estado": "idle"}}
    abierta, cerrada, de_tmux = fila("abierta", "abierta"), fila("cerrada", "cerrada"), fila("cc-una", "abierta")
    de_otro = dict(fila("codex", "abierta"), abrir=["codex", "resume", "abierta"], fuente="codex")
    for f, quiere in ((abierta, "pts/8"), (cerrada, ""), (de_tmux, ""), (de_otro, "")):
        if ns["otra_terminal"](f) != quiere:
            fallos.append("otra_terminal(%s) = %r" % (f["name"], ns["otra_terminal"](f)))
    if ns["pestanas_de"]([abierta])[0]:
        fallos.append("`r` abriria una segunda copia de la que sigue abierta")
    if not ns["pestanas_de"]([cerrada])[0] or not ns["pestanas_de"]([de_tmux])[0]:
        fallos.append("una cerrada o una de tmux ya no se abren")
    if "--fork-session" not in ns["pestanas_de"]([abierta], "opus")[0][0][1]:
        fallos.append("con otro modelo es una copia aparte y tiene que abrirse")
    for teclas in ((ENTER,), (ESPACIO, R, UNO)):
        abiertas, pintado = pulsa([abierta], *teclas)
        if abiertas or AVISO + "pts/8" not in pintado:
            fallos.append("%r sobre la abierta: abre %r y %s" % (
                teclas, abiertas, "avisa" if AVISO in pintado else "no avisa"))
        if len(pulsa([cerrada], *teclas)[0]) != 1:
            fallos.append("%r sobre la cerrada ya no la abre" % (teclas,))
    # Abierta en otra terminal con esta lista delante: el registro se lee al pulsar, no el de antes.
    siempre = ns["registro_cc"]
    for teclas in ((ENTER,), (ESPACIO, R, UNO)):
        ns["registro_cc"] = lambda ahora=None: {} if ns["_CACHE_CC"] else siempre()
        ns["_CACHE_CC"].update(t=0, v={})
        if pulsa([abierta], *teclas)[0]:
            fallos.append("%r se fia del registro de hace un rato y abre otra copia" % (teclas,))
    ns["registro_cc"] = siempre
    # Con otro modelo es una copia aparte, y se tiene que poder pedir desde el propio selector.
    abiertas, _p = pulsa([abierta], ESPACIO, R, ord("m"), UNO)
    if len(abiertas) != 1 or "--fork-session" not in abiertas[0]:
        fallos.append("con otro modelo no se abre desde el selector: %r" % abiertas)
    # Marcadas las dos: se abre la cerrada, la otra se deja y se dice donde esta.
    abiertas, pintado = pulsa([abierta, cerrada], ESPACIO, ESPACIO, R, UNO)
    if len(abiertas) != 1 or "cerrada" not in abiertas[0] or "1 left alone, open in pts/8" not in pintado:
        fallos.append("con las dos marcadas abre %r y no dice donde esta la otra" % abiertas)
    # En 80 columnas el final del aviso se recorta: la terminal tiene que ir delante.
    aqui = dict(fila("cc-dos", "dos"), attached=True)
    _a, pintado = pulsa([aqui, abierta], ESPACIO, ESPACIO, R, UNO, ancho=80)
    if "1 left alone, open in pts/8" not in pintado:
        fallos.append("en 80 columnas no se llega a leer en que terminal esta")
    # TAB carga el historial y no se relee. Una de ahi que se abre fuera entra por las vivas: con
    # las dos filas, una sola marca la abria dos veces.
    vieja, viva = dict(fila("vieja", "vieja"), fuente="historial"), fila("vieja", "vieja")
    de_verdad, ns["sesiones_externas"] = ns["sesiones_externas"], lambda vistos=(): [vieja]
    abiertas, _p = pulsa([cerrada], TAB, NADA, ESPACIO, R, ord("m"), UNO, luego=[viva])
    if len(abiertas) != 1:
        fallos.append("una del historial abierta fuera, marcada una vez, se abre %d" % len(abiertas))
    # Las inventadas no llevan id, y no por eso son la misma.
    sin_id = [dict(vieja, name="demo-%d" % i, meta={}) for i in range(3)]
    ns["sesiones_externas"] = lambda vistos=(): sin_id
    abiertas, _p = pulsa([ns["sesiones_demo"]()[2]], TAB, *[ESPACIO] * 4, R, UNO)
    if "4 marked" not in _p:
        fallos.append("TAB no enseña las sesiones sin id, que son las de la demo")
    ns["sesiones_externas"] = de_verdad
    # En 40 columnas sigue leyendose en cual esta.
    if AVISO + "pts/8" not in pulsa([abierta], ENTER, ancho=40)[1]:
        fallos.append("en 40 columnas ENTER no dice en que terminal esta")
    # La marcada se fue de la lista: no es que este abierta en otro sitio.
    abiertas, pintado = pulsa([cerrada], ESPACIO, NADA, R, UNO, luego=[abierta])
    if abiertas or AVISO in pintado or "Mark which ones" not in pintado:
        fallos.append("la marcada ya no esta y `r` dice otra cosa: abre %r" % abiertas)
    # La demo no tiene nada que preguntarle a la maquina.
    ns["registro_cc"] = lambda ahora=None: fallos.append("la demo lee el registro de verdad") or {}
    inventada = ns["sesiones_demo"]()[2]
    pulsa([inventada], ENTER), pulsa([inventada], ESPACIO, R, UNO)
    for m in fallos:
        print("FALLO:", m)
    print("%d fallo(s)" % len(fallos) if fallos
          else "ok: una sesion abierta en otra terminal se señala y no se duplica")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
