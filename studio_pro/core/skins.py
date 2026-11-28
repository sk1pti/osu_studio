# -*- coding: utf-8 -*-
"""Локальный каталог скинов osu! (.osk). Архив читается в памяти, на диск ничего не распаковывается.

Каталог хранится в папке данных: skins/ (сами архивы) и skins/index.json (метаданные).
Папка skins/inbox/ — куда можно сбросить новые версии: они подхватываются и обновляют скин с тем же именем.
"""
import hashlib
import json
import re
import shutil
import time
import zipfile
from pathlib import Path

MAX_ARCHIVE = 80 * 1024 * 1024     # больше — не открываем
MAX_IMAGE = 8 * 1024 * 1024        # картинка больше — не показываем


def parse_skin_ini(text):
    """Имя, автор, версия и цвета комбо из skin.ini. Остальное игнорируется."""
    meta = {"name": "", "author": "", "version": "", "colours": {}}
    section = ""
    for raw in text.lstrip("\ufeff").splitlines():
        line = raw.split("//", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip().lower()
            continue
        if ":" not in line:
            continue
        key, value = (x.strip() for x in line.split(":", 1))
        if section == "general":
            if key.lower() == "name":
                meta["name"] = value.strip("# -").strip()
            elif key.lower() == "author":
                meta["author"] = value
            elif key.lower() == "version":
                meta["version"] = value
        elif section == "colours":
            m = re.match(r"^\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})", value)
            if m and all(int(x) <= 255 for x in m.groups()):
                meta["colours"][key] = tuple(int(x) for x in m.groups())
    if not meta["name"]:
        meta["name"] = "Без названия"
    return meta


def version_tuple(v):
    """'2.5' -> (2, 5). Нечисловые части отбрасываются, так что сравнение не падает."""
    parts = [int(p) for p in re.findall(r"\d+", str(v))]
    return tuple(parts) if parts else (0,)


def read_osk(path):
    """Возвращает (метаданные, список имён файлов архива). Бросает ValueError для битого или слишком большого файла."""
    path = Path(path)
    if path.stat().st_size > MAX_ARCHIVE:
        raise ValueError("архив больше 80 МБ — такой скин не открываем")
    try:
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if not n.endswith("/")]
            ini_name = next((n for n in names if n.lower().endswith("skin.ini")), None)
            if ini_name is None:
                raise ValueError("в архиве нет skin.ini: это не скин osu!")
            raw = z.read(ini_name)
    except zipfile.BadZipFile as e:
        raise ValueError("файл не является архивом .osk") from e
    meta = parse_skin_ini(raw.decode("utf-8", errors="replace"))
    meta["files"] = len(names)
    return meta, names


def find_asset(names, base):
    """Лучший файл для картинки base (hitcircle, cursor, ...): без @2x, png перед jpg. None, если нет."""
    candidates = []
    for n in names:
        stem = Path(n).name.lower()
        for ext in (".png", ".jpg", ".jpeg"):
            if stem == base + ext:
                candidates.append((0 if ext == ".png" else 1, n))
            elif stem == f"{base}@2x{ext}":
                candidates.append((2, n))
    if not candidates:
        return None
    return min(candidates)[1]


def load_asset_bytes(path, name):
    """Байты одного файла из архива с ограничением размера. None, если файла нет или он слишком большой."""
    with zipfile.ZipFile(path) as z:
        info = z.getinfo(name)
        if info.file_size > MAX_IMAGE:
            return None
        return z.read(name)


def skin_key(name):
    """Ключ для сравнения одного скина в разных версиях: название без регистра и лишних символов."""
    return re.sub(r"[^0-9a-zа-яё]+", "", str(name).lower())


class SkinLibrary:
    def __init__(self, root):
        self.root = Path(root)
        self.files_dir = self.root / "skins"
        self.inbox = self.files_dir / "inbox"
        self.index_path = self.files_dir / "index.json"
        self.files_dir.mkdir(parents=True, exist_ok=True)
        self.inbox.mkdir(parents=True, exist_ok=True)

    # ── Индекс ──────────────────────────────────────────────────────
    def _load(self):
        if not self.index_path.exists():
            return []
        try:
            return json.loads(self.index_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return []

    def _save(self, entries):
        tmp = self.index_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.index_path)

    def list(self):
        """Скины каталога, по имени."""
        return sorted(self._load(), key=lambda e: e["name"].lower())

    def get(self, skin_id):
        return next((e for e in self._load() if e["id"] == skin_id), None)

    # ── Добавление и обновление ─────────────────────────────────────
    def add(self, path):
        """Добавляет скин или обновляет его. Возвращает (статус, запись): added | updated | same | older."""
        src = Path(path)
        meta, _ = read_osk(src)
        key = skin_key(meta["name"])
        entries = self._load()
        existing = next((e for e in entries if skin_key(e["name"]) == key), None)
        if existing is not None:
            new_v, old_v = version_tuple(meta["version"]), version_tuple(existing["version"])
            if new_v == old_v:
                return "same", existing
            if new_v < old_v:
                return "older", existing
        digest = hashlib.sha256(src.read_bytes()).hexdigest()
        target = self.files_dir / f"{digest[:16]}.osk"
        shutil.copyfile(src, target)
        record = {"id": digest[:16], "name": meta["name"], "author": meta["author"],
                  "version": meta["version"], "file": target.name, "files": meta["files"],
                  "added": int(time.time())}
        entries = [e for e in entries if e is not existing]
        entries.append(record)
        self._save(entries)
        if existing is not None:
            old_file = self.files_dir / existing["file"]
            if old_file.exists() and old_file != target:
                old_file.unlink()
            return "updated", record
        return "added", record

    def scan_inbox(self):
        """Импортирует все .osk из папки входящих. Возвращает список (имя_файла, статус)."""
        out = []
        for f in sorted(self.inbox.glob("*.osk")):
            try:
                status, rec = self.add(f)
                out.append((f.name, status))
            except ValueError as e:
                out.append((f.name, f"ошибка: {e}"))
        return out

    def remove(self, skin_id):
        entries = self._load()
        record = next((e for e in entries if e["id"] == skin_id), None)
        if record is None:
            return False
        self._save([e for e in entries if e["id"] != skin_id])
        f = self.files_dir / record["file"]
        if f.exists():
            f.unlink()
        return True

    def archive_path(self, skin_id):
        rec = self.get(skin_id)
        return self.files_dir / rec["file"] if rec else None


def preview_parts(path, name):
    """Что нужно для превью: байты картинок (или None) и цвета комбо. Ничего не распаковывает на диск."""
    meta, names = read_osk(path)
    parts = {}
    for key, base in (("background", "menu-background"), ("hitcircle", "hitcircle"),
                      ("overlay", "hitcircleoverlay"), ("cursor", "cursor")):
        asset = find_asset(names, base)
        parts[key] = load_asset_bytes(path, asset) if asset else None
    combos = [v for k, v in sorted(meta["colours"].items()) if k.lower().startswith("combo")]
    parts["combo"] = combos
    parts["meta"] = meta
    return parts
