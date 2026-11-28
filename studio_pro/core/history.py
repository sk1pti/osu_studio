# -*- coding: utf-8 -*-
"""Стек отмены и повтора. Хранит снимки состояния; страница сама решает, что в снимке.

Логика простая: перед изменением записываем текущее состояние (record). Отмена возвращает прошлое
и кладёт текущее в повтор. Новое изменение очищает повтор, как в обычных редакторах.
"""


class History:
    def __init__(self, limit=100):
        self._undo = []
        self._redo = []
        self.limit = limit

    def record(self, state):
        """Запоминает состояние перед изменением. Новое изменение обрывает ветку повтора."""
        self._undo.append(state)
        if len(self._undo) > self.limit:
            del self._undo[0]
        self._redo.clear()

    def can_undo(self):
        return bool(self._undo)

    def can_redo(self):
        return bool(self._redo)

    def undo(self, current):
        """Возвращает предыдущее состояние или None. Текущее уходит в повтор."""
        if not self._undo:
            return None
        self._redo.append(current)
        return self._undo.pop()

    def redo(self, current):
        """Возвращает состояние после отмены или None. Текущее уходит обратно в отмену."""
        if not self._redo:
            return None
        self._undo.append(current)
        return self._redo.pop()

    def clear(self):
        self._undo.clear()
        self._redo.clear()
