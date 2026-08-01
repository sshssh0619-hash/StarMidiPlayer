# StarMidiPlayer

Windows 11 MIDI player for the StarCraft: Brood War map **스타합주실 v1.3.3**.

## Use

1. Run `StarMidiPlayer.exe` (or `py gui.py` during development).
2. Open a `.mid` file, choose the StarCraft window, then press Play.
3. Keep the game running normally; the app brings the chosen window to the foreground just before playback.

## Safe testing

Simulation mode is on by default and never sends Windows key input. Click **Test Keyboard** after loading a MIDI file to inspect every distinct played note: MIDI number, note name, octave, mapped key, modifiers, and channel. Unmapped notes are highlighted red. The **Live Log** tab records every logical key-down/key-up event, skipped note, overlap hold count, and cleanup action. Enable **Send keys to StarCraft** only when ready to control the selected game window.

The parser merges all MIDI tracks, honors every `set_tempo` event, schedules simultaneous notes together, and holds/releases overlapping notes independently. Its speed control scales the final event schedule.

## Map layout

The confirmed normal octave is MIDI C4–C5: `Q 2 W 3 E R 5 T 6 Y 7 U I` maps chromatically from C through the next C. MIDI C3–B3 uses the same keys with `Shift`; MIDI C#5–C6 uses `Space`. Notes outside those three playable octaves are ignored instead of being transposed incorrectly. MIDI channel 2 (zero-based channel 1) enables Alto mode with `Ctrl`; change `alto_channels` in `keymap.json` if a different channel should be Alto. The lower-row keys remain explicitly unassigned in that file because their map behaviour is unconfirmed.

## Build the EXE

Install Python 3.11+ with the `py` launcher, then double-click `build_exe.bat`. The single-file executable is generated at `dist\StarMidiPlayer.exe`. PyInstaller embeds the provisional `keymap.json` inside the executable.

## Note about StarCraft input

Windows only delivers `SendInput` keystrokes to the foreground game window. If the game runs as administrator, launch StarMidiPlayer as administrator too, otherwise Windows blocks the input due to privilege isolation.
