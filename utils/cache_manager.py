import os
import shutil
import logging
from pathlib import Path

def clear_map_cache(mod_path: str, vanilla_path: str = None) -> bool:
    """
    Deletes the map/cache folder in the mod and in the user's Documents folder.
    """
    try:
        # 1. Mod-specific cache
        mod_cache = os.path.join(mod_path, 'map', 'cache')
        if os.path.isdir(mod_cache):
            shutil.rmtree(mod_cache)
            logging.info(f"Cleared mod map cache at {mod_cache}")

        # 2. Paradox Interactive Documents cache
        # Paths typically like: Documents/Paradox Interactive/Victoria 2/<mod_name>/map/cache
        mod_name = os.path.basename(mod_path)
        docs_path = Path(os.path.expanduser('~/Documents/Paradox Interactive/Victoria 2'))
        
        # We try to find the mod folder in Documents
        if docs_path.exists():
            # Sometimes it's the mod folder name, sometimes it's just 'Victoria 2' if the mod didn't set a user_dir
            # Search for map/cache inside subdirs
            for p in docs_path.glob(f'**/map/cache'):
                if p.is_dir():
                    shutil.rmtree(p)
                    logging.info(f"Cleared Documents map cache at {p}")

        return True
    except Exception as e:
        logging.error(f"Error clearing map cache: {e}")
        return False
