#!/usr/bin/env python3
"""`--json` no saca ni una linea de conversacion, y sus campos son de tipo cerrado.

Un `--json` acaba en barras de estado, en scripts de terceros y en pipes que nadie
previo. El panel puede ensenar el ultimo prompt porque lo esta mirando una persona
delante de su propia pantalla; una salida canalizable, no. Este test es lo que sostiene
esa promesa cuando alguien anada un campo mas dentro de seis meses.

Y sostiene la otra mitad del contrato: `schema`. La version del programa no sirve para
saber si los campos siguen ahi —sube por un color o por un texto—, asi que quien
consume esto necesita un numero que solo se mueva cuando algo deja de estar. La lista
de abajo ES el esquema 1: quitar un campo o cambiarle el tipo sin subir el numero
rompe a un tercero en silencio, y aqui se para antes.

El titulo se comprueba aparte y con el programa entero. Una sesion sin titulo propio se
ensena con la primera frase de un mensaje tuyo, y esa frase salia por aqui: la fila de
pega de este test ya traia el titulo puesto, asi que no podia verlo. Ahora hay una sesion
sin titulo por cada sitio del que `--json` saca filas.
"""
import contextlib, io, json, os, pathlib, subprocess, sys, tempfile, time

os.environ["SERENO_DEMO"] = "1"
RAIZ = pathlib.Path(__file__).resolve().parent.parent
ns = {"__name__": "sereno_test"}
exec(compile((RAIZ / "sereno").read_text(), "sereno", "exec"), ns)

SECRETO = "CANARIO-CONVERSACION-QUE-NO-DEBE-SALIR"
CAMPOS = {
    # `id` es la clave de la fila (nombre de tmux en una viva, uuid en una del
    # historial) y `session_id` es el id de la sesion de Claude, el que se le pasa a
    # `--resume`. Van los dos porque no son lo mismo, y confundirlos era un bug.
    "id": str, "session_id": str,
    "title": str, "project": str, "branch": str, "source": str,
    "state": str, "writing": bool, "tool_pending": bool, "turn_closed": bool,
    "idle_seconds": int,
    "attached": bool, "cwd_exists": bool,
    "memory_mb": int, "context_tokens": int, "context_max": int,
    "model": str, "pid": str,
    # El acumulado. `null` sin `--usage`, que es como corre este test.
    "input_tokens": int, "output_tokens": int, "cache_write_tokens": int,
    "cache_read_tokens": int, "assistant_turns": int, "compactions": int,
    "peak_context_tokens": int,
    "working_seconds": int, "api_cost_usd": float,
    "estimated_cost_usd": float,
    # Con quien choca y cuanto, en cifras. Nunca la RUTA: un path de cliente
    # dice tanto como una frase de la conversacion, y esto se canaliza.
    "clash_level": int, "clash_with": str, "clash_files": int,
    "clash_command": str,
    # Enum cerrado y en ingles. Nunca el comando que se atasca, que si sale en el panel.
    "stuck": list,
    # Los Codex hijos: pid, modelo, tiempo vivo y su run. Ni cwd ni tarea.
    "codex_children": list,
}
ESTADOS = {"writing", "in_command", "waiting", "stopped", "unknown"}

# Version del contrato que describe la tabla CAMPOS de arriba. Si este test falla por
# un campo que falta o cambia de tipo, el arreglo no es tocar la tabla y ya: es subir
# `ESQUEMA_JSON` en `sereno` y aqui, porque alguien ahi fuera lee esos campos.
ESQUEMA = 1
# Lo que envuelve a las filas. Ni una clave mas de las que estan aqui: un consumidor que
# haga `for s in d["sessions"]` no puede encontrarse otra cosa donde no la espera.
#
# La cuota del plan vive AQUI y no dentro de cada fila a proposito: es de la CUENTA, no de
# la sesion. Repetida en cuarenta filas invita a sumarla, que es justo lo que no significa.
# Los tres campos valen `null` mientras no se haya ejecutado `sereno-cuota`, que es el
# programa aparte —y el unico— que abre una conexion. Anadirlos NO sube `ESQUEMA`: nada
# se ha quitado ni ha cambiado de tipo, y quien lea el esquema 1 sigue leyendo lo mismo.
SOBRE = {"sereno": str, "schema": int, "sessions": list,
         "quota_session_pct": int, "quota_weekly_pct": int, "quota_fetched_at": int,
         # Los Codex sin sesion conocida: no son de ninguna fila, van aqui.
         "codex_orphans": list}


