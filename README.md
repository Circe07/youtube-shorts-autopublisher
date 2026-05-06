# YouTube Shorts Autopublisher

Python script to schedule and upload Shorts from a local folder, without reusing videos that were already scheduled.

## What it does

- Reads videos from a local folder.
- Uses the filename as the title with a coffee cup prefix (`☕ `).
- Leaves description empty.
- Schedules uploads at `07:00`, `14:00`, and `21:00` in the `America/Chicago` timezone.
- Starts from the date you provide and then continues day by day.
- Avoids reposting videos using `published_videos.json`.

## Requirements

- Python 3.10+ recommended.
- Google Cloud project with YouTube Data API v3 enabled.
- Desktop OAuth credentials file named `client_secret.json`.

## Installation

```bash
pip install -r requirements.txt
```

## Usage

1. Place `client_secret.json` in the project folder.
2. Simple interactive mode (asks for folder and date):

```bash
python autopublisher.py
```

You can also run it by double-clicking:

```bash
publicar_shorts.bat
```

3. Parameter mode:

```bash
python autopublisher.py --videos-dir "C:\path\to\my_shorts" --start-date 2026-05-07
```

Useful options:

- `--token-file token.json` (default: `token.json`)
- `--state-file published_videos.json` (default: `published_videos.json`)
- `--dry-run` to preview the schedule without uploading

Dry-run example:

```bash
python autopublisher.py --videos-dir "C:\path\to\my_shorts" --start-date 2026-05-07 --dry-run
```

## Notes

- On first run, an OAuth flow opens in your browser to authorize your YouTube channel.
- YouTube requires `publishAt` to be a future datetime, so the script automatically skips past slots.
- If a file already appears in `published_videos.json`, it will not be scheduled again.
