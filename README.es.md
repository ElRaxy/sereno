<div align="center">

<img src="docs/hero.webp" alt="Un sereno con su manojo de llaves levanta el farol en una calle empedrada donde los portales son ventanas de terminal, unas cuantas encendidas" width="880">

# sereno

### Nueve sesiones de agente abiertas. ¿Cuál está atascada?

**Una interfaz de terminal que te dice qué está haciendo _de verdad_ cada sesión de Claude Code, no solo que existe.**

Un fichero de Python · cero dependencias · también lista tus sesiones de Codex, Gemini, Antigravity y Kilo Code

<br>

[![CI](https://img.shields.io/github/actions/workflow/status/ElRaxy/sereno/ci.yml?style=flat-square&label=ci&labelColor=16161e&color=5fff5f)](https://github.com/ElRaxy/sereno/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/ElRaxy/sereno?style=flat-square&labelColor=16161e&color=5fff5f)](https://github.com/ElRaxy/sereno/releases/latest)
[![Python](https://img.shields.io/badge/python-3.8+-00afff?style=flat-square&labelColor=16161e)](https://www.python.org/)
[![Dependencias](https://img.shields.io/badge/dependencias-ninguna-5fff5f?style=flat-square&labelColor=16161e)](#-instalación)
[![Instalación](https://img.shields.io/badge/instalar-un%20fichero-ffaf00?style=flat-square&labelColor=16161e)](#-instalación)
[![Licencia](https://img.shields.io/badge/licencia-MIT-af87ff?style=flat-square&labelColor=16161e)](LICENSE)

[English](README.md) · **Español**

<br>

<img src="docs/demo.gif" alt="sereno funcionando sobre sesiones inventadas" width="880">
</div>

```bash
brew install elraxy/tap/sereno
sereno
```

---

## Contenido

- [Por qué](#-por-qué)
- [Los cuatro estados](#-los-cuatro-estados-y-por-qué-cuestan)
- [Leer una fila](#-leer-una-fila)
- [Instalación](#-instalación)
- [Uso](#-uso)
- [De dónde salen los datos](#-de-dónde-salen-los-datos)
- [Lo que hace, y lo que no](#-lo-que-hace-y-lo-que-no-hace-a-propósito)
- [Privacidad](#-privacidad)
- [Requisitos](#-requisitos)
- [Preguntas frecuentes](#-preguntas-frecuentes)
- [Configuración](#-configuración)
- [Sobre el código](#-sobre-el-código)
- [Contribuir](#-contribuir)
- [Créditos](#-créditos)

---

## 🌙 Por qué

Un **sereno** era el vigilante nocturno que recorría las calles españolas hasta los años
setenta, con su farol y las llaves de todos los portales de su ronda. Tú dormías; él pasaba a
mirar. Si algo iba mal, era el que se enteraba.

Ahora mismo tienes nueve pestañas abiertas. Dos agentes están a media tarea. Uno lleva once
minutos bloqueado en su propio `pytest`. Otro terminó hace veinte minutos y te está esperando.
Y otro se está comiendo 900 MB por un encargo que abandonaste antes de comer.

Desde fuera las nueve son idénticas. Averiguar cuál es cuál significa entrar en las nueve, leer
la última pantalla de cada una y perder el hilo de lo que estabas haciendo.

**Un gestor de sesiones te dice que las nueve existen. `sereno` te dice qué están haciendo.**

---

## 🔎 Los cuatro estados, y por qué cuestan

|  | qué significa | por qué no sale de un `ps` |
|:--|:--|:--|
| 🟢 **escribiendo** | está redactando la respuesta ahora mismo | — |
| 🟠 **en un comando** | lanzó una herramienta y el resultado no ha vuelto | **este es el que importa** |
| ⚪ **te espera a ti** | terminó y nadie ha contestado | igualito que "se ha caído" |
| ⚫ **parada, te espera a ti** | lo mismo, pero hace más de seis horas | estas son las que conviene cerrar |

Un agente metido en un `Bash` de tres minutos **no escribe nada en su transcript**, así que por
fecha de modificación parece parado — y parado parece abandonado. `sereno` lee la cola del
transcript y comprueba si el último `tool_use` llegó a recibir su `tool_result`.

Esa comprobación es toda la diferencia entre *«se ha colgado»* y *«está trabajando, no la toques»*.

La fecha de modificación miente también al revés: sigue fresca durante los noventa segundos
**posteriores** a que la sesión te conteste, que es justo la ventana en la que quieres saber cuál
te está esperando ya. Así que al transcript se le hace una segunda pregunta: ¿cerró el turno el
CLI? Pulsar ESC cuenta como cerrarlo: una sesión que acabas de interrumpir es la que más
claramente te espera.

Medido el 2026-08-28 contra el propio spinner de Claude Code sobre nueve sesiones vivas,
**16 de 48 muestras que decían `escribiendo` eran sesiones ya paradas** — un tercio. Ninguna al
revés, así que el error tenía dirección: escondía justo las que te reclamaban. Con la
comprobación del turno, el mismo banco da 4 de 26.

```mermaid
flowchart LR
    T["últimas 80 líneas del transcript"] --> A{"un tool_use sin<br>su tool_result?"}
    A -->|sí| S1["🟠 en un comando"]
    A -->|no| D{"cerró el turno el CLI?<br>(stop_reason = end_turn)"}
    D -->|sí| C
    D -->|"no / no consta"| B{"escrito en los<br>últimos 90 s?"}
    B -->|sí| S2["🟢 escribiendo"]
    B -->|no| C{"parada desde hace<br>menos de seis horas?"}
    C -->|sí| S3["⚪ te espera a ti"]
    C -->|no| S4["⚫ parada"]
    T -.->|"sin transcript"| S5["desconocido — nunca se adivina"]

    classDef fact fill:#1f2430,stroke:#5c6773,color:#e6e6e6
    classDef ask fill:#2b3242,stroke:#5c6773,color:#e6e6e6
    classDef out fill:#3a3f4b,stroke:#8a8f99,color:#ffffff
    class T fact
    class A,B,C,D ask
    class S1,S2,S3,S4,S5 out
```

Para un `ps`, los cuatro son el mismo proceso vivo. Y el orden también cuenta: **la comprobación
de la herramienta gana a «está escribiendo»**, porque la línea del `tool_use` acaba de
escribirse en el fichero, así que las dos son ciertas a la vez y solo la segunda dice algo.

> Cada estado lo compone **el código** a partir de hechos tipados leídos del transcript: tres
> booleanos y una fecha. A ningún modelo se le pide que resuma nada, así que nada puede decirte
> con aplomo que una sesión va bien cuando no va. Si los hechos faltan, la fila dice
> `desconocido` en vez de elegir la respuesta amable. Con un hueco: una sesión que se quedó en el
> registro tras morir su proceso sale como `waiting` o `stopped`, y en `--json` como `waiting`
> aunque no tenga transcript.

---

## 📖 Leer una fila

```
 ▎ ◐ Refactor payment webhooks  checkout-api ⎇feat/webhooks      now ▰▰▰▰▱  88% 512 MB
 │ │            │                    │            │               │     │     │     │
 │ │            │                    │            │               │     │     │     └ memoria
 │ │            │                    │            │               │     │     └ % de la ventana
 │ │            │                    │            │               │     └ contexto gastado
 │ │            │                    │            │               └ tiempo parada
 │ │            │                    │            └ rama de git
 │ │            │                    └ proyecto
 │ │            └ título — el que Claude se puso, o tu /rename
 │ └ ◐ en un comando · ● escribiendo · nada = te espera
 └ cursor. Se pone amarillo cuando la fila está marcada.
```

Entre el estado y el título va una columna más, y lleva dos avisos: `⧉`, otra sesión está
escribiendo en el mismo sitio, y `↻`, esta está dando vueltas. Cuando coinciden, el choque se
queda la columna — si no lo ves, dos sesiones pueden pisarse el trabajo; si no ves el otro,
pierdes minutos. Los dos salen enteros en el panel y en `--list`.

Y cuando la lista **mezcla CLIs**, una más: de cuál es la sesión.

| | |
|---|---|
| `✦` | Claude Code |
| `◆` | Codex |
| `▲` | Gemini |
| `◇` | Antigravity |
| `⬡` | Kilo Code |

Solo aparece cuando hay algo que distinguir. Dentro de la pestaña de un solo CLI la columna
desaparece y el título recupera esas dos — repetir el mismo símbolo en toda la lista solo dice lo
que la pestaña activa ya decía. La pestaña lleva su glifo, así que la barra es la leyenda.

**El título es lo último que se recorta.** Estrecha la ventana y ceden antes las columnas de
apoyo, en este orden: la memoria, luego el proyecto (que se estrecha antes de irse) y por
último la barra de contexto. El título aguanta entero hasta unas 45 columnas, porque es lo
único que distingue una sesión de otra. Y ensanchar no vuelve a quitar ninguna columna, así que
redimensionar no hace saltar la fila.

Una columna que no tiene nada que decir no ocupa: sin tmux no hay columna de memoria, y en una
pestaña de Codex no hay columna de contexto, en vez de dieciocho blancos en cada línea.

El panel de la derecha enseña **el último prompt y la última respuesta** de esa sesión, para
que puedas decidir si volver a ella sin abrirla — y además las cifras exactas de contexto
(`176k / 200k`) y el modelo.

### Lo que ha estado haciendo

El panel dice lo último que hizo una sesión. Lo que no dice es el **camino**, que es donde se
ve si avanza o da vueltas. Debajo del prompt y de la respuesta va un rastro corto de las
últimas llamadas a herramienta, cada una con lo que tardó y cómo acabó:

```
▸ lo que ha estado haciendo  (+4 antes)
  ! el mismo comando ha fallado 3 veces
  ·    2s  Read · tests/webhooks/test_retry.py
  ·    1s  Edit · src/webhooks/handler.py
  ✗   34s  Bash · pytest tests/webhooks -x -q
  ✗   31s  Bash · pytest tests/webhooks -x -q
  ✗   33s  Bash · pytest tests/webhooks -x -q
  ◐   12m  Bash · pytest tests/webhooks -x -q
```

`·` hecha · `✗` volvió con error · `∅` una búsqueda que no encontró nada · `◐` todavía
corriendo, con el reloj andando.

Las dos líneas que empiezan por `!` son los únicos juicios de la pantalla, y ninguno es una
corazonada: se cuentan, no se intuyen. **El mismo comando fallando tres veces seguidas** es
donde para una persona, y tres es además el presupuesto de reintentos que este proyecto ya usa
en todo lo demás. **Dos búsquedas seguidas que no encuentran nada** es el otro, y es dos y no
tres a propósito: un reintento fallido puede ser un flake, pero una segunda búsqueda que vuelve
vacía ya dice que la pregunta está mal hecha. Cualquier otra cosa por medio corta la cuenta:
dos greps vacíos con una edición en medio son trabajo, no un barrido.

No cuesta ni una lectura más. El rastro sale de la misma cola del transcript que el panel ya
abre, y solo para la fila bajo el cursor — y las mismas dos cuentas se hacen para todas las
filas en pantalla, con la pasada que `sereno` ya da, que es lo que pone el `↻` en la lista sin
esperar a que te acerques a esa fila.

**Cuenta con que esto hable poco.** Sobre 10.375 llamadas reales de los doce transcripts más
grandes de la máquina donde se escribió, el aviso de bucle saltó en **cero** ventanas y el de
barrido en **una**. No es un fallo, y los umbrales no se aflojaron para sacar un número más
lucido: cuando un comando falla, el intento siguiente suele ser un comando ligeramente distinto,
así que tres idénticos seguidos es raro. Un aviso que sale a todas horas es un aviso que dejas
de leer, y las cuentas se quedan donde las puso la evidencia.

Veinte minutos colgada de una llamada **no** se lleva una línea propia — eso ya lo dice
`estado`, y el mismo hecho dos veces no es una segunda opinión. El rastro lo enseña como lo que
es: un glifo y un reloj.

### Las que nunca arrancaron

Una sesión cuyas respuestas no consumieron ni un token nunca recibió una contestación, y reanudarla
te devuelve su error de arranque y nada más. Esas ordenan por debajo de todo, se pintan en gris y
la cabecera las cuenta aparte — `3 reanudables · 1 sin arrancar`, no `4 reanudables`.

El caso especial se gana el sitio. En la máquina donde se escribió esto eran 21 de 39 filas del
historial, y 16 de ellas la misma sesión relanzada en bucle y muerta en el acto con `API Error: 401
· Please run /login`. Como acababan de morir, eran las filas más recientes, así que el orden por
defecto las ponía arriba de una lista cuyo único trabajo es decirte a cuál volver.

Dos guardas, las dos porque un cero no siempre es un cero:

- Solo con el transcript leído entero. A medias, un cero significa *todavía no se sabe*.
- **Nunca una sesión viva.** Una que acabas de lanzar aún no ha contestado, y es justo la fila que
  más quieres ver.

### Las que nacieron para tirarse

En la máquina donde se escribió esto, **46 de las 200 filas del historial no eran sesiones de
nadie**: eran un optimizador de skills lanzándose a sí mismo — veintidós *"Score how well the
response satisfies…"* y veintidós *"Complete the following task…"*. Ocupaban el sitio de las
reales en la lista, salían en `--hoy`, y metían proyectos como `skillopt_sleep_claude_ylulwmwr`
en el reparto de `--disk`.

No se detectan por lo que dicen, que sería adivinar y cambiaría con cada versión del script que
las lanza. Se detectan por **dónde nacieron**: su directorio de trabajo cuelga del temporal del
sistema (`$TMPDIR`, `/tmp`, `/var/folders`…), un sitio del que nadie reanuda nada porque mañana
ya no existe.

- No se ofrecen para reanudar, ni cuentan como trabajo en `--hoy`.
- `--disk` **sí** dice lo que pesan, aparte, igual que hace con los subagentes: su peso es real
  aunque no sean trabajo tuyo.
- `--find` las salta **y lo dice** — *"(78 sesiones de usar y tirar de un temporal sin mirar —
  añade `--all`)"*. Un buscador que calla lo que no mira contesta "no se dijo nunca" cuando la
  verdad es "no lo miré". Con `--all` las mira. Solo busca en sesiones de Claude Code: Codex,
  Gemini, Antigravity y Kilo Code no se miran, ni con `--all`.

**El precio, dicho claro:** si de verdad trabajas dentro de `/tmp`, esas sesiones no te saldrán
en la lista. Es un intercambio consciente — el caso raro cede ante el que pasa todos los días.

### Las que ya no tienen sitio al que volver

Una sesión cuyo directorio de trabajo ya no existe no admite vuelta: reanudarla te deja en un `cd`
a un sitio que no está. Mismo trato que las de arriba — al fondo, en gris y contadas aparte.

Es la gemela del caso anterior y hace la misma pregunta por el otro lado. Aquellas nunca
contestaron; estas contestaron de sobra y perdieron el destino.

En la máquina donde se escribió esto eran **40 de las 46 filas** del historial. Y no es el
resultado raro de una tarde: quitando las 53 sesiones que un optimizador dejó esa mañana, siguen
siendo **28 de 37**, de dos clases muy concretas — worktrees ya borradas (10 de 15) y directorios
temporales (18 de 18, todos).

Se hunden, no se ocultan. Un directorio que hoy no está puede ser una worktree que vuelvas a crear
o un disco que vuelvas a montar, y la comprobación se cachea por ruta durante 30 segundos, así que
la fila vuelve sola. Esconderlas sería cambiar un error por el contrario.

El caché evita que la comprobación se repita, y eso es todo lo que evita: la recarga corre síncrona
en el bucle que pinta, así que un montaje de red colgado —donde un `stat` no vuelve nunca— congela
la lista. Medido inyectando 1 s de latencia por `stat`: 37,4 s la primera pasada.

Dos guardas, las dos porque un directorio ausente no siempre es un directorio ausente:

- **Sin ruta no hay afirmación.** Una sesión sin `cwd` anotado no se marca nunca: señalar una fila
  por un dato que falta es justo el error que esto arregla.
- **Nunca una sesión viva.** Su proceso corre dentro de ese directorio, así que existe por
  definición, y preguntarlo sería gastar un `stat` para confirmar lo obvio.

El hecho también sale en `--json`, como `cwd_exists`, para que una statusline filtre lo reanudable
de verdad en vez de adivinarlo por el nombre del proyecto.

### Sobre la barra de contexto

Contesta lo que hoy contestas abriendo la sesión: *¿le cabe otra tarea, o toca compactar?* El
número sale del transcript —cada respuesta apunta lo que costó—, así que no se estima nada ni
se llama a ninguna API.

Lo único que Claude Code no apunta es **el tope**. Una sesión que corre en la ventana de un
millón se registra como `claude-opus-5`, igual que una de 200k. Así que sereno lo deduce en
este orden, y para en el primero que responde:

1. `SERENO_CTX_MAX`, si lo pones tú. Lo has dicho tú, no se discute.
2. **Lo que dice esta sesión.** Primero la línea `cost-state` que el CLI escribe al cerrar —su
   `modelUsage` va indexado por `claude-opus-5[1m]`, con el sufijo— y, si no la hay, el sufijo
   `[1m]` en el modelo del transcript.
3. El `model` de tu `~/.claude/settings.json`. Eso es la *máquina*, no la sesión.
4. Si no hay nada de lo anterior, la ventana estándar.
5. Y por encima de todo lo de 2-4, una guarda: el tope no puede quedar por debajo del contexto
   ya visto. Una sesión con 560k dentro no tiene un tope de 200k lo diga quien lo diga.

La regla 5 es la que mantiene honesta la barra: el porcentaje no pasa del 100%, y hay un test que
falla si algún día lo hace. La excepción la pones tú: un `SERENO_CTX_MAX` por debajo de lo que la
sesión ya lleva dentro se toma tal cual.

**Y esa guarda tiene memoria: mira también el pico**, no solo el contexto de ahora. Compactar
borra la prueba —la ventana cae a 16k y una sesión de un millón pasa a dibujarse contra la
estándar—, así que el pico se reconstruye del transcript: el `usage` de cada respuesta y el
`preTokens` de cada compactación, que es contexto y no un acumulado (comprobado contra la
respuesta anterior: mediana +0,4%, 165 de 169 dentro del ±5%).

Cuando el pico corrige, corrige en un solo sentido: una sesión marcaba 171k sobre 200k —un
**86%**, "compacta ya"— cuando eran 171k de un millón, un **17%**.

**Vuelto a medir el 2026-08-28, sobre 599 transcripts: corrige cero.** No porque se haya roto
—301 de esas filas pasan de 200k de pico— sino porque el paso 3 ya las caza todas: el
`~/.claude/settings.json` de esta máquina dice `opus[1m]`, así que nada llega a la guarda. Es la
última línea, no un camino habitual, y solo se gana el sueldo en una máquina cuyos ajustes no lo
digan. La primera medición, sobre 524 transcripts, encontró 30 (5,7%).

Cobertura sobre esos mismos 599: `preTokens` en **115** y `cost-state` en **40** — este último se
ha triplicado desde 13, así que el sufijo que nombra la ventana llega mucho más a menudo que antes.

El pico sale de leer el transcript entero, y **eso lo hace ahora también la lista**, un trozo por
refresco: ver [Leer sin bloquear](#leer-sin-bloquear). Y el sentido contrario —probar que una sesión
*no* es de un millón— no tiene más evidencia que el `cost-state`. Vuelto a comprobar sobre los
599: **ni una auto-compactación**, que delataría el umbral, y **ni un solo `message.model` con
sufijo**.

Lo primero ahora está comprobado y no deducido: cada compactación escribe
`compactMetadata.trigger`, y las **182** de esta máquina dicen `manual`. Una compactación manual
ocurre cuando tú la pides, así que su `preTokens` dice lo que la sesión llevaba dentro — nunca
dónde estaba el techo.

**La 2 va antes que la 3, y funciona en los dos sentidos.** Tu configuración global es la floja
—una sesión lanzada con otro `--model` no la cumple— así que el único hecho que describe *esta*
sesión manda sobre ella, para subir el tope **y** para bajarlo. Con el orden anterior, una
sesión de 200k en una máquina configurada para la ventana grande se pintaba sobre un millón: un
6% donde tocaba un 30%.

El sentido que baja se apoya en un caso que no se ha visto en la máquina donde se escribió esto:
de los 15 transcripts con `cost-state`, los 11 que nombran un modelo principal lo nombran con
sufijo, y los otros cuatro traen el `modelUsage` vacío. La regla 5 acota lo que puede salir mal
—bajar por debajo de lo ya gastado es imposible—. Y el Haiku que el CLI usa para los títulos se
ignora al leer esa línea: si no, una conversación de nada bajaría el tope por su cuenta.

---

## ⚡ Instalación

En realidad no hay nada que instalar. `sereno` es un fichero de Python. Todas las vías de abajo
acaban con ese mismo fichero en algún sitio de tu `PATH`.

Homebrew e `install.sh` dejan además **`sereno-cuota`** al lado: el sidecar que pregunta cuánto
llevas gastado del plan y escribe `~/.sereno/cuota.json`, que `sereno` lee como leería cualquier
otro fichero. Es un programa aparte a propósito —`sereno` no hace red y ese sí— y no estás
obligado a ejecutarlo nunca: sin él simplemente no hay celda de cuota.

> **Esta página describe `main`.** Homebrew y Releases te dan la 1.43.0, que no tiene lo que el
> [registro de cambios](CHANGELOG.md) apunta en *Unreleased*: `--restore`, las filas de los Codex
> en marcha y los arreglos de `--stop`, `--find` y el relevo. En la 1.43.0 `--stop my` también
> cierra `my-branch`, y el cuadro del relevo no dice que Codex y Claude arrancan sin pedir permiso.
> *La de una línea* y *Con git* te dan `main`.

**Con Homebrew**

```bash
brew install elraxy/tap/sereno
```

Es la única vía que además te **actualiza**: `brew upgrade` te trae la siguiente versión sin
que tengas que enterarte de que existe.

**La de una línea**

```bash
curl -fsSL https://raw.githubusercontent.com/ElRaxy/sereno/main/install.sh | sh
```

**Desde la página de Releases, sin meter un script en la shell**

Si prefieres no pasar un script de internet por `sh` —y como costumbre, mejor no—, entra en
[**Releases**](https://github.com/ElRaxy/sereno/releases/latest) y descarga desde el navegador
`sereno` y `SHA256SUMS`. Comprueba que lo que has descargado es lo que publiqué y luego ponlo en su
sitio:

```bash
cd ~/Downloads && shasum -a 256 --ignore-missing -c SHA256SUMS &&
  mkdir -p ~/.local/bin && chmod +x sereno && mv sereno ~/.local/bin/
```

En Linux es `sha256sum` en vez de `shasum -a 256`. `SHA256SUMS` lleva también `sereno-cuota`; `--ignore-missing` se lo salta si no lo has descargado.

**Desde la página del repositorio**

Abre [`sereno`](https://github.com/ElRaxy/sereno/blob/main/sereno) y usa el botón de descarga de
GitHub. Es el mismo fichero que baja el instalador, en la versión que tenga `main` hoy.

**Con git, si prefieres seguir los cambios**

```bash
mkdir -p ~/.local/bin
git clone https://github.com/ElRaxy/sereno.git && ln -s "$PWD/sereno/sereno" ~/.local/bin/sereno
```

Con el enlace simbólico, un `git pull` actualiza el comando.

**Leer el instalador antes de ejecutarlo**

```bash
curl -fsSLo /tmp/install.sh https://raw.githubusercontent.com/ElRaxy/sereno/main/install.sh
less /tmp/install.sh && sh /tmp/install.sh
```

Son 53 líneas: comprueba que tienes Python 3.8 o más nuevo, baja los dos ficheros a
`~/.local/bin` y te avisa si esa carpeta no está en tu `PATH`. Con `SERENO_BIN` los pones en
otro sitio. Si el que falla al bajar es el sidecar, lo dice y sigue: `sereno` funciona sin él,
y perder la instalación entera por un accesorio sería el peor cambio.

---

Python 3.8 o más nuevo es la lista completa de dependencias. Ni venv, ni lock file, ni cadena de
suministro. Lo mandas por `scp` a un servidor y funciona allí también. Para desinstalarlo,
borras el fichero.

> **Aquí ponía que no habría fórmula de Homebrew, y el motivo era bueno:** una fórmula es una
> segunda copia del número de versión, y una copia que escribe una persona se queda vieja la
> semana que se te olvide. Lo que cambió no fue la opinión, fue que ese número ya no lo escribe
> nadie. `release.sh` bumpea la fórmula él mismo, y solo **después** de haberse descargado el
> asset publicado y haber comprobado que es el programa y que dice ser esa versión — así que el
> tap no puede apuntar a algo que no se haya verificado. Vive en
> [**ElRaxy/homebrew-tap**](https://github.com/ElRaxy/homebrew-tap), tiene su propio CI en macOS
> y en Linux, y la fórmula vuelve a comprobar el shebang y la versión antes de instalar nada:
> la v1.13.0 se publicó con un asset que no era el programa, y las releases de GitHub son
> inmutables, así que ese fichero roto sigue ahí para siempre.

---

## 🕹 Uso

```bash
sereno            # el selector
sereno --list     # lista y ya, no toca nada
sereno --json     # los mismos hechos, para tu statusline o tus scripts
sereno --watch    # se queda ahí y te avisa en cuanto una para y te espera
sereno --find "eso que recuerdas a medias"
sereno --usage    # añade lo que lleva quemado cada sesión
sereno --disk     # lo que pesan los transcripts, por proyecto
sereno --now      # qué está ejecutando cada sesión viva, todas de una vez
sereno --help
```

### `--find`

Para la sesión que sabes que tuviste y no encuentras. Busca en **lo que se dijo** —tus prompts
y las respuestas del agente— e imprime los aciertos con suficiente línea alrededor para
reconocerlos; después abre el selector con solo esas, así que `ENTER` te devuelve dentro.

```bash
sereno --find "idempotencia del webhook"
sereno --find "idempotencia del webhook" --all   # todas las sesiones de Claude Code, no solo las 200 más recientes
```

Buscar en los ficheros en crudo habría sido tres líneas más corto e inútil. Medido sobre 506
transcripts aquí: 287 ficheros contenían la palabra y 25 la tenían en algo dicho por alguien. El
resto eran volcados de `tool_result` —greps, contenidos de ficheros, salidas de comandos— y el
`CLAUDE.md` del proyecto, que el CLI pega en **cada** sesión. Con eso dentro, cualquier palabra
de tu propio proyecto casa en todas partes.

### Codex hijos en marcha

Un proceso `codex` vivo aparece como una fila hija sangrada de la sesión de Claude
Code que lo lanzó, incluso a través de una shell intermedia. El selector, `--list`
y `--now` muestran modelo y tiempo vivo, más fase, ronda e ID del run cuando
constan. La atribución sigue los procesos padres; compartir directorio no basta.
No hace falta ningún wrapper ni metadato de run.

`--json` añade `codex_children` a cada sesión y una lista `codex_orphans` en el
nivel superior para los procesos sin sesión madre conocida. Ambas contienen solo
`pid`, `model`, `alive_seconds`, `run_id`, `phase` y `ronda`, con `null` donde no
conste el dato; no incluyen comandos, prompts ni respuestas. El esquema JSON sigue en 1.

`--watch` avisa una vez cuando desaparece un hijo, con el timbre y la notificación
habituales. Si su run ya terminó, incluye el veredicto registrado: `ready`,
`code_failure` o `infra`. `--demo` incluye un hijo ficticio.

### `--watch`

Déjalo en un panel que te sobre. No dice nada hasta que una sesión **deja de trabajar**: el
paso de estar escribiendo (o corriendo un comando suyo) a esperarte a ti. No "está parada":
casi todas lo están casi siempre, y un aviso que salta cada veinte segundos es un aviso que
dejas de leer.

```bash
sereno --watch              # cada 20s
sereno --watch --every 60
```

Avisa de cuatro cambios, y solo de cambios: que una sesión **pare**, que dos **empiecen** a
escribir en el mismo sitio, que una **empiece** a dar vueltas, y que una **cruce** un escalón de
contexto. Si usas `sereno-cuota` hay un quinto: que la cuota de 5 horas de tu plan
llegue al 80 % o al 95 %. Veinte minutos del mismo bucle son una línea, no una por vuelta — y una
sesión que ya estaba dando vueltas cuando arrancaste `--watch` es parte de la línea base, no una novedad.

El cuarto es el único aviso que no habla de lo que la sesión hace, sino de lo que le queda para
seguir haciéndolo, y el único que se atiende compactando en vez de mirando. Salta cuando una
sesión cruza el **80%** y otra vez al **90%** de su ventana de contexto — al cruzarlo, no
mientras sigue por encima, así que media hora al 92% es una línea. Si compacta, el nivel baja
solo y la siguiente subida vuelve a ser noticia. Una sesión cuyo tope no consta no dice nada:
ahí un `null` es "no se midió", nunca "llena".

```bash
SERENO_CTX_AVISO=70,85 sereno --watch   # tus escalones
SERENO_CTX_AVISO=0 sereno --watch       # sin avisos de contexto
```

Te llega un aviso de escritorio (`osascript` en macOS, `notify-send` en Linux — los dos ya
están en tu sistema) y una línea por stdout, así que funciona por SSH y se puede canalizar. La
primera vuelta siempre calla: solo fija la línea base, o arrancarlo te anunciaría todo lo que
ya sabías.

`--json` te da tus sesiones vivas con un `state` estable
(`writing` · `in_command` · `waiting` · `stopped` · `unknown`), sus cifras de contexto, la
memoria y los segundos parada. **No lleva prompts ni respuestas.** El selector puede
enseñártelos porque estás mirando tu propia pantalla; un pipe no, así que no lo hace. Tampoco en el
título: una sesión sin título propio se llama en el selector como uno de tus primeros mensajes, y
aquí su `title` es una cadena vacía. Para distinguirlas están `session_id` y `project`. El título
que se puso Claude, o tu `/rename`, sí sale, con un hueco: el de Claude se busca en las últimas 80
líneas del transcript (40 en una huérfana), así que en una sesión larga donde quedó más atrás `title`
también sale vacío.

```bash
sereno --json | jq -r '.sessions[] | select(.state=="waiting") | .title'
sereno --json --all      # añade el historial reanudable de Claude Code
sereno --json | jq -r '.sessions[] | .session_id'   # para pasárselos a `claude --resume`
```

**Si no hay nada vivo, `--json` devuelve el historial de Claude Code**, o las huérfanas
del registro si no hay historial. `select(.source == "claude")` quita el historial, no las
huérfanas. Los otros CLI que enseña `TAB` no salen
en `--json`, ni con `--all`.

**`id` y `session_id` no son lo mismo, y conviene saber cuál quieres.** `id` es la **clave de la
fila**: el nombre de la sesión de tmux en una viva (`cc-storefront-90a6fb95`) y el uuid en una del
historial — sirve para casar filas entre dos llamadas. `session_id` es el **id de la sesión de
Claude**, el que se le pasa a `--resume`, y es `null` si la fila es de otro CLI. Iban mezclados en
un solo campo hasta la 1.10.0, y en el selector eso significaba que la tecla que copia daba un
nombre de tmux que no reanudaba nada.

<details>
<summary><strong>Tres sitios donde merece la pena engancharlo</strong></summary>

<br>

**Un prompt de shell que diga cuántas te esperan.** Sale barato para correrlo en cada prompt, y
calla cuando la respuesta es cero:

```bash
sereno_espera() {
  local n
  n=$(sereno --json 2>/dev/null | jq '[.sessions[] | select(.state=="waiting" and .source=="claude")] | length')
  [ "${n:-0}" -gt 0 ] && printf ' ⏳%s' "$n"
}
PS1='$(sereno_espera) \w $ '
```

**Una barra de tmux con la sesión más cerca de compactar.** La que interesa saber es la que se
está quedando sin ventana, no la que más memoria gasta:

```bash
# .tmux.conf
set -g status-right '#(sereno --json | jq -r "[.sessions[] | select(.context_max>0)] \
  | max_by(.context_tokens/.context_max) \
  | \"\(.title[0:24]) \(.context_tokens*100/.context_max | floor)%\"") '
```

**Cualquier cosa que tenga que esperar a que un agente termine.** `state` es un enum cerrado, así
que esto es un bucle y no una apuesta:

```bash
until [ "$(sereno --json | jq -r '.sessions[] | select(.id=="'"$id"'") | .state')" = waiting ]; do
  sleep 20
done
say "te reclama"
```

**`schema` dice si tu script sigue valiendo.** El sobre trae `sereno` —la versión del programa— y
`schema` —la del contrato—, y se mueven por motivos distintos: `sereno` sube por un color o por una
errata; `schema`, solo cuando un campo cambia de nombre, de tipo o desaparece. Añadir uno nuevo
**no** lo sube: nadie se rompe por recibir de más. Así que fija `schema` y no `sereno`: mientras
valga `1`, un script escrito hoy sigue leyendo lo mismo. Un test se niega a dejar que un campo
desaparezca sin que el número se mueva con él.

Todos los campos son tipados y todos los estados salen de ese mismo enum, así que aquí nada tiene
que interpretar prosa. `context_max` vale `null` cuando el tope no consta, que es por lo que la
línea de tmux filtra por él antes de dividir.

</details>

| tecla | |
|:--|:--|
| `↑` `↓` / `j` `k` | moverse |
| `ENTER` | abrirla |
| `SPACE` | marcar · `v` un rango · `a` todas · `i` invertir · `d` las paradas más de una hora |
| `r` | abrir las marcadas de una vez — pregunta dónde, si hay más de un sitio. Va igual en la lista de sesiones pasadas que sale cuando no hay nada vivo, y en la que abre `--find`. Una parada cuya carpeta ya no existe no se abre, y lo dice |
| `c` | entregar las marcadas a otro CLI — pregunta a cuál, dónde abrirlas, y lo recuerda |
| `n` | qué están ejecutando **todas**, en una pantalla |
| `x` | cerrar las marcadas — pregunta antes, y avisa si alguna está a media tarea; lo que cierras se queda cerrado |
| `s` / `S` | ordenar por actividad · contexto · proyecto · memoria · **gasto** / invertir |
| `y` | copiar el id de la sesión, el que se le pasa a `claude --resume` (o pincharlo — ver abajo) |
| `/` | filtrar por título mientras escribes |
| `TAB` | cambiar de CLI: Claude · Codex · Gemini · Kilo · todas — cada fila lleva el glifo del suyo cuando la lista los mezcla |
| `?` | el resto |

**El ratón funciona.** Click para seleccionar, doble click para abrir, click derecho (o en la
barra del borde izquierdo) para marcar, rueda para desplazar. Las pestañas de arriba y los
botones de abajo son botones de verdad.

**Y los valores subrayados se copian al pincharlos.** Con sereno abierto no puedes seleccionar
arrastrando: el reporte de ratón está encendido y el terminal le pasa el arrastre a la
aplicación. Así que lo que ibas a volver a teclear es un click: el proyecto, el id de sesión y
las cabeceras de *what you last said* y *what it last replied*, que copian el texto más allá de lo
que cupo, sin su formato: los bloques de código se quedan fuera. Va por OSC 52, que no necesita
ningún programa extra y funciona por SSH; el rótulo de abajo dice lo que se ha enviado, y que
llegue depende de tu terminal (Terminal.app ignora OSC 52).

Dos de ellos copian a propósito algo que no se puede leer en pantalla: `project` enseña
`docs-site · main` y copia `/Users/you/code/docs-site`, y la cabecera de la respuesta copia más de
lo que se ve. Un click que copiara lo pintado te devolvería justo lo que acabas de leer.

Cerrar, reabrir con `r` y relevar no te echan del selector. Cerrar cuatro sesiones y abrir una quinta es una visita,
no cinco.

### `--usage`

La barra de contexto dice lo llena que está la ventana **ahora mismo**. No dice cuánto lleva
quemado la sesión: una que ha compactado tres veces marca 20% con doce horas dentro. `--usage`
añade eso — entrada y salida, caché leída, cuántas respuestas, cuántas compactaciones, el pico
de contexto al que llegó y los minutos que de verdad estuvo trabajando.

```bash
sereno --list --usage
sereno --json --usage | jq -r '.sessions[] | "\(.title)  \(.output_tokens) salida"'
```

Va apagado por defecto porque la cifra está repartida por todo el transcript: la cola no sirve,
hay que leer el fichero entero. Medido aquí, son 0,11 ms el transcript mediano y 223 ms el mayor
del disco (89 MB) — bien cuando lo pides, mal para una statusline que corre cada pocos segundos. El
selector sí lo lee, de todas las sesiones de la lista: primero la que está bajo el cursor y luego
las demás, por trozos.

#### Leer sin bloquear

En el selector esa lectura no se hace de una vez. Cada vuelta del bucle —cada tecla y cada 2,5 s—
se gasta un presupuesto de **25 ms** leyendo lo que falte, empezando por la fila que estás mirando
e insistiendo con ella hasta terminarla. Lo que vuelve a medias se distingue: mientras falta algo,
el panel pone «leyendo…» en vez de una cifra, porque media lectura da media cifra y en una columna
que dice «gastado» eso se lee como el total.

Medido sobre las 40 sesiones de esta máquina: **345 ms en una sola vuelta** antes, y ahora 12
vueltas de **38 ms como mucho** (el presupuesto se mira después de cada fila, así que una vuelta
puede pasarse lo que cueste una). Con todo leído, la vuelta cuesta 0,002 ms. El mayor transcript
del disco pasó de un tirón de 120 ms a cuatro vueltas.

El **pico** es la excepción y se usa aunque la lectura vaya a medias: solo puede crecer, así que
un parcial se queda corto pero nunca se pasa. En el transcript de 89 MB ya cruza los 200k en la
primera vuelta, así que la barra se corrige enseguida. El **orden por gasto**, en cambio, no
admite parciales —ordenaría por lo leído y no por lo gastado—, así que una fila a medias espera
al fondo y sube una sola vez, al terminar.

Cuatro cifras y **ningún total**. La caché leída no es material nuevo —es lo ya enviado que se
vuelve a leer— y es cien veces mayor que todo lo demás junto (300M frente a 3M en una sesión de
ocho horas). Sumarla con la entrada da un número enorme que no significa nada, así que las cuatro
partes van sueltas y quien quiera un total lo compone sabiendo qué está sumando.

**Los contadores de tokens, turnos, pico y tiempo activo describen el hilo principal**, para
mantener su significado. El coste estimado incluye además los `.jsonl` bajo
`<transcript sin .jsonl>/subagents/` y `<transcript sin .jsonl>/workflows/`, recursivamente.
Las llamadas sin uso registrado siguen sin constar.

El `totalCostUSD` del CLI sigue intacto como `api_cost_usd` en `--json --usage`.
A su lado, `estimated_cost_usd` usa tarifas estáticas en el código, con fecha y fuente:
lo que cobra el CLI (`cost-state`), contrastado con ccusage 20.0.40 y models.dev, 2026-10-22.
Cada mensaje usa su modelo y la última línea de su `message.id`. Los modelos desconocidos y
los mensajes `<synthetic>` no suman; si ningún mensaje tiene tarifa, el resultado es `null`.
La lista de uso y el panel de gasto muestran
`~$X.XX est.` junto a la cifra autoritativa del CLI cuando existe; ninguna implica un cobro de suscripción.
La caché escrita usa el desglose registrado de 5 minutos/1 hora: 5 minutos a la tarifa de
escritura de la tabla y 1 hora al doble de la entrada. Sin desglose, toda escritura cuenta como
5 minutos. Haiku 5.5 usa su tarifa base hasta 100k tokens. Las tarifas pueden quedar antiguas;
sereno funciona sin red y nunca las actualiza automáticamente.

La revisión independiente del 2026-10-22 reprodujo el total Claude de ccusage del 2026-10-21:
$1616.0318 al contar subagentes, escritura de 1 hora y lectura de caché de Sonnet 5.5; el
cálculo con solo el hilo principal y 5 minutos daba $419.84 (un 74,02% menos). Es el contraste
de aquella revisión, no una medición nueva ni una garantía de coincidir con cada total del CLI.

#### Ordenar por lo gastado

`s` recorre los modos y el quinto es **gasto**: arriba la que más ha consumido, entrada nueva más
salida. Es el único de los cinco que ordena por un dato que hay que ir a buscar al transcript, así
que solo lee al entrar en el modo — 94 ms las 8 sesiones vivas de esta máquina y 389 ms las 40 del
historial la primera vez, y luego nada.

No es la barra de contexto con otro nombre, y el caso que los separa es el de arriba: **compactar
vacía la ventana y no devuelve lo ya consumido**. Medido aquí sobre 40 sesiones, las tres que
habían compactado eran 2ª, 3ª y 4ª por gasto y 5ª, 7ª y 8ª por contexto. Frente a *actividad* no
se parecen en nada (rho 0,13): esa ordena por lo reciente, no por lo acumulado.

Da bastante igual qué cifra se tome —`out`, `entrada+salida` y `caché leída` correlacionan
rho ≥ 0,98 entre sí sobre esos 40 transcripts y comparten el mismo top 5—, así que se toma la que
se puede explicar en una línea. El dinero queda fuera por otra razón: el `totalCostUSD` solo lo
escribe el CLI **al cerrar**, así que estaba en 16 de 40 sesiones y en **ninguna** de las vivas.

Se puede dejar puesto: `SERENO_SORT=spend`, o `-spend` para invertirlo.

### `c` — entregar una sesión a otro CLI

**Es un relevo, no una migración, y no puede ser otra cosa.** El contexto de una sesión de Claude
vive en su transcript, con sus ids de herramienta; no hay formato que otro CLI pueda recoger y
continuar. Lo que hace `c` es abrir una sesión **nueva** del otro CLI, plantada en el mismo
directorio, con un briefing de dónde se quedó la de Claude y en qué rama:

```
Estás relevando a una sesión de Claude Code y continúas su trabajo — ERES tú esa sesión ahora, así
que sigue donde la dejó en vez de empezar de cero. Lo que viene es dónde iba. Su transcripción
completa está en disco si necesitas más.

  proyecto: /Users/tu/code/checkout-api
  rama: feat/webhooks
  título: Refactor payment webhooks
  estado: en un comando

  sus últimas llamadas a herramienta:
    ·   2s  Read · tests/webhooks/test_retry.py
    ✗  34s  Bash · pytest tests/webhooks -x -q
    ◐   1m  Bash · pytest tests/webhooks -x -q

  lo último que se le pidió:
    El webhook de Stripe reintenta sin parar cuando falla la escritura en la base de datos.

  lo último que dijo:
    Lo tengo: el handler solo confirma después de escribir.

  su transcripción completa está aquí — léela para tener toda la historia antes de seguir:
    /Users/tu/.claude/projects/-Users-tu-code-checkout-api/<id>.jsonl

Oriéntate primero en ese directorio y luego sigue con el trabajo de arriba.
```

**Ahí van tu último prompt y la última respuesta**, hasta 1.000 caracteres de cada uno, y la ruta
del transcript con el encargo de leerlo. El CLI que recibe el relevo puede mandar todo eso a su
proveedor. La tecla `k` del cuadro de abajo lo sube a 4.000 para un
relevo suelto y `SERENO_RELEVO=completo` lo hace siempre. `SERENO_RELEVO=seco` deja fuera las tres
cosas y el título, porque una sesión sin título propio lo saca de uno de sus primeros mensajes. Las
llamadas a herramientas se quedan, con sus órdenes y nombres de fichero. Donde más importa es con Warp: ahí el briefing viaja dentro de
`~/.warp/launch_configurations/claude-relevo.yaml`, que se queda en el disco y solo puedes leer tú.

**La sesión nueva no pregunta antes de actuar.** Codex arranca con
`--dangerously-bypass-approvals-and-sandbox` y Claude con `--permission-mode bypassPermissions`,
use lo que use la sesión de origen. Gemini arranca con sus valores por defecto. El cuadro lo dice
junto a Codex y a Claude.

`c` abre ese cuadro en vez de lanzar de golpe:

```
Entregar 3 sesiones a:

· Refactor payment webhooks
· Fix flaky login test
· Migrate CI to reusable workflows

[1] codex   [2] claude
    codex — sin sandbox ni permisos
    claude — sin pedir permisos
    gemini — no instalado
    antigravity, kilo — sin comprobar cómo se le pasa un prompt
[k] extracto corto del último prompt y respuesta, y la ruta del transcript
[m] modelo: por defecto
[w] abrirlas en: tmux

[1-9] entregar    [otra tecla] cancelar
```

El CLI del que vienen las filas no se ofrece — pero solo cuando lo es de **todas**: con la
selección mezclada salen los dos, porque alguna fila puede ir a cada uno. Cualquier otra tecla
cancela.

`m` rota el modelo con el que arranca la sesión nueva — `por defecto` (no pasar flag) más lo que
liste `SERENO_MODELOS` (`opus,sonnet,haiku` de fábrica). Solo aparece cuando hay entre qué elegir
y el destino sabe recibir modelo: `claude --model <m>` y `codex -m <m>`, verificados contra cada
`--help`; `gemini` arranca con el suyo, porque su flag no está comprobado. La elección **no**
persiste entre arranques —un modelo elegido un día y todavía puesto al siguiente es una sorpresa—; solo la
variable de entorno se queda. **Reabrir una sesión parada de Claude con otro modelo la bifurca**
(`--fork-session`): el transcript viejo se queda como estaba y la sesión nueva arranca con id
propio. Sin eso, un mismo transcript llevaría dos modelos dentro, y de ahí es de donde sereno lee
el modelo y el tope de contexto. Reabrir `por defecto` no bifurca nada. Una sesión reanudada con una ventana mayor sale alta en la barra hasta que
aterriza su propio `cost-state`.

`w` rota dónde se abren las ventanas, la misma pregunta que hace `r`. Y **el último destino pasa
al frente y el último sitio se queda puesto**: quien releva a Codex una vez suele relevar a Codex
siempre, y empezar cada vez por el primero de la lista es hacerle teclear lo mismo una y otra vez.

Los CLI que **no** se pueden ofrecer salen en gris en vez de esconderse — con uno solo instalado
no habría forma de enterarse de que esto va con más. Van agrupados por su motivo, y los dos no son
el mismo: *no instalado* se arregla instalándolo, y *sin comprobar cómo se le pasa un prompt* pide
que alguien confirme en el `--help` de ese CLI cómo se le da el prompt inicial.

Una sesión cuyo directorio ya no existe **se queda fuera** en vez de arrancar en `~`: un relevo
que empieza en el sitio equivocado parece que ha funcionado. La comprobación exige ruta
**absoluta**, no solo que exista: `Path("").is_dir()` devuelve `True` en Python, porque lee la
ruta vacía como `.`, así que una fila sin directorio apuntado pasaba entera la guarda y abría el
CLI donde estuviera el proceso, anunciando una entregada.

**Va en los dos sentidos.** Una sesión de Codex se entrega a Claude igual que una de Claude se
entrega a Codex, y el briefing dice de cuál de los dos viene en vez de nombrar siempre a Claude.
Sin elegir nada, el destino es el CLI disponible que **no** sea el de las filas — que es también
por lo que nada se entrega al programa bajo el que ya corre: Codex a Codex abría una sesión en
blanco y la contaba como relevo.

Para que eso signifique algo, una fila de Codex tenía que saber dónde vive. Su índice solo trae
`{id, thread_name, updated_at}`, así que el directorio se lee de la cabecera de su rollout
(`payload.cwd`) — solo de las filas que se van a pintar, y solo su primera línea. La que no tenga
rollout legible se queda con el directorio vacío en vez de heredar el de la vecina, y se queda
fuera del relevo como cualquier otra fila sin sitio donde plantarse.

Solo se ofrecen los CLI que estén de verdad en tu `PATH`. Hoy la tabla tiene `codex`
(`codex [PROMPT]`), `claude` (`claude [PROMPT]`) y `gemini` (`gemini -i <prompt>`), que abren
sesión interactiva con un prompt inicial, comprobado en el `--help` de cada uno; añadir otro es una
línea, pero antes hay que verificar su flag en vez de suponerlo.

### `--now`

El panel ya pinta el recorrido de llamadas de la sesión bajo el cursor — con su cronómetro, sus
fallos y su detección de atascos. **De la sesión bajo el cursor.** Enterarse de en qué andan
nueve sesiones costaba bajar el cursor nueve veces, así que en la práctica se acababa entrando
en cada una. Esto es ese mismo recorrido, el de todas, en una pantalla:

```
4 vivas · 2 trabajando, 2 te esperan

Refactor payment webhooks  ·  checkout-api                  en un comando
  ! el mismo comando ha fallado 3 veces
    ✗  31s  Bash · pytest tests/webhooks -x -q
    ✗  33s  Bash · pytest tests/webhooks -x -q
    ◐   1m  Bash · pytest tests/webhooks -x -q

Fix flaky login test  ·  checkout-api                       escribiendo
  ! 2 búsquedas seguidas sin ningún resultado
    ·   1s  Edit · tests/test_login.py
    ✗   1s  Bash · rg -n freeze_time tests/
    ✗   1s  Bash · rg -n 'clock|monotonic' tests/

Draft release notes v2.4  ·  docs-site                      te espera a ti · hace 7m
    ·   3s  Bash · git log --oneline v2.3..HEAD
    ·   1s  Write · NOTES.md

Migrate CI to reusable workflows  ·  infra                  te espera a ti · hace 2h
  ! el mismo comando ha fallado 3 veces
    ✗  12s  Bash · act -j build --dryrun
    ✗  11s  Bash · act -j build --dryrun
    ✗  12s  Bash · act -j build --dryrun
```

La misma lectura que el panel, los mismos hechos, y ni un fichero más abierto por fila que la
cola que cada una ya necesita. **La tecla `n` enseña lo mismo sin salir del selector** — lo compone una sola función, así que la pantalla y la terminal no pueden acabar diciendo cosas distintas de los mismos hechos. La cabecera no puede desmentir a las filas de debajo: se cuenta a
partir de ellas, y hay un test que falla si alguna vez discrepan.

### `--hoy`

La pregunta de las nueve de la noche: **qué ha dado de sí el día**. `--now` es la foto del
instante y `--disk` el peso acumulado; ninguno contesta esto.

```
Hoy · desde las 05:00 · 5 sesiones en 4 proyectos
  la primera a las 10:07, la última a las 10:42

por proyecto
  storefront                   4       ahora
  sereno                       1       ahora

a medias
  ● Mejora continua de Sereno              sereno          escribiendo          ahora   47%
  ● Tienda de Shopify                      storefront      escribiendo          ahora   33%
  ○ Warp error review                      storefront      te espera a ti    hace 37m   14%
```

**El día empieza a las cinco de la mañana, no a medianoche.** Quien cierra a la una y media
pregunta por el trabajo que acaba de hacer, y un corte a las 00:00 le contestaría *"nada tocado
hoy"* justo cuando más lo mira — un fallo que se lee como una respuesta plausible, no como un
error. `SERENO_JORNADA=7` mueve la hora.

Es barato porque el filtro va por `mtime` **antes** de abrir nada: de 877 transcripts, un día
normal toca menos de veinte. **`--hoy --usage`** añade lo que gastó cada proyecto —respuestas y
tiempo activo— y eso sí lee los transcripts enteros:

```
  storefront                         2       ahora   89 respuestas · 37m
  sereno                             1       ahora   177 respuestas · 1h 01m
```

En *a medias* manda el orden, no el reloj del disco: primero lo que sigue corriendo, debajo lo
que te espera y por lo más reciente. La columna del proyecto solo aparece si la jornada tocó más
de uno, y el ancho del título sale del más largo que se vaya a pintar.

Sin `--usage` esos campos van a `null` y **no a cero**: nadie los ha medido, y un cero ahí se
leería como "no trabajó". *A medias* usa el mismo corte que la lista (`estado_estable`: te espera
hasta las seis horas, parada después), no uno propio: dos umbrales darían dos respuestas
distintas a la misma pregunta según por dónde se mire.

### `--disk`

Lo que pesan los transcripts, y dónde está ese peso. El panel da el tamaño de la fila bajo el
cursor y nada más, así que el reparto no se veía — y en la máquina donde se escribió esto resultó
ser **3,4 GB en 595 sesiones**, con 3.464 MB de ellos en un solo proyecto y **403 MB en cinco
sesiones**.

```
3.4 GB en 595 sesiones · /Users/tu/.claude/projects
  y 285 transcripts de subagentes, 436 KB

por proyecto
  storefront                       442      3.4 GB
  y 56 proyectos más, 3.8 MB entre todos

las que más pesan
     85.2 MB  hace 25d  Rehacer la portada del catálogo       445cdc22
     84.9 MB  hace 20d  Continuar con el catálogo             68e64cae
     …

102 de ellas (2,9 MB) ya no tienen sitio al que volver.

lo que recuperarías, según lo que lleve sin tocarse
  más de 7d        337      2.5 GB
  más de 30d       210      1.9 GB
  más de 90d        95    788.0 MB
  cada tramo incluye los de abajo · borrar un transcript deja esa sesión fuera de --resume para siempre
```

**El total dice lo que OCUPA; el último bloque dice lo que recuperarías.** Son preguntas distintas,
y solo la segunda es la razón por la que uno lanza esto alguna vez. Los tramos van anidados —lo de
más de 90 días está dentro de lo de más de 30—, así que se leen como «y si apuro un poco más,
cuánto más», y sumarlos contaría dos veces la misma sesión. Solo se pintan los tramos con algo
dentro: una máquina con años de historial ve cuatro líneas y una recién estrenada ve una. Una
sesión cuya fecha no se pudo leer no entra en **ninguno**: un fichero que desapareció entre dos
`stat` no es prueba de que sea viejo.

**No borra nada, no se ofrece a hacerlo y no llama basura a nada.** `sereno` no escribe en nada que
sea de una sesión, y un historial gordo no es un problema: es un hecho con el que tú decides qué
hacer. Leerlo cuesta 340 ms para 595 sesiones: un `stat` a cada una, el `cwd` de su cabecera, y el
título solo de las pocas que imprime.

Los transcripts de subagentes (`agent-*.jsonl`) que están junto a las sesiones se cuentan aparte:
aquí son 285 ficheros y 436 KB. Los de las carpetas `subagents/` y `workflows/` de cada sesión aún
no se cuentan, así que el total puede quedarse corto.

### `--dismiss` — vaciar el registro de lo que ya no corre

El registro del lanzador (`~/.claude/warp-sessions/live/`) guarda una entrada por sesión, y las de
las que murieron se quedan ahí: son las **huérfanas** que el selector ofrece para reanudar. Cuando
ya no las quieres ofrecidas, `--dismiss` archiva de una vez todas las entradas **cuyo proceso está
muerto**, sin tocar ninguna con el proceso en marcha. Una entrada sin proceso apuntado cuenta como
muerta. Si no hay nada vivo, `sereno` a secas las archiva por su cuenta cuando ninguna huérfana se puede reanudar.

```bash
sereno --dismiss
# Descartadas 11 entradas.
```

**No borra: mueve.** Las entradas van a `~/.claude/warp-sessions/dismissed/<fecha>/`, así que
volver atrás es un `mv`. Y no toca el transcript: la conversación sigue en `~/.claude/projects` y
la sesión se sigue pudiendo reanudar desde el historial (TAB en el selector, o
`claude --resume <id>`). Lo único que se pierde es que te la vuelvan a ofrecer al abrir la terminal.

Hasta la 1.30.2 este flag no hacía nada si tenías una sesión abierta — ver el CHANGELOG.

### `--stop` y `--stop-all` — parar sesiones vivas desde un script

`--stop-all` cierra las sesiones de tmux que llevan Claude Code dentro, en el socket que vigila
(`claude-code` de fábrica), con todas sus ventanas; `--stop <nombre>` para una por su nombre, corra lo
que corra. Las dos
matan la sesión de tmux y archivan su entrada del registro — lo mismo que marcarla y cerrarla desde el
selector, pero sin abrirlo, para scripts y atajos. El nombre tiene que ser exacto. Las que no están
abiertas en tmux no se tocan, y el código de salida es 1 si alguna de las pedidas no se paró.

«Con Claude dentro» es que el registro de sereno la apuntó al abrirse, o que alguno de sus paneles tiene
un proceso de Claude Code, directamente o debajo de cualquier otro programa. **También un editor**: uno
con Claude en su panel de terminal, o un script que llama a `claude -p`, se cierra entero, con lo que
esté sin guardar. Cualquier otra sesión de ese socket sigue
abierta, y `--stop-all` dice cuántas y cuáles. Si no puede saber qué corre en una, no la cierra, lo
dice y sale con 1. `--close-sel all` y las demás palabras que eligen por estado siguen la misma regla.
El selector y `--list` siguen enseñando todas las sesiones del socket; `--list` marca las que no llevan
Claude, y `--hook` no las cuenta.

```bash
sereno --stop-all         # Paradas 3 sesiones.
sereno --stop mi-rama     # Parada mi-rama.
```

Para parar sesiones pero dejarlas **reanudables** en vez de archivarlas, usa `--stop-sel "idle"`.

### Restaurar tras un corte

*De momento solo en `main`: la 1.43.0 no lo tiene.*

`sereno --restore` (alias `--restaurar`) lee un snapshot escrito por una **herramienta externa**
antes de un reinicio o corte de corriente. Sereno no crea estos snapshots ni restaura sesiones
automáticamente. Imprime el plan y pregunta `[y/N]` en una terminal; sin terminal solo imprime
el plan y termina correctamente. `--yes` autoriza expresamente la ejecución.

```bash
sereno --restore
sereno --restore --from "$HOME/.claude/restore/20261103-230000" --yes
sereno --restore --yes --all
sereno --restore --notify
```

Sin `--from`, elige el snapshot con el mayor `ts_epoch` estrictamente anterior al arranque
actual (`sysctl -n kern.boottime`, campo `sec`). Nunca selecciona un snapshot
tomado después del arranque. Si no hay ninguno elegible, muestra una explicación y sale con
código 1. `--from <dir>` selecciona un directorio de snapshot concreto, que también debe ser
estrictamente anterior al arranque actual.

La herramienta externa debe crear `<SERENO_RESTORE_DIR>/<AAAAMMDD-HHMMSS>/` con estos ficheros:

| Fichero | Formato |
|:--|:--|
| `meta.txt` | Una línea `clave=valor` por dato: `ts_epoch`, `boottime_epoch`, `host`, `sesiones`, `codex_huerfanas`, `cmux`. Los epochs son segundos; `cmux` vale `exportado`, `ausente` o `error` |
| `sesiones.tsv` | Cabecera separada por tabuladores: `tmux_session`, `session_id`, `cwd`, `pid`, `started_epoch`, `creada_tmux`, `enganchada`; una sesión por fila |
| `codex.tsv` | Cabecera separada por tabuladores: `run_id`, `phase`, `pid`, `pid_vivo`, `output_file`; `pid_vivo=0` señala una run huérfana |
| `hibernadas` (opcional) | Un fichero, o directorio de ficheros, con tokens completos del ID de sesión o nombre de sesión tmux que debe quedar hibernada |
| `cmux.json` (opcional) | La salida oficial de `cmux restore-session --export` |

Los ficheros ausentes y las filas mal formadas no rompen la restauración; la entrada ignorada
se cuenta en el resumen. Se saltan las sesiones ya vivas en el socket tmux de sereno o en el
registro de procesos vivos de Claude. Las demás se clasifican según la última escritura de
su transcript respecto a `ts_epoch`: primero las activas, de más reciente a más antigua;
después las quietas durante más de las horas configuradas (justo en el límite aún se consideran
activas); al final las hibernadas. Los
retardos solo se aplican a las sesiones que arrancan automáticamente. Los paneles quietos
esperan Enter salvo con `--all`; los hibernados siempre esperan Enter.

Cada sesión reanudada recibe un prompt inicial que explica el reinicio o corte a la hora del
snapshot, la pérdida de sus subagentes, Codex y procesos de fondo, y la necesidad de revisar
lo que dejaron escrito y retomar solo lo pendiente, sin repetir pasos completados ni acciones
que necesiten aprobación humana. Si se define `SERENO_RUNS_DIR`, añade las runs huérfanas de
`codex.tsv` solo cuando `<SERENO_RUNS_DIR>/<run_id>/status.json` contiene el `session_id` de
esa sesión.

Con `cmux.json` y un CLI de cmux que responda, reconstruye los workspaces y splits horizontales
y verticales en el orden del export. Los paneles se asocian mediante
`terminal.agent.sessionId` o, si falta ese ID, mediante `terminal.resumeBinding.checkpointId`
contra el nombre de tmux. Las shells normales y los paneles cuya sesión ya esté viva se
convierten en terminales vacíos en su directorio guardado. Solo se recrea la pestaña
seleccionada de cada pane; las demás se enumeran como no recreadas y no se aplican las
posiciones guardadas de los divisores. Las sesiones ausentes del layout reciben un workspace
propio al final. Sin export/CLI de cmux utilizable, sereno usa el mismo lanzador y orden de
preferencia que al abrir varias sesiones marcadas. El resumen indica sesiones lanzadas,
paneles esperando Enter, sesiones ya vivas saltadas, filas ignoradas, paneles no recreados y
ruta y hora del snapshot.

| Variable | Por defecto | Para qué sirve |
|:--|:--|:--|
| `SERENO_RESTORE_DIR` | `~/.claude/restore` | Directorio padre de los snapshots externos y las marcas de aviso |
| `SERENO_RESUME_CMD` | Binario `claude` resuelto seguido de `--resume {id}` | Plantilla de reanudación; `{id}` debe ser un token separado tras el troceado de argumentos, se sustituye entero y se añade el prompt inicial como último argumento |
| `SERENO_RESTORE_STAGGER` | `10` | Segundos entre lanzamientos automáticos |
| `SERENO_RESTORE_IDLE_HOURS` | `3` | Horas sin escrituras del transcript antes del snapshot para clasificar una sesión como quieta |
| `SERENO_CMUX_BIN` | `/Applications/cmux.app/Contents/Resources/bin/cmux` si existe; si no, `cmux` del `PATH` | CLI de cmux; se invoca con `CMUX_QUIET=1` |
| `SERENO_RUNS_DIR` | Vacío (desactivado) | Raíz opcional de los directorios de runs de Codex |

Las rutas con espacios deben ir entre comillas dentro de la plantilla, por ejemplo
`SERENO_RESUME_CMD='"/Applications/My Tools/claude" --resume {id}'`. La plantilla es una lista
de argumentos, no sintaxis de shell: no se evalúan tuberías, redirecciones ni sustituciones
de comandos.

`--notify` nunca lanza nada. Está pensado para un LaunchAgent con `RunAtLoad` (el plist no se
incluye aquí). Si un snapshot elegible tiene sesiones pendientes de restaurar, envía una
notificación de escritorio con `sereno --restore` y escribe
`<SERENO_RESTORE_DIR>/avisado-<boottime>` para avisar una sola vez por arranque. Sin trabajo
elegible no hay aviso. Este modo sale con 0 salvo errores de uso.

### 🎭 Probarlo con sesiones inventadas

```bash
sereno --demo          # o SERENO_DEMO=1 sereno
```

Sesiones inventadas, proyectos inventados: no lee ninguna tuya, no escribe ningún fichero y no abre
nada. Vale para el selector, `--list`, `--now` y `--json`;
`--disk`, `--hoy`, `--find`, `--restore` y `--add` no tienen demo y lo dicen. **Úsalo para cualquier cosa que publiques.** El panel
de detalle enseña prompts y respuestas reales, así que una captura de un gestor de sesiones es
una forma sorprendentemente eficaz de publicar el trabajo de un cliente — la primera toma del GIF
de arriba salió con nombres de clientes dentro, y por eso existen el modo demo y un test que lo
vigila.

### 🔔 Una línea al abrir la terminal

```bash
# ~/.zshrc o ~/.bashrc
sereno --hook
```

Imprime una línea cuando hay algo corriendo o quedan en el registro sesiones cuyo proceso murió, y
nada en los demás casos.

---

## 💾 De dónde salen los datos

Claude Code ya lo escribe todo, en `~/.claude/projects/<proyecto>/<uuid>.jsonl`: una línea de JSON
por evento, según va corriendo la sesión. `sereno` saca el estado de las **últimas 80 líneas** de
como mucho 40 de esos ficheros. El selector lee además entero cada fichero de la lista, por trozos,
para el gasto y el pico, y `--find` y `--usage` también leen ficheros enteros. No hay nada más: ni
fichero de configuración, ni demonio, ni índice, ni telemetría, ni una llamada a ninguna API. Lo instalas y ya conoce todas las
sesiones que has abierto en tu vida.

| qué lee | qué saca de ahí |
|:--|:--|
| la fecha de modificación, y el `stop_reason` del turno | si está escribiendo ahora mismo |
| el último par `tool_use` / `tool_result` | si está atascada dentro de un comando |
| el `message.usage` de la última respuesta | contexto gastado, y el modelo |
| `cwd`, `gitBranch` | proyecto y rama |
| `aiTitle`, `lastPrompt` | el título y el panel |
| `~/.claude/sessions/<pid>.json` | `busy` / `waiting` / `idle`, escrito en vez de deducido |

Eso cuesta **4 ms** para las sesiones vivas y **16 ms** para el historial entero, medido contra
1.248 transcripts y 3,8 GB. Y se cachea por fecha de modificación, así que un fichero que no se ha
movido no se lee dos veces.

Ese último fichero es el único que no es un transcript. Claude Code escribe uno por proceso vivo y lo
reescribe cada vez que la sesión cambia de estado, y tapa el agujero que la fecha de modificación no
puede tapar: una sesión tres minutos dentro de un `Bash` no escribe nada, así que por fecha figura
parada justo mientras trabaja — y una que te está pidiendo permiso tiene un `tool_use` sin
`tool_result`, que se leía como «esperando a un comando suyo» cuando en realidad te esperaba a **ti**.
Afina el veredicto, no lo sustituye: Codex y Gemini no tienen nada parecido, y un `status` que este
programa no conoce cuenta como desconocido, nunca como parada. Un fichero cuyo PID ya no corre
tampoco cuenta.

**La cuota del plan es la única cifra que no está en el disco**, y por eso llega desde un programa
aparte. Cuánto llevas gastado de la ventana de 5 horas y de la semanal solo lo sabe Anthropic, y
preguntarlo cuesta una conexión — que `sereno` no hace y, gracias a `tests/test_sin_red.py`, no puede
hacer. Así que lo pregunta `sereno-cuota`, que escribe `~/.sereno/cuota.json`, y `sereno` lee ese
fichero como leería cualquier otro, sin enterarse de dónde salió. Lo ejecutas o no: sin fichero no hay
celda en la cabecera, los tres campos `quota_*` de `--json` valen `null`, `--watch` no avisa de la cuota, y no cambia nada más. Toma
prestado el token OAuth que Claude Code ya tiene en tu llavero (de momento, solo en macOS) y no hace nada más con él — no lo
refresca, no lo reescribe, no lo imprime y no sigue una redirección con él — y si ha caducado te enseña la última lectura buena, **con
su edad** cuando pasa de 15 minutos, en vez de un cero, que se leería como «no has gastado nada».

Las de Codex, Gemini y Antigravity salen de sus propias carpetas de historial y se reabren con el
`resume` de su CLI. **Kilo Code** es el raro: es un fork de opencode y guarda todas las sesiones
de todos los proyectos en una sola base SQLite (`~/.local/share/kilo/kilo.db`, o `$XDG_DATA_HOME`),
que `sereno` abre en **solo lectura** (SQLite puede crear al lado sus ficheros `-shm` y `-wal`). El proyecto, la rama y el título salen de una consulta en
vez de cuarenta lecturas de fichero — y el peso de la sesión no se enseña, porque ese fichero es de
todos los proyectos a la vez y su tamaño no diría nada de una sesión. Ninguna de las cuatro es un
proceso vivo, así que `sereno` se niega a «cerrarlas» en vez de fingir que ha hecho algo.

Kilo se lista, pero **no es destino de relevo**. `kilo` no está instalado en la máquina donde se
escribió esto, así que no se ha comprobado contra su `--help` cómo se le pasa un prompt inicial, y
un lanzador escrito leyendo el fuente de otro es una suposición. El cuadro de relevo lo dice tal
cual, apagado — la misma regla que deja fuera a Antigravity, y no un olvido.

<details>
<summary><strong>Opcional: tmux y Warp</strong></summary>

<br>

Si tus sesiones corren dentro de tmux, además tienes memoria en vivo por sesión, cuáles ya tienen
una terminal enganchada, y poder matarlas de verdad. En macOS con Warp, `ENTER` abre la sesión en
una **ventana nueva** en vez de quedarse con la que estás mirando.

Los dos son opcionales. Sin ellos pierdes la columna de memoria — que entonces no ocupa nada, en
vez de quedarse ahí vacía — y cerrar sesiones, y `ENTER` hace `exec` sobre la terminal actual, salvo
que siga abierta en otra: entonces te dice en cuál, porque con dos copias de la misma sesión se
pierden mensajes.
Las quietas siguen en la lista mientras su ventana esté abierta: Claude Code apunta sus procesos
vivos en `~/.claude/sessions` y sereno lo lee. Con un Claude Code tan viejo que no lo escriba solo
queda la transcripción, y entonces la que lleve 90 segundos callada está detrás de `TAB`.

Abrir **varias a la vez** —`r` y `c`— va por uno de estos. `r` pregunta por cuál, cuando hay más
de uno a mano; con uno solo no hay nada que elegir y no aparece ningún cuadro — salvo que
haya modelo que elegir, porque el cuadro es el único sitio donde vive el `[m]`.
`SERENO_LANZADOR` fija uno. **Warp es el único que las junta**: una sola ventana con una
pestaña por sesión. Los demás abren una ventana por sesión:

| | qué abre | necesita |
|---|---|---|
| **Warp** | **una sola ventana**, con una pestaña por sesión | macOS con Warp instalado |
| **iTerm2** | una ventana de iTerm2 por sesión | macOS con iTerm2 instalado |
| **kitty** | una ventana de kitty por sesión, con su título y su directorio | macOS con kitty instalado |
| **tmux** | una ventana de tmux por sesión, en la que ya estás | estar *dentro* de tmux — el único que funciona fuera de macOS |
| **Terminal.app** | una ventana de Terminal por sesión | macOS |

**Una sesión que ya se ve en otra ventana se muda aquí, no se duplica.** Marcarla y pulsar `r` la
trae: el reenganche va con `tmux attach -d`, que suelta al cliente anterior. Sin ese `-d` la sesión
acaba con **dos** clientes y tmux la encoge al tamaño del más pequeño, así que las dos vistas
quedan mal. Hasta la 1.43.0 esas sesiones ni se abrían — `r` las descartaba, y marcando seis de las
que cuatro ya estaban abiertas se abrían dos.

Terminal.app va último a propósito: macOS **restaura** sus ventanas al reiniciar, así que un día
de relevos deja ventanas resucitando al arrancar. iTerm2 va antes que kitty porque reutiliza su
proceso: kitty se lanza con `open -n` y gasta una instancia por ventana.

Ese `-n` no es un descuido. Con `--single-instance`, la segunda llamada y la tercera se las traga
la instancia que ya está viva y **`open` devuelve 0 en las tres abriendo una sola ventana** — un
`open` que sale bien no prueba que haya pasado nada. Y va por `open` y no llamando a `kitty`
directamente porque así se queda en primer plano hasta que su orden termina, que bloquearía el
selector entero mientras hubiera una sesión abierta.

**gnome-terminal** no está, y aquí tampoco es un olvido: los lanzadores de este programa no se
ponen a ojo. La forma exacta de pedir una ventana con una orden dentro se mide primero —como se
hizo con los cinco, uno a uno— y para eso hace falta una máquina Linux con escritorio.

VS Code **no** está, y no es un olvido sino una decisión medida: no tiene forma de ejecutar un
comando en su terminal integrada desde fuera. La única vía que existe —una tarea con
`runOn: folderOpen` en un workspace temporal— no llegó a dispararse, ni con una carpeta nueva ni
con una que VS Code ya conocía. Abrir la carpeta sin enganchar la sesión sería justo la media
verdad que este programa existe para no contar.

Sin ninguno de los cinco, `r` y `c` lo dicen y paran, en vez de anunciar pestañas que nadie abrió —
que es lo que hacían hasta la 1.24.0, cuando no reventaban directamente: `open` es un comando de
macOS y en Linux la llamada lanzaba excepción.

Para los cuatro que no son Warp, la orden viaja en un **guion en disco** y no inline: `do script`,
`create window ... command` y `tmux new-window` reciben la orden como una sola cadena, y el briefing de un relevo lleva saltos
de línea y comillas — inline es el mismo fallo que rompía el YAML de Warp con otro traje. El guion
hace `cd` al directorio de la sesión (y **aborta** si ya no está, en vez de seguir en `~`), quita
`TMUX` del entorno (reenganchar es `tmux attach`, que dentro de tmux se niega con *sessions should
be nested with care*) y **se borra antes del exec** — un fichero borrado sigue siendo legible por
el descriptor que `sh` ya tiene abierto, así que el resto corre igual y el briefing no se queda en
el disco. Si la ventana no llega a abrirse, o el directorio ya no está, el guion sí se queda. Vive en `~/.sereno/lanzar`, en
`0700`, no en `/tmp`.

</details>

---

## 📊 Lo que hace, y lo que no hace a propósito

Casi todo lo demás que hay en este hueco **lanza y orquesta** sesiones: arranca él los agentes, así
que los conoce porque los ha hecho él. `sereno` lee lo que los CLI ya escribieron, que es justo por
lo que ve sesiones que abriste el mes pasado, desde una terminal de la que no ha oído hablar, en una
máquina a la que has entrado por SSH. Solo arranca un agente cuando se lo pides: al abrir o reabrir
una sesión (`ENTER`, `r`), al pasarla a otro CLI (`c`) o con `--restore`.

**Lo que sabe depende del CLI.** Cada fila de Claude Code dice si la sesión está escribiendo, dentro
de un comando o esperándote; en Kilo Code, solo la que está bajo el cursor. Un Codex en marcha sale
debajo de la sesión de Claude que lo lanzó, con su modelo y el tiempo que lleva, pero sin su estado.
Lo demás, Gemini y Antigravity incluidos, es una lista de sesiones pasadas para reabrir.

**Nunca va a:**

- **lanzar agentes por su cuenta, ni orquestarlos.** Esa es la mitad llena de este hueco, y la mitad que necesita
  adueñarse de tu flujo de trabajo para funcionar. Usa uno de esos para levantar una flota, y luego
  este para ver qué está haciendo.
- **escribir en un transcript, ni en nada que sea de una sesión.** Cierra las sesiones que le
  marques, y esa es toda la destrucción que lleva dentro. `--stop-all` cierra las que llevan
  Claude dentro en el socket de tmux que vigila (`claude-code` de fábrica) y deja abiertas las demás.
- **abrir una conexión.** `sereno` no tiene una sola línea de red, y un test del CI tumba la build
  si aparece alguna. Lo que un relevo le pasa a otro agente está en *Privacidad*.
- **preguntarle a un modelo qué le parece.** Cada estado lo compone el código a partir de hechos
  tipados.

Lo que eso te da, en concreto:

Cada fila de abajo existe en algún otro sitio. La gracia no es que sereno inventara ninguna — es
que ninguna otra herramienta las tiene todas, y ninguna en esta forma.

| Lo que hace sereno | Dónde más lo tienes | Qué pierdes ahí |
|:--|:--|:--|
| Lista sesiones de otros proyectos que no arrancó él | el picker nativo de `claude --resume`; showagent; dashboards como claude-command-center | solo Claude (nativo); solo historial, nada de qué está viva ahora mismo (showagent); una app de escritorio o un servidor (dashboards) |
| Muestra Claude, Codex y Gemini en una lista, con el estado en vivo de Claude | showagent (una TUI en Go); runtimes de flota como Orca (TypeScript) y herdr (Rust) | un navegador de historial, no una lista de vivas (showagent); una app de escritorio o un demonio que corre los agentes por ti (Orca, herdr) |
| Entrega una sesión viva a otro CLI | herramientas sueltas como handoff y session-migrate; showagent y specstory convierten el transcript | un comando aparte, no tu lista de sesiones; una copia convertida de los turnos, no el estado propio del CLI |
| Contexto restante por fila | claude-command-center ("live context left") | una licencia no OSI, gratis solo para uso no comercial |
| Busca en lo que se dijo de verdad | `--find`; wallfacer, ai-session-search | herramientas de un solo uso, cada una lo suyo |
| Una TUI por SSH, un fichero de stdlib, cero dependencias | — | esto es lo que nada más junta |

---

## 🔒 Privacidad

Lee tus prompts y las respuestas de tu agente para pintarlos en tu pantalla. Eso merece una
respuesta directa, no una promesa:

**`sereno` no tiene una sola línea de red.** Ni `socket`, ni `urllib`, ni `requests` — la lista
entera de imports es `base64, os, stat, sys, json, re, shlex, shutil, subprocess, time,
datetime, pathlib, sqlite3, unicodedata, uuid, traceback` y `curses`. No hay dentro nada capaz de abrir una conexión.

**Dos programas que no son `sereno` sí usan la red:**

- **El agente al que le entregas una sesión.** `c` le pasa el proyecto, el título, las últimas
  llamadas a herramientas, el último prompt, la última respuesta y la ruta del transcript, con el
  encargo de leerlo. Ese agente trabaja con su proveedor, así que todo eso puede acabar allí.
  `SERENO_RELEVO=seco` deja fuera el título, el prompt, la respuesta y la ruta. Desde Kilo Code, esa
  ruta es la de su base de datos, que guarda todas las sesiones de todos los proyectos.
- **`sereno-cuota`**, que se instala al lado y solo corre si lo lanzas tú. Le pregunta a Anthropic
  cuánto llevas gastado de tu plan, con el token de Claude Code. No manda texto de tus
  conversaciones.

Los únicos programas externos que llega a ejecutar son `ps` (memoria, ascendencia y líneas de órdenes, de las que solo se queda con las de Claude y Codex), `tmux` (listar y matar
sesiones, y abrir una ventana por sesión), `open` (pasarle una sesión a Warp o a kitty), `osascript`
(una ventana de iTerm2 o de Terminal.app por sesión, y —con `--watch` o `--restore --notify`— el aviso de escritorio), `defaults` (leer
tu locale en macOS) y `notify-send` para ese mismo aviso fuera de macOS. `--restore` añade `sysctl`
(cuándo arrancó la máquina) y, si lo tienes, `cmux` (recomponer sus ventanas; `SERENO_CMUX_BIN` dice cuál). `ENTER` sin Warp le
deja tu terminal a `/bin/sh`. Sin telemetría, sin analíticas, sin comprobación de actualizaciones.

**La orden que reabre una sesión la ejecuta tu terminal, no `sereno`** — Warp la escribe en una
shell *interactiva*, donde mandan tus alias. Por eso el CLI entra con su ruta absoluta
(`shutil.which`) siempre que esté en tu `PATH`: un alias llamado `claude` no puede colar flags que
tú no pediste en una sesión que acabas de reabrir. Si no está en tu `PATH`, va el nombre pelado y
el alias mandaría. Pasó una vez, en la máquina del autor, y
el flag era `--allow-dangerously-skip-permissions`. El fichero de arranque decía
`claude --resume <id>` y el `ps` decía otra cosa.

Una cosa que conviene decir clara: un aviso de `--watch` mete el **título de la sesión** en el
centro de notificaciones del sistema, que en una máquina compartida o mientras compartes
pantalla es un sitio donde igual no lo quieres. El aviso lleva el título y el proyecto. Una sesión
sin título propio lo saca de tu primer mensaje, así que ese texto también puede acabar ahí.

`tests/test_sin_red.py` recorre el AST en cada vuelta de CI y falla si aparece un import de red,
o un binario externo que no esté en esa lista. No hace falta que me creas: el test *es* la
palabra.

En [`SECURITY.md`](SECURITY.md) está la lista completa de lo que lee, lo que escribe y lo que
ejecuta, y es donde se reporta cualquier cosa explotable.

---

## ✅ Requisitos

| | |
|:--|:--|
| **macOS** | funciona, y es donde se construyó |
| **Linux** | funciona — el CI arranca el TUI de verdad en un pty sobre Ubuntu, y abre las pestañas llamando a tmux de verdad, que allí es la única vía. `--restore` es solo para macOS de momento |
| **Windows** | no. `curses` no está en la librería estándar de Python ahí. **Con WSL, sí** |
| **Python** | 3.8 o más nuevo, sin paquetes |
| **Terminal** | cualquiera. Usa 256 colores si los hay y degrada con elegancia si no |

---

## 🩺 Preguntas frecuentes

<details>
<summary><strong>Lo he instalado y no sale nada</strong></summary>

<br>

Mira `ls ~/.claude/projects`, que es lo único que necesita. Si la carpeta está vacía es que no
has usado Claude Code en esta máquina (o `$HOME` no es el que crees, cosa que pasa bajo `sudo`).

Si lista sesiones pero faltan las que esperabas, pulsa `TAB`: una sesión cuya ventana cerraste
cuenta como historial, no como viva, y el historial solo se carga entonces.

</details>

<details>
<summary><strong>`x` me dice «historial, no procesos: no hay nada que cerrar»</strong></summary>

<br>

Correcto, y a propósito. Sin tmux no hay proceso que matar: la sesión es un fichero en disco.
`sereno` se niega en vez de fingir que ha hecho algo. Usa `ENTER` para reanudarla, o borra tú el
transcript si lo que quieres es que desaparezca.

</details>

<details>
<summary><strong>La columna de memoria está vacía</strong></summary>

<br>

La memoria es por proceso, y solo conoce el proceso si la sesión corre dentro de tmux bajo el
socket que vigila (`SERENO_TMUX_SOCK`, por defecto `claude-code`). Lo demás sigue funcionando.

</details>

<details>
<summary><strong>¿Ralentiza algo? ¿Toca mis sesiones?</strong></summary>

<br>

Para la lista lee la **cola** de 40 transcripts como mucho y cachea por fecha de modificación: 4 ms para los
vivos, 16 ms para el historial completo, medido sobre 1.248 transcripts y 3,8 GB. Nunca escribe
en un transcript, ni en nada que pertenezca a una sesión.

Sí escribe algunas cosas suyas, todas pequeñas y todas tuyas para borrarlas: su registro en
`~/.claude/warp-sessions/` (`SERENO_REGISTRY`), un `preferencias.json` al lado que recuerda el
último CLI al que relevaste y dónde abriste ventanas la última vez, ficheros de arranque en
`~/.warp/launch_configurations/` cuando reabres, relevas o restauras, un guion de usar y tirar en
`~/.sereno/lanzar/` cuando las pestañas no van a Warp, y una marca por arranque en
`~/.claude/restore/` si usas `--restore --notify`. `r` escribe su fichero de Warp aunque las
pestañas vayan a otro sitio, y `--restore` su guion también con Warp. Esos ficheros llevan los títulos de las sesiones, y un título puede ser
uno de tus primeros mensajes; tras un relevo, también el último prompt y la última respuesta.

</details>

<details>
<summary><strong>¿Cómo lo desinstalo?</strong></summary>

<br>

```bash
brew uninstall sereno          # o: rm ~/.local/bin/sereno, si instalaste el fichero
rm -rf ~/.sereno               # los guiones de usar y tirar y la última lectura de la cuota
rm -rf ~/.claude/warp-sessions # su registro y tus preferencias guardadas
find ~/.warp/launch_configurations -maxdepth 1 \( -name claude-restore.yaml -o -name claude-abrir.yaml \
  -o -name claude-relevo.yaml -o -name 'sereno-restore-*.yaml' \) -delete
find ~/.claude/restore -maxdepth 1 -name 'avisado-*' -delete
```

Con la primera línea deja de funcionar. Las dos últimas borran sus ficheros de arranque de Warp y las
marcas de `--restore --notify`. Los de Warp son los que más importan:
`claude-relevo.yaml` lleva texto de la conversación de tu último relevo. Si instalaste con
`install.sh` o lo bajaste tú, borra también `~/.local/bin/sereno-cuota`. No toca ningún dotfile tuyo, y todo lo que lee lo deja como estaba.

</details>

---

## 🔧 Configuración

No hay fichero de configuración que editar. Todo son variables de entorno. Los ficheros que deja
sereno están en *¿Cómo lo desinstalo?*.

| Variable | Por defecto | |
|:--|:--|:--|
| `SERENO_LANG` | tu locale | `en` o `es`. En macOS lee `AppleLocale` |
| `SERENO_DEMO` | apagado | `1` para sesiones inventadas. Ponla antes de cualquier captura |
| `SERENO_CTX_MAX` | deducido | tope de contexto en tokens, cuando la cascada falla |
| `SERENO_CTX_AVISO` | `80,90` | los porcentajes a los que avisa `--watch`. Un `0` apaga el aviso de contexto |
| `SERENO_SORT` | `activity` | con qué orden abre el selector: `context`, `project`, `memory`, `spend`. Un `-` delante lo invierte |
| `SERENO_MODELOS` | `opus,sonnet,haiku` | los modelos que rota la tecla `[m]` al reabrir o relevar. `por defecto` (sin flag) va siempre primero |
| `SERENO_RELEVO` | extracto corto | qué lleva un relevo: `completo` para extractos más largos, `seco` para dejar fuera el título, el último prompt, la última respuesta y la ruta del transcript |
| `SERENO_ARNES` | todos | el único CLI que se ofrece para un relevo: `codex`, `claude` o `gemini` |
| `SERENO_LANZADOR` | pregunta | dónde se abren varias sesiones: `warp`, `iterm`, `kitty`, `tmux` o `terminal` |
| `SERENO_JORNADA` | `5` | la hora a la que empieza el día para `--hoy` |
| `SERENO_TMUX_AUTO` | apagado | `1` para que el selector corra dentro de tmux y los relevos se abran en la misma ventana |
| `SERENO_KILO_DB` | la encuentra | la base de datos de Kilo Code que se lee |
| `SERENO_TMUX_SOCK` | `claude-code` | qué socket de tmux se lee |
| `SERENO_DIR` | `~/.sereno` | dónde deja la cuota `sereno-cuota` |
| `SERENO_CLAUDE_SESSIONS_DIR` | `~/.claude/sessions` | dónde apunta Claude Code sus procesos vivos |
| `SERENO_REGISTRY` | `~/.claude/warp-sessions` | dónde vive el registro opcional del lanzador |
| `SERENO_BIN` | `~/.local/bin` | dónde deja el fichero `install.sh` |
| `SERENO_DEBUG` | apagado | `1` para que el selector no se trague un error de curses. Útil
  si sale sin decir por qué |

```bash
# ventana de un millón, en inglés, sin tocar nada permanente
SERENO_CTX_MAX=1000000 SERENO_LANG=en sereno
```

---

## 🧠 Sobre el código

Un fichero, solo librería estándar.

Los comentarios están **en castellano** a propósito. Explican *por qué* está cada cosa como está,
casi siempre nombrando el incidente que lo provocó, y traducirlos lo aplanaría a prosa genérica.
La interfaz sí es bilingüe.

<details>
<summary><strong>Tres decisiones que merece la pena conocer</strong></summary>

<br>

**La fila del cursor cambia de fondo, no de vídeo.** `A_REVERSE` pinta la fila entera de blanco y
tira a la basura el color de cada columna —el estado, el proyecto, la memoria— justo en la única
fila que estás mirando.

**Los eventos de ratón se parsean a mano.** El ncurses que trae macOS es el 6.0 de **2015** y solo
habla el protocolo x11 de 1988, donde la columna viaja en un byte y muere en la 223. En una
ventana ancha, los clicks del panel derecho aterrizan en otro sitio. `sereno` pide SGR y lo parsea
él, sin dejar de aceptar `KEY_MOUSE` de un ncurses moderno.

**Los `agent-*.jsonl` no son sesiones.** Claude Code deja los transcripts de sus subagentes al
lado de los reales: 213 contra 1.035 en la máquina donde se construyó esto. No se reanudan y no
tienen título propio, así que la lista salía enterrada bajo veinte copias del mismo prompt de
subagente hasta que se filtraron.

</details>

---

Los cambios entre versiones están en [CHANGELOG.md](CHANGELOG.md).

## 🤝 Contribuir

Issues y pull requests bienvenidos, en castellano o en inglés. La versión corta y accionable de
esta sección está en [CONTRIBUTING.md](CONTRIBUTING.md). Antes de abrir uno, pasa los tests:

```bash
python3 tests/todos.py
```

Es la misma entrada que usa el CI, así que no hay lista escrita a mano que se quede atrás: recoge
la carpeta entera, imprime una línea por fichero y termina con la cuenta. Hoy son noventa tests,
y el CI los corre todos en macOS y Ubuntu contra Python 3.8, 3.12 y 3.13. Casi todos vigilan algo
que falla **en silencio**, que es justo por lo que existen:

- **`test_demo_aislado.py`** — el modo demo no puede devolver ni una fila que venga del disco de
  verdad. Planta un canario en un `HOME` de mentira y recorre todas las funciones que leen datos.
  `test_demo_no_escribe.py` cubre la otra mitad: cada orden y cada tecla, y ni un fichero tocado.
- **`test_i18n.py`** — cada cadena que se imprime pasa por `_()` y tiene traducción con los mismos
  `{huecos}`. Recorre el AST, así que también caza una frase escrita a pelo. El inglés es la clave,
  así que una traducción que falta no revienta: aparece en el idioma equivocado y ya.
- **`test_sin_red.py`** — ni sockets, ni un binario externo fuera de la lista declarada.
- **`test_contexto.py`** — la barra de contexto no puede pasar del 100%.
- **`test_json_sin_conversacion.py`** — `--json` no lleva dentro ni prompt ni respuesta, tampoco de título.
- **`test_cuota_sin_redirecciones.py`** — dos servidores locales, uno que redirige al otro: el token
  no llega nunca al segundo, y tampoco se manda por `http://` a secas.
- **`test_stop_all_solo_claude.py`** — un tmux de verdad con sesiones de Claude y otras mezcladas: solo
  se cierran las primeras.
- **`test_uso.py`** — tres líneas de la misma respuesta cuentan una vez, la caché leída no se
  suma nunca con la entrada, y leer solo lo nuevo da exactamente lo que leerlo entero.
- **`test_recorrido.py`** — un bucle son tres fallos del *mismo* comando, un barrido son dos
  búsquedas vacías seguidas, y lo que no se pudo observar nunca cuenta como éxito.
- **`test_panel_geometria.py`** — el terminal se sustituye por un doble que apunta cada
  escritura, así ninguna celda se pinta dos veces ni nada se sale del marco.
- **`test_orden_en_pantalla.py`** — la tecla del orden llega hasta `gasto`, la lista se pinta en
  ese orden, y una lectura a medias sale como «leyendo…» y no como una cifra. Con las filas
  VACIADAS de consumo: la demo lo trae precocinado, y con él puesto el test pasaba igual sin el
  cableado que dice probar.
- **`test_nombre_e_id.py`** — el título se corta por la primera frase, dos sesiones con el
  mismo nombre se separan con su id corto, y el id que se enseña y se copia es el de la sesión
  de Claude y no el nombre de la sesión de tmux.
- **`test_suelo_38.py`** — nada usa sintaxis posterior a 3.8. El CI ya corre en 3.8, pero
  avisa tarde: quien escribió la línea tiene 3.12 y ahí compila sin rechistar.
- Y el TUI arrancando en un pty, `--watch` avisando en el flanco, `--find` leyendo solo lo dicho,
  los flags desconocidos diciéndose, y una sesión reanudada seguida hasta el fichero que escribe.

Normas de la casa:

- **Un test que no has visto fallar no vale.** Rompe el código a propósito, míralo ponerse rojo y
  arréglalo. La mitad de estos se escribieron así, después de que la primera versión diera por
  bueno algo que no lo era. Desde la 1.33.0 ese ritual es un test más:
  `tests/test_mutantes.py` rompe doscientas nueve guardas de verdad, una a una, sobre una copia del
  árbol, y
  falla si alguna sobrevive — o si un ancla ya no existe, que quiere decir que el catálogo se quedó
  viejo y hay que reescribir la entrada en vez de saltarla en silencio.
- **Un test que no está cableado tampoco vale.** El CI corre `tests/todos.py`, que recoge la
  carpeta entera: no hay lista escrita a mano que se pueda olvidar. La había, y una auditoría
  encontró diecisiete de cuarenta y cuatro ficheros que no corrían nunca con los checks en verde.
- **Las actions van fijadas por SHA** y el repositorio lo exige, así que un cambio de workflow con
  `@v4` se rechaza. Las subidas de versión las abre Dependabot.

### Publicar una versión

```bash
# 1. subir VERSION en `sereno` y añadir la sección al CHANGELOG.md, en un PR
# 2. una vez esté en main:
./release.sh 1.14.0
```

Ese es el procedimiento entero, y es un guion en vez de una lista de comandos por un motivo.
Antes era una lista, y una de sus líneas era `git show $SHA:sereno > /tmp/rel/sereno`. **En zsh
eso no extrae nada**: `$SHA:sereno` empieza por `:s`, el modificador de sustitución, así que el
shell se come el sufijo y el comando pasa a ser `git show <sha>` — que imprime el log del commit.
Sin error y con exit 0. **La v1.13.0 publicó ese log como su binario**, y las releases de GitHub
son inmutables, así que no se pudo reemplazar.

La trampa solo salta cuando la ruta empieza por `s`, y el fichero de aquí se llama `sereno`. Por
eso el guion hace lo que una lista escrita no puede: **se niega a publicar** si lo que extrajo no
empieza por el shebang o no dice ser la versión que se publica, y **se vuelve a descargar** el
asset publicado para compararlo antes de dar el OK. `tests/test_release_guardas.py` lo corre
contra repos de mentira y comprueba que aborta, que dice por qué, y que no deja ningún tag detrás.

Después de eso, y solo después, `release.sh` llama a `./bump-tap.sh`, que apunta la fórmula de
Homebrew a la versión recién verificada. Guion aparte por una razón concreta: dentro de
`release.sh` viviría detrás de `gh release create`, o sea que probarlo exigiría publicar una
release de verdad. Por su cuenta lo ejerce entero `tests/test_bump_tap.py` contra un remoto de
mentira: clona, edita, **empuja y relee del remoto**, sin tocar la red. Si el paso del tap falla,
el mensaje lo dice **sin llamarlo FALLO**: la release está publicada y es buena, y te da el
comando exacto para reintentar solo esa parte.

Tres variables de entorno lo gobiernan, y existen para probarlo más que para el día a día:
`SERENO_SIN_TAP=1` se salta el paso del tap, y `SERENO_TAP_REMOTO` / `SERENO_ASSET_BASE` apuntan el
bump a un remoto de mentira y a un directorio local de assets — que es como `test_bump_tap.py`
ejerce el camino entero, empujón incluido, sin tocar la red.

`release.sh` llama a `gh`, así que sale a la red — es una herramienta de mantenimiento y **no
forma parte del programa publicado**. La release lleva dos ficheros: `sereno`, que es el que
cubre `test_sin_red.py`, y `sereno-cuota`, que va aparte porque sí abre una conexión.

El GIF se regenera con `vhs demo.tape` ([vhs](https://github.com/charmbracelet/vhs)) — y mirando
los fotogramas antes de commitearlos. Con `SERENO_DEMO=1` delante, siempre: el panel enseña
prompts de verdad.

La tarjeta social es `docs/social-preview.png`, y los cuatro pasos que la rehacen están en la
cabecera de `docs/social-preview.html`. Su tira es una captura de verdad del programa en modo
demo, no una maqueta, así que se queda desfasada cuando cambia la interfaz. Es el único artefacto
que no se puede subir desde aquí: GitHub no tiene API para él, así que se sube a mano en
**Settings › General › Social preview** y se comprueba leyendo el `og:image` de la página pública
del repo.

Cualquier cosa explotable va a [`SECURITY.md`](SECURITY.md), no a un issue público.

---

## 👤 Créditos

Hecho por **[Alex Micó](https://github.com/ElRaxy)**, que tenía nueve pestañas de Claude Code
abiertas y ni idea de a cuál volver.

Escrito con **Claude Code (Opus 5)** de coautor — incluida la tarde que se fue en descubrir que
macOS trae un ncurses de 2015. Apropiado, para una herramienta cuyo trabajo es vigilar sesiones de
Claude Code.

Si te ahorra una ronda de clicks por nueve pestañas, una ⭐ ayuda a que lo encuentre más gente.

---

## 📄 Licencia

MIT — mira [LICENSE](LICENSE). Haz con esto lo que quieras.
