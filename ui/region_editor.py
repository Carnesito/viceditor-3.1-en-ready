import os
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QListWidget,
                               QPushButton, QLabel, QComboBox, QMessageBox, QInputDialog, QDialogButtonBox)
from core.models import Region


class RegionEditorDialog(QDialog):
    def __init__(self, mod_data, mod_path, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Manage Regions')
        self.resize(600, 400)
        
        self.mod_data = mod_data
        self.mod_path = mod_path

        layout = QHBoxLayout()
        
        # Left: List of regions
        left = QVBoxLayout()
        left.addWidget(QLabel('Regions'))
        self.list_regions = QListWidget()
        left.addWidget(self.list_regions)
        
        self.btn_add = QPushButton('New Region')
        left.addWidget(self.btn_add)
        
        layout.addLayout(left, 1)
        
        # Right: List of provinces in region
        right = QVBoxLayout()
        right.addWidget(QLabel('Region Provinces'))
        self.list_provs = QListWidget()
        right.addWidget(self.list_provs)
        
        layout.addLayout(right, 1)
        
        # Bottom buttons
        main_v = QVBoxLayout()
        main_v.addLayout(layout)
        
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.on_save)
        buttons.rejected.connect(self.reject)
        main_v.addWidget(buttons)
        
        self.setLayout(main_v)
        
        self._load_regions()
        self.list_regions.currentRowChanged.connect(self._on_region_changed)
        self.btn_add.clicked.connect(self.on_add_region)

    def _load_regions(self):
        self.list_regions.clear()
        for r in self.mod_data.regions:
            self.list_regions.addItem(r.name)

    def _on_region_changed(self, idx):
        self.list_provs.clear()
        if idx < 0: return
        region = self.mod_data.regions[idx]
        for pid in region.provinces:
            prov = self.mod_data.provinces.get(pid)
            self.list_provs.addItem(f"{pid} - {prov.name if prov else 'Unknown'}")

    def on_add_region(self):
        name, ok = QInputDialog.getText(self, 'New Region', 'Region name:')
        if ok and name.strip():
            name = name.strip()
            if any(r.name == name for r in self.mod_data.regions):
                QMessageBox.warning(self, 'Error', 'The region already exists')
                return
            self.mod_data.regions.append(Region(name=name, provinces=[]))
            self._load_regions()

    def on_save(self):
        # We assume regions are already updated in mod_data manually or through province panel
        # This dialog just shows them for now, but if we had a move button it would be here
        self.accept()
