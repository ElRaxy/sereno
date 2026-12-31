#!/usr/bin/env python3
"""Una huerfana que no se abre NO se archiva. Si se archiva, se pierde.

Las huerfanas son las sesiones que sobrevivieron a cerrar Warp: viven como entradas en el
registro y la lista las ofrece para reanudarlas. Archivar una es decir "esta ya esta
resuelta", y a partir de ahi **no se vuelve a ofrecer**.

El orden estaba al reves:

    path = write_launch_config(elegidas)
    archive(elegidas, "restored")          # <- primero
    subprocess.run(["open", ...])          # <- y luego, sin mirar

Asi que un `open` que fallara —una maquina sin Warp, un Linux donde ese binario ni
existe— dejaba las huerfanas marcadas como restauradas sin haberlas abierto: no se
reanudaban y ademas desaparecian de la lista. No es un mensaje equivocado, es perderlas.

El control positivo es la mitad que hace que esto pruebe algo: cuando SI se abren, se
archivan. Sin el, un `archive` borrado del codigo pasaria el caso de arriba.
"""
import contextlib, io, os, pathlib, sys, tempfile

RAIZ = pathlib.Path(__file__).resolve().parent.parent


def carga(abre):
    os.environ["SERENO_TMUX_SOCK"] = "no-existe-este-socket"
    os.environ.pop("SERENO_DEMO", None)
    ns = {"__name__": "sereno_test"}
    exec(compile((RAIZ / "sereno").read_text(), "sereno", "exec"), ns)
    ns["LAUNCH"] = pathlib.Path(tempfile.mkdtemp())
    ns["abre_varias"] = lambda pestanas, config, cual=None: (
        ("warp", len(pestanas)) if abre else (None, 0))
    return ns


def huerfana(tmp, sid):
    f = tmp / f"{sid}.env"
    f.write_text(f"id={sid}\ncwd=/home/u/proyecto\n")
    return {"id": sid, "cwd": "/tmp", "title": "una", "_file": f,
            "resume_flags__list": []}


