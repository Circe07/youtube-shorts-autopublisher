# Autopublicador de YouTube Shorts

Script en Python para programar Shorts desde una carpeta local, sin repetir videos ya usados.

## Que hace

- Lee videos de una carpeta local.
- Usa como titulo el nombre del archivo con prefijo de taza de cafe (`☕ `).
- Deja descripcion vacia.
- Programa publicaciones a las `07:00`, `14:00` y `21:00` en zona `America/Chicago`.
- Arranca desde la fecha indicada y luego continua dia por dia.
- Evita repetir videos gracias a `published_videos.json`.

## Requisitos

- Python 3.10+ recomendado.
- Proyecto de Google Cloud con YouTube Data API v3 habilitada.
- Archivo OAuth de escritorio `client_secret.json`.

## Instalacion

```bash
pip install -r requirements.txt
```

## Uso

1. Coloca `client_secret.json` en la carpeta del proyecto.
2. Modo simple (interactivo, te pregunta carpeta y fecha):

```bash
python autopublisher.py
```

Tambien puedes ejecutar con doble clic el archivo:

```bash
publicar_shorts.bat
```

3. Modo con parametros:

```bash
python autopublisher.py --videos-dir "C:\ruta\mis_shorts" --start-date 2026-05-07
```

Opciones utiles:

- `--token-file token.json` (por defecto `token.json`)
- `--state-file published_videos.json` (por defecto `published_videos.json`)
- `--dry-run` para ver planificacion sin subir

Ejemplo dry run:

```bash
python autopublisher.py --videos-dir "C:\ruta\mis_shorts" --start-date 2026-05-07 --dry-run
```

## Notas

- En la primera ejecucion se abrira el flujo OAuth en el navegador para autorizar tu canal.
- YouTube exige que `publishAt` sea una fecha/hora futura; por eso el script salta horarios pasados automaticamente.
- Si un archivo ya figura en `published_videos.json`, no se vuelve a programar.
