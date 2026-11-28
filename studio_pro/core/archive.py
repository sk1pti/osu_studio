# -*- coding: utf-8 -*-
"""Единая обработка .osz: читаем архив, преобразуем каждый .osu, остальное копируем как есть."""
import zipfile


def decode_osu_bytes(raw: bytes) -> str:
    """Декодирует .osu: UTF-8 с BOM, затем cp1251/cp1252 (старые карты), затем с заменой."""
    for enc in ("utf-8-sig", "cp1251", "cp1252"):
        try:
            return raw.decode(enc).replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


def map_osz(src, dest, transform):
    """Переписывает архив src в dest.

    transform(name, text) -> (new_name, new_text, info)
      * name — имя .osu внутри архива;
      * new_name — имя в результате (можно сохранить прежним);
      * info — произвольные данные, которые функция вернёт вызывающему (например, статистику).
    Возвращает список info для всех .osu в порядке архива.
    Файлы, не являющиеся .osu, копируются без изменений.
    """
    infos = []
    with zipfile.ZipFile(src, "r") as zin, zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            raw = zin.read(item.filename)
            if item.filename.lower().endswith(".osu"):
                text = decode_osu_bytes(raw)
                new_name, new_text, info = transform(item.filename, text)
                zout.writestr(new_name, new_text.replace("\n", "\r\n").encode("utf-8"))
                infos.append(info)
            else:
                zout.writestr(item, raw)
    return infos


def list_osu_names(src):
    with zipfile.ZipFile(src, "r") as z:
        return [n for n in z.namelist() if n.lower().endswith(".osu")]
