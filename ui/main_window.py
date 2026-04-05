import os
import json
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMainWindow, QApplication, QToolBar, QFileDialog, QLabel, QMenu, QMenuBar, QDialog, QLineEdit, QComboBox, QMessageBox, QLineEdit, QComboBox, QProgressDialog
from .map_canvas import MapCanvas
from .province_panel import ProvincePanel
from .country_panel import CountryPanel
from .region_editor import RegionEditorDialog
from .new_province_wizard import NewProvinceWizard
from .settings_dialog import SettingsDialog
from core.map_engine import MapEngine
from core.new_province_controller import create_new_province

from core.mod_loader import ModLoader
from core.commands import UndoRedoStack, EditProvinceCommand
from core.writer import ClausewitzWriter


class ModLoadWorker(QThread):
    finished = Signal(object)  # mod_data
    error = Signal(str)
    progress = Signal(str)  # status message

    def __init__(self, mod_path, vanilla_path, scenario_date='1836.1.1'):
        super().__init__()
        self.mod_path = mod_path
        self.vanilla_path = vanilla_path
        self.scenario_date = scenario_date

    def run(self):
        try:
            print("Worker: Starting mod load")
            self.progress.emit("Loading mod data...")
            loader = ModLoader()
            mod_data = loader.load(self.mod_path, self.vanilla_path, self.scenario_date)
            print(f"Worker: Loaded {len(mod_data.provinces)} provinces, {len(mod_data.countries)} countries")
            self.progress.emit("Data loaded, initializing map engine...")
            map_engine = MapEngine(mod_data)
            self.progress.emit("Loading map image...")
            bmp_path = self._resolve_map_file('map/provinces.bmp')
            print(f"Worker: BMP path: {bmp_path}")
            if not bmp_path:
                raise Exception("Could not find map/provinces.bmp")
            map_engine.load_bmp(bmp_path)
            self.progress.emit("Map ready")
            print("Worker: Finished successfully")
            self.finished.emit((mod_data, map_engine))
        except Exception as e:
            print(f"Worker: Error: {e}")
            self.error.emit(str(e))

    def _resolve_map_file(self, relative_path: str) -> str:
        mod_file = os.path.join(self.mod_path, relative_path.replace('/', os.sep))
        if os.path.exists(mod_file):
            return mod_file
        if self.vanilla_path:
            vanilla_file = os.path.join(self.vanilla_path, relative_path.replace('/', os.sep))
            if os.path.exists(vanilla_file):
                return vanilla_file
        return ''


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Victoria 2 Map Editor')
        self.resize(1200, 800)

        self.settings = self.load_settings()

        self.mod_data = None
        self.map_engine = None
        self.mod_path = ''
        self.current_mode = 'political'
        self.undo_redo = UndoRedoStack()
        self.writer = ClausewitzWriter()

        self._init_ui()

    def _init_ui(self):
        self.canvas = MapCanvas(self)
        self.setCentralWidget(self.canvas)

        self.status_label = QLabel('Ready')
        self.statusBar().addWidget(self.status_label)

        self.toolbar = QToolBar('Modes')
        self.addToolBar(self.toolbar)

        self.search_edit = QLineEdit(self)
        self.search_edit.setPlaceholderText('Search province...')
        self.search_edit.setFixedWidth(150)
        self.toolbar.addWidget(self.search_edit)





        menu_bar = self.menuBar()
        file_menu = menu_bar.addMenu('File')

        open_action = QAction('Open Mod...', self)
        open_action.triggered.connect(self.open_mod)
        file_menu.addAction(open_action)

        save_action = QAction('Save All', self)
        save_action.triggered.connect(self.save_all)
        file_menu.addAction(save_action)

        exit_action = QAction('Exit', self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        map_menu = menu_bar.addMenu('Map')

        new_province_action = QAction('New Province', self)
        new_province_action.triggered.connect(self.open_new_province_wizard)
        map_menu.addAction(new_province_action)

        tools_menu = menu_bar.addMenu('Tools')
        states_action = QAction('Manage States (Regions)', self)
        states_action.triggered.connect(self.open_state_manager)
        tools_menu.addAction(states_action)
        
        pops_action = QAction('Manage Population (POPs)', self)
        pops_action.triggered.connect(self.open_pop_manager)
        tools_menu.addAction(pops_action)

        self.action_clear_cache = QAction('Clear Map Cache', self)
        self.action_clear_cache.triggered.connect(self.on_clear_cache)
        tools_menu.addAction(self.action_clear_cache)

        self.action_region_editor = QAction('Region Editor', self)

        settings_action = QAction('Settings', self)
        settings_action.triggered.connect(self.open_settings)
        file_menu.addAction(settings_action)

        self.province_panel = ProvincePanel(self)
        self.addDockWidget(Qt.RightDockWidgetArea, self.province_panel)

        self.country_panel = CountryPanel(self)
        self.addDockWidget(Qt.LeftDockWidgetArea, self.country_panel)

        self.canvas.province_clicked.connect(self.on_province_clicked)
        self.canvas.province_hovered.connect(self.on_province_hovered)
        self.canvas.province_painted.connect(self.on_paint_province)
        self.canvas.painting_finished.connect(self.on_painting_finished)

        self.province_panel.apply_requested.connect(self.on_apply_province)
        self.province_panel.save_requested.connect(self.on_save_province)
        self.province_panel.discard_requested.connect(self.on_discard_province)

        self.country_panel.country_selected.connect(self.on_country_selected)
        self.country_panel.country_updated.connect(self.on_country_updated)

        self.search_edit.textChanged.connect(self.on_search_text_changed)

        self.province_panel.apply_requested.connect(self.on_apply_province)
        self.province_panel.save_requested.connect(self.on_save_province)
        self.province_panel.discard_requested.connect(self.on_discard_province)

    def load_settings(self):
        settings_dir = os.path.expanduser('~/.vic2_editor')
        settings_file = os.path.join(settings_dir, 'settings.json')
        if os.path.exists(settings_file):
            try:
                with open(settings_file, 'r') as f:
                    return json.load(f)
            except:
                pass
        return {'vanilla_path': '', 'localisation_lang': 'English', 'brush_size': 1}

    def set_mode(self, mode: str):
        self.canvas.set_mode(mode)

    def _resolve_map_file(self, relative_path):
        candidate = os.path.join(self.mod_path, relative_path.replace('/', os.sep))
        if os.path.exists(candidate):
            return candidate
        return ''

    def _save_settings(self):
        """Save settings to ~/.vic2_editor/settings.json."""
        settings_dir = os.path.expanduser('~/.vic2_editor')
        if not os.path.exists(settings_dir):
            os.makedirs(settings_dir)
        settings_file = os.path.join(settings_dir, 'settings.json')
        try:
            with open(settings_file, 'w') as f:
                json.dump(self.settings, f)
        except Exception as e:
            print(f"Error saving settings: {e}")

    def _is_valid_vanilla_path(self, path):
        """Check if a path is a valid Victoria 2 installation, not a mod."""
        if not path or not os.path.exists(path):
            return False
        
        # Must have map/definition.csv
        map_def = os.path.join(path, 'map', 'definition.csv')
        if not os.path.exists(map_def):
            return False
        
        # Must NOT have common/scenarios.txt (usually specific to mods)
        scenarios_file = os.path.join(path, 'common', 'scenarios.txt')
        if os.path.exists(scenarios_file):
            return False
            
        return True

    def _detect_vanilla_path(self):
        """Try to detect Victoria 2 installation path."""
        import winreg
        
        # Rutas comunes en Windows
        common_paths = [
            os.path.expandvars(r'%ProgramFiles%\Steam\steamapps\common\Victoria 2'),
            os.path.expandvars(r'%ProgramFiles(x86)%\Steam\steamapps\common\Victoria 2'),
            r'C:\Program Files\Steam\steamapps\common\Victoria 2',
            r'C:\Program Files (x86)\Steam\steamapps\common\Victoria 2',
            r'D:\Steam\steamapps\common\Victoria 2',  # Some users use another partition
        ]
        
        # Intenta desde el registro de Windows
        try:
            reg = winreg.ConnectRegistry(None, winreg.HKEY_LOCAL_MACHINE)
            key = winreg.OpenKey(reg, r'SOFTWARE\Wow6432Node\Valve\Steam')
            steam_path = winreg.QueryValueEx(key, 'InstallPath')[0]
            common_paths.insert(0, os.path.join(steam_path, 'steamapps', 'common', 'Victoria 2'))
        except:
            pass
        
        for path in common_paths:
            if os.path.exists(path) and os.path.exists(os.path.join(path, 'map', 'definition.csv')):
                # Validar que NO sea un mod: no debe tener common/scenarios.txt
                scenarios_file = os.path.join(path, 'common', 'scenarios.txt')
                if not os.path.exists(scenarios_file):
                    return path
        return ''

    def open_mod(self):
        folder = QFileDialog.getExistingDirectory(self, 'Select mod folder')
        if not folder:
            return
        
        # Verify that selected folder has valid mod files
        map_dir = os.path.join(folder, 'map')
        bmp_path = os.path.join(map_dir, 'provinces.bmp')
        def_csv = os.path.join(map_dir, 'definition.csv')
        
        if not os.path.exists(bmp_path) or not os.path.exists(def_csv):
            QMessageBox.warning(self, 'Invalid folder', 
                              'The selected folder does not appear to be a valid Victoria 2 mod.\n'
                              'It must contain map/provinces.bmp and map/definition.csv')
            return
        
        self.mod_path = folder
        vanilla_path = self.settings.get('vanilla_path', '')
        
        # Check if existing path is valid
        if not self._is_valid_vanilla_path(vanilla_path):
            # Attempt automatic detection
            detected = self._detect_vanilla_path()
            if self._is_valid_vanilla_path(detected):
                vanilla_path = detected
                self.settings['vanilla_path'] = vanilla_path
                self._save_settings()
            else:
                # Force user to select vanilla path
                QMessageBox.information(self, 'Victoria 2 Path Required', 
                                    'The Victoria 2 installation directory is required to load the mod.\n'
                                    'Please select the folder where Victoria 2 is installed.')
                
                while True:
                    vanilla_path = QFileDialog.getExistingDirectory(self, 'Select Victoria 2 Installation Folder')
                    if not vanilla_path:
                        return # User cancelled
                    
                    if self._is_valid_vanilla_path(vanilla_path):
                        self.settings['vanilla_path'] = vanilla_path
                        self._save_settings()
                        break
                    else:
                        QMessageBox.warning(self, 'Invalid Folder', 
                                          'The selected folder is not a valid Victoria 2 installation.\n'
                                          'It must contain map/definition.csv and must not be a mod.')
        
        # Detect scenarios
        loader = ModLoader()
        scenarios = loader.detect_scenarios(self.mod_path, vanilla_path)
        
        scenario_date = '1836.1.1'
        if len(scenarios) > 1:
            # Show scenario selection dialog
            selected = self._select_scenario(scenarios)
            if selected:
                scenario_date = selected[1]
            else:
                return  # User canceled
        
        # Show progress dialog
        self.progress_dialog = QProgressDialog("Loading mod...", "Cancel", 0, 0, self)
        self.progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
        self.progress_dialog.setAutoClose(True)
        self.progress_dialog.setAutoReset(True)
        
        # Crear worker thread with scenario_date
        print(f"Starting worker for mod: {self.mod_path}, vanilla: {vanilla_path}, scenario: {scenario_date}")
        self.load_worker = ModLoadWorker(self.mod_path, vanilla_path, scenario_date)
        self.load_worker.progress.connect(self.progress_dialog.setLabelText)
        self.load_worker.finished.connect(self._on_mod_loaded)
        self.load_worker.error.connect(self._on_mod_load_error)
        self.progress_dialog.canceled.connect(self.load_worker.terminate)
        
        self.load_worker.start()

    def _select_scenario(self, scenarios):
        """Show dialog to select scenario."""
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QComboBox, QPushButton, QHBoxLayout
        
        dialog = QDialog(self)
        dialog.setWindowTitle('Select Scenario')
        dialog.setModal(True)
        
        layout = QVBoxLayout()
        layout.addWidget(QLabel('Available scenarios:'))
        
        combo = QComboBox()
        for name, date in scenarios:
            combo.addItem(f"{name} ({date})", (name, date))
        
        layout.addWidget(combo)
        
        button_layout = QHBoxLayout()
        ok_button = QPushButton('Accept')
        cancel_button = QPushButton('Cancel')
        button_layout.addWidget(ok_button)
        button_layout.addWidget(cancel_button)
        layout.addLayout(button_layout)
        
        dialog.setLayout(layout)
        
        selected = None
        def on_ok():
            nonlocal selected
            selected = combo.currentData()
            dialog.accept()
        
        def on_cancel():
            dialog.reject()
        
        ok_button.clicked.connect(on_ok)
        cancel_button.clicked.connect(on_cancel)
        
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return selected
        return None

    def _on_mod_loaded(self, result):
        print("Mod loaded successfully")
        self.progress_dialog.close()
        mod_data, map_engine = result
        self.mod_data = mod_data
        self.map_engine = map_engine

        self.canvas.load_map(self.map_engine)

        self.country_panel.load_countries(self.mod_data.countries)
        
        self.statusBar().showMessage(f'Mod loaded: {len(self.mod_data.provinces)} provinces, {len(self.mod_data.countries)} countries')

    def _on_mod_load_error(self, error_msg):
        print(f"Mod load error: {error_msg}")
        self.progress_dialog.close()
        QMessageBox.critical(self, 'Error loading mod', f'Error: {error_msg}')
        self.statusBar().showMessage('Error loading mod')

        if self.mod_data:
            num_provinces = len(self.mod_data.provinces)
            num_countries = len(self.mod_data.countries)
            self.statusBar().showMessage(f'Mod loaded: {num_provinces} provinces, {num_countries} countries')
        else:
            self.statusBar().showMessage('No mod loaded')

        self.setWindowTitle('Victoria 2 Map Editor')

    def save_all(self):
        if not self.mod_data:
            self.statusBar().showMessage('No mod loaded')
            return

        saved = 0
        for province in self.mod_data.provinces.values():
            if province.dirty:
                try:
                    self.writer.save_province(province, self.mod_path)
                    province.dirty = False
                    saved += 1
                except Exception as e:
                    self.statusBar().showMessage(f'Error saving province {province.id}: {e}')
                    return
        try:
            self.writer.save_regions(self.mod_data.regions, self.mod_path)
        except Exception as e:
            self.statusBar().showMessage(f'Error saving regions: {e}')
        
        self.statusBar().showMessage(f'Save complete: {saved} provinces and regions updated')

    def on_province_clicked(self, province_id: int):
        if not self.mod_data:
            return
        self.canvas.select_province(province_id)
        province = self.mod_data.provinces.get(province_id)
        if province:
            self.province_panel.load_province(province, self.mod_data.countries, 
                                             self.mod_data.regions, self.mod_data.continents, None, self.mod_data.all_terrains)
            self.statusBar().showMessage(f'Province {province_id}: {province.name} | Owner: {province.owner}')

    def on_province_hovered(self, province_id: int):
        if not self.mod_data:
            return
        province = self.mod_data.provinces.get(province_id)
        if province:
            self.status_label.setText(f'Hover Province {province_id}: {province.name}')

    def on_apply_province(self):
        if not self.mod_data or not self.province_panel.province:
            return

        province = self.province_panel.province
        changes = self.province_panel.get_changes()
        for k, v in changes.items():
            old_val = getattr(province, k)
            if old_val != v:
                if k == 'region':
                    if old_val:
                        old_region = next((r for r in self.mod_data.regions if r.name == old_val), None)
                        if old_region and province.id in old_region.provinces:
                            old_region.provinces.remove(province.id)
                    if v:
                        new_region = next((r for r in self.mod_data.regions if r.name == v), None)
                        if new_region:
                            if province.id not in new_region.provinces:
                                new_region.provinces.append(province.id)
                        else:
                            from core.models import Region
                            self.mod_data.regions.append(Region(name=v, provinces=[province.id]))
                
                base_scenario = self.mod_data.base_scenario_date
                next_scenario = self.mod_data.get_next_scenario(self.mod_data.scenario_date)
                cmd = EditProvinceCommand(province, k, old_val, v, self.mod_data.scenario_date, base_scenario, next_scenario)
                self.undo_redo.execute(cmd)

        province.dirty = True
        self.province_panel.load_province(province, self.mod_data.countries, self.mod_data.regions, self.mod_data.continents, None, self.mod_data.all_terrains)
        if self.map_engine:
            self.canvas._update_overlay()

        self._update_title_dirty()

    def on_save_province(self):
        if not self.mod_data or not self.province_panel.province:
            return
        province = self.province_panel.province
        try:
            filepath = self.writer.save_province(province, self.mod_path)
            self.statusBar().showMessage(f'Province {province.id} saved in {filepath}')
            self._update_title_dirty()
        except Exception as e:
            self.statusBar().showMessage(f'Error saving province: {str(e)}')

    def on_discard_province(self):
        if not self.province_panel.province:
            return
        province = self.province_panel.province
        self.province_panel.load_province(province, self.mod_data.countries, self.mod_data.regions, self.mod_data.continents, None, self.mod_data.all_terrains)
        self.statusBar().showMessage('Changes discarded')

    def keyPressEvent(self, event):
        if event.modifiers() == Qt.ControlModifier and event.key() == Qt.Key.Key_Z:
            if self.undo_redo.undo():
                if self.map_engine:
                    self.canvas._update_overlay()
                self._update_title_dirty()
                self.statusBar().showMessage('Undo')
            return
        if event.modifiers() == Qt.ControlModifier and event.key() == Qt.Key.Key_Y:
            if self.undo_redo.redo():
                if self.map_engine:
                    self.canvas._update_overlay()
                self._update_title_dirty()
                self.statusBar().showMessage('Redo')
            return
        super().keyPressEvent(event)

    def _update_title_dirty(self):
        dirty = any(p.dirty for p in self.mod_data.provinces.values()) if self.mod_data else False
        self.setWindowTitle(f'Victoria 2 Map Editor - {os.path.basename(self.mod_path)}{"*" if dirty else ""}')

    def toggle_paint_country_mode(self, checked):
        if checked:
            country = self.country_panel.get_selected_country()
            if not country:
                self.statusBar().showMessage('Select a country first')
                self.paint_country_btn.setChecked(False)
                return
            self.canvas.set_paint_mode(True, country)
            self.statusBar().showMessage(f'Assign Country Mode activated ({country})')
        else:
            self.canvas.set_paint_mode(False, '')
            self.statusBar().showMessage('Assign Country Mode deactivated')

    def on_paint_province(self, province_id: int):
        if not self.mod_data or not self.canvas._paint_country:
            return
        target = self.canvas._paint_country
        if province_id in self.mod_data.provinces:
            self.map_engine.set_province_owner(province_id, target)
            self.map_engine._province_pixels.pop(province_id, None)
            self.canvas._update_overlay()

    def on_painting_finished(self, painted_ids: set):
        if not painted_ids:
            self.statusBar().showMessage('No provinces were painted')
            return
        changed = len(painted_ids)
        selected_tag = self.canvas._paint_country
        self.canvas.set_paint_mode(False, '')
        # self.paint_country_btn.setChecked(False)
        self.statusBar().showMessage(f'Assigned {changed} provinces to {selected_tag}.')

    def on_country_selected(self, tag: str):
        if not self.mod_data:
            return
        ids = self.map_engine.get_provinces_by_country(tag)
        self.canvas.highlight_provinces(ids, (255, 255, 0, 180))
        self.statusBar().showMessage(f'Country {tag}: {len(ids)} provinces highlighted')

    def on_country_updated(self, tag: str):
        self.country_panel.load_countries(self.mod_data.countries)
        self.canvas._update_overlay()

    def open_region_editor(self):
        if not self.mod_data:
            self.statusBar().showMessage('No mod loaded')
            return
        dialog = RegionEditorDialog(self.mod_data, self.mod_path, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.statusBar().showMessage('Regions saved')

    def open_new_province_wizard(self):
        if not self.mod_data or not self.map_engine:
            self.statusBar().showMessage('No mod loaded')
            return

        wizard = NewProvinceWizard(self.mod_data, self.map_engine, self)
        wizard.province_created.connect(self.on_province_created)

        if wizard.exec() == QDialog.DialogCode.Accepted:
            try:
                wizard_data = {
                    'name': wizard.field('name'),
                    'owner': wizard.field('owner'),
                    'trade_goods': wizard.field('trade_goods'),
                    'life_rating': wizard.field('life_rating'),
                    'is_sea': wizard.field('is_sea')
                }
                painted_pixels = list(wizard.page(1).painted_pixels)

                province = create_new_province(wizard_data, painted_pixels, self.mod_data, self.map_engine, self.mod_path)
                self.statusBar().showMessage(f'Province {province.id} created successfully')
                self.canvas.load_map(self.map_engine)  # reload to show new province
                wizard.province_created.emit(province)

            except Exception as e:
                self.statusBar().showMessage(f'Error creating province: {str(e)}')

    def on_province_created(self, province):
        # Optional: select the new province or something
        pass



    def open_state_manager(self):
        if not self.mod_data:
            QMessageBox.warning(self, 'Notice', 'No mod loaded.')
            return
        from ui.state_manager import StateManagerDialog
        dialog = StateManagerDialog(self.mod_data, self.mod_path, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            if self.province_panel and self.province_panel.province:
                self.province_panel.load_province(
                    self.province_panel.province, 
                    self.mod_data.countries, 
                    self.mod_data.regions, 
                    self.mod_data.continents, 
                    None, 
                    self.mod_data.all_terrains
                )

    def open_pop_manager(self):
        if not self.mod_data:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, 'Notice', 'No mod loaded.')
            return
            
        from ui.pop_manager import PopManagerDialog
        from PySide6.QtWidgets import QDialog
        dialog = PopManagerDialog(self.mod_data, self.mod_path, self)
        dialog.exec()

    def open_settings(self):
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.settings.update(dialog.current_settings)
            # Apply settings if needed, e.g., brush size for new province wizard
            self.statusBar().showMessage('Settings saved')

    def on_search_text_changed(self, text: str):
        if not self.mod_data or not text.strip():
            return
        text = text.strip().lower()
        for pid, prov in self.mod_data.provinces.items():
            if str(pid) == text or (prov.name and prov.name.lower().startswith(text)):
                self.canvas.center_on_province(pid)
                self.statusBar().showMessage(f'Province {pid}: {prov.name}')
                break

    def on_clear_cache(self):
        if not self.mod_path:
            QMessageBox.warning(self, 'No Mod', 'Load a mod first.')
            return
        
        from utils.cache_manager import clear_map_cache
        success = clear_map_cache(self.mod_path, self.settings.get('vanilla_path'))
        if success:
            QMessageBox.information(self, 'Cache Cleared', 'Map cache has been cleared successfully.')
        else:
            QMessageBox.warning(self, 'Error', 'Failed to clear some cache files.')
