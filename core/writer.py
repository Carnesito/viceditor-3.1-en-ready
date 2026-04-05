import os
from .parser import ClausewitzParser

class ClausewitzWriter:
    def __init__(self):
        self.parser = ClausewitzParser()

    def write_file(self, data: dict, filepath: str, encoding: str = 'latin-1') -> None:
        content = self.dict_to_string(data)
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, 'w', encoding=encoding, errors='ignore') as f:
            f.write(content)

    def dict_to_string(self, data: dict, indent: int = 0) -> str:
        def format_value(val, level):
            if isinstance(val, dict):
                return '{\n' + self.dict_to_string(val, level+1) + '\n' + '\t'*level + '}'
            if isinstance(val, list):
                # numeric/simple list
                if all(not isinstance(x, dict) for x in val):
                    if len(val) <= 12:
                        elems = ' '.join(str(self._format_simple(v)) for v in val)
                        return '{ ' + elems + ' }'
                    # multi-line
                    lines = []
                    line = ''
                    count = 0
                    for item in val:
                        part = str(self._format_simple(item))
                        if count == 12:
                            lines.append(line.strip())
                            line = ''
                            count = 0
                        line += part + ' '
                        count += 1
                    if line:
                        lines.append(line.strip())
                    inner = '\n'.join('\t'*(level+1) + l for l in lines)
                    return '{\n' + inner + '\n' + '\t'*level + '}'
                else:
                    # list of dicts perhaps
                    elems = [format_value(x, level+1) for x in val]
                    return '{ ' + ' '.join(elems) + ' }'
            return str(self._format_simple(val))

        lines = []
        for key, val in data.items():
            if isinstance(val, dict):
                lines.append('\t'*indent + f'{key} = ' + '{')
                lines.append(self.dict_to_string(val, indent+1))
                lines.append('\t'*indent + '}')
            elif isinstance(val, list):
                if all(isinstance(x, dict) for x in val):
                    for item in val:
                        lines.append('\t'*indent + f'{key} = ' + '{')
                        lines.append(self.dict_to_string(item, indent+1))
                        lines.append('\t'*indent + '}')
                else:
                    formatted = format_value(val, indent)
                    lines.append('\t'*indent + f'{key} = {formatted}')
            else:
                formatted = format_value(val, indent)
                lines.append('\t'*indent + f'{key} = {formatted}')

        return '\n'.join(lines)

    def _format_simple(self, value):
        if isinstance(value, bool):
            return 'yes' if value else 'no'
        if value is None:
            return ''
        if isinstance(value, str):
            if ' ' in value or value == '':
                return f'"{value}"'
            return value
        return value

    def save_province(self, province, mod_path: str):
        from utils.backup import backup_files

        # Determinar el directorio correcto (subcarpeta)
        if hasattr(province, 'file_path') and province.file_path:
            # Intentar extraer la subcarpeta original asumiendo la estructura history/provinces/<subfolder>/archivo.txt
            parts = province.file_path.replace('\\', '/').split('/')
            try:
                prov_idx = parts.index('provinces')
                subfolder = parts[prov_idx + 1] if len(parts) > prov_idx + 2 else ''
                history_dir = os.path.join(mod_path, 'history', 'provinces', subfolder)
            except ValueError:
                history_dir = os.path.join(mod_path, 'history', 'provinces')
        else:
            history_dir = os.path.join(mod_path, 'history', 'provinces', 'editor_new')
            
        os.makedirs(history_dir, exist_ok=True)
        basename = f'{province.id} - {province.name}.txt'
        filepath = os.path.join(history_dir, basename)

        # Backup existing file
        backup_files([filepath], mod_path)

        lines = []
        def add(key, value):
            if value is None or value == '':
                return
            if isinstance(value, bool):
                # Only write boolean if True; 'port = no' is not valid in Vic2 history
                if not value:
                    return
                val = 'yes'
            elif isinstance(value, int):
                # Don't write zero-value infrastructure fields (they are the default)
                if value == 0 and key in ('railroad', 'fort', 'naval_base', 'colonial', 'colony'):
                    return
                val = str(value)
            else:
                val = str(value)
            lines.append(f'{key} = {val}')

        add('owner', province.base_attributes.get('owner', province.owner))
        add('controller', province.base_attributes.get('controller', province.controller))

        cores = province.base_attributes.get('cores', province.cores)
        if cores:
            for c in cores:
                lines.append(f'add_core = {c}')

        add('trade_goods', province.base_attributes.get('trade_goods', province.trade_goods))
        add('life_rating', province.base_attributes.get('life_rating', province.life_rating))
        add('colonial', province.base_attributes.get('colonial', province.colonial))
        add('colony', province.base_attributes.get('colony', province.colony))
        add('port', province.base_attributes.get('port', province.port))
        add('railroad', province.base_attributes.get('railroad', province.railroad))
        add('fort', province.base_attributes.get('fort', province.fort))
        add('naval_base', province.base_attributes.get('naval_base', province.naval_base))
        add('terrain', province.base_attributes.get('terrain', province.terrain))

        for key, value in province.raw_extra.items():
            if isinstance(value, dict):
                writer = self.dict_to_string({key: value}, 0)
                lines.append(writer)
            elif isinstance(value, list):
                lines.append(f'{key} = ' + self.dict_to_string({key: value}, 0).split('=',1)[1].strip())
            else:
                lines.append(f'{key} = {value}')

        if province.history_raw:
            lines.append('')
            for date_key, date_val in province.history_raw.items():
                if isinstance(date_val, dict):
                    lines.append(f'{date_key} = {{')
                    sub = self.dict_to_string(date_val, 1)
                    if sub:
                        lines.append(sub)
                    lines.append('}')
                elif isinstance(date_val, list):
                    inner = ' '.join(str(x) for x in date_val)
                    lines.append(f'{date_key} = {{ {inner} }}')
                else:
                    lines.append(f'{date_key} = {date_val}')

        with open(filepath, 'w', encoding='latin-1', errors='ignore') as f:
            f.write('\n'.join(lines))

        province.dirty = False
        return filepath

    def save_regions(self, regions: list, mod_path: str):
        import os
        path = os.path.join(mod_path, 'map', 'region.txt')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='latin-1', errors='ignore') as f:
            for region in regions:
                f.write(f'{region.name} = {{\n')
                if region.provinces:
                    ids = ' '.join(str(x) for x in region.provinces)
                    f.write(f'    {ids}\n')
                f.write('}\n\n')

    def save_pops(self, provinces, mod_path: str):
        from utils.backup import backup_files
        
        # Group provinces by pop_file_path
        files_to_write = {}
        for prov in provinces.values():
            if not prov.pops and not prov.pop_file_path:
                continue
                
            path = prov.pop_file_path
            if not path:
                path = os.path.join(mod_path, 'history', 'pops', '1836.1.1', 'editor_pops.txt')
                
            if path not in files_to_write:
                files_to_write[path] = {}
                
            prov_pops_dict = {}
            for pop in prov.pops:
                if pop.type not in prov_pops_dict:
                    prov_pops_dict[pop.type] = []
                prov_pops_dict[pop.type].append({
                    "culture": pop.culture,
                    "religion": pop.religion,
                    "size": str(pop.size)
                })
            
            files_to_write[path][str(prov.id)] = prov_pops_dict

        for path, file_data in files_to_write.items():
            if os.path.exists(path):
                backup_files([path], mod_path)
            self.write_file(file_data, path)
