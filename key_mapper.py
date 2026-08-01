"""Map MIDI pitches to the custom map's keyboard controls."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class KeyStroke:
    key: str
    modifiers: tuple[str, ...] = ()


class KeyMapper:
    """Map the confirmed Q-to-I octave and its Shift/Space neighbours."""

    def __init__(self, map_file: str | Path):
        data = json.loads(Path(map_file).read_text(encoding="utf-8"))
        self._normal = {int(note): key for note, key in data["normal"].items()}
        # Kept separately so unconfirmed lower-row controls are never guessed,
        # while a later confirmed entry becomes usable by configuration alone.
        self._normal.update({
            int(note): key
            for note, key in data.get("optional_lower_row", {}).get("keys", {}).items()
            if isinstance(key, str) and key
        })
        self._alto_channels = set(data.get("alto_channels", [1]))
        self._octave_down = data.get("octave_down_modifier", "shift")
        self._octave_up = data.get("octave_up_modifier", "space")
        self._alto_modifier = data.get("alto_modifier", "ctrl")
        self._octave_semitones = int(data.get("octave_semitones", 12))

    def map_note(self, note: int, channel: int) -> KeyStroke | None:
        # The map's normal keyboard is C4 (60) through C5 (72).  Shift and
        # Space each select exactly one adjacent octave, so do not silently
        # fold notes farther away into an incorrect pitch.
        key = self._normal.get(note)
        modifiers: list[str] = []
        if key is None:
            key = self._normal.get(note + self._octave_semitones)
            if key is not None:
                modifiers.append(self._octave_down)
        if key is None:
            key = self._normal.get(note - self._octave_semitones)
            if key is not None:
                modifiers.append(self._octave_up)
        if key is None:
            return None
        if channel in self._alto_channels:
            modifiers.append(self._alto_modifier)
        return KeyStroke(key, tuple(modifiers))

    @staticmethod
    def note_name(note: int) -> tuple[str, int]:
        """Return a conventional MIDI note name and octave (C4 is MIDI 60)."""
        names = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
        return names[note % 12], note // 12 - 1
