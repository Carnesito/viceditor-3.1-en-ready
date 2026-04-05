import re

def parse_vic2_date(date_str: str) -> tuple[int, int, int]:
    """
    Parses a Victoria 2 date string (e.g., '1836.1.1' or '1861.4.12')
    into a mathematically comparable tuple (YYYY, M, D).
    Returns (0, 0, 0) if parsing fails.
    """
    if not isinstance(date_str, str):
        return (0, 0, 0)
    
    # Strip any potential surrounding quotes or whitespace
    date_str = date_str.strip('"\' \t')
    
    parts = date_str.split('.')
    try:
        if len(parts) >= 3:
            return (int(parts[0]), int(parts[1]), int(parts[2]))
        elif len(parts) == 2:
            return (int(parts[0]), int(parts[1]), 1)
        elif len(parts) == 1:
            return (int(parts[0]), 1, 1)
    except ValueError:
        pass
    
    return (0, 0, 0)
