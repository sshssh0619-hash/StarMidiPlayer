"""Threaded real-time scheduler for tempo-aware MIDI note events."""
from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Callable

from key_mapper import KeyMapper, KeyStroke
from keyboard_sender import KeyboardSender
from midi_parser import MidiNoteEvent, MidiParser


class MidiPlayer:
    def __init__(self, mapper: KeyMapper, sender: KeyboardSender,
                 on_status: Callable[[str], None], on_log: Callable[[str], None]):
        self._mapper, self._sender = mapper, sender
        self._on_status, self._on_log = on_status, on_log
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def playing(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def play(self, path: str | Path, speed: float, send_keys: bool) -> None:
        self.stop()
        events = MidiParser().parse(path)  # Timing is already tempo-map aware.
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, args=(events, speed, send_keys), daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread is not threading.current_thread():
            # Event.wait below wakes immediately, so a full join prevents an old
            # playback thread from releasing keys during a new playback session.
            self._thread.join()
        self._thread = None

    @staticmethod
    def _description(event: MidiNoteEvent, stroke: KeyStroke | None) -> str:
        name, octave = KeyMapper.note_name(event.note)
        modifiers = "+".join(mod.upper() for mod in stroke.modifiers) if stroke else "-"
        key = stroke.key.upper() if stroke else "UNMAPPED"
        return f"MIDI {event.note} ({name}{octave}), ch {event.channel + 1}: {modifiers} {key}"

    def _run(self, events: list[MidiNoteEvent], speed: float, send_keys: bool) -> None:
        active: dict[tuple[int, int], list[KeyStroke]] = {}
        held: dict[KeyStroke, int] = {}
        mode = "Send keys" if send_keys else "Simulation"
        try:
            if send_keys and not self._sender.activate_target():
                self._on_status("Could not activate the selected window.")
                return
            self._on_log(f"--- {mode} started ({speed:.2f}x) ---")
            started = time.perf_counter()
            for event in events:
                deadline = started + event.time_seconds / speed
                if self._stop.wait(max(0.0, deadline - time.perf_counter())):
                    self._on_log("--- Playback stopped ---")
                    return
                stroke = self._mapper.map_note(event.note, event.channel)
                if stroke is None:
                    if event.is_note_on:
                        self._on_log("SKIP " + self._description(event, None))
                    continue
                identity = (event.channel, event.note)
                if event.is_note_on:
                    if held.get(stroke, 0) == 0:
                        self._on_log("KEY DOWN " + self._description(event, stroke))
                        if send_keys:
                            # The map detects the key edge.  SendInput emits a
                            # complete modifier-down, note-down/up, modifier-up
                            # sequence so Windows never receives a stuck key.
                            self._sender.send_stroke(stroke)
                        self._on_log("KEY UP   " + self._description(event, stroke) + " (tap)")
                    else:
                        self._on_log("HOLD +1 " + self._description(event, stroke))
                    held[stroke] = held.get(stroke, 0) + 1
                    active.setdefault(identity, []).append(stroke)
                elif active.get(identity):
                    released = active[identity].pop(0)
                    held[released] -= 1
                    if held[released] == 0:
                        self._on_log("NOTE OFF  " + self._description(event, released))
                        del held[released]
                    else:
                        self._on_log("HOLD -1 " + self._description(event, released))
            self._on_status("Finished")
            self._on_log("--- Playback finished ---")
        except Exception as exc:
            self._on_status(f"Playback error: {exc}")
            self._on_log(f"ERROR: {exc}")
        finally:
            for stroke in list(held):
                self._on_log(f"NOTE OFF  cleanup: {'+'.join(stroke.modifiers + (stroke.key,)).upper()}")
