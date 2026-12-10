"""A small TOML reader for Python 3.8 to 3.10, which have no tomllib (on 3.11 and newer config.py uses tomllib).

It reads what jobboard.toml needs: tables, arrays of tables, dotted and quoted keys, strings (basic, literal and
both multi-line forms), integers, floats, booleans, arrays and inline tables. Dates and times are not supported;
anything it cannot read stops with the line number.
"""
import re

__all__ = ['loads', 'TOMLError']


class TOMLError(ValueError):
    pass


_BARE = re.compile(r'[A-Za-z0-9_-]+')
_NUM = re.compile(r'[+-]?(?:0x[0-9A-Fa-f_]+|0o[0-7_]+|0b[01_]+|inf|nan|'
                  r'[0-9][0-9_]*(?:\.[0-9_]+)?(?:[eE][+-]?[0-9_]+)?)')
_DATE = re.compile(r'\d{4}-\d{2}-\d{2}|\d{2}:\d{2}')
_ESC = {'b': '\b', 't': '\t', 'n': '\n', 'f': '\f', 'r': '\r', '"': '"', '\\': '\\'}
_END = ' \t\n,]}#'


class _Parser:
    def __init__(self, text):
        self.s = text.replace('\r\n', '\n')
        self.i = 0

    def err(self, msg):
        raise TOMLError('line %d: %s' % (self.s.count('\n', 0, self.i) + 1, msg))

    def at(self, tok):
        return self.s.startswith(tok, self.i)

    def ws(self):
        while self.i < len(self.s) and self.s[self.i] in ' \t':
            self.i += 1

    def ws_nl(self):
        """Spaces, line ends and comments: between statements and inside arrays."""
        while self.i < len(self.s):
            c = self.s[self.i]
            if c in ' \t\n':
                self.i += 1
            elif c == '#':
                self.comment()
            else:
                break

    def comment(self):
        j = self.s.find('\n', self.i)
        self.i = len(self.s) if j < 0 else j

    def eol(self):
        self.ws()
        if self.at('#'):
            self.comment()
        if self.i < len(self.s):
            if self.s[self.i] != '\n':
                self.err('expected the end of the line, found %r' % self.s[self.i:self.i + 20])
            self.i += 1

    # ---------------------------------------------------------------- keys
    def key(self):
        parts = []
        while True:
            self.ws()
            if self.at('"'):
                parts.append(self.basic())
            elif self.at("'"):
                parts.append(self.literal())
            else:
                m = _BARE.match(self.s, self.i)
                if not m:
                    self.err('expected a key, found %r' % self.s[self.i:self.i + 20])
                parts.append(m.group())
                self.i = m.end()
            self.ws()
            if not self.at('.'):
                return parts
            self.i += 1

    # ---------------------------------------------------------------- values
    def value(self):
        if self.at('"""'):
            return self.ml_basic()
        if self.at("'''"):
            return self.ml_literal()
        if self.at('"'):
            return self.basic()
        if self.at("'"):
            return self.literal()
        if self.at('['):
            return self.array()
        if self.at('{'):
            return self.inline()
        for word, val in (('true', True), ('false', False)):
            if self.at(word) and self.s[self.i + len(word):self.i + len(word) + 1] in ('',) + tuple(_END):
                self.i += len(word)
                return val
        if _DATE.match(self.s, self.i):
            self.err('dates and times need Python 3.11 or newer; write them as strings')
        m = _NUM.match(self.s, self.i)
        if not m or self.s[m.end():m.end() + 1] not in ('',) + tuple(_END):
            self.err('cannot read the value %r' % self.s[self.i:self.i + 30].split('\n')[0])
        self.i = m.end()
        t = m.group().replace('_', '')
        body = t.lstrip('+-')
        if body in ('inf', 'nan'):
            return float(t)
        if body[:2] in ('0x', '0o', '0b'):
            return int(body, 0) * (-1 if t.startswith('-') else 1)
        if '.' in t or 'e' in t or 'E' in t:
            return float(t)
        return int(t)

    def _escape(self):
        c = self.s[self.i + 1:self.i + 2]
        if c in _ESC:
            self.i += 2
            return _ESC[c]
        if c in ('u', 'U'):
            n = 4 if c == 'u' else 8
            h = self.s[self.i + 2:self.i + 2 + n]
            if len(h) != n or not re.fullmatch(r'[0-9A-Fa-f]+', h):
                self.err('bad \\%s escape' % c)
            self.i += 2 + n
            return chr(int(h, 16))
        self.err('unknown escape \\%s' % c)

    def basic(self):
        self.i += 1
        out = []
        while True:
            if self.i >= len(self.s) or self.s[self.i] == '\n':
                self.err('a string is not closed')
            c = self.s[self.i]
            if c == '"':
                self.i += 1
                return ''.join(out)
            if c == '\\':
                out.append(self._escape())
            else:
                out.append(c)
                self.i += 1

    def literal(self):
        j = self.s.find("'", self.i + 1)
        nl = self.s.find('\n', self.i + 1)
        if j < 0 or (0 <= nl < j):
            self.err('a string is not closed')
        out = self.s[self.i + 1:j]
        self.i = j + 1
        return out

    def _close(self, q):
        """At a run of quotes that ends a multi-line string: up to two extra quotes belong to the string."""
        n = 0
        while self.s[self.i + n:self.i + n + 1] == q:
            n += 1
        if n < 3:
            return None
        n = min(n, 5)
        self.i += n
        return q * (n - 3)

    def ml_basic(self):
        self.i += 3
        if self.at('\n'):
            self.i += 1
        out = []
        while True:
            if self.i >= len(self.s):
                self.err('a """ string is not closed')
            if self.at('"""'):
                tail = self._close('"')
                return ''.join(out) + tail
            c = self.s[self.i]
            if c == '\\':
                m = re.match(r'\\[ \t]*\n[ \t\n]*', self.s[self.i:])
                if m:                                      # line-ending backslash: drop it and the white space
                    self.i += m.end()
                    continue
                out.append(self._escape())
            else:
                out.append(c)
                self.i += 1

    def ml_literal(self):
        self.i += 3
        if self.at('\n'):
            self.i += 1
        j = self.s.find("'''", self.i)
        if j < 0:
            self.err("a ''' string is not closed")
        out = self.s[self.i:j]
        self.i = j
        return out + self._close("'")

    def array(self):
        self.i += 1
        out = []
        while True:
            self.ws_nl()
            if self.at(']'):
                self.i += 1
                return out
            out.append(self.value())
            self.ws_nl()
            if self.at(','):
                self.i += 1
            elif self.at(']'):
                self.i += 1
                return out
            else:
                self.err("expected ',' or ']' in an array")

    def inline(self):
        self.i += 1
        t = {}
        self.ws()
        if self.at('}'):
            self.i += 1
            return t
        while True:
            keys = self.key()
            if not self.at('='):
                self.err("expected '=' in an inline table")
            self.i += 1
            self.ws()
            self.put(t, keys, self.value())
            self.ws()
            if self.at(','):
                self.i += 1
            elif self.at('}'):
                self.i += 1
                return t
            else:
                self.err("expected ',' or '}' in an inline table")

    # ---------------------------------------------------------------- tables
    def walk(self, d, keys):
        for k in keys:
            if k not in d:
                d[k] = {}
            d = d[k]
            if isinstance(d, list):
                if not d or not isinstance(d[-1], dict):
                    self.err('%r is not a table' % k)
                d = d[-1]
            elif not isinstance(d, dict):
                self.err('%r is already a value, not a table' % k)
        return d

    def put(self, d, keys, v):
        t = self.walk(d, keys[:-1])
        if keys[-1] in t:
            self.err('%r is set twice' % '.'.join(keys))
        t[keys[-1]] = v

    def parse(self):
        root = {}
        cur = root
        while True:
            self.ws_nl()
            if self.i >= len(self.s):
                return root
            if self.at('[['):
                self.i += 2
                keys = self.key()
                if not self.at(']]'):
                    self.err("expected ']]'")
                self.i += 2
                self.eol()
                parent = self.walk(root, keys[:-1])
                arr = parent.setdefault(keys[-1], [])
                if not isinstance(arr, list):
                    self.err('%r is already a table, not an array of tables' % '.'.join(keys))
                cur = {}
                arr.append(cur)
            elif self.at('['):
                self.i += 1
                keys = self.key()
                if not self.at(']'):
                    self.err("expected ']'")
                self.i += 1
                self.eol()
                cur = self.walk(root, keys)
            else:
                keys = self.key()
                if not self.at('='):
                    self.err("expected '=' after the key %r" % '.'.join(keys))
                self.i += 1
                self.ws()
                self.put(cur, keys, self.value())
                self.eol()


def loads(text):
    """Read TOML text into a dict, like tomllib.loads."""
    return _Parser(text).parse()
