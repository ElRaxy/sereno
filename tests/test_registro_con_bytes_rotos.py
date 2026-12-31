#!/usr/bin/env python3
"""Una entrada del registro que no es UTF-8 valido no tumba la lista entera.

El lanzador escribe los flags con `printf '%q'`; con un locale que no es UTF-8, un emoji
del prompt sale medio escapado (`$'\xf0\237\223\236 ...'`: el primer byte crudo y el resto
en octal) y el fichero deja de ser UTF-8. `read_entry` hacia `read_text()` y el
UnicodeDecodeError subia hasta `main`: `claude-sessions` sin argumentos daba un traceback
al encender el Mac (2026-12-08, siete entradas asi).

El control positivo: el resto de claves de esa misma entrada se siguen leyendo.

Y lo mismo con el historial, que escribe otro programa. Un numero donde va la carpeta, el
modelo o el titulo cerraba el selector y todas las listas, tambien `--json`. Aqui se cambia
cada dato de un historial bueno, uno a uno, por diez cosas que no son: nada puede reventar, y
el fichero se dice.

Y lo que trae no le da ordenes a tu terminal. Un titulo con `ESC[2J` dentro borraba la pantalla en
`--list`, en `--find` y en `--disk`.
"""
import contextlib, copy, io, json, os, pathlib, re, subprocess, sys, tempfile

RAIZ = pathlib.Path(__file__).resolve().parent.parent

UUID = "%08d-1111-4111-8111-111111111111"
# Un historial con todo lo que se lee de el, y bueno.
BUENO = [
    {"type": "user", "cwd": "/x/app", "gitBranch": "main", "timestamp": "2026-12-30T10:00:00.000Z",
     "message": {"role": "user", "content": "Arregla el login de la tienda, que falla a ratos"}},
    {"type": "assistant", "cwd": "/x/app", "timestamp": "2026-12-30T10:00:05.000Z",
     "message": {"role": "assistant", "id": "m1", "model": "claude-opus-5", "stop_reason": "tool_use",
                 "usage": {"input_tokens": 9, "output_tokens": 9, "cache_read_input_tokens": 9,
                           "cache_creation_input_tokens": 9,
                           "cache_creation": {"ephemeral_5m_input_tokens": 4,
                                              "ephemeral_1h_input_tokens": 5}},
                 "content": [{"type": "text", "text": "Voy a mirarlo"},
                             {"type": "tool_use", "id": "t1", "name": "Bash",
                              "input": {"command": "git commit -m x a.py"}}]}},
    {"type": "user", "timestamp": "2026-12-30T10:00:09.000Z",
     "message": {"role": "user", "content": [
         {"type": "tool_result", "tool_use_id": "t1", "is_error": False,
          "content": [{"type": "text", "text": "Exit code 1\\nnada"}]}]}},
    {"type": "system", "subtype": "compact_boundary", "compactMetadata": {"preTokens": 900}},
    {"type": "last-prompt", "lastPrompt": "Arregla el login"},
    {"type": "cost-state", "totalCostUSD": 1.5, "modelUsage": {"claude-opus-5[1m]": {"x": 1}}},
    {"type": "ai-title", "aiTitle": "Arreglar el login"},
]
MALOS = (None, 5, "x", [1, {"a": 2}], {"a": [1]}, 1.5, -5, 10 ** 400, float("inf"), "a\0b")


def _sitios(x, donde=()):
    """La ruta de cada dato de un JSON, de fuera adentro."""
    yield donde
    for k, v in (x.items() if isinstance(x, dict) else enumerate(x) if isinstance(x, list) else ()):
        yield from _sitios(v, donde + (k,))