def uuid_de(n):
    return "%08d-2222-3333-4444-555555555555" % n


def titulos(tmp):
    """Fallos de `title` con el programa de verdad: cada via por la que llega una fila, con
    una sesion sin titulo propio, y al lado las que si lo tienen."""
    fallos = []
    proy = tmp / ".claude/projects/-home-alguien-tienda"
    vivas = tmp / "registro/live"
    bin_ = tmp / "bin"
    for d in (proy, vivas, bin_):
        d.mkdir(parents=True)

    def transcript(n, hace, titulo=None):
        lineas = [{"type": "user", "cwd": "/home/alguien/tienda", "message": {
                      "role": "user", "content": SECRETO + " y cambia el logo de la tienda"}},
                  {"type": "assistant", "message": {"role": "assistant", "content": [
                      {"type": "text", "text": "hecho"}], "stop_reason": "end_turn"}}]
        if titulo:
            lineas.append({"type": "ai-title", "aiTitle": titulo})
        f = proy / (uuid_de(n) + ".jsonl")
        f.write_text("\n".join(json.dumps(x) for x in lineas) + "\n")
        os.utime(f, (time.time() - hace, time.time() - hace))

    def registra(n, *mas):
        (vivas / ("%d.env" % n)).write_text("\n".join(
            ("id=" + uuid_de(n), "project_dir='%s'" % proy, "cwd=/home/alguien/tienda",
             "pid=", "title=tienda") + mas) + "\n")

    def programa(nombre, texto):
        (bin_ / nombre).write_text("#!/bin/sh\n" + texto)
        (bin_ / nombre).chmod(0o755)

    # Un tmux con una sesion y un `ps` con dos Codex: uno hijo de ella y otro suelto, los
    # dos con el encargo escrito en su linea de ordenes, que es donde lo lleva de verdad.
    programa("tmux", "[ -f '%s/sin-tmux' ] && exit 1\n"
                     "printf 'cc-tienda\\t1788700000\\t0\\t\\t4242\\t$0\\n'\n" % tmp)
    programa("ps", "cat <<'FIN'\n 4242 1 01:00 claude\n"
                   " 4243 4242 01:00 codex exec -m modelo-a %s y sigue\n"
                   " 4244 1 01:00 codex exec -m modelo-b %s y sigue\nFIN\n"
                   % (SECRETO, SECRETO))
    entorno = dict(os.environ, HOME=str(tmp), SERENO_REGISTRY=str(tmp / "registro"),
                   SERENO_DIR=str(tmp), SERENO_CLAUDE_SESSIONS_DIR=str(tmp / "nada"),
                   SERENO_LANG="en", PATH="%s:%s" % (bin_, os.environ["PATH"]))
    for v in ("SERENO_DEMO", "CLAUDE_DEMO", "TMUX"):
        entorno.pop(v, None)

    def pide(caso, espera, *args):
        r = subprocess.run([sys.executable, str(RAIZ / "sereno"), "--json", *args],
                           capture_output=True, text=True, env=entorno, timeout=60)
        if SECRETO in r.stdout:
            fallos.append("%s: --json lleva tu primer mensaje dentro" % caso)
        sobre = json.loads(r.stdout)
        salen = {s["session_id"]: s["title"] for s in sobre["sessions"]}
        if salen != {uuid_de(n): tit for n, tit in espera.items()}:
            fallos.append("%s: los titulos son %r y no %r" % (caso, salen, espera))
        return sobre

    transcript(1, 5)                                    # la de tmux, por su registro
    registra(1, "tmux_session=cc-tienda")
    transcript(2, 5)                                    # viva, y tmux no la ve
    transcript(3, 5, "Titulo de Claude")
    transcript(4, 7200)                                 # historial
    transcript(5, 7200, "Otro titulo")
    transcript(6, 5)                                    # la renombraste: es cosa tuya
    (proy / uuid_de(6)).mkdir()
    (proy / uuid_de(6) / "custom-title.json").write_text('{"customTitle": "Mi nombre"}')
    en_marcha = {1: "", 2: "", 3: "Titulo de Claude", 6: "Mi nombre"}
    sobre = pide("vivas", en_marcha)
    hijos = [h["model"] for s in sobre["sessions"] for h in s["codex_children"]]
    if hijos != ["modelo-a"] or [h["model"] for h in sobre["codex_orphans"]] != ["modelo-b"]:
        fallos.append("los Codex no salieron, asi que no se ha probado nada de ellos")
    pide("vivas, con --usage", en_marcha, "--usage")
    pide("vivas e historial", {**en_marcha, 4: "", 5: "Otro titulo"}, "--all")

    # Sin nada vivo sale el historial, y sin historial, las huerfanas del registro.
    (tmp / "sin-tmux").touch()
    for n in (1, 2, 3, 6):
        (proy / (uuid_de(n) + ".jsonl")).unlink()
    pide("solo historial", {4: "", 5: "Otro titulo"})
    for n in (4, 5):
        (proy / (uuid_de(n) + ".jsonl")).unlink()
    # El transcript de una huerfana puede no estar en la carpeta de siempre.
    lejos = tmp / "lejos"
    lejos.mkdir()
    for n, titulo in ((7, None), (8, "Huerfana con titulo"), (9, None)):
        transcript(n, 7200, titulo)
        (proy / (uuid_de(n) + ".jsonl")).rename(lejos / (uuid_de(n) + ".jsonl"))
        registra(n, *(("title=puesto-a-mano", "title_explicit=1") if n == 9 else ()))
        f = vivas / ("%d.env" % n)
        f.write_text(f.read_text().replace(str(proy), str(lejos)))
    (vivas / "1.env").unlink()
    pide("huerfanas", {7: "", 8: "Huerfana con titulo", 9: "puesto-a-mano"})
    return fallos


