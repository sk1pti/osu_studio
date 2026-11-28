import pytest
# -*- coding: utf-8 -*-
"""Тестовые данные пишутся во временную папку, а не в проект."""
import os
import tempfile

os.environ.setdefault("OSU_STUDIO_HOME", tempfile.mkdtemp(prefix="osu_studio_test_"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("OSU_STUDIO_NO_AUDIO", "1")
os.environ.setdefault("OSU_STUDIO_NO_SPLASH", "1")


@pytest.fixture(scope="module")
def window():
    """Главное окно программы на время модуля тестов."""
    from PySide6.QtWidgets import QApplication
    from studio_pro.ui.theme import apply_theme
    from studio_pro.ui.app import App
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    win = App()
    win.show()
    yield win
    win.close()


_EXIT_STATUS = [0]


def pytest_sessionfinish(session, exitstatus):
    """Закрываем окна и дожидаемся фоновых задач. Итоговую сводку pytest печатает уже после этого."""
    from PySide6.QtWidgets import QApplication
    from studio_pro.ui.worker import wait_all
    wait_all(10.0)
    _EXIT_STATUS[0] = int(exitstatus)
    app = QApplication.instance()
    if app is not None:
        for w in QApplication.topLevelWidgets():
            w.close()
            w.deleteLater()
        app.processEvents()


def pytest_unconfigure(config):
    """После итоговой сводки выходим с кодом тестов. Падение при выходе интерпретатора (segfault)
    возникает из-за порядка уничтожения объектов Qt в этой среде, не из-за логики программы."""
    import os
    import sys
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(_EXIT_STATUS[0])
