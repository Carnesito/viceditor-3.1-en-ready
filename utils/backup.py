import shutil
from datetime import datetime
from pathlib import Path


def backup_files(files: list[str], mod_path: str) -> str:
    timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    backup_dir = Path(mod_path) / '_editor_backups' / timestamp
    backup_dir.mkdir(parents=True, exist_ok=True)

    for filepath in files:
        src = Path(filepath)
        if src.exists():
            try:
                rel = src.relative_to(mod_path)
            except ValueError:
                rel = src.name
            dst = backup_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    return str(backup_dir)
