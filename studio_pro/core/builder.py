# -*- coding: utf-8 -*-
import os, zipfile
from pathlib import Path
from .io import read_text, safe_name, set_val, set_background, get_val

METADATA_KEYS = ("Title", "TitleUnicode", "Artist", "ArtistUnicode", "Creator", "Source", "Tags")


def clean_metadata(meta):
    """Очищает значения: убирает переводы строк и пробелы по краям. Пустые поля не попадают в карту."""
    out = {}
    for key in METADATA_KEYS:
        value = " ".join(str((meta or {}).get(key, "") or "").split())
        if value:
            out[key] = value
    return out


def apply_metadata(text, meta):
    """Пишет поля метаданных в [Metadata]. Пустые поля не трогает: остаётся как было."""
    for key, value in clean_metadata(meta).items():
        text = set_val(text, key, value, "Metadata")
    return text


def build_osz(files, audio, bg, name, auto, dp, lad, out_dir, meta=None, versions=None):
    if not files or not Path(audio).is_file(): raise ValueError("Нет файлов или аудио")
    name = safe_name(name)
    if auto and len(files) not in lad:
        raise ValueError("Авто-лестница поддерживает от 1 до %d дифов, а выбрано %d. "
                         "Отключи авто-лестницу или уменьши количество." % (max(lad), len(files)))
    names = lad.get(len(files)) if auto else None
    if versions:
        versions = [str(v).strip() for v in versions if str(v).strip()]
        if versions and len(versions) != len(files):
            raise ValueError("Названий дифов %d, а файлов %d: должно совпадать" % (len(versions), len(files)))
        names = versions or names
    os.makedirs(out_dir, exist_ok=True)   # папку могли удалить после запуска программы
    out_path = Path(out_dir) / (name + ".osz")
    used = set()
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(audio, os.path.basename(audio))
        if bg and Path(bg).is_file(): z.write(bg, os.path.basename(bg))
        for i, p in enumerate(files):
            t = read_text(p); t = set_val(t, "AudioFilename", os.path.basename(audio), "General", " ")
            if bg: t = set_background(t, os.path.basename(bg))
            t = apply_metadata(t, meta)
            if names:
                ver = names[i]
                if ver in dp:   # параметры сложности — только для названий из лестницы
                    cs, ar, od, hp = dp[ver]
                    t = set_val(t, "CircleSize", cs, "Difficulty"); t = set_val(t, "ApproachRate", ar, "Difficulty")
                    t = set_val(t, "OverallDifficulty", od, "Difficulty"); t = set_val(t, "HPDrainRate", hp, "Difficulty")
                t = set_val(t, "Version", ver, "Metadata")
            ver = get_val(t, "Version") or "Diff%d" % (i + 1)
            if ver in used: ver = "%s %d" % (ver, i + 1); t = set_val(t, "Version", ver, "Metadata")
            used.add(ver)
            z.writestr(safe_name("%s - %s (%s) [%s].osu" % (get_val(t, "Artist"), get_val(t, "Title"), get_val(t, "Creator"), ver)), t.replace("\n", "\r\n").encode("utf-8"))
    return out_path

def extract_reference(osz_path, dest_dir, selected_name=None):
    with zipfile.ZipFile(osz_path) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".osu")]
        if not names:
            raise ValueError("В архиве нет .osu файлов")
        pick = selected_name or names[0]
        if pick not in names:
            raise ValueError("Файл не найден в архиве: %s" % pick)
        data = z.read(pick)
    dest = Path(dest_dir) / safe_name(os.path.basename(pick))
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return dest, names
