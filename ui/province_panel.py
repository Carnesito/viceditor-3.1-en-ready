from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDockWidget, QWidget, QLabel, QLineEdit, QComboBox,
                               QListWidget, QPushButton, QSpinBox, QCheckBox, QVBoxLayout,
                               QHBoxLayout, QGridLayout, QListWidgetItem)

TRADE_GOODS = [
    "coal", "iron", "sulfur", "timber", "cotton", "dye",
    "wool", "silk", "grain", "fish", "fruit", "cattle",
    "tobacco", "coffee", "tea", "sugar", "opium",
    "precious_metal", "gold", "tropical_wood", "rubber",
    "oil", "ivory", "slaves"
]

class ProvincePanel(QDockWidget):
    apply_requested = Signal()
    save_requested = Signal()
    discard_requested = Signal()

    def __init__(self, parent=None):
        super().__init__('Province', parent)
        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self.province = None

        self._build_ui()

    def _build_ui(self):
        widget = QWidget()
        layout = QVBoxLayout()

        grid = QGridLayout()

        self.lbl_id = QLabel('Province #')
        grid.addWidget(self.lbl_id, 0, 0, 1, 2)

        grid.addWidget(QLabel('Name'), 1, 0)
        self.txt_name = QLineEdit()
        grid.addWidget(self.txt_name, 1, 1)

        grid.addWidget(QLabel('Owner'), 2, 0)
        self.cmb_owner = QComboBox()
        grid.addWidget(self.cmb_owner, 2, 1)

        grid.addWidget(QLabel('Controller'), 3, 0)
        self.cmb_controller = QComboBox()
        grid.addWidget(self.cmb_controller, 3, 1)

        grid.addWidget(QLabel('Cores'), 4, 0)
        cores_layout = QVBoxLayout()
        self.list_cores = QListWidget()
        cores_layout.addWidget(self.list_cores)
        btns = QHBoxLayout()
        self.btn_add_core = QPushButton('+')
        self.btn_remove_core = QPushButton('-')
        btns.addWidget(self.btn_add_core)
        btns.addWidget(self.btn_remove_core)
        cores_layout.addLayout(btns)
        grid.addLayout(cores_layout, 4, 1)

        grid.addWidget(QLabel('Trade Goods'), 5, 0)
        self.cmb_trade = QComboBox()
        self.cmb_trade.addItems([''] + TRADE_GOODS)
        grid.addWidget(self.cmb_trade, 5, 1)

        grid.addWidget(QLabel('Life Rating'), 6, 0)
        self.spin_life = QSpinBox()
        self.spin_life.setRange(0, 99)
        grid.addWidget(self.spin_life, 6, 1)

        grid.addWidget(QLabel('Colonial'), 7, 0)
        self.cmb_colonial = QComboBox()
        self.cmb_colonial.addItems(['0', '1'])
        grid.addWidget(self.cmb_colonial, 7, 1)



        grid.addWidget(QLabel('Naval Base'), 8, 0)
        self.spin_naval = QSpinBox()
        self.spin_naval.setRange(0, 5)
        grid.addWidget(self.spin_naval, 8, 1)

        grid.addWidget(QLabel('Fort'), 9, 0)
        self.spin_fort = QSpinBox()
        self.spin_fort.setRange(0, 5)
        grid.addWidget(self.spin_fort, 9, 1)

        grid.addWidget(QLabel('Railroad'), 10, 0)
        self.spin_railroad = QSpinBox()
        self.spin_railroad.setRange(0, 5)
        grid.addWidget(self.spin_railroad, 10, 1)

        grid.addWidget(QLabel('Terrain'), 11, 0)
        self.cmb_terrain = QComboBox()
        self.cmb_terrain.addItems(['', 'plains', 'forest', 'hills', 'mountains'])
        grid.addWidget(self.cmb_terrain, 11, 1)

        grid.addWidget(QLabel('Continent'), 12, 0)
        self.cmb_continent = QComboBox()
        grid.addWidget(self.cmb_continent, 12, 1)



        grid.addWidget(QLabel('Region'), 14, 0)
        self.cmb_region = QComboBox()
        self.cmb_region.setEditable(True)
        grid.addWidget(self.cmb_region, 14, 1)

        layout.addLayout(grid)

        bottom = QHBoxLayout()
        self.btn_apply = QPushButton('Apply')
        self.btn_save = QPushButton('Save Province')
        self.btn_discard = QPushButton('Discard')
        bottom.addWidget(self.btn_apply)
        bottom.addWidget(self.btn_save)
        bottom.addWidget(self.btn_discard)

        layout.addLayout(bottom)

        widget.setLayout(layout)
        self.setWidget(widget)

        self.btn_add_core.clicked.connect(self.add_core)
        self.btn_remove_core.clicked.connect(self.remove_core)
        self.btn_apply.clicked.connect(lambda: self.apply_requested.emit())
        self.btn_save.clicked.connect(lambda: self.save_requested.emit())
        self.btn_discard.clicked.connect(lambda: self.discard_requested.emit())

    def add_core(self):
        if self.cmb_owner.currentText():
            self.list_cores.addItem(self.cmb_owner.currentText())

    def remove_core(self):
        for item in self.list_cores.selectedItems():
            self.list_cores.takeItem(self.list_cores.row(item))

    def load_province(self, province, all_countries, all_regions, all_continents=None, all_climates=None, all_terrains=None):
        self.province = province
        self.lbl_id.setText(f'Province #{province.id}')
        self.txt_name.setText(province.name)

        self.cmb_owner.clear()
        self.cmb_controller.clear()
        tags = [''] + sorted(list(all_countries.keys()))
        self.cmb_owner.addItems(tags)
        self.cmb_controller.addItems(tags)
        if province.owner:
            idx = self.cmb_owner.findText(str(province.owner))
            if idx >= 0:
                self.cmb_owner.setCurrentIndex(idx)
        if province.controller:
            idx = self.cmb_controller.findText(str(province.controller))
            if idx >= 0:
                self.cmb_controller.setCurrentIndex(idx)

        self.list_cores.clear()
        for c in province.cores:
            self.list_cores.addItem(QListWidgetItem(c))

        self.cmb_trade.setCurrentText(str(province.trade_goods) if province.trade_goods else '')
        self.spin_life.setValue(province.life_rating)
        self.cmb_colonial.setCurrentText(str(province.colonial))

        self.spin_naval.setValue(province.naval_base)
        self.spin_fort.setValue(province.fort)
        self.spin_railroad.setValue(province.railroad)

        self.cmb_terrain.clear()
        terrain_list = ['']
        if all_terrains:
            terrain_list += sorted(all_terrains)
        else:
            terrain_list += ['plains', 'forest', 'hills', 'mountains']
        self.cmb_terrain.addItems(terrain_list)
        if province.terrain:
            self.cmb_terrain.setCurrentText(str(province.terrain))

        self.cmb_continent.clear()
        continent_list = ['']
        if all_continents:
            continent_list += sorted(all_continents.keys())
        self.cmb_continent.addItems(continent_list)
        if province.continent:
            self.cmb_continent.setCurrentText(str(province.continent))



        self.cmb_region.clear()
        self.cmb_region.addItems([''] + [r.name for r in all_regions])
        self.cmb_region.setCurrentText(province.region)

    def get_changes(self):
        if not self.province:
            return {}
        return {
            'name': self.txt_name.text().strip(),
            'owner': self.cmb_owner.currentText(),
            'controller': self.cmb_controller.currentText(),
            'cores': [self.list_cores.item(i).text() for i in range(self.list_cores.count())],
            'trade_goods': self.cmb_trade.currentText(),
            'life_rating': self.spin_life.value(),
            'colonial': int(self.cmb_colonial.currentText()),

            'naval_base': self.spin_naval.value(),
            'fort': self.spin_fort.value(),
            'railroad': self.spin_railroad.value(),
            'terrain': self.cmb_terrain.currentText(),
            'continent': self.cmb_continent.currentText(),

            'region': self.cmb_region.currentText(),
        }

    def discard(self):
        if self.province:
            self.load_province(self.province, {}, [])