def main():
    fallos = []
    for abre, deberia_archivar in ((False, False), (True, True)):
        tmp = pathlib.Path(tempfile.mkdtemp())
        ns = carga(abre)
        ns["ROOT"] = tmp / "registro"
        elegidas = [huerfana(tmp, "aaaa1111"), huerfana(tmp, "bbbb2222")]
        archivadas = []
        real_archive = ns["archive"]
        ns["archive"] = lambda items, folder: (archivadas.extend(items)
                                               or real_archive(items, folder))
        _path, pestanas = ns["write_launch_config"](elegidas)
        # La decision la toma el PROGRAMA, no este fichero: `reanuda` es la que abre y
        # archiva, y es la que usan las dos rutas de verdad. Replicar aqui el `if hechas`
        # —como hacia la primera version de este test— dejaba pasar invertirlo en el
        # codigo: los dos mutantes (`if True:` y `if False:`) sobrevivian en verde.
        cual, hechas = ns["reanuda"](pestanas, ns["CONFIG_NAME"], elegidas)
        if bool(archivadas) != deberia_archivar:
            fallos.append(f"con abre={abre} se archivaron {len(archivadas)}: "
                          f"se esperaba {'archivar' if deberia_archivar else 'NO archivar'}")
        # Y el fichero de la huerfana sigue donde estaba cuando no se abrio: es lo que
        # hace que la lista se la vuelva a ofrecer manana.
        sigue = all(h["_file"].exists() for h in elegidas)
        if abre and sigue:
            fallos.append("abiertas y sin archivar: volverian a ofrecerse ya reanudadas")
        if not abre and not sigue:
            fallos.append("sin abrir, el fichero de la huerfana ya no esta: perdida")

    # Si solo se abre una de dos no se sabe cual fallo, asi que no se archiva ninguna.
    tmp = pathlib.Path(tempfile.mkdtemp())
    ns = carga(True)
    ns["ROOT"] = tmp / "registro"
    ns["abre_varias"] = lambda pestanas, config, cual=None: ("tmux", 1)
    dos = [huerfana(tmp, "dddd4444"), huerfana(tmp, "eeee5555")]
    ns["reanuda"](ns["write_launch_config"](dos)[1], ns["CONFIG_NAME"], dos)
    if not all(h["_file"].exists() for h in dos):
        fallos.append("se abre una de dos y se archivan las dos: la otra se pierde")

    # La tecla `r` del selector, por la via de verdad: `main()` compone el `ejecutar` y el
    # selector lo llama con el sitio y el modelo elegidos. Con dos parametros en vez de
    # cuatro reventaba, curses se lo tragaba y salia «sin cambios».
    tmp = pathlib.Path(tempfile.mkdtemp())
    ns = carga(True)
    ns["ROOT"], ns["archive"] = tmp / "registro", lambda items, folder: None
    una = dict(huerfana(tmp, "cccc3333"), _transcript=tmp / "t.jsonl",
               resume_flags__list=["--model", "sonnet"])
    ida = dict(huerfana(tmp, "ffff6666"), _transcript=tmp / "t.jsonl", cwd=str(tmp / "borrada"))
    abiertas = []
    ns["orphans"], ns["live_sessions"] = lambda: [una, ida], lambda *a, **k: []
    ns["_quiza_en_tmux"], ns["DEMO"] = lambda argv: None, False
    ns["fila_de_huerfana"] = lambda e: {"name": e["id"], "meta": e}
    ns["abre_varias"] = lambda pestanas, config, cual=None: (
        abiertas.append((cual, [p[1] for p in pestanas])) or (cual, len(pestanas)))
    # Una de Codex, marcada tras pulsar TAB: no es del registro y tiene que abrirse igual.
    ajena = {"name": "x", "title": "x", "abrir": ["codex", "resume", "x"], "meta": {"cwd": "/tmp"}}

    def selector(filas, muertas=False, ejecutar=None, **_k):
        for extra in (("tmux",), ("tmux", "opus")):
            ejecutar("reopen", filas, *extra)
        aviso, _q = ejecutar("reopen", filas + [ajena], "tmux")
        if "1 " not in aviso.split("\u00b7")[-1]:
            fallos.append(f"no se dice que una no tiene directorio al que volver: {aviso!r}")
        sola = [f for f in filas if f["name"] == "ffff6666"]
        aviso, quedan = ejecutar("reopen", sola, "tmux")
        if "tmux" in aviso or "1 " not in aviso or len(quedan) != 2:
            fallos.append(f"sin ninguna que abrir se culpa al lanzador: {aviso!r}")
        return "hecho", []
    ns["pick_ui"] = selector
    argv, entrada = sys.argv, sys.stdin
    sys.argv, sys.stdin = ["sereno"], type("Tty", (), {"isatty": lambda self: True})()
    try:
        ns["main"]()
    except (TypeError, KeyError) as e:
        fallos.append(f"reabrir una huerfana con `r` revienta: {e!r}")
    finally:
        sys.argv, sys.stdin = argv, entrada
    # La que perdio su directorio no se abre; la de Codex, solo en la tercera.
    if [(c, len(o)) for c, o in abiertas] != [("tmux", 1), ("tmux", 1), ("tmux", 2)]:
        fallos.append(f"no se abren las que son, donde se eligio: {abiertas}")
    elif "cccc3333" not in abiertas[2][1][0] or "codex" not in abiertas[2][1][1]:
        fallos.append(f"marcadas juntas, falta la huerfana o la de Codex: {abiertas[2]}")
    elif "opus" in abiertas[0][1][0] or not abiertas[1][1][0].endswith("--model opus --fork-session"):
        fallos.append(f"el modelo elegido no gana al que traia la sesion: {abiertas}")

    # `--yes` con otra sesion abierta fuera de tmux: esa no se toca y la huerfana se reanuda.
    # Con todas las de tmux ya en su pestana, no hay nada que hacer y no es un error.
    externa = {"name": "gggg7777", "attached": False, "working": False, "meta": {"id": "gggg7777"}}
    en_tmux = {"name": "cc-x", "attached": True, "working": False, "meta": {"id": "x"}}
    ns["registro_cc"] = lambda ahora=None: ({} if ns["_CACHE_CC"]       # leido hace un rato
                                            else {"gggg7777": {"pid": 1, "estado": "idle"}})
    ns["orphans"], ns["print_live"] = lambda: [una], lambda *a, **k: None
    ns["reparte_claude"] = lambda filas, foto=None: (filas, [], [])
    for filas, quiere in (([externa], (0, 1)), ([externa, en_tmux], (0, 0))):
        ns["live_sessions"], hasta = lambda *a, filas=filas, **k: list(filas), len(abiertas)
        ns["_CACHE_CC"].update(t=0, v={})
        sys.argv = ["sereno", "--yes"]
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                hecho = ns["main"](), len(abiertas) - hasta
        finally:
            sys.argv = argv
        if hecho != quiere or any("gggg7777" in o for _c, os_ in abiertas[hasta:] for o in os_):
            fallos.append(f"--yes con {[f['name'] for f in filas]}: {hecho} y no {quiere}")

    # Sin huerfanas, con historial y en una terminal: no hay nada que reabrir, y `--yes` no pregunta.
    ns["orphans"], ns["sesiones_de_disco"] = lambda: [], lambda *a, **k: [externa]
    ns["live_sessions"] = lambda *a, **k: [externa]
    ns["pick_ui"] = lambda *a, **k: fallos.append("--yes abre el selector y espera una tecla")
    for orden, dice in ((["--yes"], False), (["--hook", "--yes"], True)):
        sys.argv, salida = ["sereno", *orden], io.StringIO()
        sys.stdin = type("Tty", (), {"isatty": lambda self: True})()
        ns["_CACHE_CC"].clear()
        try:
            with contextlib.redirect_stdout(salida):
                ns["main"]()
        finally:
            sys.argv, sys.stdin = argv, entrada
        if bool(salida.getvalue().strip()) != dice:
            fallos.append(f"{orden} escribe {salida.getvalue()!r}")

    # Reabierta a mano, sin pasar por el lanzador, deja de ofrecerse: lo dice el CLI, y se le
    # pregunta en el momento en vez de fiarse de lo leido hace un rato.
    ns = carga(True)
    ns["LIVE"], ns["DEMO"] = pathlib.Path(tempfile.mkdtemp()), False
    for sid in ("aaaa1111", "bbbb2222"):
        huerfana(ns["LIVE"], sid)
    ns["_CACHE_CC"].update(t=0, v={})
    ns["registro_cc"] = lambda ahora=None: ({} if ns["_CACHE_CC"]
                                            else {"aaaa1111": {"pid": 1, "estado": "idle"}})
    if [e["id"] for e in ns["orphans"]()] != ["bbbb2222"]:
        fallos.append(f"se ofrece reanudar una que ya esta abierta: {ns['orphans']()}")

    # Y la decision sigue estando en UN solo sitio. Cuando estaba escrita dos veces —una
    # en el selector y otra en la linea de comandos— arreglarla en una copia dejaba la
    # otra invertida, que es exactamente como se colo el fallo que esta release arregla.
    fuente = (RAIZ / "sereno").read_text()
    restaurados = fuente.count('"restored")')
    if restaurados != 1:
        fallos.append(f"la decision de archivar como restaurada esta en {restaurados} "
                      "sitios: vuelve a haber copias que se pueden invertir por separado")
    if "def reanuda(" not in fuente:
        fallos.append("ya no existe `reanuda`: la decision volvio a las rutas")
    # Las dos rutas la llaman a ella, y ninguna abre por su cuenta.
    for ruta in ('reanuda(pestanas, CONFIG_NAME, elegidas, donde)',
                 'reanuda(pestanas, CONFIG_NAME, resumable + skipped)'):
        if ruta not in fuente:
            fallos.append(f"una ruta dejo de pasar por `reanuda`: falta {ruta}")

    for f in fallos:
        print("FALLA:", f)
    print("OK: test_huerfanas_no_se_archivan_sin_abrir" if not fallos
          else f"{len(fallos)} fallos")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
