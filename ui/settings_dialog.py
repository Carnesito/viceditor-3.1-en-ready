import os
import json
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
                               QComboBox, QSpinBox, QDialogButtonBox, QMessageBox)


class SettingsDialog(QDialog):
    def __init__(self, current_settings, parent=None):
        super().__init__(parent)
        self.current_settings = current_settings.copy()
        self.setWindowTitle('Settings')

        layout = QVBoxLayout()

        self.vanilla_edit = QLineEdit(self.current_settings.get('vanilla_path', ''))
        layout.addWidget(QLabel('Vanilla Victoria 2 Path:'))
        layout.addWidget(self.vanilla_edit)

        self.lang_combo = QComboBox()
        self.lang_combo.addItems(['English', 'French', 'German', 'Spanish'])
        self.lang_combo.setCurrentText(self.current_settings.get('localisation_lang', 'English'))
        layout.addWidget(QLabel('Localization Language:'))
        layout.addWidget(self.lang_combo)

        self.brush_spin = QSpinBox()
        self.brush_spin.setRange(1, 20)
        self.brush_spin.setValue(self.current_settings.get('brush_size', 1))
        layout.addWidget(QLabel('Brush size for new province:'))
        layout.addWidget(self.brush_spin)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.save_settings)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.setLayout(layout)

    def _is_valid_vanilla_path(self, path):
        """Minimal check for valid vanilla path."""
        if not path or not os.path.exists(path):
            return False
        map_def = os.path.join(path, 'map', 'definition.csv')
        if not os.path.exists(map_def):
            return False
        return True

    def save_settings(self):
        v_path = self.vanilla_edit.text().strip()
        if v_path and not self._is_valid_vanilla_path(v_path):
            QMessageBox.warning(self, 'Invalid Folder', 
                              'The selected Victoria 2 path is not valid.\n'
                              'It must contain map/definition.csv.')
            return

        settings_dir = os.path.expanduser('~/.vic2_editor')
        if not os.path.exists(settings_dir):
            os.makedirs(settings_dir)
        settings_file = os.path.join(settings_dir, 'settings.json')
        settings = {
            'vanilla_path': v_path,
            'localisation_lang': self.lang_combo.currentText(),
            'brush_size': self.brush_spin.value()
        }
        try:
            with open(settings_file, 'w') as f:
                json.dump(settings, f)
            self.current_settings.update(settings)
            self.accept()
        except Exception as e:
            QMessageBox.warning(self, 'Error', f'Could not save settings: {e}')
