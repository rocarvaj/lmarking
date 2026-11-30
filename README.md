# lmarking (light e-marking)

Herramienta para profesores que usan Moodle:

1. **Imprimir**: genera un PDF con una copia del enunciado por alumno. Cada página lleva un código QR, el nombre y el ID del alumno.
2. **Escanear**: se escanean las pruebas ya corregidas (en cualquier orden, en uno o varios PDFs). La herramienta reconoce a qué alumno pertenece cada página y genera un **ZIP listo para subir a Moodle** como archivos de retroalimentación.

Todo se procesa en el computador del profesor: ningún dato de alumnos se envía a internet.

## Instalación

Requisito: [uv](https://docs.astral.sh/uv/getting-started/installation/), el instalador de Python. No hace falta instalar nada más en el sistema.

Luego, en una terminal:

```bash
uv tool install git+https://github.com/rocarvaj/lmarking
```

Para actualizar a una versión nueva: `uv tool upgrade lmarking`.

## Uso con interfaz gráfica

```bash
lmarking gui
```

Se abre una página en el navegador con dos pestañas, una para cada paso (imprimir y escanear).

## Uso desde el terminal

### 1. Descargar el CSV desde Moodle

En la tarea: **Ver todas las entregas** → *Acción sobre las calificaciones* → **Descargar hoja de calificaciones**. El nombre del archivo determina los nombres de salida; por ejemplo, `Lab05-MAT214.csv`.

### 2. Generar el PDF para imprimir

```bash
lmarking imprimir Lab05-MAT214.csv enunciado.pdf
```

Esto crea `Lab05-MAT214/Lab05-MAT214_imprimir.pdf`.

- `-b` / `--paginas-blanco`: intercala una hoja en blanco (también con QR) después de cada página, útil para que los alumnos respondan atrás.
- `--guardar-individuales`: guarda además un PDF por alumno.

### 3. Corregir, escanear y generar el ZIP

```bash
lmarking escanear Lab05-MAT214.csv escaneo1.pdf escaneo2.pdf
```

Esto crea, dentro de `Lab05-MAT214/`:

- `Lab05-MAT214_retroalimentacion.zip`: se sube en Moodle desde **Ver todas las entregas** → *Acción sobre las calificaciones* → **Subir varios archivos de retroalimentación en un ZIP**.
- `_revisar_manualmente.pdf` (solo si hace falta): contiene las páginas en las que no se pudo leer el QR ni el ID impreso.

Al final se muestra un resumen: cuántos alumnos tienen retroalimentación, qué alumnos del CSV no aparecen en el escaneo y qué IDs leídos no están en el CSV.

Opciones:

- `-t Lab05`: nombre de la tarea en los archivos. Por defecto se usa lo que va antes del primer guion en el nombre del CSV.
- `-p` / `--previsualizar`: muestra el resumen sin escribir archivos.

## Consejos

- Si la tarea de Moodle tiene grupos, usa el CSV de la tarea completa.
- Si un QR no se puede leer, la herramienta intenta leer el texto `ID: 1234567` impreso al lado (OCR). Por eso conviene no tapar esa zona al corregir.
- Escanea a 200–300 dpi.

## Desarrollo

```bash
uv sync
uv run lmarking --help
```

## Autor

Desarrollado por [**Rodolfo Carvajal**](https://github.com/rocarvaj).
