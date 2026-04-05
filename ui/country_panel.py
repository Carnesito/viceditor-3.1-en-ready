from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QDockWidget, QWidget, QLabel, QLineEdit, QListWidget,
                               QPushButton, QVBoxLayout, QHBoxLayout, QListWidgetItem,
                               QDialog, QFormLayout, QDialogButtonBox, QComboBox, QColorDialog)


class CountryEditorDialog(QDialog):
    def __init__(self, country, parent=None):
        super().__init__(parent)
        self.country = country
        self.setWindowTitle(f'Edit country {country.tag}')

        self.name_edit = QLineEdit(country.name)
        self.color_btn = QPushButton('Color')
        self.primary_culture = QLineEdit(country.primary_culture)
        self.religion = QLineEdit(country.religion)
        self.government = QComboBox()
        self.government.addItems(['', 'constitutional_monarchy', 'democracy', 'HM_government', 'dictatorship'])
        self.government.setCurrentText(country.government)

        layout = QFormLayout()
        layout.addRow('Name', self.name_edit)
        layout.addRow('Color', self.color_btn)
        layout.addRow('Primary Culture', self.primary_culture)
        layout.addRow('Religion', self.religion)
        layout.addRow('Government', self.government)

        self.color_btn.clicked.connect(self.choose_color)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        vlayout = QVBoxLayout()
        vlayout.addLayout(layout)
        vlayout.addWidget(buttons)

        self.setLayout(vlayout)

    def choose_color(self):
        initial = QColor(*self.country.color)
        c = QColorDialog.getColor(initial, self, 'Select color')
        if c.isValid():
            self.country.color = (c.red(), c.green(), c.blue())

    def accept(self):
        self.country.name = self.name_edit.text().strip()
        self.country.primary_culture = self.primary_culture.text().strip()
        self.country.religion = self.religion.text().strip()
        self.country.government = self.government.currentText().strip()
        super().accept()


class CountryPanel(QDockWidget):
    country_selected = Signal(str)
    country_updated = Signal(str)

    def __init__(self, parent=None):
        super().__init__('Countries', parent)
        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)

        self._all_countries = {}

        widget = QWidget()
        layout = QVBoxLayout()

        self.search = QLineEdit()
        self.search.setPlaceholderText('Search country...')
        layout.addWidget(self.search)

        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget)

        self.btn_select = QPushButton('Highlight country')
        layout.addWidget(self.btn_select)

        widget.setLayout(layout)
        self.setWidget(widget)

        self.search.textChanged.connect(self._filter)
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        self.list_widget.itemDoubleClicked.connect(self._on_item_double_clicked)

        self.btn_select.clicked.connect(self._on_btn_select)

    def load_countries(self, countries):
        self._all_countries = countries
        self._refresh_list()

    def _refresh_list(self):
        self.list_widget.clear()
        for tag, country in sorted(self._all_countries.items()):
            item = QListWidgetItem(f'{tag} - {country.name}')
            item.setData(Qt.UserRole, tag)
            if country.color:
                color = QColor(*country.color)
                item.setBackground(color)
            self.list_widget.addItem(item)

    def _filter(self, text):
        text = text.lower().strip()
        self.list_widget.clear()
        for tag, country in sorted(self._all_countries.items()):
            if not text or text in tag.lower() or text in country.name.lower():
                item = QListWidgetItem(f'{tag} - {country.name}')
                item.setData(Qt.UserRole, tag)
                if country.color:
                    item.setBackground(QColor(*country.color))
                self.list_widget.addItem(item)

    def _on_item_clicked(self, item):
        tag = item.data(Qt.UserRole)
        self.country_selected.emit(tag)

    def _on_item_double_clicked(self, item):
        tag = item.data(Qt.UserRole)
        country = self._all_countries.get(tag)
        if not country:
            return
        dlg = CountryEditorDialog(country, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._refresh_list()
            self.country_updated.emit(tag)

    def _on_btn_select(self):
        item = self.list_widget.currentItem()
        if item:
            tag = item.data(Qt.UserRole)
            self.country_selected.emit(tag)

    def get_selected_country(self):
        item = self.list_widget.currentItem()
        if not item:
            return ''
        return item.data(Qt.UserRole)