def _todo(ns, p):
    """Por este fichero pasan todos los que leen un historial, y lo que sale se imprime."""
    for fino in (False, True):
        fila = ns["fila_de_transcript"](p, fino=fino)
        fila["_uso"] = ns["_uso"](p)
        ns["detalles"](fila)
        ns["last_user_text"](p)
        ns["ai_title"](fila["meta"])
        ns["_cwd_de_cabecera"](p)
        ns["USO"] = fino                       # `--usage`: que tampoco salga un Infinity
        json.dumps(ns["filas_json"]([fila], con_dicho=True), ensure_ascii=False,
                   allow_nan=False).encode()
        with contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO(), "utf-8")) as f:
            ns["print_live"](ns["colisiones"](ns["ordena"](ns["desambigua"]([fila]))))
            ns["print_hallazgos"](ns["buscar"]("login"), "login")
            f.flush()
    return fila


def historial_raro(ns):
    fallos, n, raros = [], 0, ns.get("RAROS", set())
    with tempfile.TemporaryDirectory() as d:
        ns["PROJECTS"] = pathlib.Path(d)
        carpeta = pathlib.Path(d) / "-x-app"
        carpeta.mkdir()

        def prueba(lineas, que):
            nonlocal n
            for f in carpeta.glob("*.jsonl"):
                f.unlink()
            n += 1
            p = carpeta / (UUID % n + ".jsonl")
            p.write_text("\n".join(l if isinstance(l, str) else json.dumps(l) for l in lineas) + "\n")
            raros.clear()
            try:
                return _todo(ns, p), str(p) in raros
            except Exception as ex:
                fallos.append("%s: %s: %s" % (que, type(ex).__name__, ex))
                return {}, True

        fila, raro = prueba(BUENO, "el bueno")
        if raro or fila.get("title_full") != "Arreglar el login" or fila.get("rama") != "main":
            fallos.append("el bueno no sale entero: raro=%s %s" % (raro, fila.get("title_full")))
        for i, linea in enumerate(BUENO):
            for donde in _sitios(linea):
                for malo in MALOS:
                    otra = copy.deepcopy(BUENO)
                    sitio = otra
                    for paso in ((i,) + donde)[:-1]:
                        sitio = sitio[paso]
                    sitio[((i,) + donde)[-1]] = malo
                    prueba(otra, "linea %d %s = %r" % (i, "/".join(map(str, donde)), malo))
        # Lo que no se entiende se dice, y el resto de la sesion se queda.
        for que, lineas in (("una lista por linea", ["[1,2]", "42"] + BUENO),
                            ("carpeta que es un numero", BUENO + [{"type": "x", "cwd": 7}]),
                            ("carpeta con un nulo", BUENO + [{"type": "x", "cwd": "/x/a\0b"}]),
                            ("tokens de menos", BUENO + [{"type": "assistant", "message": {
                                "usage": {"input_tokens": -1}}}]),
                            ("coste infinito", BUENO + [{"type": "cost-state", "totalCostUSD": float("inf")}]),
                            ("titulo que es un numero", BUENO + [{"type": "ai-title", "aiTitle": 5}])):
            fila, raro = prueba(lineas, que)
            if not raro or fila.get("title_full") != "Arreglar el login" or fila.get("proyecto") != "app":
                fallos.append("%s: raro=%s %s" % (que, raro, fila.get("title_full")))
        if not prueba(["\0" * 400], "todo ceros")[1]:
            fallos.append("un fichero de ceros no se dice")
        # Y lo que es normal no se dice: un dato vacio, y la linea que se esta escribiendo.
        for que, lineas in (("mensaje nulo", BUENO + [{"type": "user", "message": None}]),
                            ("linea a medias", BUENO + ['{"type":"user","mess'])):
            if prueba(lineas, que)[1]:
                fallos.append("%s: sale como raro, y pasa todos los dias" % que)
        for mitad in ("\\ud83d", "\\uD83D"):
            medio = BUENO + ['{"type":"ai-title","aiTitle":"Medio emoji %s"}' % mitad]
            if prueba(medio, "medio emoji")[0].get("title_full") != "Medio emoji ?":
                fallos.append("medio emoji no sale: " + mitad)
        # El codigo de salida de una orden, con mas cifras de las que `int()` admite.
        largo = json.loads(json.dumps(BUENO).replace("Exit code 1", "Exit code " + "9" * 5000))
        prueba(largo, "codigo de salida de 5000 cifras")
        if ns["_texto_resultado"]({"content": "Exit code " + "9" * 5000})[1] is not None:
            fallos.append("5000 cifras no son un codigo de salida")
        for ruta in ("/x/a\0b", "/" + "a" * 5000):
            try:
                if ns["raiz_repo"](ruta) or ns["hay_sitio"]("/x/a\0b"):
                    fallos.append("dice que existe una carpeta que no puede existir")
            except (OSError, ValueError) as ex:
                fallos.append("mirar si existe %r: %s" % (ruta[:9], ex))
        nombre = carpeta / (UUID % n) / "custom-title.json"
        nombre.parent.mkdir()
        for malo in ("[1]", '{"customTitle": 5}', "{", '{"customTitle": null}'):
            nombre.write_text(malo)
            if ns["custom_title"]({"_transcript": carpeta / (UUID % n + ".jsonl")}) != "":
                fallos.append("custom-title.json con %s" % malo)
    if n < 300:
        fallos.append("solo se han probado %d historiales" % n)
    return fallos


