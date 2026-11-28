# -*- coding: utf-8 -*-
import math

import pytest

from studio_pro.core.publish_check import checklist_to_report_items, publish_checklist
from studio_pro.core.report import combined_markdown


def _map(n=40, title="T", tags="a b", audio="audio.mp3"):
    lines, t = [], 1000
    for i in range(n):
        x = int(256 + 150 * math.cos(i * 0.4))
        y = int(192 + 110 * math.sin(i * 0.4))
        lines.append(f"{x},{y},{t},1,0,0:0:0:0:")
        t += 180
    return ("osu file format v14\n\n[General]\nAudioFilename: " + audio + "\nMode: 0\n\n"
            f"[Metadata]\nTitle:{title}\nArtist:A\nCreator:C\nVersion:V\nTags:{tags}\n\n"
            "[Difficulty]\nCircleSize:4\nApproachRate:9\nOverallDifficulty:8\nHPDrainRate:5\nSliderMultiplier:1.4\n\n"
            "[TimingPoints]\n0,500,4,2,1,60,1,0\n\n[HitObjects]\n" + "\n".join(lines) + "\n")


def _by_title(items, prefix):
    return next(i for i in items if i["title"].startswith(prefix))


def test_complete_map_passes_publish_checks():
    items = publish_checklist(_map(), audio_exists=True)
    assert _by_title(items, "Указан аудиофайл")["ok"] is True
    assert _by_title(items, "Заполнены теги")["ok"] is True
    assert _by_title(items, "Хитсаунды")["ok"] is None   # ручная проверка


def test_missing_audio_and_tags_fail():
    items = publish_checklist(_map(tags=""), audio_exists=False)
    assert _by_title(items, "Указан аудиофайл")["ok"] is False
    assert _by_title(items, "Заполнены теги")["ok"] is False


def test_short_map_fails_length_rule():
    items = publish_checklist(_map(n=5), audio_exists=True)
    assert _by_title(items, "Длительность")["ok"] is False


def test_report_items_map_to_levels():
    items = [{"title": "А", "ok": True, "detail": ""}, {"title": "Б", "ok": False, "detail": "x"},
             {"title": "В", "ok": None, "detail": ""}]
    levels = [lvl for lvl, _ in checklist_to_report_items(items)]
    assert levels == ["ok", "err", "manual"]


def test_combined_report_has_every_section():
    md = combined_markdown("Полный отчёт", [("Линтер", [("err", "плохо")]), ("Правила", [])], source="a.osu")
    assert "## Линтер" in md and "## Правила" in md
    assert "Замечаний нет" in md and "❌ | плохо" in md


@pytest.fixture(scope="module")
def window():
    from PySide6.QtWidgets import QApplication
    from studio_pro.ui.theme import apply_theme
    from studio_pro.ui.app import App
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    win = App()
    win.show()
    yield win
    win.close()


def test_timeline_steps_clamp_to_range(window):
    window.switch_page("humanize")
    tl = window.pages["humanize"].timeline
    tl.set_range(0, 1000)
    tl.set_value(500)
    window._timeline_step(100)
    assert tl.value() == 600
    window._timeline_step(10_000)
    assert tl.value() == 1000
    window._timeline_edge(end=False)
    assert tl.value() == 0


def test_timeline_keys_ignored_on_pages_without_timeline(window):
    window.switch_page("lint")
    window._timeline_step(100)   # не падает
    assert window._timeline() is None


def test_full_report_file_has_all_sections(window, tmp_path):
    import glob, os
    from studio_pro import config
    audio = tmp_path / "audio.mp3"
    audio.write_bytes(b"ID3")
    osu = tmp_path / "m.osu"
    osu.write_text(_map(), encoding="utf-8")
    window.switch_page("lint")
    page = window.pages["lint"]
    page.l_path.setText(str(osu))
    page.export_full()
    files = glob.glob(os.path.join(config.D_WIP, "m_full_report.md"))
    assert files, "полный отчёт должен быть сохранён"
    body = open(files[0], encoding="utf-8").read()
    for heading in ("## Файл и валидность", "## Рейт-правила", "## Чек-лист перед публикацией"):
        assert heading in body
