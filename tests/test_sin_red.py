#!/usr/bin/env python3
"""El programa no puede abrir una conexion, y aqui se demuestra.

Es la pregunta razonable de cualquiera que se plantee instalarlo: esto lee tus
prompts y las respuestas de tu agente. La respuesta no deberia ser "confia en mi",
asi que el test recorre el AST y falla si aparece un import de red, y ademas fija
la lista COMPLETA de programas externos que se lanzan.
"""
import ast, pathlib, re, sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
FUENTE = (RAIZ / "sereno").read_text()

RED = {"socket", "ssl", "http", "urllib", "urllib2", "requests", "httpx", "ftplib",
       "smtplib", "telnetlib", "asyncio", "xmlrpc", "webbrowser", "poplib",
       "imaplib", "aiohttp", "websockets"}

# Todo binario externo que puede ejecutar. Si aparece uno nuevo, este test obliga a
# anadirlo aqui a mano — que es justo el momento de preguntarse si debe estar.
# Cada uno de estos esta aqui porque hace falta y porque no sale de la maquina:
#   ps        -> RAM por arbol de procesos          defaults -> el idioma en macOS
#   tmux      -> las sesiones vivas                 open     -> reabrir una pestana
#   osascript -> el aviso de escritorio en macOS    notify-send -> el mismo en Linux
#   sysctl    -> la hora de arranque (--restore)    cmux     -> recomponer ventanas (--restore)
# Anadir uno nuevo obliga a pasar por aqui, que es justo lo que se pretende.
PERMITIDOS = {"ps", "open", "defaults", "tmux", "/bin/sh", "osascript", "notify-send",
              "sysctl", "cmux"}
# Los que se lanzan por una variable: la variable, las funciones que pueden usarla (None,
# cualquiera) y la linea del fuente que dice que programa es. Lo que no este aqui es un
# fallo: asi se colaron `sysctl` y `cmux`, que esta prueba no veia porque solo miraba el
# nombre escrito dentro de `run([...])`.
VARIABLES = {
    "TMUX_BIN": (None, 'TMUX_BIN = shutil.which("tmux")'),
    "binario": ("cmux_restore", 'shutil.which("cmux")'),
    "plan": ("_quiza_en_tmux", 'return [TMUX_BIN, "-L", SOCK, "new-session", cmd]'),
}
LANZAN = ("run", "Popen", "call", "check_call", "check_output", "system", "popen",
          "getoutput", "getstatusoutput", "startfile", "posix_spawn", "posix_spawnp",
          *(f + s for f in ("exec", "spawn") for s in ("l", "le", "lp", "lpe", "v", "ve", "vp", "vpe")))


def programa(arg, funcion):
    """El primer elemento de la orden: su nombre, `<variable X>` o `<linea N>`."""
    while isinstance(arg, ast.BinOp):            # `[binario] + args`
        arg = arg.left
    if isinstance(arg, ast.List) and arg.elts:
        arg = arg.elts[0]
    if isinstance(arg, ast.Subscript):           # `plan[0]`
        arg = arg.value
    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
        return arg.value if arg.value in PERMITIDOS else arg.value.rsplit("/", 1)[-1]
    if isinstance(arg, ast.Name):
        donde = VARIABLES.get(arg.id, ("", ""))[0]
        if donde is None or donde == funcion:
            return f"<variable {arg.id}>"
    return f"<linea {arg.lineno}>"


def lanzamientos(nodo, funcion=""):
    """(funcion, orden) de cada llamada del programa que puede lanzar otro."""
    for h in ast.iter_child_nodes(nodo):
        dentro = h.name if isinstance(h, ast.FunctionDef) else funcion
        if (isinstance(h, ast.Call) and isinstance(h.func, ast.Attribute)
                and h.func.attr in LANZAN):
            orden = h.args[:1] + [k.value for k in h.keywords if k.arg == "args"]
            yield dentro, orden[0] if orden else h
        yield from lanzamientos(h, dentro)


