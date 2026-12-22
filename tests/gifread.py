# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""A small GIF reader for the tests: size, loop flag, and every frame as it is shown."""
import struct


def _blocks(b, i):
    out = bytearray()
    while b[i]:
        out += b[i + 1:i + 1 + b[i]]
        i += b[i] + 1
    return bytes(out), i + 1


def _lzw(data, low):
    clear, end = 1 << low, (1 << low) + 1
    out, table, size, prev = bytearray(), [], low + 1, None
    acc = bits = pos = 0
    while True:
        while bits < size:
            if pos >= len(data):
                return out
            acc |= data[pos] << bits
            bits += 8
            pos += 1
        code = acc & ((1 << size) - 1)
        acc >>= size
        bits -= size
        if code == clear:
            table = [bytes([i]) for i in range(clear)] + [b'', b'']
            size, prev = low + 1, None
            continue
        if code == end:
            return out
        if prev is None:
            entry = table[code]
        else:
            entry = table[code] if code < len(table) else prev + prev[:1]
            if len(table) < 4096:
                table.append(prev + entry[:1])
                if len(table) == 1 << size and size < 12:
                    size += 1
        out += entry
        prev = entry


def read(path, pixels=False):
    """{'size', 'loop', 'delays' (centiseconds), 'frames' (RGB bytes per frame, when pixels)}."""
    b = path.read_bytes()
    assert b[:6] == b'GIF89a', b[:6]
    w, h, flags = struct.unpack('<HHB', b[6:11])
    i = 13
    glob = b''
    if flags & 0x80:
        glob = b[i:i + 3 * (2 << (flags & 7))]
        i += len(glob)
    canvas = bytearray(w * h * 3)
    got = {'size': (w, h), 'loop': None, 'delays': [], 'frames': []}
    clear = None
    while b[i] != 0x3B:
        if b[i] == 0x21:
            label = b[i + 1]
            if label == 0xF9:
                packed, delay, index = struct.unpack('<BHB', b[i + 3:i + 7])
                clear = index if packed & 1 else None
                got['delays'].append(delay)
                i += 8
                continue
            if label == 0xFF and b[i + 3:i + 14] == b'NETSCAPE2.0':
                got['loop'] = struct.unpack('<H', b[i + 16:i + 18])[0]
            _, i = _blocks(b, i + 2)
            continue
        assert b[i] == 0x2C, 'bad block %#x' % b[i]
        x, y, fw, fh, packed = struct.unpack('<HHHHB', b[i + 1:i + 10])
        i += 10
        table = glob
        if packed & 0x80:
            table = b[i:i + 3 * (2 << (packed & 7))]
            i += len(table)
        low = b[i]
        data, i = _blocks(b, i + 1)
        if pixels:
            index = _lzw(data, low)
            assert len(index) == fw * fh, (len(index), fw, fh)
            for row in range(fh):
                at = ((y + row) * w + x) * 3
                for col, v in enumerate(index[row * fw:(row + 1) * fw]):
                    if v != clear:
                        canvas[at + col * 3:at + col * 3 + 3] = table[v * 3:v * 3 + 3]
            got['frames'].append(bytes(canvas))
        clear = None
    return got
