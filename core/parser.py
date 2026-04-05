import re

class ClausewitzParser:
    def parse_file(self, filepath: str, encoding: str = 'latin-1') -> dict:
        with open(filepath, 'r', encoding=encoding, errors='ignore') as f:
            text = f.read()
        return self.parse_string(text)

    def parse_string(self, text: str) -> dict:
        # Remove comments
        def remove_comments(t: str) -> str:
            return re.sub(r'#.*', '', t)

        cleaned = remove_comments(text)
        tokens = self._tokenize(cleaned)
        parsed, _ = self._parse_tokens(tokens, 0)
        if isinstance(parsed, list):
            # Top-level anonymous list; wrap in dict? keep as list
            return {'__anon__': parsed}
        return parsed

    def _tokenize(self, text: str) -> list[str]:
        # Keep quoted strings as one token
        pattern = r'"[^"]*"|\{|\}|=|[^\s\{\}=]+'
        raw_tokens = re.findall(pattern, text)
        # strip quotes from quoted tokens
        tokens = [tok if not (tok.startswith('"') and tok.endswith('"')) else tok[1:-1] for tok in raw_tokens]
        return [t for t in tokens if t.strip() != '']

    def _parse_tokens(self, tokens: list[str], i: int):
        result = {}
        anon_list = []
        is_list_mode = False
        # If first token is '{', handle frame outside
        if i < len(tokens) and tokens[i] == '{':
            i += 1

        while i < len(tokens):
            token = tokens[i]
            if token == '}':
                i += 1
                break
            # Anonymous list entries when no '=' present and not a brace
            if i + 1 < len(tokens) and tokens[i+1] == '=':
                key = token
                i += 2
                if i < len(tokens) and tokens[i] == '{':
                    value, i = self._parse_tokens(tokens, i)
                else:
                    value = tokens[i]
                    i += 1
                # convert plain numeric values remain as strings
                # store duplicate keys as list
                if key in result:
                    if not isinstance(result[key], list):
                        result[key] = [result[key]]
                    result[key].append(value)
                else:
                    result[key] = value
            elif token == '{':
                # Anonymous list block
                sub, i = self._parse_tokens(tokens, i)
                if isinstance(sub, dict) and '__anon__' in sub:
                    anon_list.extend(sub['__anon__'])
                else:
                    anon_list.append(sub)
                is_list_mode = True
            else:
                # Could be anonymous list element (e.g., sea_starts = { 1 2 }) should not reach here normally
                anon_list.append(token)
                is_list_mode = True
                i += 1

        if is_list_mode and not result:
            # process anonymous list into typed values
            return [self._coerce_value(v) for v in anon_list], i
        # coerce map values
        for k, v in list(result.items()):
            if isinstance(v, list):
                result[k] = [self._coerce_value(x) if not isinstance(x, dict) else x for x in v]
            elif isinstance(v, dict):
                pass
            else:
                result[k] = self._coerce_value(v)
        return result, i

    def _coerce_value(self, value):
        if isinstance(value, dict):
            return value
        if isinstance(value, str):
            if value.isdigit():
                return value
            # keep yes/no as strings for writeback and consistency
            return value
        return value
