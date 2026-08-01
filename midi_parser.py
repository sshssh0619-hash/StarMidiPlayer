"""Standard MIDI parsing with tempo-map aware event timing."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import mido


@dataclass(frozen=True, order=True)
class MidiNoteEvent:
    time_seconds: float
    note: int
    velocity: int
    channel: int
    is_note_on: bool


class MidiParser:
    """Turns every track in a Type 0 or Type 1 MIDI file into one timed stream."""

    DEFAULT_TEMPO = 500_000  # microseconds per beat (120 BPM)

    def parse(self, path: str | Path) -> list[MidiNoteEvent]:
        midi = mido.MidiFile(path)
        if midi.type == 2:
            raise ValueError("Type 2 MIDI files contain independent sequences and are not supported.")

        absolute_ticks: list[tuple[int, int, mido.Message | mido.MetaMessage]] = []
        for track_index, track in enumerate(midi.tracks):
            tick = 0
            for message in track:
                tick += message.time
                absolute_ticks.append((tick, track_index, message))
        # Meta tempo messages must take effect before musical events at the same tick.
        absolute_ticks.sort(key=lambda item: (item[0], 0 if item[2].type == "set_tempo" else 1, item[1]))

        tempo = self.DEFAULT_TEMPO
        last_tick = 0
        now = 0.0
        result: list[MidiNoteEvent] = []
        for tick, _, message in absolute_ticks:
            now += mido.tick2second(tick - last_tick, midi.ticks_per_beat, tempo)
            last_tick = tick
            if message.type == "set_tempo":
                tempo = message.tempo
            elif message.type in ("note_on", "note_off"):
                is_on = message.type == "note_on" and message.velocity > 0
                result.append(MidiNoteEvent(now, message.note, message.velocity, message.channel, is_on))
        return result
