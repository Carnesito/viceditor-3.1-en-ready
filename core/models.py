from dataclasses import dataclass, field

@dataclass
class Pop:
    type: str
    culture: str
    religion: str
    size: int

@dataclass
class Province:
    id: int
    color: tuple[int, int, int]
    name: str
    owner: str = ""
    controller: str = ""
    cores: list[str] = field(default_factory=list)
    trade_goods: str = ""
    life_rating: int = 0
    colonial: int = 0
    colony: int = 0
    port: bool = False
    naval_base: int = 0
    fort: int = 0
    railroad: int = 0
    terrain: str = ""
    continent: str = ""
    climate: str = ""
    region: str = ""
    pops: list[Pop] = field(default_factory=list)
    pop_file_path: str = ""
    is_sea: bool = False
    history_raw: dict = field(default_factory=dict)
    raw_extra: dict = field(default_factory=dict)
    base_attributes: dict = field(default_factory=dict)
    dirty: bool = False

@dataclass
class Country:
    tag: str
    color: tuple[int, int, int]
    primary_culture: str = ""
    cultures: list[str] = field(default_factory=list)
    religion: str = ""
    government: str = ""
    name: str = ""
    file_path: str = ""
    history_raw: dict = field(default_factory=dict)
    base_attributes: dict = field(default_factory=dict)

@dataclass
class Region:
    name: str
    provinces: list[int] = field(default_factory=list)

@dataclass
class ModData:
    mod_path: str
    max_provinces: int = 0
    provinces: dict[int, Province] = field(default_factory=dict)
    countries: dict[str, Country] = field(default_factory=dict)
    regions: list[Region] = field(default_factory=list)
    continents: dict[str, list[int]] = field(default_factory=dict)
    climates: dict[str, list[int]] = field(default_factory=dict)
    sea_province_ids: set[int] = field(default_factory=set)
    color_to_id: dict[tuple, int] = field(default_factory=dict)
    all_terrains: list[str] = field(default_factory=list)
    cultures: list[str] = field(default_factory=list)
    religions: list[str] = field(default_factory=list)
    scenario_date: str = "1836.1.1"
    base_scenario_date: str = "1836.1.1"
    scenarios: list = field(default_factory=list)

    def get_next_scenario(self, current_date: str) -> str | None:
        from core.utils import parse_vic2_date
        current = parse_vic2_date(current_date)
        
        future = []
        for s in self.scenarios:
            s_date = parse_vic2_date(s[1])
            if s_date > current:
                future.append(s[1])
                
        if future:
            future.sort(key=lambda d: parse_vic2_date(d))
            return future[0]
        return None