"""PySide6 application entry point with safe MIDI mapping diagnostics."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication, QAbstractItemView, QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout,
    QHeaderView, QLabel, QMainWindow, QPlainTextEdit, QPushButton, QSlider,
    QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from key_mapper import KeyMapper
from keyboard_sender import KeyboardSender, list_windows
from midi_parser import MidiParser
from player import MidiPlayer


class PlaybackBridge(QObject):
    status_changed = Signal(str)
    log_added = Signal(str)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("StarMidiPlayer")
        self.setMinimumSize(760, 580)
        root = Path(__file__).resolve().parent
        self.mapper = KeyMapper(root / "keymap.json")
        self.sender = KeyboardSender()
        self.bridge = PlaybackBridge()
        self.player = MidiPlayer(self.mapper, self.sender, self.bridge.status_changed.emit, self.bridge.log_added.emit)
        self.path: str | None = None

        self.open_button = QPushButton("Open MIDI...")
        self.test_button = QPushButton("Test Keyboard")
        self.play_button = QPushButton("Play")
        self.stop_button = QPushButton("Stop")
        self.window_list = QComboBox()
        self.refresh_button = QPushButton("Refresh")
        self.send_keys = QCheckBox("Send keys to StarCraft")
        self.simulation = QCheckBox("Simulation mode (do not send keys)")
        self.simulation.setChecked(True)
        self.speed = QSlider(Qt.Horizontal)
        self.speed.setRange(25, 200)
        self.speed.setValue(100)
        self.speed_label = QLabel("1.00x")
        self.status = QLabel("Choose a MIDI file. Simulation mode is enabled.")
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.clear_log_button = QPushButton("Clear Log")
        self.mapping_table = QTableWidget(0, 7)
        self.mapping_table.setHorizontalHeaderLabels(
            ["MIDI", "Note", "Octave", "Channel", "Mapped key", "Modifiers", "Status"]
        )
        self.mapping_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.mapping_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        form = QFormLayout()
        form.addRow("MIDI file", self.open_button)
        target_row = QHBoxLayout(); target_row.addWidget(self.window_list); target_row.addWidget(self.refresh_button)
        form.addRow("Target window", target_row)
        mode_row = QHBoxLayout(); mode_row.addWidget(self.send_keys); mode_row.addWidget(self.simulation)
        form.addRow("Output mode", mode_row)
        speed_row = QHBoxLayout(); speed_row.addWidget(self.speed); speed_row.addWidget(self.speed_label)
        form.addRow("Playback speed", speed_row)

        controls = QHBoxLayout()
        controls.addWidget(self.test_button); controls.addStretch(); controls.addWidget(self.play_button); controls.addWidget(self.stop_button)
        log_page = QWidget(); log_layout = QVBoxLayout(log_page)
        log_actions = QHBoxLayout(); log_actions.addWidget(self.clear_log_button); log_actions.addStretch()
        log_layout.addLayout(log_actions); log_layout.addWidget(self.log)
        test_page = QWidget(); test_layout = QVBoxLayout(test_page); test_layout.addWidget(self.mapping_table)
        self.tabs = QTabWidget(); self.tabs.addTab(log_page, "Live Log"); self.tabs.addTab(test_page, "Test Keyboard")
        layout = QVBoxLayout(); layout.addLayout(form); layout.addLayout(controls); layout.addWidget(self.status); layout.addWidget(self.tabs)
        container = QWidget(); container.setLayout(layout); self.setCentralWidget(container)

        self.open_button.clicked.connect(self.choose_file)
        self.test_button.clicked.connect(self.show_keyboard_test)
        self.play_button.clicked.connect(self.play)
        self.stop_button.clicked.connect(self.stop)
        self.refresh_button.clicked.connect(self.refresh_windows)
        self.clear_log_button.clicked.connect(self.log.clear)
        self.send_keys.toggled.connect(self._send_keys_toggled)
        self.simulation.toggled.connect(self._simulation_toggled)
        self.speed.valueChanged.connect(lambda value: self.speed_label.setText(f"{value / 100:.2f}x"))
        self.bridge.status_changed.connect(self.status.setText)
        self.bridge.log_added.connect(self.append_log)
        self.refresh_windows()

    def _send_keys_toggled(self, checked: bool) -> None:
        if checked:
            self.simulation.setChecked(False)
        elif not self.simulation.isChecked():
            self.simulation.setChecked(True)

    def _simulation_toggled(self, checked: bool) -> None:
        if checked:
            self.send_keys.setChecked(False)
        elif not self.send_keys.isChecked():
            self.send_keys.setChecked(True)

    def append_log(self, line: str) -> None:
        self.log.appendPlainText(line)
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())

    def choose_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open MIDI", "", "MIDI files (*.mid *.midi)")
        if path:
            self.path = path
            self.status.setText(f"Loaded: {Path(path).name}")

    def refresh_windows(self) -> None:
        self.window_list.clear()
        for window in list_windows():
            self.window_list.addItem(window.title, window.handle)

    def show_keyboard_test(self) -> None:
        if not self.path:
            self.status.setText("Open a MIDI file first.")
            return
        try:
            events = MidiParser().parse(self.path)
        except Exception as exc:
            self.status.setText(f"Unable to open MIDI: {exc}")
            return
        notes = sorted({(event.note, event.channel) for event in events if event.is_note_on})
        self.mapping_table.setRowCount(len(notes))
        for row, (note, channel) in enumerate(notes):
            name, octave = self.mapper.note_name(note)
            stroke = self.mapper.map_note(note, channel)
            values = [str(note), name, str(octave), str(channel + 1),
                      stroke.key.upper() if stroke else "-",
                      "+".join(mod.upper() for mod in stroke.modifiers) if stroke else "-",
                      "Mapped" if stroke else "UNMAPPED"]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if stroke is None:
                    item.setBackground(QColor("#8b1e1e"))
                    item.setForeground(QColor("white"))
                self.mapping_table.setItem(row, column, item)
        self.tabs.setCurrentIndex(1)
        unmapped = sum(self.mapper.map_note(note, channel) is None for note, channel in notes)
        self.status.setText(f"Keyboard test: {len(notes)} notes, {unmapped} unmapped.")

    def play(self) -> None:
        if not self.path:
            self.status.setText("Open a MIDI file first.")
            return
        should_send = self.send_keys.isChecked()
        if should_send:
            hwnd = self.window_list.currentData()
            if not hwnd:
                self.status.setText("Select the StarCraft window first.")
                return
            self.sender.set_target(hwnd)
        try:
            self.player.play(self.path, self.speed.value() / 100, should_send)
            self.tabs.setCurrentIndex(0)
            self.status.setText("Playing..." if should_send else "Simulating...")
        except Exception as exc:
            self.status.setText(f"Unable to start playback: {exc}")

    def stop(self) -> None:
        self.player.stop()
        self.status.setText("Stopped")

    def closeEvent(self, event) -> None:
        self.player.stop()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
