import os
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QListWidget,
                               QPushButton, QLabel, QComboBox, QMessageBox, QInputDialog, QListWidgetItem)
from core.models import Region
from core.writer import ClausewitzWriter


class StateManagerDialog(QDialog):
    def __init__(self, mod_data, mod_path, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Manejar Estados (Regiones)')
        self.resize(800, 600)
        
        self.mod_data = mod_data
        self.mod_path = mod_path
        
        # UI Elements
        self.lst_states = QListWidget()
        self.lst_state_provs = QListWidget()
        self.lst_state_provs.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.lst_orphan_provs = QListWidget()
        self.lst_orphan_provs.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)

        self.btn_add_state = QPushButton('New State')
        self.btn_del_state = QPushButton('Delete State')
        self.btn_remove_prov = QPushButton('Remove from State')
        self.btn_add_prov = QPushButton('Assign to State')
        
        self.btn_save = QPushButton('Save and Apply Changes')

        self._build_ui()
        self._load_data()

    def _build_ui(self):
        main_layout = QVBoxLayout()
        cols_layout = QHBoxLayout()

        # Columna 1: Estados
        col1 = QVBoxLayout()
        col1.addWidget(QLabel('<b>1. Estados (Regiones)</b>'))
        col1.addWidget(self.lst_states)
        c1_btns = QHBoxLayout()
        c1_btns.addWidget(self.btn_add_state)
        c1_btns.addWidget(self.btn_del_state)
        col1.addLayout(c1_btns)

        # Columna 2: Provincias del Estado
        col2 = QVBoxLayout()
        col2.addWidget(QLabel('<b>2. Provincias Asignadas</b>'))
        col2.addWidget(self.lst_state_provs)
        col2.addWidget(self.btn_remove_prov)

        # Column 3: Orphan Provinces
        col3 = QVBoxLayout()
        col3.addWidget(QLabel('<b>3. Provincias Sin Asignar (Terrestres)</b>'))
        col3.addWidget(self.lst_orphan_provs)
        col3.addWidget(self.btn_add_prov)

        cols_layout.addLayout(col1)
        cols_layout.addLayout(col2)
        cols_layout.addLayout(col3)

        main_layout.addLayout(cols_layout)
        
        # Save Button area
        bottom = QHBoxLayout()
        bottom.addStretch()
        bottom.addWidget(self.btn_save)
        main_layout.addLayout(bottom)

        self.setLayout(main_layout)

        # Connect signals
        self.lst_states.currentRowChanged.connect(self._on_state_selected)
        self.btn_add_state.clicked.connect(self.on_add_state)
        self.btn_del_state.clicked.connect(self.on_del_state)
        self.btn_remove_prov.clicked.connect(self.on_remove_province)
        self.btn_add_prov.clicked.connect(self.on_add_province)
        self.btn_save.clicked.connect(self.on_save)

    def _get_orphan_provinces(self):
        # Provinces assigned to any region
        assigned_pids = set()
        for r in self.mod_data.regions:
            assigned_pids.update(r.provinces)
            
        all_pids = set(self.mod_data.provinces.keys())
        sea_pids = self.mod_data.sea_province_ids
        
        # Orphans = All - Assigned - Sea
        return all_pids - assigned_pids - sea_pids

    def _load_data(self):
        self._refresh_states_list()
        self._refresh_orphans_list()

    def _refresh_states_list(self, select_idx=0):
        self.lst_states.clear()
        for r in self.mod_data.regions:
            self.lst_states.addItem(r.name)
        if self.lst_states.count() > 0:
            if select_idx >= self.lst_states.count():
                select_idx = self.lst_states.count() - 1
            self.lst_states.setCurrentRow(select_idx)
        else:
            self.lst_state_provs.clear()

    def _on_state_selected(self, idx):
        self.lst_state_provs.clear()
        if idx < 0 or idx >= len(self.mod_data.regions):
            return
        
        region = self.mod_data.regions[idx]
        for pid in region.provinces:
            prov = self.mod_data.provinces.get(pid)
            name = prov.name if prov else "Unknown"
            item = QListWidgetItem(f"{pid} - {name}")
            item.setData(100, pid)  # Guarda el ID
            self.lst_state_provs.addItem(item)

    def _refresh_orphans_list(self):
        self.lst_orphan_provs.clear()
        orphans = sorted(list(self._get_orphan_provinces()))
        for pid in orphans:
            prov = self.mod_data.provinces.get(pid)
            name = prov.name if prov else "Unknown"
            item = QListWidgetItem(f"{pid} - {name}")
            item.setData(100, pid)
            self.lst_orphan_provs.addItem(item)

    def on_add_state(self):
        name, ok = QInputDialog.getText(self, 'New State', 'State identifier (e.g. USA_99):')
        if ok and name.strip():
            name = name.strip()
            if any(r.name == name for r in self.mod_data.regions):
                QMessageBox.warning(self, 'Error', 'This state already exists.')
                return
            self.mod_data.regions.append(Region(name=name))
            self._refresh_states_list(len(self.mod_data.regions) - 1)

    def on_del_state(self):
        idx = self.lst_states.currentRow()
        if idx < 0:
            return
        state_name = self.mod_data.regions[idx].name
        
        reply = QMessageBox.question(self, 'Delete State', f'Are you sure you want to delete state {state_name}?\nIts provinces will become orphans.', QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            # Delete the region
            del self.mod_data.regions[idx]
            self._refresh_states_list(idx - 1 if idx > 0 else 0)
            self._refresh_orphans_list()

    def on_remove_province(self):
        # Remove selected province from current state and make it an orphan
        state_idx = self.lst_states.currentRow()
        if state_idx < 0:
            return
            
        region = self.mod_data.regions[state_idx]
        selected_items = self.lst_state_provs.selectedItems()
        
        if not selected_items:
            return
            
        for item in selected_items:
            pid = item.data(100)
            if pid in region.provinces:
                region.provinces.remove(pid)
                
        # Refresh lists
        self._on_state_selected(state_idx)
        self._refresh_orphans_list()

    def on_add_province(self):
        
        if not selected_items:
            return
            
        for item in selected_items:
            pid = item.data(100)
            if pid not in region.provinces:
                region.provinces.append(pid)
                
        # Refrescar listas
        self._on_state_selected(state_idx)
        self._refresh_orphans_list()

    def on_save(self):
        # 1. Update prov.region parameter for all provinces in mod_data to match our lists
        for prov in self.mod_data.provinces.values():
            prov.region = ""
            
        for region in self.mod_data.regions:
            for pid in region.provinces:
                if pid in self.mod_data.provinces:
                    self.mod_data.provinces[pid].region = region.name
                    
        # 2. Guardar archivo map/region.txt
        writer = ClausewitzWriter()
        try:
            writer.save_regions(self.mod_data.regions, self.mod_path)
            QMessageBox.information(self, 'Saved', 'States were saved and synchronized successfully.')
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, 'Error', f'Ha ocurrido un problema al guardar:\n{e}')
