import argparse
import json
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Iterable, List

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
SCHEDULE_TIMES = [time(7, 0), time(14, 0), time(21, 0)]
VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
TITLE_PREFIX = "☕ "


def get_chicago_tz() -> ZoneInfo:
    try:
        return ZoneInfo("America/Chicago")
    except ZoneInfoNotFoundError as exc:
        raise RuntimeError(
            "No se encontro la zona horaria 'America/Chicago'. "
            "Instala tzdata con: pip install tzdata"
        ) from exc


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Programa y sube Shorts a YouTube desde una carpeta local."
    )
    parser.add_argument(
        "--videos-dir",
        type=Path,
        help="Carpeta donde estan los videos. Si se omite, se pregunta en consola.",
    )
    parser.add_argument(
        "--start-date",
        help="Fecha de inicio en formato YYYY-MM-DD (hora de Chicago). Si se omite, se pregunta en consola.",
    )
    parser.add_argument(
        "--client-secrets",
        default=Path("client_secret.json"),
        type=Path,
        help="Ruta al archivo OAuth 2.0 client_secret.json.",
    )
    parser.add_argument(
        "--token-file",
        default=Path("token.json"),
        type=Path,
        help="Ruta para guardar/leer el token OAuth.",
    )
    parser.add_argument(
        "--state-file",
        default=Path("published_videos.json"),
        type=Path,
        help="Archivo para llevar control de videos ya programados.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Solo muestra la planificacion, sin subir videos.",
    )
    return parser.parse_args()


def prompt_for_missing_inputs(args: argparse.Namespace) -> None:
    if args.videos_dir is None:
        while True:
            raw_value = input("Ruta de carpeta de videos: ").strip().strip('"')
            if not raw_value:
                print("Debes ingresar una ruta.")
                continue
            candidate = Path(raw_value)
            if not candidate.exists() or not candidate.is_dir():
                print("La carpeta no existe o no es valida. Intenta de nuevo.")
                continue
            args.videos_dir = candidate
            break

    if not args.start_date:
        while True:
            raw_date = input("Fecha de inicio (YYYY-MM-DD, hora Chicago): ").strip()
            try:
                datetime.strptime(raw_date, "%Y-%m-%d")
            except ValueError:
                print("Fecha invalida. Usa formato YYYY-MM-DD.")
                continue
            args.start_date = raw_date
            break


def load_state(state_file: Path) -> set[str]:
    if not state_file.exists():
        return set()
    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        raise ValueError(f"El archivo de estado {state_file} no contiene JSON valido.")
    if not isinstance(data, dict) or "published_files" not in data:
        raise ValueError("El archivo de estado no tiene la estructura esperada.")
    published = data["published_files"]
    if not isinstance(published, list):
        raise ValueError("published_files debe ser una lista.")
    return set(str(item) for item in published)


def save_state(state_file: Path, published_files: Iterable[str]) -> None:
    payload = {"published_files": sorted(set(published_files))}
    state_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def get_video_files(videos_dir: Path, published_files: set[str]) -> List[Path]:
    if not videos_dir.exists() or not videos_dir.is_dir():
        raise FileNotFoundError(f"La carpeta de videos no existe: {videos_dir}")
    files = sorted(
        [
            path
            for path in videos_dir.iterdir()
            if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS
        ]
    )
    return [path for path in files if path.name not in published_files]


def build_schedule_slots(start_date_str: str, number_of_slots: int) -> List[datetime]:
    try:
        start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("start-date debe tener formato YYYY-MM-DD.") from exc

    chicago_tz = get_chicago_tz()
    now_chicago = datetime.now(chicago_tz)
    current_date = start_date
    slots: List[datetime] = []

    while len(slots) < number_of_slots:
        for schedule_time in SCHEDULE_TIMES:
            slot = datetime.combine(current_date, schedule_time, tzinfo=chicago_tz)
            if slot <= now_chicago:
                continue
            slots.append(slot)
            if len(slots) >= number_of_slots:
                break
        current_date += timedelta(days=1)

    return slots


def get_authenticated_service(client_secrets: Path, token_file: Path):
    creds = None
    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not client_secrets.exists():
                raise FileNotFoundError(
                    f"No se encontro client_secret.json en la ruta: {client_secrets}"
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secrets), SCOPES)
            creds = flow.run_local_server(port=0)
        token_file.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)


def upload_video(youtube, video_path: Path, publish_at: datetime) -> str:
    title = f"{TITLE_PREFIX}{video_path.stem}"
    request_body = {
        "snippet": {
            "title": title,
            "description": "",
            "categoryId": "22",
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_at.isoformat(),
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(video_path), chunksize=-1, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=request_body, media_body=media)
    response = request.execute()
    return response["id"]


def is_upload_limit_exceeded(error: HttpError) -> bool:
    try:
        payload = json.loads(error.content.decode("utf-8"))
    except (ValueError, AttributeError, UnicodeDecodeError):
        return False

    reasons = payload.get("error", {}).get("errors", [])
    return any(item.get("reason") == "uploadLimitExceeded" for item in reasons)


def main() -> None:
    args = parse_args()
    prompt_for_missing_inputs(args)
    published_files = load_state(args.state_file)
    pending_videos = get_video_files(args.videos_dir, published_files)

    if not pending_videos:
        print("No hay videos nuevos para programar.")
        return

    slots = build_schedule_slots(args.start_date, len(pending_videos))

    print("Planificacion calculada:")
    for video_path, publish_at in zip(pending_videos, slots):
        print(f" - {video_path.name} -> {publish_at.isoformat()}")

    if args.dry_run:
        print("Dry run activado: no se realizaron subidas.")
        return

    youtube = get_authenticated_service(args.client_secrets, args.token_file)
    scheduled_count = 0

    for video_path, publish_at in zip(pending_videos, slots):
        try:
            video_id = upload_video(youtube, video_path, publish_at)
            published_files.add(video_path.name)
            save_state(args.state_file, published_files)
            scheduled_count += 1
            print(
                f"Programado: {video_path.name} | id={video_id} | publica={publish_at.isoformat()}"
            )
        except HttpError as exc:
            if is_upload_limit_exceeded(exc):
                remaining = len(pending_videos) - scheduled_count
                print("")
                print("Se alcanzo el limite de subidas de YouTube para esta cuenta/canal.")
                print("No se intentaran mas subidas en esta ejecucion.")
                print(f"Programados en esta ejecucion: {scheduled_count}")
                print(f"Pendientes para la proxima ejecucion: {remaining}")
                return
            raise

    print(f"Proceso terminado. Videos programados en esta ejecucion: {scheduled_count}")


if __name__ == "__main__":
    main()