def vigilante():
    """`--watch` lee las mismas filas, y su aviso tiene que seguir diciendo cual es: es tu
    pantalla, no una tuberia, y un uuid no se reconoce."""
    espacio = dict(ns)
    exec(compile((RAIZ / "sereno").read_text(), "sereno", "exec"), espacio)
    fila = {"name": uuid_de(1), "title_full": "Cambia el logo", "title": "Cambia el logo",
            "_dicho": True, "attached": False, "meta": {}, "idle": 1.0,
            "pulso": {"escribe": True, "herramienta": False}}
    vueltas = [[fila], [dict(fila, idle=200.0, pulso={"escribe": False, "herramienta": False})]]
    avisos = []

    class Reloj:
        strftime = staticmethod(time.strftime)
        time = staticmethod(time.time)

        @staticmethod
        def sleep(_s):
            if not vueltas:
                raise KeyboardInterrupt

    espacio.update(live_sessions=lambda **kw: vueltas.pop(0), time=Reloj,
                   notifica=lambda titulo, cuerpo: avisos.append(cuerpo))
    with contextlib.redirect_stdout(io.StringIO()):
        espacio["watch"](cada=0)
    return [] if avisos == ["Cambia el logo"] else [
        "--watch ya no dice que sesion te espera: %r" % avisos]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        fallos = titulos(pathlib.Path(tmp).resolve())
    fallos += vigilante()
    fila = {
        "name": "una-sesion", "title": "t", "title_full": "t", "idle": 12.7,
        "attached": True, "mem_mb": 512.4, "pid": "999", "proyecto": "p", "rama": "b",
        "fuente": "claude", "created": 0, "meta": {"cwd": "/x", "lastPrompt": SECRETO},
        "pulso": {"escribe": False, "herramienta": False, "ctx": 176_000,
                  "modelo": "claude-opus-5", "lastPrompt": SECRETO, "aiTitle": "t"},
        # Lo que `detalles()` deja pegado a la fila cuando ya se ha mirado el panel.
        "_det": {"lastPrompt": SECRETO, "resp": SECRETO, "tool": SECRETO,
                 # El recorrido lleva comandos dentro: que no se escape por --json.
                 "ruta": [{"res": SECRETO}]},
    }
    (salida,) = ns["filas_json"]([fila])

    if SECRETO in str(salida):
        fallos.append("el JSON lleva conversacion dentro")
    sobran = set(salida) - set(CAMPOS)
    if sobran:
        fallos.append(f"campos no declarados: {sorted(sobran)} "
                      "(anadelos a este test y confirma que no llevan conversacion)")
    faltan = set(CAMPOS) - set(salida)
    if faltan:
        fallos.append(f"campos que desaparecieron: {sorted(faltan)} — eso ROMPE a "
                      f"quien lea el esquema {ESQUEMA}: sube ESQUEMA_JSON en `sereno` "
                      "y aqui, y dilo en el CHANGELOG")
    for k, tipo in CAMPOS.items():
        v = salida.get(k)
        if v is not None and not isinstance(v, tipo):
            fallos.append(f"{k} es {type(v).__name__}, se esperaba {tipo.__name__} o null")
    if salida.get("state") not in ESTADOS:
        fallos.append(f"estado fuera del enum: {salida.get('state')!r}")

    # ── el sobre: lo que envuelve a las filas, y el numero de contrato ──────
    if ns["ESQUEMA_JSON"] != ESQUEMA:
        fallos.append(f"el programa dice esquema {ns['ESQUEMA_JSON']} y este test "
                      f"describe el {ESQUEMA}: uno de los dos se quedo atras")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ns["print_json"]([fila])
    try:
        sobre = json.loads(buf.getvalue())
    except Exception as e:
        sobre = None
        fallos.append(f"lo que imprime --json no es JSON: {e}")
    if sobre is not None:
        if set(sobre) != set(SOBRE):
            fallos.append(f"el sobre de --json cambio: sobran "
                          f"{sorted(set(sobre) - set(SOBRE))}, faltan "
                          f"{sorted(set(SOBRE) - set(sobre))}")
        for k, tipo in SOBRE.items():
            # `null` cuela, igual que en las filas y por lo mismo: distingue "no se
            # midio" de un cero. Sin `sereno-cuota` corriendo, los tres de la cuota son
            # null SIEMPRE, y este test corre asi.
            if k in sobre and sobre[k] is not None and not isinstance(sobre[k], tipo):
                fallos.append(f"sobre.{k} es {type(sobre[k]).__name__}, se esperaba "
                              f"{tipo.__name__}")
        if sobre.get("schema") != ESQUEMA:
            fallos.append(f"--json anuncia esquema {sobre.get('schema')!r} y no "
                          f"{ESQUEMA}")
        if SECRETO in buf.getvalue():
            fallos.append("lo que imprime --json lleva conversacion dentro")

    # Y sobre las filas de la demo, que pasan por todas las ramas de estado.
    for r in ns["sesiones_demo"]():
        e = ns["estado_estable"](r)
        if e not in ESTADOS:
            fallos.append(f"demo {r['name']}: estado {e!r} fuera del enum")

    if fallos:
        print("FALLA:")
        for f in fallos:
            print("  -", f)
        return 1
    print(f"ok: esquema {ESQUEMA}, {len(CAMPOS)} campos tipados, enum cerrado, "
          "cero conversacion")
    return 0


if __name__ == "__main__":
    sys.exit(main())
