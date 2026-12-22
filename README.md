# Voces

Servicio web local que clona una voz autorizada y la usa para leer texto en español.
Usa el modelo [Qwen3-TTS](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base) en tu propio equipo:
la GPU NVIDIA si la hay, la GPU del Mac (Apple Silicon) o, como último recurso, la CPU.

> Usa solo tu voz o la de alguien que te haya autorizado a clonarla con IA.

## Instalar en otro equipo

Con Docker Compose no se instala nada más en el equipo: Python, `ffmpeg` y el modelo quedan dentro de Docker.

El programa elige solo: GPU NVIDIA, si no la del Mac, y si no la CPU. Lo que cambia es cómo lo arrancas:

| Equipo | Cómo arrancarlo | Usa |
|---|---|---|
| PC con NVIDIA | Docker, con `compose.nvidia.yaml` | GPU NVIDIA |
| Mac, todo en Docker | Docker | CPU: 44 a 58 s por frase |
| Mac, sin Docker | [Python directo](#mac-con-gpu-sin-docker) | GPU del Mac: unos 5 s por frase |
| Mac que usa el PC con NVIDIA | [Túnel SSH](#usarlo-desde-otro-equipo) | GPU del PC |

Tiempos medidos en un Mac M4 Pro con frases de unos 5 segundos. Falta probarlo en una tarjeta NVIDIA real.

### Qué necesitas

- [Docker](https://docs.docker.com/get-started/get-docker/) con Compose. En Windows, Docker Desktop con WSL2.
- Con GPU NVIDIA: una GTX 16, RTX o posterior (CUDA 13 no admite las GTX 900 y 1000), un controlador
  compatible con CUDA 13 y, en Linux, el
  [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).
- Sin GPU: 14 GB de memoria para Docker. Con 12 GB funciona, pero al límite.
- Unos 22 GB libres e internet, también cada vez que se carga el modelo.

Copia la carpeta del proyecto **sin `.venv/`**. Si quieres llevarte tus voces, incluye `datos/`;
si la clonas de GitHub, cópiala aparte, porque no se sube al repositorio.

### Arrancar

Dentro de la carpeta, con GPU NVIDIA:

```bash
docker compose -f compose.yaml -f compose.nvidia.yaml up -d --build
```

Sin GPU NVIDIA, también en Mac (usa la CPU, más lento):

```bash
docker compose up -d --build
```

Abre <http://127.0.0.1:8000> y pulsa **Cargar modelo**. La primera vez descarga unos 4,5 GB.
Al transcribir el primer fragmento descarga Whisper, otros 1,6 GB.

### Uso diario

Arranca solo con Docker, salvo que lo hayas detenido. Para detenerlo:

```bash
docker compose down
```

Para ver qué está pasando:

```bash
docker compose logs -f
```

Las voces quedan en `datos/` y el modelo en un volumen de Docker, así que no se pierden al detenerlo ni al actualizar.
`docker compose down -v` sí borra el modelo descargado.

### Comprobar que quedó bien

Arriba en la página debe decir:

- **Servidor:** `conectado`
- **Hardware:** el nombre de tu GPU. Si dice `CPU` y tienes NVIDIA, revisa el controlador y que usaste `compose.nvidia.yaml`.
- **Modelo:** su nombre y `cargado y listo`, después de cargarlo.

Con NVIDIA, este comando debe mostrar tu tarjeta:

```bash
docker compose exec voces nvidia-smi
```

### Mac con GPU: sin Docker

Docker en Mac ejecuta los contenedores en una máquina virtual Linux, y PyTorch no puede usar desde ahí la GPU de Apple. Para aprovecharla hay que instalarlo directamente. Estos pasos también sirven en Linux.

1. Instala Python 3.12 y `ffmpeg`.

   En Mac, con [Homebrew](https://brew.sh):

   ```bash
   brew install python@3.12 ffmpeg
   ```

   En Ubuntu 24.04:

   ```bash
   sudo apt install python3.12-venv ffmpeg
   ```

2. Dentro de la carpeta del proyecto, crea el entorno:

   ```bash
   python3.12 -m venv .venv
   ```

3. Instala las dependencias:

   ```bash
   .venv/bin/pip install -r requirements.txt
   ```

4. Si lo tienes corriendo en Docker, detenlo con `docker compose down`: usan el mismo puerto. Arranca el servicio:

   ```bash
   .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```

5. Abre <http://127.0.0.1:8000> y pulsa **Cargar modelo**. La primera vez descarga unos 4,5 GB.

### Usarlo desde otro equipo

El servicio **no pide contraseña**: quien llegue al puerto puede usar y borrar las voces. Por eso los comandos
solo lo abren en el propio equipo. Para entrar desde otro, usa un túnel SSH y abre <http://127.0.0.1:8000>.
El equipo del servicio debe aceptar conexiones SSH, y el puerto 8000 del tuyo debe estar libre:

```bash
ssh -L 8000:127.0.0.1:8000 usuario@equipo
```

## Arquitectura

```mermaid
flowchart LR
    U[Navegador<br/>web/index.html]
    subgraph E[Tu equipo]
        A[Servidor FastAPI<br/>app/]
        F[ffmpeg<br/>recorta el fragmento]
        Y[yt-dlp + deno<br/>baja el audio]
        M[Qwen3-TTS y Whisper<br/>NVIDIA, Mac o CPU]
        D[(datos/<br/>voces guardadas)]
        C[(Caché del modelo)]
    end
    YT[YouTube]
    HF[Hugging Face]

    U <-->|HTTP, puerto 8000| A
    A --> F --> D
    A --> Y --> YT
    A <--> D
    A -->|una generación a la vez| M
    M --> C
    C -.->|primera descarga| HF
```

- **Navegador:** muestra el estado, reproduce el archivo y marca el fragmento. No usa frameworks.
- **Servidor:** valida los datos y coordina todo. No hay base de datos.
- **Voces:** cada una es una carpeta `datos/<id>/` con `referencia.wav` y `voz.json`.
- **Modelo:** se carga una vez y sigue en memoria hasta apagar el servicio.
- **Audios generados:** no se guardan en el servidor; descárgalos si los quieres conservar.

El texto y las voces se procesan en tu equipo. Solo se conecta a internet para descargar o comprobar el modelo
y para traer audio de YouTube.

### Carpetas

```text
app/            Servidor
  main.py       Arranque, página y estado
  config.py     Variables de entorno
  modelo.py     Hardware, carga del modelo y generación
  voces.py      Guardar, listar y borrar voces
  youtube.py    Traer audio de YouTube
  audios.py     Generar WAV y convertir a MP3
  analisis.py   Detectar cuándo se habla y cuántas voces hay
  transcripcion.py  Escribir lo que se dice en el fragmento
web/            Página web
tests/          Pruebas
datos/          Tus voces (se crea al guardar la primera)
```

### Rutas

| Ruta | Qué hace |
|---|---|
| `GET /` | Página web |
| `GET /hardware` | Hardware, estado del modelo y avance |
| `POST /modelo` | Carga el modelo |
| `POST /youtube` | Devuelve el audio de un video |
| `GET /youtube/{tarea}` | Avance de esa descarga |
| `GET /voces` | Lista las voces |
| `POST /analizar` | Dice cuándo se habla y qué voz es |
| `POST /transcribir` | Escribe lo que se dice en el fragmento |
| `GET /transcribir` | Avance de la descarga de Whisper |
| `POST /voces` | Guarda una voz |
| `DELETE /voces/{id}` | Borra una voz |
| `POST /audios` | Genera un WAV |
| `POST /mp3` | Convierte un WAV a MP3 |

## Diagrama de secuencia

```mermaid
sequenceDiagram
    actor P as Persona
    participant W as Página web
    participant S as Servidor
    participant Y as YouTube
    participant D as datos/
    participant M as Qwen3-TTS

    Note over P,D: 1. Agregar una voz
    opt Desde un enlace de YouTube
        P->>W: Pega el enlace
        W->>S: POST /youtube
        S->>Y: Descarga solo el audio
        Y-->>S: Audio
        S-->>W: Audio, sin guardar copia
    end
    P->>W: Marca el fragmento
    W->>S: POST /transcribir
    S-->>W: Texto escrito por Whisper
    P->>W: Revisa el texto y lo aprueba
    W->>S: POST /voces
    S->>S: ffmpeg recorta el fragmento
    S->>D: Guarda referencia.wav y voz.json
    S-->>W: Voz guardada

    Note over P,M: 2. Generar audio
    P->>W: Elige la voz y escribe el texto
    W->>S: POST /audios
    S->>D: Lee la voz
    opt Modelo sin cargar
        S->>M: Carga el modelo
    end
    S->>M: Texto y voz de referencia
    M-->>S: Audio
    S-->>W: WAV

    Note over P,S: 3. Descargar
    alt WAV
        P->>W: Descargar WAV
        W-->>P: Archivo WAV
    else MP3
        P->>W: Descargar MP3
        W->>S: POST /mp3
        S-->>W: MP3
        W-->>P: Archivo MP3
    end
```

## Configuración

Variables de entorno, todas opcionales:

| Variable | Por defecto | Para qué |
|---|---|---|
| `DISPOSITIVO` | se detecta | Forzar `cuda:0`, `mps` o `cpu` |
| `DATOS` | `datos/` | Carpeta de las voces |
| `MODELO` | `Qwen/Qwen3-TTS-12Hz-1.7B-Base` | Modelo de Hugging Face |
| `WHISPER` | `openai/whisper-large-v3-turbo` | Modelo que transcribe el fragmento |
| `MODO_PRUEBA` | apagado | Con `1` genera un tono, sin cargar el modelo |

## Problemas frecuentes

- **Notas de voz de WhatsApp:** guarda el audio en el equipo (`.opus`, `.ogg` o `.m4a`) y elígelo en la página.
  Mandarte un audio no autoriza a clonar la voz: pide permiso a quien habla.
- **La voz suena poco natural:** guarda la voz con un fragmento de 10 a 15 segundos en que se hable con naturalidad, usa frases cortas
  con puntuación y marca «Generar 3 versiones»: cada una sale con otra entonación.
- **El audio sale raro o con ruido al final:** la transcripción debe coincidir palabra por palabra con el fragmento.
  Whisper la escribe solo, pero puede fallar con nombres propios, música o ruido: léela mientras escuchas.
- **YouTube deja de funcionar:** actualiza `yt-dlp` y reinicia el servicio. En Docker, ejecuta `docker compose build --no-cache` y arráncalo de nuevo.

  ```bash
  .venv/bin/pip install -U "yt-dlp[default]"
  ```

- **No carga el modelo:** revisa la conexión a internet; se consulta Hugging Face aunque ya esté descargado.
- **Hay varias personas en el audio:** elige una de las voces detectadas (la 1 es la que más habla) y pulsa uno de sus fragmentos.
  Para afinarlo, arrástralo o estira sus bordes en la vista ampliada; pulsar en el espectro lo lleva a ese momento.
- **Las voces detectadas no cuadran:** es una estimación; voces muy parecidas pueden salir como una sola. Escucha el fragmento antes de guardarlo.
- **Avisos de `sox` o `flash-attn`:** no impiden generar audio.

## Pruebas

No necesitan GPU, modelo ni internet:

```bash
.venv/bin/python -m tests.test_hardware
```

```bash
.venv/bin/python -m tests.test_youtube
```

```bash
.venv/bin/python -m tests.test_analisis
.venv/bin/python -m tests.test_transcripcion
```

`datos/` contiene grabaciones de voz y nombres: no la subas a un repositorio.

## Licencia

El código usa la licencia [MIT](LICENSE). Los modelos Qwen3-TTS y Whisper, y las dependencias tienen las suyas.
La licencia no da permiso para clonar la voz de nadie: eso lo autoriza cada persona.
