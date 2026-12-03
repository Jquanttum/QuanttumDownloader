"""A small QR code encoder (byte mode, error-correction level M, versions 1-10) with no dependencies.

Used to show the pairing code for the phone remote. ``encode("text")`` returns a square list of rows of booleans
(True = dark module) without the blank border; the caller adds a four-module quiet zone when drawing.
"""

from __future__ import annotations

# version -> (EC codewords per block, [(block count, data codewords per block), ...]) for level M
_BLOCKS = {
    1: (10, [(1, 16)]), 2: (16, [(1, 28)]), 3: (26, [(1, 44)]), 4: (18, [(2, 32)]), 5: (24, [(2, 43)]),
    6: (16, [(4, 27)]), 7: (18, [(4, 31)]), 8: (22, [(2, 38), (2, 39)]), 9: (22, [(3, 36), (2, 37)]),
    10: (26, [(4, 43), (1, 44)]),
}
_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42],
          9: [6, 26, 46], 10: [6, 28, 50]}


class QRTooLong(ValueError):
    pass


def _data_capacity(version: int) -> int:
    return sum(n * d for n, d in _BLOCKS[version][1])


# -- Reed-Solomon over GF(256) ------------------------------------------------------------------------
_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _mul(a: int, b: int) -> int:
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _generator(degree: int) -> list[int]:
    poly = [1]
    for i in range(degree):
        nxt = [0] * (len(poly) + 1)
        for j, c in enumerate(poly):
            nxt[j] ^= c
            nxt[j + 1] ^= _mul(c, _EXP[i])
        poly = nxt
    return poly


def _remainder(data: list[int], degree: int) -> list[int]:
    gen = _generator(degree)
    rem = [0] * degree
    for byte in data:
        factor = byte ^ rem[0]
        rem = rem[1:] + [0]
        for i in range(degree):
            rem[i] ^= _mul(gen[i + 1], factor)
    return rem


def _bits(value: int, count: int) -> list[int]:
    return [(value >> i) & 1 for i in range(count - 1, -1, -1)]


