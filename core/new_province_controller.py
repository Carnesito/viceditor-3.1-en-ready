from core.models import Province
from core.writer import ClausewitzWriter
from core.parser import ClausewitzParser
from utils.backup import backup_files
import os


def create_new_province(wizard_data, painted_pixels, mod_data, map_engine, mod_path):
    """
    Crea una nueva provincia completa.
    """
    # Validaciones
    if not painted_pixels:
        raise ValueError("No pixels were painted for the new province")

    name = wizard_data.get('name', '').strip()
    if not name:
        raise ValueError("Province name cannot be empty")

    new_id = mod_data.max_provinces
    if new_id in mod_data.provinces:
        raise ValueError(f"El ID {new_id} ya existe")

    # Generate unique color
    new_color = map_engine.generate_unique_color()

    # Crear objeto Province
    province = Province(
        id=new_id,
        color=new_color,
        name=name,
        owner=wizard_data.get('owner', ''),
        trade_goods=wizard_data.get('trade_goods', ''),
        life_rating=wizard_data.get('life_rating', 30),
        port=False,  # default
        naval_base=0,
        fort=0,
        railroad=0,
        is_sea=wizard_data.get('is_sea', False)
    )

    # Backup files to modify
    files_to_backup = [
        os.path.join(mod_path, 'map', 'provinces.bmp'),
        os.path.join(mod_path, 'map', 'definition.csv'),
        os.path.join(mod_path, 'map', 'default.map'),
        os.path.join(mod_path, 'history', 'provinces', f'{new_id} - {name}.txt'),
        os.path.join(mod_path, 'map', 'continent.txt'),
        os.path.join(mod_path, 'map', 'positions.txt'),
        os.path.join(mod_path, 'map', 'adjacencies.csv')
    ]
    backup_dir = backup_files([f for f in files_to_backup if os.path.exists(f)], mod_path)

    try:
        # Paint pixels in map_engine
        map_engine.paint_new_province(painted_pixels, new_color)

        # Update color_lookup
        map_engine._color_lookup[new_color] = new_id

        # Coastal and Continent Automation
        import math
        h, w = map_engine._bmp_array.shape[:2] if map_engine._bmp_array is not None else (0, 0)
        sea_neighbors = set()
        land_neighbors = set()
        
        if h > 0 and w > 0:
            for y, x in painted_pixels:
                for dy, dx in [(-1,0), (1,0), (0,-1), (0,1)]:
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w:
                        if (ny, nx) not in painted_pixels:
                            pid = map_engine.get_province_at(nx, ny)
                            if pid is not None and pid != new_id:
                                if pid in mod_data.sea_province_ids:
                                    sea_neighbors.add((pid, ny, nx)) # sea_id, contact_y, contact_x
                                else:
                                    land_neighbors.add(pid)
        
        new_continent = ""
        for land_id in land_neighbors:
            for cont_name, ids in mod_data.continents.items():
                if land_id in ids:
                    new_continent = cont_name
                    break
            if new_continent:
                break
                
        if new_continent:
            # Dynamically add to the contiguous or found continent
            province.continent = new_continent
            if new_continent not in mod_data.continents:
                mod_data.continents[new_continent] = []
            mod_data.continents[new_continent].append(new_id)

            cont_path = os.path.join(mod_path, 'map', 'continent.txt')
            if os.path.exists(cont_path):
                with open(cont_path, 'r', encoding='latin-1', errors='ignore') as f:
                    cont_text = f.read()
                import re
                escaped_cont = re.escape(new_continent)
                pattern = f"({escaped_cont}\\s*=\\s*{{)([\\s\\S]*?)(}})"
                match = re.search(pattern, cont_text, re.IGNORECASE)
                if match:
                    if str(new_id) not in match.group(2).split():
                        new_text = cont_text[:match.end(2)] + f" {new_id} " + cont_text[match.start(3):]
                        with open(cont_path, 'w', encoding='latin-1', errors='ignore') as f:
                            f.write(new_text)

        if sea_neighbors and not province.is_sea:
            province.port = True
            province.naval_base = 1
            
            # --- SUPER-ALGORITHM: PORT GENERATION ---
            from collections import Counter
            sea_contacts = [] # List of (sea_id, land_y, land_x, sea_y, sea_x)
            h, w = map_engine._bmp_array.shape[:2]
            
            for y, x in painted_pixels:
                for dy, dx in [(-1,0), (1,0), (0,-1), (0,1)]:
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w:
                        pid = map_engine.get_province_at(nx, ny)
                        if pid in mod_data.sea_province_ids:
                            sea_contacts.append((pid, y, x, ny, nx))

            if sea_contacts:
                sea_id_counts = Counter(c[0] for c in sea_contacts)
                primary_sea_id = sea_id_counts.most_common(1)[0][0]
                primary_contacts = [c for c in sea_contacts if c[0] == primary_sea_id]
                
                best_pixel = None
                max_sea_score = -1
                best_normal = (0, 0)
                
                for sid, ly, lx, sy, sx in primary_contacts:
                    score = 0
                    avg_dy, avg_dx = 0, 0
                    radius = 4
                    for dy in range(-radius, radius + 1):
                        for dx in range(-radius, radius + 1):
                            ry, rx = sy + dy, sx + dx
                            if 0 <= ry < h and 0 <= rx < w:
                                if map_engine.get_province_at(rx, ry) == primary_sea_id:
                                    score += 1
                                    avg_dy += (ry - ly)
                                    avg_dx += (rx - lx)
                    
                    if score > max_sea_score:
                        max_sea_score = score
                        best_pixel = (ly, lx, sy, sx)
                        best_normal = (avg_dy, avg_dx)

                ly, lx, sy, sx = best_pixel
                ndy, ndx = best_normal
                mag = math.hypot(ndy, ndx)
                if mag > 0:
                    ndy /= mag
                    ndx /= mag
                else:
                    ndy, ndx = sy - ly, sx - lx
                    mag2 = math.hypot(ndy, ndx)
                    if mag2 > 0:
                        ndy /= mag2
                        ndx /= mag2

                found_pos = (sy, sx)
                for offset in range(10, 3, -1):
                    ty, tx = int(ly + ndy * offset), int(lx + ndx * offset)
                    if 0 <= ty < h and 0 <= tx < w:
                        if map_engine.get_province_at(tx, ty) == primary_sea_id:
                            found_pos = (ty, tx)
                            break
                
                port_y, port_x = found_pos
                sea_id = primary_sea_id
            else:
                # Fallback extreme
                sea_id, port_y, port_x = list(sea_neighbors)[0]
            
            # 1. Update positions.txt (BMP COORDINATES as in version 1.0)
            pos_path = os.path.join(mod_path, 'map', 'positions.txt')
            pos_block = f"\n{new_id} = {{\n\tbuilding_position = {{\n\t\tnaval_base = {{\n\t\t\tx = {float(port_x):.6f}\n\t\t\ty = {float(port_y):.6f}\n\t\t}}\n\t}}\n}}\n"
            if os.path.exists(pos_path):
                with open(pos_path, 'a', encoding='latin-1', errors='ignore') as f:
                    f.write(pos_block)
            
            # 2. Update adjacencies.csv (ESSENTIAL for auto-port recognition)
            adj_path = os.path.join(mod_path, 'map', 'adjacencies.csv')
            if os.path.exists(adj_path):
                with open(adj_path, 'r', encoding='latin-1', errors='ignore') as f:
                    lines = f.readlines()
                insert_idx = len(lines)
                for i, line in enumerate(lines):
                    if line.startswith('-1;-1'):
                        insert_idx = i
                        break
                # Format: From;To;Type;Through;Distance;Comment;;;;
                new_adj_line = f"{int(new_id)};{int(sea_id)};sea;-1;0;{name.lower()} coast;;;;\n"
                lines.insert(insert_idx, new_adj_line)
                with open(adj_path, 'w', encoding='latin-1', errors='ignore', newline='') as f:
                    f.writelines(lines)

        # Add to mod_data
        mod_data.provinces[new_id] = province
        mod_data.max_provinces = new_id + 1
        mod_data.color_to_id[new_color] = new_id  

        # If it is sea province, add to sea_starts
        if province.is_sea:
            mod_data.sea_province_ids.add(new_id)

        # Save provinces.bmp
        bmp_path = os.path.join(mod_path, 'map', 'provinces.bmp')
        map_engine.save_bmp(bmp_path)

        # Add line to definition.csv (strict format: ID;R;G;B;Name;x;)
        def_path = os.path.join(mod_path, 'map', 'definition.csv')
        with open(def_path, 'a', encoding='latin-1') as f:
            f.write(f'{new_id};{new_color[0]};{new_color[1]};{new_color[2]};{name};x;\n')

        # Update max_provinces in default.map
        default_path = os.path.join(mod_path, 'map', 'default.map')
        if os.path.exists(default_path):
            import re
            with open(default_path, 'r', encoding='latin-1', errors='ignore') as f:
                default_text = f.read()
            new_default_text = re.sub(
                r'(max_provinces\s*=\s*)\d+',
                fr'\g<1>{new_id + 1}',
                default_text
            )
            with open(default_path, 'w', encoding='latin-1', errors='ignore') as f:
                f.write(new_default_text)

        # Add to localisation
        loc_path = os.path.join(mod_path, 'localisation', 'editor_provinces.csv')
        os.makedirs(os.path.dirname(loc_path), exist_ok=True)
        with open(loc_path, 'a', encoding='latin-1', errors='ignore') as f:
            # 14 semicolons before the x
            f.write(f'PROV{new_id};{name};;;;;;;;;;;;;x\n')
            f.write(f'{new_id};{name};;;;;;;;;;;;;x\n')

        # Create history file
        writer = ClausewitzWriter()
        writer.save_province(province, mod_path)

        # Clear Map Cache
        from utils.cache_manager import clear_map_cache
        clear_map_cache(mod_path)

        return province

    except Exception as e:
        # Rollback: restore from backup
        for f in files_to_backup:
            if os.path.exists(f + '.bak'):
                os.rename(f + '.bak', f)
        # Limpiar cambios en memoria
        if new_id in mod_data.provinces:
            del mod_data.provinces[new_id]
        if new_color in map_engine._color_lookup:
            del map_engine._color_lookup[new_color]
        map_engine._province_pixels.pop(new_id, None)
        mod_data.max_provinces -= 1
        if province.is_sea:
            mod_data.sea_province_ids.discard(new_id)
        raise e