def de_punta_a_punta():
    """El programa entero, con un historial raro al lado de uno bueno: salen los dos."""
    fallos = []
    with tempfile.TemporaryDirectory(dir=str(pathlib.Path.home())) as d:
        carpeta = pathlib.Path(d) / ".claude/projects/app"       # sin `-`: no se sabe de donde es
        carpeta.mkdir(parents=True)
        for i, lineas in enumerate((BUENO, [{"type": "user", "cwd": 7}, 42])):
            (carpeta / (UUID % (i + 1) + ".jsonl")).write_text(
                "\n".join(json.dumps(l) for l in lineas) + "\n")
        entorno = dict(os.environ, HOME=d, SERENO_LANG="en", SERENO_TMUX_SOCK="no-existe",
                       CODEX_HOME=d, XDG_DATA_HOME=d)
        for orden, sale in ((["--list"], "Arreglar el login"), (["--json", "--all"], "Arreglar el login"),
                            (["--hoy"], "Arreglar el login"), (["--find", "tienda"], "tienda"),
                            (["--disk"], "app"), (["--hook"], "")):
            r = subprocess.run([sys.executable, str(RAIZ / "sereno")] + orden, env=entorno, timeout=60,
                               stdin=subprocess.DEVNULL, capture_output=True, text=True)
            if r.returncode or sale not in r.stdout or "Traceback" in r.stderr:
                fallos.append("%s: rc=%d %s" % (orden, r.returncode, r.stderr[-160:]))
            # `--find` solo abre el que lleva la palabra, y al abrir una terminal no se dice.
            if (UUID % 2 in r.stderr) != (orden[0] not in ("--find", "--hook")):
                fallos.append("%s: el fichero raro %s" % (orden, "no se dice" if orden[0] != "--hook"
                                                          else "se dice al abrir una terminal"))
    return fallos

# Color, borrar la pantalla, el nombre de la ventana, texto del reves, el CSI de un byte y un salto.
VENENO = "A\x1b[35;7mB\x1b[2J\x1b]0;otro\x07\u202e\u200e\u200f\u061c\x9b31m\r\nC"
DE_SERENO = re.compile("\x1b\\[[012]m")                 # negrita, atenuado y fin: las suyas
MANDAN = re.compile("[\x00-\x09\x0b-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]|otro")
INTACTOS = ("type", "subtype", "timestamp", "id", "tool_use_id", "role", "stop_reason")


def _envenena(x, clave=""):
    if isinstance(x, dict):
        return {k: _envenena(v, k) for k, v in x.items()}
    if isinstance(x, list):
        return [_envenena(v) for v in x]
    if not isinstance(x, str) or clave in INTACTOS:
        return x
    return "claude-" + VENENO if clave == "model" else x + VENENO + " en la tienda que falla a ratos"


