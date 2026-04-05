import os
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QGroupBox, QFormLayout, 
                               QPushButton, QLabel, QComboBox, QMessageBox, QInputDialog, QListWidgetItem, QSpinBox, QLineEdit)
from core.models import Pop
from core.writer import ClausewitzWriter

class PopManagerDialog(QDialog):
    POP_TYPES = ['aristocrats', 'artisans', 'bureaucrats', 'capitalists', 'clergymen', 'clerks', 'craftsmen', 
                 'farmers', 'labourers', 'officers', 'slaves', 'soldiers']

    def __init__(self, mod_data, mod_path, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Manage Population (POPs)')
        self.resize(900, 600)
        
        self.mod_data = mod_data
        self.mod_path = mod_path
        self.current_prov_id = None
        self.current_pop_idx = -1
        
        self._build_ui()
        self._load_data()

    def _build_ui(self):
        main_layout = QHBoxLayout()

        # Left Column: Provinces
        col_left = QVBoxLayout()
        col_left.addWidget(QLabel('<b>1. Provincias Terrestres</b>'))
        
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText('Buscar ID o Nombre...')
        col_left.addWidget(self.search_box)
        
        self.lst_provinces = QListWidget()
        col_left.addWidget(self.lst_provinces)
        
        # Center Column: POPs in Province
        col_center = QVBoxLayout()
        col_center.addWidget(QLabel('<b>2. Local Population Types</b>'))
        self.lst_pops = QListWidget()
        col_center.addWidget(self.lst_pops)
        
        center_btns = QHBoxLayout()
        self.btn_add_pop = QPushButton('New')
        self.btn_del_pop = QPushButton('Delete')
        self.btn_dup_pop = QPushButton('Clone')
        center_btns.addWidget(self.btn_add_pop)
        center_btns.addWidget(self.btn_del_pop)
        center_btns.addWidget(self.btn_dup_pop)
        col_center.addLayout(center_btns)

        # Right Column: Editor
        col_right = QVBoxLayout()
        self.grp_editor = QGroupBox('<b>3. Editor de Grupo (POP)</b>')
        editor_layout = QFormLayout()
        
        self.cmb_type = QComboBox()
        self.cmb_type.addItems(self.POP_TYPES)
        self.cmb_culture = QComboBox()
        self.cmb_culture.addItems(self.mod_data.cultures)
        self.cmb_religion = QComboBox()
        self.cmb_religion.addItems(self.mod_data.religions)
        self.spin_size = QSpinBox()
        self.spin_size.setRange(0, 999999999)
        self.spin_size.setSingleStep(100)
        
        editor_layout.addRow('Tipo:', self.cmb_type)
        editor_layout.addRow('Cultura:', self.cmb_culture)
        editor_layout.addRow('Religion:', self.cmb_religion)
        editor_layout.addRow('Size:', self.spin_size)
        
        self.btn_apply_pop = QPushButton('Apply to this group')
        editor_layout.addRow(QLabel(''), self.btn_apply_pop)
        
        self.grp_editor.setLayout(editor_layout)
        col_right.addWidget(self.grp_editor)
        
        col_right.addStretch()
        self.btn_save_all = QPushButton('Save Changes to Mod')
        col_right.addWidget(self.btn_save_all)

        main_layout.addLayout(col_left, 1)
        main_layout.addLayout(col_center, 1)
        main_layout.addLayout(col_right, 1)
        self.setLayout(main_layout)

        # Conectar eventos
        self.search_box.textChanged.connect(self._filter_provinces)
        self.lst_provinces.currentRowChanged.connect(self._on_prov_selected)
        self.lst_pops.currentRowChanged.connect(self._on_pop_selected)
        
        self.btn_add_pop.clicked.connect(self.on_add_pop)
        self.btn_del_pop.clicked.connect(self.on_del_pop)
        self.btn_dup_pop.clicked.connect(self.on_dup_pop)
        
        self.btn_apply_pop.clicked.connect(self.on_apply_pop_edit)
        self.btn_save_all.clicked.connect(self.on_save_all)
        
        self.grp_editor.setEnabled(False)
        self._all_prov_items = []

    def _load_data(self):
        self.lst_provinces.clear()
        self._all_prov_items = []
        
        sorted_pids = sorted(list(set(self.mod_data.provinces.keys()) - self.mod_data.sea_province_ids))
        for pid in sorted_pids:
            prov = self.mod_data.provinces[pid]
            lbl = f"{pid} - {prov.name}"
            item = QListWidgetItem(lbl)
            item.setData(100, pid)
            self.lst_provinces.addItem(item)
            
    def _filter_provinces(self, text):
        query = text.lower().strip()
        for i in range(self.lst_provinces.count()):
            item = self.lst_provinces.item(i)
            item.setHidden(query not in item.text().lower())

    def _on_prov_selected(self, idx):
        if idx < 0: return
        item = self.lst_provinces.item(idx)
        if not item: return
        
        self.current_prov_id = item.data(100)
        self._refresh_pops()
        
    def _refresh_pops(self, select_idx=0):
        self.lst_pops.clear()
        prov = self.mod_data.provinces.get(self.current_prov_id)
        if not prov: return
        
        for i, pop in enumerate(prov.pops):
            lbl = f"{pop.size} {pop.type} ({pop.culture}, {pop.religion})"
            item = QListWidgetItem(lbl)
            item.setData(100, i)
            self.lst_pops.addItem(item)
            
        if self.lst_pops.count() > 0:
            if select_idx >= self.lst_pops.count(): select_idx = self.lst_pops.count() - 1
            self.lst_pops.setCurrentRow(select_idx)
        else:
            self.grp_editor.setEnabled(False)

    def _on_pop_selected(self, idx):
        if idx < 0:
            self.grp_editor.setEnabled(False)
            return
            
        self.current_pop_idx = idx
        prov = self.mod_data.provinces[self.current_prov_id]
        pop = prov.pops[idx]
        
        self.cmb_type.setCurrentText(pop.type)
        self.cmb_culture.setCurrentText(pop.culture)
        self.cmb_religion.setCurrentText(pop.religion)
        self.spin_size.setValue(pop.size)
        
        self.grp_editor.setEnabled(True)

    def on_apply_pop_edit(self):
        if self.current_pop_idx < 0: return
        prov = self.mod_data.provinces[self.current_prov_id]
        pop = prov.pops[self.current_pop_idx]
        
        pop.type = self.cmb_type.currentText()
        pop.culture = self.cmb_culture.currentText()
        pop.religion = self.cmb_religion.currentText()
        pop.size = self.spin_size.value()
        
        self._refresh_pops(self.current_pop_idx)

    def on_add_pop(self):
        if not self.current_prov_id: return
        prov = self.mod_data.provinces[self.current_prov_id]
        
        c = self.mod_data.cultures[0] if self.mod_data.cultures else 'north_andean'
        r = self.mod_data.religions[0] if self.mod_data.religions else 'catholic'
        prov.pops.append(Pop(type='farmers', culture=c, religion=r, size=1000))
        self._refresh_pops(len(prov.pops)-1)

    def on_del_pop(self):
        if self.current_pop_idx < 0: return
        prov = self.mod_data.provinces[self.current_prov_id]
        del prov.pops[self.current_pop_idx]
        self._refresh_pops(max(0, self.current_pop_idx - 1))

    def on_dup_pop(self):
        if self.current_pop_idx < 0: return
        prov = self.mod_data.provinces[self.current_prov_id]
        src_pop = prov.pops[self.current_pop_idx]
        
        cloned = Pop(type=src_pop.type, culture=src_pop.culture, religion=src_pop.religion, size=src_pop.size)
        prov.pops.append(cloned)
        self._refresh_pops(len(prov.pops)-1)

    def on_save_all(self):
        # Usar writer modificado
        writer = ClausewitzWriter()
        try:
            writer.save_pops(self.mod_data.provinces, self.mod_path)
            QMessageBox.information(self, 'Saved', 'Population synchronized successfully and saved in mod/history/pops.')
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, 'Error', f'Ha ocurrido un problema al guardar las poblaciones:\n{e}')
