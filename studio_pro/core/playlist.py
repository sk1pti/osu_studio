# -*- coding: utf-8 -*-
"""Логика плейлиста без Qt: порядок, переход вперёд и назад, перемешивание."""
import random


class Playlist:
    def __init__(self, tracks=None, shuffle=False, rng=None):
        self.tracks = list(tracks or [])
        self.index = -1
        self.shuffle = shuffle
        self._rng = rng or random.Random()

    def __len__(self):
        return len(self.tracks)

    @property
    def current(self):
        return self.tracks[self.index] if 0 <= self.index < len(self.tracks) else None

    def set_tracks(self, tracks):
        self.tracks = list(tracks)
        self.index = -1

    def random_start(self):
        if not self.tracks:
            return None
        self.index = self._rng.randrange(len(self.tracks))
        return self.current

    def next(self):
        if not self.tracks:
            return None
        if self.shuffle and len(self.tracks) > 1:
            choices = [i for i in range(len(self.tracks)) if i != self.index]
            self.index = self._rng.choice(choices)
        else:
            self.index = (self.index + 1) % len(self.tracks)
        return self.current

    def prev(self):
        if not self.tracks:
            return None
        self.index = (self.index - 1) % len(self.tracks)
        return self.current

    def select(self, index):
        if 0 <= index < len(self.tracks):
            self.index = index
            return self.current
        return None