def sin_ordenes(ns):
    """Ni una orden de las que traiga un historial llega a la terminal, salga por donde salga."""
    fallos = []
    if ns.get("limpio", str)("uno\tdos\n\x1b[1mtres") != "uno\tdos\ntres":
        fallos.append("limpio se lleva los saltos y los tabuladores, que no son ordenes")
    # Cada una sola en su linea, y escrita de las dos maneras que admite JSON: la que no es ASCII
    # puede venir tal cual, y un DEL tambien. Mirar solo si hay `\\u` se las dejaba.
    for orden in ("\x1b[2J", "\x7f", "\x9b2J", "\x9d0;otro\x9c", "\u202e", "\u2066", "\u200f", "\u061c"):
        for ascii_ in (True, False):
            j = ns["lee_linea"](json.dumps({"text": "a" + orden + "b"}, ensure_ascii=ascii_))
            if j["text"] != "ab":
                fallos.append("%r pasa dentro de una linea: %r" % (orden, j["text"]))
    with tempfile.TemporaryDirectory(dir=str(pathlib.Path.home())) as d:
        ns["PROJECTS"] = pathlib.Path(d)
        p = pathlib.Path(d) / "-x-app" / (UUID % 1 + ".jsonl")
        p.parent.mkdir()
        ns["de_usar_y_tirar"] = lambda ruta: False
        ns["cwd_procesos"] = lambda pids: {}
        titulos = [l for l in BUENO if l["type"] != "ai-title"]
        for que, lineas in (("con titulo", BUENO), ("sin titulo", titulos)):
            p.write_text("\n".join(json.dumps(_envenena(l)) for l in lineas) + "\n")
            ns["_CACHE_DISCO"].clear()
            e = {"id": UUID % 1, "_transcript": p, "cwd": "/x/" + VENENO, "title": VENENO,
                 "started": VENENO, "resume_flags__list": [VENENO]}
            externa = ns["_fila_externa"]("codex", "s1", VENENO, 1.0, ["codex"])
            for nombre, pinta in (
                    ("--list", lambda: ns["print_live"](ns["live_sessions"](con_ram=False, fino=True) + [externa])),
                    ("--now", ns["cmd_now"]), ("--hoy", ns["cmd_hoy"]), ("--disk", ns["cmd_disk"]),
                    ("--find", lambda: ns["print_hallazgos"](ns["buscar"]("tienda"), "tienda")),
                    ("huerfana", lambda: print(ns["describe"](e))),
                    ("huerfana con nombre", lambda: print(ns["describe"](dict(e, title_explicit="1")))),
                    ("choque", lambda: print(ns["_texto_colision"]({
                        "ficheros": ["/x/" + VENENO], "titulo": "t", "segundos_desde_la_ultima": None})))):
                with contextlib.redirect_stdout(io.StringIO()) as f:
                    pinta()
                sale = f.getvalue()
                if len(sale) < 5:
                    fallos.append("%s, %s: no sale nada que mirar" % (nombre, que))
                pasa = sorted(set(MANDAN.findall(DE_SERENO.sub("", sale))))
                if pasa:
                    fallos.append("%s, %s: llegan a la terminal %r" % (nombre, que, pasa))
            fila = ns["fila_de_transcript"](p)
            if "\n" in fila["title_full"] + fila["proyecto"] + fila["rama"]:
                fallos.append("%s: un salto de linea pinta una fila que no existe" % que)
            if fila["meta"]["cwd"] != "/x/app" + VENENO + " en la tienda que falla a ratos":
                fallos.append("la ruta para entrar en la carpeta ya no es la que era")
    return fallos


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
    fallos += historial_raro(ns) + de_punta_a_punta() + sin_ordenes(ns)
    if fallos:
        print("FALLA:", *fallos[:20], sep="\n  ")
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
