"""Preferences and text export shared by the demo and the dashboard."""
from pathlib import Path

from PySide6.QtCore import QSaveFile, QIODevice
from PySide6.QtWidgets import QApplication, QFileDialog, QMainWindow

from .dialogs import preferences


class BaseWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.build_layout()
        selected_theme, self.authorization_seconds = preferences.load()
        self.apply_theme(selected_theme == 'dark')

    def build_layout(self):
        raise NotImplementedError

    def apply_theme(self, dark):
        raise NotImplementedError

    def apply_settings(self, selected_theme, seconds):
        if hasattr(self, 'runner') and seconds != self.authorization_seconds:
            self.runner.end_session()
        self.authorization_seconds = seconds
        self.apply_theme(selected_theme == 'dark')

    def open_settings(self):
        dialog = preferences.SettingsDialog(self, 'dark' if self.is_dark else 'light',
                                            self.authorization_seconds, self.apply_settings)
        dialog.exec()
        dialog.deleteLater()

    @staticmethod
    def export_message(target, message, duration):
        if hasattr(target, 'notice'):
            target.notice.setText(message)
        else:
            target.statusBar().showMessage(message, duration)

    def copy_text(self, text, target):
        QApplication.clipboard().setText(text)
        self.export_message(target, "Displayed details copied", 3500)

    def export_detail_text(self, text, window):
        path, _ = QFileDialog.getSaveFileName(window, "Save displayed details", "t7-details.txt", "Text files (*.txt)")
        if not path:
            return
        if Path(path).suffix.lower() != ".txt":
            self.export_message(window, "Choose a .txt file for the details export.", 6000)
            return
        output = QSaveFile(path)
        data = text.encode("utf-8")
        if not output.open(QIODevice.OpenModeFlag.WriteOnly):
            self.export_message(window, "Unable to open export destination", 6000)
            return
        if output.write(data) != len(data):
            output.cancelWriting()
            self.export_message(window, "Unable to write details; export cancelled", 6000)
            return
        if not output.commit():
            self.export_message(window, "Unable to save details", 6000)
            return
        self.export_message(window, "Displayed details saved", 3500)
