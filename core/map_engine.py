import numpy as np
from PIL import Image

class MapEngine:
    def __init__(self, mod_data):
        self.mod_data = mod_data
        self._bmp_array: np.ndarray = None
        self._color_lookup: dict = {}
        self._province_pixels: dict = {}
        self._overlay_cache: dict = {}

    def load_bmp(self, bmp_path: str) -> None:
        img = Image.open(bmp_path).convert('RGB')
        self._bmp_array = np.array(img, dtype=np.uint8)

        h, w, _ = self._bmp_array.shape
        flat = self._bmp_array.reshape(-1, 3)
        unique_colors = np.unique(flat, axis=0)

        self._color_lookup.clear()
        for color in unique_colors:
            key = tuple(int(c) for c in color.tolist())
            if key in self.mod_data.color_to_id:
                self._color_lookup[key] = self.mod_data.color_to_id[key]

        self._province_pixels.clear()

    def get_province_at(self, x: int, y: int):
        if self._bmp_array is None:
            return None
        if y < 0 or y >= self._bmp_array.shape[0] or x < 0 or x >= self._bmp_array.shape[1]:
            return None
        r, g, b = self._bmp_array[y, x]
        return self._color_lookup.get((int(r), int(g), int(b)))

    def get_provinces_by_country(self, country_tag: str):
        if not country_tag:
            return []
        return [pid for pid, prov in self.mod_data.provinces.items() if prov.owner == country_tag]

    def set_province_owner(self, province_id: int, country_tag: str):
        prov = self.mod_data.provinces.get(province_id)
        if prov:
            prov.owner = country_tag
            prov.dirty = True

    def _get_country_color(self, province_id: int):
        prov = self.mod_data.provinces.get(province_id)
        if not prov or not prov.owner:
            return None
        country = self.mod_data.countries.get(prov.owner)
        if country and isinstance(country.color, tuple) and len(country.color) == 3:
            return country.color
        if prov.owner:
            return (180, 180, 180)
        return None

    def generate_political_overlay(self) -> np.ndarray:
        if self._bmp_array is None:
            return None
        h, w, _ = self._bmp_array.shape
        
        # Create a 3D lookup table for RGB to RGBA
        color_map = np.zeros((256, 256, 256, 4), dtype=np.uint8)
        
        for (r, g, b), pid in self._color_lookup.items():
            if pid in self.mod_data.sea_province_ids:
                continue
            color = self._get_country_color(pid)
            if color is not None:
                color_map[r, g, b] = (*color, 153)
        
        # Use advanced indexing to map RGB to RGBA
        overlay = color_map[self._bmp_array[:, :, 0], self._bmp_array[:, :, 1], self._bmp_array[:, :, 2]]
        
        return overlay

    def generate_life_rating_overlay(self) -> np.ndarray:
        if self._bmp_array is None:
            return None
        h, w, _ = self._bmp_array.shape
        overlay = np.zeros((h, w, 4), dtype=np.uint8)

        for (r, g, b), pid in self._color_lookup.items():
            prov = self.mod_data.provinces.get(pid)
            if not prov or pid in self.mod_data.sea_province_ids:
                continue
            try:
                lr = int(prov.life_rating)
            except Exception:
                continue
            lr = max(0, min(99, lr))
            t = lr / 99.0 if 99 else 0
            red = int((1 - t) * 255)
            green = int(t * 255)
            blue = 50
            mask = np.all(self._bmp_array == [r, g, b], axis=2)
            overlay[mask, 0:3] = (red, green, blue)
            overlay[mask, 3] = 153

        return overlay

    def highlight_province(self, province_id: int, color_rgba: tuple) -> np.ndarray:
        if self._bmp_array is None:
            return None
        h, w, _ = self._bmp_array.shape
        overlay = np.zeros((h, w, 4), dtype=np.uint8)

        prov = self.mod_data.provinces.get(province_id)
        if not prov:
            return overlay
        mask = np.all(self._bmp_array == list(prov.color), axis=2)
        overlay[mask, 0:4] = color_rgba
        return overlay

    def get_province_centroid(self, province_id: int):
        if province_id in self._province_pixels:
            coords = self._province_pixels[province_id]
        else:
            prov = self.mod_data.provinces.get(province_id)
            if not prov:
                return (0, 0)
            mask = np.all(self._bmp_array == list(prov.color), axis=2)
            ys, xs = np.where(mask)
            coords = list(zip(xs.tolist(), ys.tolist()))
            self._province_pixels[province_id] = coords

        if not coords:
            return (0, 0)
        avg_x = int(sum(x for x, y in coords) / len(coords))
        avg_y = int(sum(y for x, y in coords) / len(coords))
        return (avg_x, avg_y)

    def paint_new_province(self, pixels: list[tuple[int, int]], new_color: tuple[int, int, int]) -> None:
        for row, col in pixels:
            if 0 <= row < self._bmp_array.shape[0] and 0 <= col < self._bmp_array.shape[1]:
                self._bmp_array[row, col] = new_color

    def save_bmp(self, output_path: str) -> None:
        img = Image.fromarray(self._bmp_array, 'RGB')
        img.save(output_path, format='BMP')

    def generate_unique_color(self) -> tuple[int, int, int]:
        used = set(self._color_lookup.keys())
        import random
        while True:
            c = (random.randint(1, 255), random.randint(0, 255), random.randint(0, 255))
            if c not in used:
                return c