def _codewords(payload: bytes, version: int) -> list[int]:
    capacity = _data_capacity(version)
    bits = _bits(0b0100, 4) + _bits(len(payload), 8 if version < 10 else 16)
    for byte in payload:
        bits += _bits(byte, 8)
    bits += [0] * min(4, capacity * 8 - len(bits))
    bits += [0] * (-len(bits) % 8)
    data = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = (0xEC, 0x11)
    while len(data) < capacity:
        data.append(pad[(len(data) - len(bits) // 8) % 2])
    ec_len, groups = _BLOCKS[version]
    blocks: list[list[int]] = []
    pos = 0
    for count, size in groups:
        for _ in range(count):
            blocks.append(data[pos:pos + size])
            pos += size
    ecs = [_remainder(b, ec_len) for b in blocks]
    out: list[int] = []
    for i in range(max(len(b) for b in blocks)):
        out += [b[i] for b in blocks if i < len(b)]
    for i in range(ec_len):
        out += [e[i] for e in ecs]
    return out


# -- matrix --------------------------------------------------------------------------------------------
class _Matrix:
    def __init__(self, version: int) -> None:
        self.version = version
        self.size = version * 4 + 17
        self.dark = [[False] * self.size for _ in range(self.size)]
        self.func = [[False] * self.size for _ in range(self.size)]
        self._function_patterns()

    def _set(self, x: int, y: int, value: bool) -> None:
        self.dark[y][x] = value
        self.func[y][x] = True

    def _function_patterns(self) -> None:
        n = self.size
        for i in range(n):
            self._set(6, i, i % 2 == 0)
            self._set(i, 6, i % 2 == 0)
        for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    x, y = cx + dx, cy + dy
                    if 0 <= x < n and 0 <= y < n:
                        self._set(x, y, max(abs(dx), abs(dy)) not in (2, 4))
        pos = _ALIGN[self.version]
        for i, cy in enumerate(pos):
            for j, cx in enumerate(pos):
                if (i == 0 and j == 0) or (i == 0 and j == len(pos) - 1) or (i == len(pos) - 1 and j == 0):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self._set(cx + dx, cy + dy, max(abs(dx), abs(dy)) != 1)
        self._format(0)          # reserve the format area (real bits are written once the mask is known)
        if self.version >= 7:
            rem = self.version
            for _ in range(12):
                rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
            bits = self.version << 12 | rem
            for i in range(18):
                a, b = n - 11 + i % 3, i // 3
                bit = bool((bits >> i) & 1)
                self._set(a, b, bit)
                self._set(b, a, bit)

    def _format(self, mask: int) -> None:
        n = self.size
        data = (0b00 << 3) | mask            # level M = 00
        rem = data
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        bits = (data << 10 | rem) ^ 0x5412
        bit = lambda i: bool((bits >> i) & 1)  # noqa: E731
        for i in range(6):
            self._set(8, i, bit(i))
        self._set(8, 7, bit(6))
        self._set(8, 8, bit(7))
        self._set(7, 8, bit(8))
        for i in range(9, 15):
            self._set(14 - i, 8, bit(i))
        for i in range(8):
            self._set(n - 1 - i, 8, bit(i))
        for i in range(8, 15):
            self._set(8, n - 15 + i, bit(i))
        self._set(8, n - 8, True)            # the always-dark module

    def place(self, data: list[int]) -> None:
        n, i = self.size, 0
        total = len(data) * 8
        for right in range(n - 1, 0, -2):
            if right == 6:
                right = 5
            for vert in range(n):
                for j in range(2):
                    x = right - j
                    y = (n - 1 - vert) if ((right + 1) & 2) == 0 else vert
                    if not self.func[y][x] and i < total:
                        self.dark[y][x] = bool((data[i >> 3] >> (7 - (i & 7))) & 1)
                        i += 1

    def mask(self, m: int) -> None:
        for y in range(self.size):
            for x in range(self.size):
                if self.func[y][x]:
                    continue
                inv = (
                    (x + y) % 2 == 0, y % 2 == 0, x % 3 == 0, (x + y) % 3 == 0, (x // 3 + y // 2) % 2 == 0,
                    x * y % 2 + x * y % 3 == 0, (x * y % 2 + x * y % 3) % 2 == 0, ((x + y) % 2 + x * y % 3) % 2 == 0,
                )[m]
                if inv:
                    self.dark[y][x] = not self.dark[y][x]

    def penalty(self) -> int:
        n, d = self.size, self.dark
        score = 0
        for grid in (d, [list(col) for col in zip(*d)]):          # rows, then columns
            for row in grid:
                run = 1
                for k in range(1, n):
                    if row[k] == row[k - 1]:
                        run += 1
                        if run == 5:
                            score += 3
                        elif run > 5:
                            score += 1
                    else:
                        run = 1
                text = "".join("1" if v else "0" for v in row)
                score += 40 * (text.count("10111010000") + text.count("00001011101"))
        for y in range(n - 1):
            for x in range(n - 1):
                if d[y][x] == d[y][x + 1] == d[y + 1][x] == d[y + 1][x + 1]:
                    score += 3
        dark = sum(v for row in d for v in row)
        score += 10 * (abs(dark * 20 - n * n * 10) // (n * n))
        return score


def encode(text: str) -> list[list[bool]]:
    """Return the QR matrix for ``text`` (UTF-8, error correction M)."""
    payload = text.encode("utf-8")
    version = next((v for v in range(1, 11)
                    if len(payload) <= _data_capacity(v) - (2 if v < 10 else 3)), None)
    if version is None:
        raise QRTooLong("Text is too long for this QR encoder")
    words = _codewords(payload, version)
    best: _Matrix | None = None
    best_score = 1 << 30
    best_mask = 0
    for m in range(8):
        mat = _Matrix(version)
        mat.place(words)
        mat.mask(m)
        mat._format(m)
        score = mat.penalty()
        if score < best_score:
            best, best_score, best_mask = mat, score, m
    assert best is not None
    return best.dark