def imports_del_fuente(arbol):
    """Los modulos que el programa importa de verdad, de primer nivel y sin repetir."""
    fuera = set()
    for n in ast.walk(arbol):
        if isinstance(n, ast.Import):
            fuera.update(a.name.split(".")[0] for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module:
            fuera.add(n.module.split(".")[0])
    return fuera


def main():
    arbol = ast.parse(FUENTE)
    fallos = []

    for n in ast.walk(arbol):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name.split(".")[0] in RED:
                    fallos.append(f"import de red en la linea {n.lineno}: {a.name}")
        elif isinstance(n, ast.ImportFrom) and n.module:
            if n.module.split(".")[0] in RED:
                fallos.append(f"import de red en la linea {n.lineno}: {n.module}")
            if n.module in ("subprocess", "os"):     # sin el `subprocess.` delante no se veria
                fallos.append(f"`from {n.module} import` en la linea {n.lineno}")
        elif isinstance(n, ast.Name) and n.id in ("__import__", "eval"):
            fallos.append(f"{n.id} en la linea {n.lineno}: esconde lo que importa")

    externos = set()
    for funcion, orden in lanzamientos(arbol):
        externos.add(programa(orden, funcion))

    # Los de variable cuentan si estan declarados y el fuente sigue diciendo cuales son.
    concretos = {e for e in externos if not e.startswith("<")}
    declaradas = {f"<variable {v}>" for v in VARIABLES}
    sueltos = externos - concretos - declaradas
    if sueltos:
        fallos.append(f"programas externos que no se sabe cuales son: {sorted(sueltos)}")
    for v, (_donde, origen) in VARIABLES.items():
        if f"<variable {v}>" in externos and origen not in FUENTE:
            fallos.append(f"{v} ya no sale de {origen!r}")
    nuevos = concretos - PERMITIDOS
    if nuevos:
        fallos.append(f"programas externos no declarados: {sorted(nuevos)}")
    # Y los documentos que prometen la lista entera los nombran todos.
    for doc in ("README.md", "README.es.md", "SECURITY.md"):
        texto = (RAIZ / doc).read_text()
        faltan = sorted(p for p in PERMITIDOS if f"`{p}" not in texto)
        if faltan:
            fallos.append(f"{doc} promete todos los programas externos y le faltan: {faltan}")

    # La promesa de privacidad del README nombra la lista ENTERA de imports, asi que es
    # una afirmacion verificable y no un adjetivo. Se comprobo por las malas: `base64`
    # entro con OSC 52 en la 1.13.0 y la lista siguio diciendo "entera" sin el, o sea que
    # el parrafo que promete que nada sale de la maquina llevaba semanas incompleto.
    reales = imports_del_fuente(arbol) - {"curses"}      # curses se nombra aparte
    for doc in ("README.md", "README.es.md"):
        texto = (RAIZ / doc).read_text()
        # Se extrae la lista del propio README y se comparan conjuntos, en vez de buscar
        # cada nombre por separado: los saltos de linea del parrafo daban falsos positivos
        # segun donde partiera la linea, y un test que falla por como esta maquetado un
        # parrafo se acaba silenciando.
        # Se localiza por `shlex` y se expande a los backticks que lo rodean. Emparejar
        # todos los backticks del fichero NO vale: los bloques ``` del README desalinean
        # los pares y la lista cae fuera de uno.
        i = texto.find("shlex")
        ini, fin = texto.rfind("`", 0, i), texto.find("`", i)
        if i < 0 or ini < 0 or fin < 0:
            fallos.append(f"{doc}: no encuentro la lista de imports que promete ser entera")
            continue
        prometidos = {x.strip() for x in texto[ini + 1:fin].replace("\n", " ").split(",")}
        faltan = sorted(reales - prometidos)
        if faltan:
            fallos.append(f"{doc} promete la lista entera de imports y le faltan: {faltan}")

    for f in fallos:
        print("FALLO:", f)
    print(f"ok: cero imports de red; solo lanza {sorted(concretos)}"
          if not fallos else f"{len(fallos)} fallo(s)")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
