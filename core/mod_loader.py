import csv
import glob
import logging
import os
import concurrent.futures
from pathlib import Path
from .models import ModData, Province, Country, Region
from .parser import ClausewitzParser
from .utils import parse_vic2_date

class ModLoader:
    def __init__(self):
        self.parser = ClausewitzParser()

    def _safe_int(self, value, default=None):
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        if isinstance(value, float):
            return int(value)
        if isinstance(value, str):
            text = value.strip()
            if text == '':
                return default
            if text.isdigit() or (text[0] in '+-' and text[1:].isdigit()):
                try:
                    return int(text)
                except ValueError:
                    return default
            try:
                # Some values may come as floats or scientific notation (e.g. 0e)
                return int(float(text))
            except Exception:
                return default
        if isinstance(value, list) and len(value) == 1:
            return self._safe_int(value[0], default)
        return default

    def _parse_color(self, raw_color):
        if raw_color is None:
            return None
        if isinstance(raw_color, tuple):
            color_values = list(raw_color)
        elif isinstance(raw_color, list):
            if len(raw_color) == 3 and not any(isinstance(x, list) for x in raw_color):
                color_values = raw_color
            elif len(raw_color) == 1 and isinstance(raw_color[0], list) and len(raw_color[0]) == 3:
                color_values = raw_color[0]
            else:
                return None
        elif isinstance(raw_color, str):
            color_values = raw_color.strip().split()
            if len(color_values) != 3:
                return None
        else:
            return None

        parsed = []
        for c in color_values[:3]:
            ival = self._safe_int(c)
            if ival is None or ival < 0 or ival > 255:
                return None
            parsed.append(ival)

        return tuple(parsed) if len(parsed) == 3 else None

    def detect_scenarios(self, mod_path: str, vanilla_path: str = '') -> list[str]:
        """Detect available scenarios in the mod."""
        scenarios = []
        
        # Check bookmarks files (usually common/bookmarks.txt)
        # We can look for any file in common/ that ends with .txt and contains bookmark = {
        bookmarks_file = self._resolve_file('common/bookmarks.txt', mod_path, vanilla_path)
        if bookmarks_file:
            try:
                bookmarks_raw = self.parser.parse_file(bookmarks_file)
                # bookmarks_raw might be a dictionary with multiple 'bookmark' keys, but ClausewitzParser typically returns a list for repeated keys
                bookmarks = bookmarks_raw.get('bookmark', [])
                if isinstance(bookmarks, dict):
                    bookmarks = [bookmarks]
                
                for bm in bookmarks:
                    if isinstance(bm, dict) and 'date' in bm:
                        date = str(bm['date']).strip()
                        name = str(bm.get('name', 'Bookmark')).strip()
                        scenarios.append((name, date))
            except Exception as e:
                logging.warning('Error parsing bookmarks.txt: %s', e)

        # Fallback: check common/scenarios.txt just in case it's an old mod
        if not scenarios:
            scenarios_file = self._resolve_file('common/scenarios.txt', mod_path, vanilla_path)
            if scenarios_file:
                try:
                    scenarios_raw = self.parser.parse_file(scenarios_file)
                    for scenario_name, scenario_data in scenarios_raw.items():
                        if isinstance(scenario_data, dict) and 'date' in scenario_data:
                            date = scenario_data['date']
                            scenarios.append((scenario_name, str(date)))
                except Exception as e:
                    logging.warning('Error parsing scenarios.txt: %s', e)
        
        # Fallback: check history/scenarios/ directories
        if not scenarios:
            scenarios_dir = os.path.join(mod_path, 'history', 'scenarios')
            if os.path.isdir(scenarios_dir):
                for item in os.listdir(scenarios_dir):
                    if os.path.isdir(os.path.join(scenarios_dir, item)):
                        scenarios.append((item, item))
        
        # Default if none found
        if not scenarios:
            scenarios = [('Default', '1836.1.1')]
        
        return scenarios

    def _resolve_file(self, relative_path: str, mod_path: str, vanilla_path: str) -> str:
        mod_file = os.path.join(mod_path, relative_path.replace('/', os.sep))
        if os.path.exists(mod_file):
            return mod_file
        if vanilla_path:
            vanilla_file = os.path.join(vanilla_path, relative_path.replace('/', os.sep))
            if os.path.exists(vanilla_file):
                return vanilla_file
        
        # If not found, try with common/ prepended (for country files)
        # common/countries.txt has paths like "countries/..." but they should be "common/countries/..."
        if relative_path.startswith('countries/'):
            mod_file = os.path.join(mod_path, f'common/{relative_path}')
            if os.path.exists(mod_file):
                return mod_file
            if vanilla_path:
                vanilla_file = os.path.join(vanilla_path, f'common/{relative_path}')
                if os.path.exists(vanilla_file):
                    return vanilla_file
        
        return ''

    def load(self, mod_path: str, vanilla_path: str = '', scenario_date: str = '1836.1.1') -> ModData:
        mod_path = os.path.abspath(mod_path)
        data = ModData(mod_path=mod_path, scenario_date=scenario_date)
        
        # Populate dynamic scenarios
        scens = self.detect_scenarios(mod_path, vanilla_path)
        data.scenarios = scens
        if scens:
            scens_sorted = sorted(scens, key=lambda s: parse_vic2_date(s[1]))
            data.base_scenario_date = scens_sorted[0][1]
        else:
            data.base_scenario_date = '1836.1.1'
            data.scenarios = [('Grand Campaign', '1836.1.1')]


        # 1. definition.csv
        def_file = self._resolve_file('map/definition.csv', mod_path, vanilla_path)
        if not def_file:
            logging.warning('definition.csv not found in mod or vanilla')
            return data

        with open(def_file, 'r', encoding='latin-1', errors='ignore') as f:
            reader = csv.reader(f, delimiter=';')
            header = next(reader, None)
            for row in reader:
                if len(row) < 5:
                    continue
                pid = self._safe_int(row[0])
                if pid is None:
                    continue
                color = self._parse_color([row[1], row[2], row[3]])
                if color is None:
                    continue
                name = row[4].strip()
                prov = Province(id=pid, color=color, name=name)
                data.provinces[pid] = prov
                data.color_to_id[color] = pid

        # 2. default.map
        default_file = self._resolve_file('map/default.map', mod_path, vanilla_path)
        if default_file:
            try:
                default_data = self.parser.parse_file(default_file)
                if 'max_provinces' in default_data:
                    mp = default_data['max_provinces']
                    mp_val = self._safe_int(mp)
                    if mp_val is not None:
                        data.max_provinces = mp_val
                if 'sea_starts' in default_data:
                    ss = default_data['sea_starts']
                    if isinstance(ss, list):
                        valid_ids = []
                        for x in ss:
                            x_val = self._safe_int(x)
                            if x_val is not None:
                                valid_ids.append(x_val)
                        data.sea_province_ids = set(valid_ids)
            except Exception as e:
                logging.warning('Error parsing default.map: %s', e)
        else:
            logging.warning('default.map not found')

        # 3. region.txt
        region_file = self._resolve_file('map/region.txt', mod_path, vanilla_path)
        if region_file:
            try:
                regions_raw = self.parser.parse_file(region_file)
                for region_name, content in regions_raw.items():
                    if not isinstance(content, list):
                        continue
                    region_ids = []
                    for x in content:
                        x_val = self._safe_int(x)
                        if x_val is not None:
                            region_ids.append(x_val)
                    region = Region(name=region_name, provinces=region_ids)
                    data.regions.append(region)
                    for pid in region.provinces:
                        if pid in data.provinces:
                            data.provinces[pid].region = region_name
            except Exception as e:
                logging.warning('Error parsing region.txt: %s', e)

        # 4. continent.txt
        cont_file = self._resolve_file('map/continent.txt', mod_path, vanilla_path)
        if cont_file:
            try:
                continents_raw = self.parser.parse_file(cont_file)
                for cont_name, content in continents_raw.items():
                    prov_list = []
                    # Content can be a dict with 'provinces' or a list directly
                    if isinstance(content, dict) and 'provinces' in content and isinstance(content['provinces'], list):
                        prov_list = content['provinces']
                    elif isinstance(content, list):
                        prov_list = content

                    safe_provs = []
                    for x in prov_list:
                        x_val = self._safe_int(x)
                        if x_val is not None:
                            safe_provs.append(x_val)

                    data.continents[cont_name] = safe_provs
                    for pid in safe_provs:
                        if pid in data.provinces:
                            data.provinces[pid].continent = cont_name
            except Exception as e:
                logging.warning('Error parsing continent.txt: %s', e)

        # 5. climate.txt
        climate_file = self._resolve_file('map/climate.txt', mod_path, vanilla_path)
        if climate_file:
            try:
                climates_raw = self.parser.parse_file(climate_file)
                for climate_name, ids in climates_raw.items():
                    if isinstance(ids, list):
                        safe_ids = []
                        for x in ids:
                            x_val = self._safe_int(x)
                            if x_val is not None:
                                safe_ids.append(x_val)
                        data.climates[climate_name] = safe_ids
                        for pid in safe_ids:
                            if pid in data.provinces:
                                data.provinces[pid].climate = climate_name
            except Exception as e:
                logging.warning('Error parsing climate.txt: %s', e)

        # 6. common/countries.txt - using multiprocessing
        countries_file = self._resolve_file('common/countries.txt', mod_path, vanilla_path)
        if countries_file:
            try:
                country_paths = {}
                with open(countries_file, 'r', encoding='latin-1', errors='ignore') as f:
                    for line in f:
                        line = line.strip()
                        if not line or line.startswith('#'):
                            continue
                        if '=' in line:
                            parts = line.split('=', 1)
                            tag = parts[0].strip()
                            path_raw = parts[1].strip().strip('"')
                            country_path = self._resolve_file(path_raw, mod_path, vanilla_path)
                            if country_path and os.path.exists(country_path):
                                country_paths[tag] = country_path
                
                def process_country_file(tag_path):
                    tag, path = tag_path
                    try:
                        country_data = self.parser.parse_file(path)
                        color = (0, 0, 0)
                        if 'color' in country_data:
                            parsed_color = self._parse_color(country_data['color'])
                            if parsed_color is not None:
                                color = parsed_color
                        country = Country(tag=tag, color=color, file_path=path)
                        country.primary_culture = country_data.get('primary_culture', '')
                        if 'culture' in country_data:
                            if isinstance(country_data['culture'], list):
                                country.cultures = country_data['culture']
                            else:
                                country.cultures = [country_data['culture']]
                        country.religion = country_data.get('religion', '')
                        country.government = country_data.get('government', '')
                        country.name = country_data.get('name', '')
                        return country
                    except Exception as e:
                        logging.warning('Error processing country %s: %s', tag, e)
                        return None
                
                # Process countries in parallel
                with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(country_paths) or 1)) as executor:
                    futures = [executor.submit(process_country_file, (tag, path)) for tag, path in country_paths.items()]
                    for future in concurrent.futures.as_completed(futures):
                        country = future.result()
                        if country:
                            data.countries[country.tag] = country
            except Exception as e:
                logging.warning('Error reading common/countries.txt: %s', e)
        else:
            logging.warning('common/countries.txt not found')

        # 6.5 history/countries
        hc_files = {}
        def add_hc_files(directory):
            if os.path.exists(directory):
                for f in glob.glob(os.path.join(directory, '*.txt')):
                    tag = os.path.basename(f)[:3].upper()
                    if len(tag) == 3 and tag.isalpha():
                        hc_files[tag] = f
                        
        if vanilla_path:
            add_hc_files(os.path.join(vanilla_path, 'history', 'countries'))
        add_hc_files(os.path.join(mod_path, 'history', 'countries'))
        
        for tag, fpath in hc_files.items():
            if tag in data.countries:
                try:
                    hc_data = self.parser.parse_file(fpath)
                    country = data.countries[tag]
                    country.history_raw = {}
                    
                    if 'primary_culture' in hc_data:
                        country.primary_culture = str(hc_data['primary_culture'])
                        country.base_attributes['primary_culture'] = country.primary_culture
                    if 'religion' in hc_data:
                        country.religion = str(hc_data['religion'])
                        country.base_attributes['religion'] = country.religion
                    if 'government' in hc_data:
                        country.government = str(hc_data['government'])
                        country.base_attributes['government'] = country.government
                        
                    for key, val in hc_data.items():
                        if key.replace('.', '').isdigit():
                            country.history_raw[key] = val

                    scenario_tuple = parse_vic2_date(data.scenario_date)
                    date_keys = [k for k in country.history_raw.keys()]
                    date_keys.sort(key=lambda d: parse_vic2_date(d))
                    
                    for date_key in date_keys:
                        date_tuple = parse_vic2_date(date_key)
                        if date_tuple > scenario_tuple:
                            continue
                        
                        date_data = country.history_raw[date_key]
                        if isinstance(date_data, dict):
                            if 'primary_culture' in date_data:
                                country.primary_culture = str(date_data['primary_culture'])
                            if 'religion' in date_data:
                                country.religion = str(date_data['religion'])
                            if 'government' in date_data:
                                country.government = str(date_data['government'])
                except Exception as e:
                    logging.warning('Error reading history/countries for %s: %s', tag, e)

        # 7. history/provinces (can be in subdirectories) - using multiprocessing
        history_files_map = {} # pid -> filepath
        
        def add_history_files_from_dir(directory, scenario_date=None):
            if os.path.exists(directory):
                # If there is a scenario_date, look first in the subdirectory
                if scenario_date and scenario_date != '1836.1.1':
                    scenario_subdir = os.path.join(directory, scenario_date)
                    if os.path.exists(scenario_subdir):
                        for f in glob.glob(os.path.join(scenario_subdir, '**', '*.txt'), recursive=True):
                            basename = os.path.basename(f)
                            pid_str = basename.split('-')[0].strip() if '-' in basename else os.path.splitext(basename)[0].strip()
                            if pid_str.isdigit():
                                history_files_map[int(pid_str)] = f
                        # If a subfolder was found, continue searching in others so base provinces are not skipped

                
                # Search in the general directory and subdirectories
                for f in glob.glob(os.path.join(directory, '**', '*.txt'), recursive=True):
                    basename = os.path.basename(f)
                    pid_str = basename.split('-')[0].strip() if '-' in basename else os.path.splitext(basename)[0].strip()
                    if pid_str.isdigit():
                        pid = int(pid_str)
                        if pid not in history_files_map:  # Do not overwrite if already found in subfolder
                            history_files_map[pid] = f
                        
        if vanilla_path:
            add_history_files_from_dir(os.path.join(vanilla_path, 'history', 'provinces'), data.scenario_date)
        add_history_files_from_dir(os.path.join(mod_path, 'history', 'provinces'), data.scenario_date)
        
        history_files = list(history_files_map.values())
        
        def process_history_file(fname):
            try:
                basename = os.path.basename(fname)
                if '-' in basename:
                    pid_str = basename.split('-')[0].strip()
                else:
                    pid_str = os.path.splitext(basename)[0].strip()
                if not pid_str.isdigit():
                    return None
                pid = int(pid_str)
                if pid not in data.provinces:
                    return None
                parsed = self.parser.parse_file(fname)
                prov = data.provinces[pid]
                prov.file_path = fname  # Set the file path for saving
                prov.history_raw = {}
                result = {'pid': pid, 'parsed': parsed}
                return result
            except Exception as e:
                logging.warning('Error reading history province %s: %s', fname, e)
                return None
        
        # Process history files in parallel
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(history_files) or 1)) as executor:
            futures = [executor.submit(process_history_file, fname) for fname in history_files]
            for future in concurrent.futures.as_completed(futures):
                result = future.result()
                if result:
                    pid = result['pid']
                    parsed = result['parsed']
                    prov = data.provinces[pid]
                    for key, value in parsed.items():
                        if key.replace('.', '').isdigit():
                            prov.history_raw[key] = value
                        else:
                            if key == 'owner':
                                prov.owner = str(value[-1]) if isinstance(value, list) else str(value)
                                prov.base_attributes['owner'] = prov.owner
                            elif key == 'controller':
                                prov.controller = str(value[-1]) if isinstance(value, list) else str(value)
                                prov.base_attributes['controller'] = prov.controller
                            elif key in ('core', 'add_core'):
                                if isinstance(value, list):
                                    prov.cores = value
                                else:
                                    prov.cores = [value]
                                prov.base_attributes['cores'] = list(prov.cores)
                            elif key == 'trade_goods':
                                prov.trade_goods = value
                                prov.base_attributes['trade_goods'] = prov.trade_goods
                            elif key == 'life_rating':
                                lr = self._safe_int(value)
                                if lr is not None:
                                    prov.life_rating = lr
                                    prov.base_attributes['life_rating'] = prov.life_rating
                            elif key == 'colonial':
                                col = self._safe_int(value)
                                if col is not None:
                                    prov.colonial = col
                                    prov.base_attributes['colonial'] = prov.colonial
                            elif key == 'colony':
                                col = self._safe_int(value)
                                if col is not None:
                                    prov.colony = col
                                    prov.base_attributes['colony'] = prov.colony
                            elif key == 'port':
                                prov.port = (str(value).lower() == 'yes')
                                prov.base_attributes['port'] = prov.port
                            elif key == 'naval_base':
                                nb = self._safe_int(value)
                                if nb is not None:
                                    prov.naval_base = nb
                                    prov.base_attributes['naval_base'] = prov.naval_base
                            elif key == 'fort':
                                ft = self._safe_int(value)
                                if ft is not None:
                                    prov.fort = ft
                                    prov.base_attributes['fort'] = prov.fort
                            elif key == 'railroad':
                                rr = self._safe_int(value)
                                if rr is not None:
                                    prov.railroad = rr
                                    prov.base_attributes['railroad'] = prov.railroad
                            elif key == 'terrain':
                                prov.terrain = value
                                prov.base_attributes['terrain'] = prov.terrain
                            else:
                                prov.raw_extra[key] = value
                            if key.replace('.', '').isdigit():
                                prov.history_raw[key] = value
                    
                    # Process date blocks in chronological order to set current values
                    scenario_tuple = parse_vic2_date(data.scenario_date)
                    date_keys = [k for k in prov.history_raw.keys()]
                    date_keys.sort(key=lambda d: parse_vic2_date(d))
                    for date in date_keys:
                        date_tuple = parse_vic2_date(date)
                        if date_tuple > scenario_tuple:
                            continue  # Skip dates after the selected scenario date
                        date_data = prov.history_raw[date]
                        if isinstance(date_data, dict):
                            for key, value in date_data.items():
                                if key == 'owner':
                                    prov.owner = str(value[-1]) if isinstance(value, list) else str(value)
                                elif key == 'controller':
                                    prov.controller = str(value[-1]) if isinstance(value, list) else str(value)
                                elif key in ('core', 'add_core'):
                                    if isinstance(value, list):
                                        prov.cores = value
                                    else:
                                        prov.cores = [value]
                                elif key == 'trade_goods':
                                    prov.trade_goods = value[-1] if isinstance(value, list) else value
                                elif key == 'life_rating':
                                    lr = self._safe_int(value)
                                    if lr is not None:
                                        prov.life_rating = lr
                                elif key == 'colonial':
                                    col = self._safe_int(value)
                                    if col is not None:
                                        prov.colonial = col
                                elif key == 'colony':
                                    col = self._safe_int(value)
                                    if col is not None:
                                        prov.colony = col
                                elif key == 'port':
                                    port_val = value[-1] if isinstance(value, list) else value
                                    prov.port = (str(port_val).lower() == 'yes')
                                elif key == 'naval_base':
                                    nb = self._safe_int(value)
                                    if nb is not None:
                                        prov.naval_base = nb
                                elif key == 'fort':
                                    ft = self._safe_int(value)
                                    if ft is not None:
                                        prov.fort = ft
                                elif key == 'railroad':
                                    rr = self._safe_int(value)
                                    if rr is not None:
                                        prov.railroad = rr
                                elif key == 'terrain':
                                    prov.terrain = value[-1] if isinstance(value, list) else value
                                # Add other properties if needed

        # 8. localisation/*.csv for country and province names
        loc_files = []
        if vanilla_path:
            v_loc_dir = os.path.join(vanilla_path, 'localisation')
            if os.path.isdir(v_loc_dir):
                loc_files.extend(glob.glob(os.path.join(v_loc_dir, '*.csv')))
                
        m_loc_dir = os.path.join(mod_path, 'localisation')
        if os.path.isdir(m_loc_dir):
            loc_files.extend(glob.glob(os.path.join(m_loc_dir, '*.csv')))

        for csv_path in loc_files:
                try:
                    with open(csv_path, 'r', encoding='latin-1', errors='ignore') as f:
                        loc_reader = csv.reader(f, delimiter=';')
                        for row in loc_reader:
                            if not row or row[0].startswith('#'):
                                continue
                            key = row[0].strip()
                            if len(row) > 1:
                                value = row[1].strip()
                                
                                # Provincial names
                                if key.isdigit():
                                    pid = int(key)
                                    if pid in data.provinces:
                                        data.provinces[pid].name = value
                                
                                # Country names
                                elif key in data.countries:
                                    data.countries[key].name = value
                except Exception as e:
                    logging.warning('Error reading localisation CSV %s: %s', csv_path, e)

        self._load_cultures_and_religions(mod_path, vanilla_path, data)
        self._load_pops(mod_path, vanilla_path, data)
        self._load_terrain(mod_path, vanilla_path, data)
        return data

    def _load_terrain(self, mod_path: str, vanilla_path: str, mod_data: ModData) -> None:
        try:
            terrain_txt = self._resolve_file('map/terrain.txt', mod_path, vanilla_path)
            terrain_bmp = self._resolve_file('map/terrain.bmp', mod_path, vanilla_path)
            provinces_bmp = self._resolve_file('map/provinces.bmp', mod_path, vanilla_path)
            
            if not all([terrain_txt, terrain_bmp, provinces_bmp]):
                return
                
            terrain_colors = {}
            raw = self.parser.parse_file(terrain_txt)
            for key, val in raw.items():
                if isinstance(val, dict) and 'type' in val and 'color' in val:
                    t_type = str(val['type'])
                    colors = val['color']
                    if not isinstance(colors, list):
                        colors = [colors]
                    for c in colors:
                        try:
                            terrain_colors[int(c)] = t_type
                        except Exception:
                            pass

            if not terrain_colors:
                return

            import numpy as np
            from PIL import Image

            t_img = Image.open(terrain_bmp)
            t_arr = np.array(t_img)
            if len(t_arr.shape) == 3:
                t_arr = t_arr[:, :, 0]

            p_img = Image.open(provinces_bmp).convert('RGB')
            p_arr = np.array(p_img, dtype=np.uint8)
            
            t_flat = t_arr.flatten()
            p_flat = p_arr.reshape(-1, 3)
            
            p_1d = (p_flat[:, 0].astype(np.uint32) << 16) | (p_flat[:, 1].astype(np.uint32) << 8) | p_flat[:, 2].astype(np.uint32)
            
            color_to_pid = {}
            for color, pid in mod_data.color_to_id.items():
                c_1d = (color[0] << 16) | (color[1] << 8) | color[2]
                color_to_pid[c_1d] = pid
                
            unique_p = np.unique(p_1d)
            all_terrains = set()
            for up in unique_p:
                if up in color_to_pid:
                    pid = color_to_pid[up]
                    mask = (p_1d == up)
                    t_colors = t_flat[mask]
                    if len(t_colors) > 0:
                        values, counts = np.unique(t_colors, return_counts=True)
                        mode_idx = values[np.argmax(counts)]
                        t_name = terrain_colors.get(int(mode_idx))
                        if t_name:
                            mod_data.provinces[pid].terrain = t_name
                            all_terrains.add(t_name)
            
            mod_data.all_terrains = sorted(list(all_terrains))

        except Exception as e:
            logging.warning('Error loading pixel terrain: %s', e)
    def _load_cultures_and_religions(self, mod_path: str, vanilla_path: str, mod_data: ModData) -> None:
        from core.parser import ClausewitzParser
        parser = ClausewitzParser()
        
        # Cultures
        cult_file = self._resolve_file('common/cultures.txt', mod_path, vanilla_path)
        if cult_file:
            c_data = parser.parse_file(cult_file)
            for group, group_data in c_data.items():
                if isinstance(group_data, dict):
                    for culture, cd in group_data.items():
                        if isinstance(cd, dict):
                            mod_data.cultures.append(culture)
        mod_data.cultures = sorted(list(set(mod_data.cultures)))
        if not mod_data.cultures:
            mod_data.cultures = ['north_andean', 'quechua', 'afro_caribeno', 'british', 'french', 'german'] # Fallback
            
        # Religions
        rel_file = self._resolve_file('common/religion.txt', mod_path, vanilla_path)
        if rel_file:
            r_data = parser.parse_file(rel_file)
            for group, group_data in r_data.items():
                if isinstance(group_data, dict):
                    for rel, rd in group_data.items():
                        if isinstance(rd, dict):
                            mod_data.religions.append(rel)
        mod_data.religions = sorted(list(set(mod_data.religions)))
        if not mod_data.religions:
            mod_data.religions = ['catholic', 'protestant', 'orthodox', 'sunni', 'shiite', 'animist']

    def _load_pops(self, mod_path: str, vanilla_path: str, mod_data: ModData) -> None:
        from core.parser import ClausewitzParser
        import glob
        from core.models import Pop
        
        parser = ClausewitzParser()
        
        pop_files = []
        start_date = mod_data.scenario_date
        v_pop_dir = os.path.join(vanilla_path, 'history', 'pops', start_date) if vanilla_path else ''
        m_pop_dir = os.path.join(mod_path, 'history', 'pops', start_date)
        
        file_map = {}
        if os.path.isdir(v_pop_dir):
            for f in glob.glob(os.path.join(v_pop_dir, '*.txt')):
                file_map[os.path.basename(f)] = f
        if os.path.isdir(m_pop_dir):
            for f in glob.glob(os.path.join(m_pop_dir, '*.txt')):
                file_map[os.path.basename(f)] = f
                
        for pop_file in file_map.values():
            try:
                data = parser.parse_file(pop_file)
                for prov_id_str, pop_blocks in data.items():
                    if not prov_id_str.isdigit():
                        continue
                        
                    pid = int(prov_id_str)
                    if pid in mod_data.provinces:
                        prov = mod_data.provinces[pid]
                        # Set this so writer knows where to save
                        if not prov.pop_file_path:
                            # Prefer the mod path counterpart if it exists, else just store vanilla path but modified path for saving wait
                            # Actually just store the file_map value
                            prov.pop_file_path = pop_file
                            
                        if not isinstance(pop_blocks, dict):
                            continue
                            
                        for pop_type, pop_instances in pop_blocks.items():
                            if isinstance(pop_instances, dict):
                                pop_instances = [pop_instances]
                            elif not isinstance(pop_instances, list):
                                continue
                                
                            for instance in pop_instances:
                                if not isinstance(instance, dict):
                                    continue
                                c = str(instance.get('culture', ''))
                                r = str(instance.get('religion', ''))
                                try:
                                    s = int(instance.get('size', 0))
                                except:
                                    s = 0
                                prov.pops.append(Pop(type=pop_type, culture=c, religion=r, size=s))
            except Exception as e:
                logging.warning(f"Error parseando pop {pop_file}: {e}")
