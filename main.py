from itertools import groupby
from os import listdir


def append_ones(data):
    result = bytearray(b'1' * (2 * len(data)))
    result[::2] = data
    return result


def encode_block(data, ones):
    n = len(data)
    word = int.from_bytes(data, 'little')
    high = ones << 7
    # Each lane's high bit is set iff its byte differs from the next one.
    # The last byte compares against zero, which isn't an input letter.
    ends = ((word ^ (word >> 8)) + (high - ones)) & high
    if ends == high:
        return append_ones(data)
    if ends.bit_count() * 64 < n:
        parts = []
        start = 0
        for marker in ends.to_bytes(n, 'little').split(b'\x80')[:-1]:
            size = len(marker) + 1
            parts.append(data[start:start + 1] + str(size).encode())
            start += size
        return b''.join(parts)

    # link selects lanes connected to a predecessor by an unbroken run.
    # Doubling the span computes all lengths together, saturating at 32.
    link = ((high ^ ends) << 1) * 255
    counts = ones
    for shift in (8, 16, 32):
        counts += (counts << shift) & link
        link &= link << shift
    wide = bool(link)
    if wide:
        counts += (counts << 64) & link
        link &= link << 64
        if link:
            counts += (counts << 128) & link

    keep = (ends >> 7) * 255
    digits = (counts & keep).to_bytes(n, 'little')
    letters = (word & keep).to_bytes(n, 'little')
    units = digits.translate(b'\0' + b'1234567890' * 3 + b'1+' + bytes(223))
    if not wide:
        result = bytearray(2 * n)
        result[::2] = letters
        result[1::2] = units
        return result.translate(None, b'\0')

    result = bytearray(3 * n)
    result[::3] = letters
    result[1::3] = digits.translate(bytes(10) + b'1' * 10 + b'2' * 10 + b'33' + bytes(224))
    result[2::3] = units
    packed = result.translate(None, b'\0')
    pieces = packed.split(b'+')
    if len(pieces) == 1:
        return packed

    # A '+' follows each run that reached saturation. The preceding end
    # marker gives its exact length, even when it started at byte zero.
    markers = ends.to_bytes(n, 'little')
    pos = -1
    parts = []
    for head in pieces[:-1]:
        pos = digits.find(b'\x20', pos + 1)
        parts.append(head)
        parts.append(str(pos - markers.rfind(b'\x80', 0, pos)).encode())
    parts.append(pieces[-1])
    return b''.join(parts)


def encode(data):
    n = len(data)
    first = data[:1]
    if n == 1 or (data[0] == data[1] and data == first * n):
        return first + str(n).encode()
    if n < 96:
        return b''.join(bytes((ch,)) + str(len(list(run))).encode() for ch, run in groupby(data))

    step = 32768
    ones = int.from_bytes(b'\x01' * step, 'little')
    parts = []
    start = 0
    while start < n:
        end = min(start + step, n)
        block = data[start:end]
        if end < n and data[end - 1] == data[end]:
            # Move the cut left to a run boundary. If the run spans the
            # whole block, skip more matching blocks and consume its tail.
            letter = data[end:end + 1]
            block = block.rstrip(letter)
            if not block:
                repeated = letter * step
                while data.startswith(repeated, end):
                    end += step
                tail = data[end:end + step]
                end += len(tail) - len(tail.lstrip(letter))
                parts.append(letter + str(end - start).encode())
                start = end
                continue
            end = start + len(block)
        parts.append(encode_block(block, ones >> (8 * (step - len(block)))))
        start = end
    return b''.join(parts)


name, = listdir('/input')
with open('/input/' + name, 'rb') as source:
    data = source.read(900002).rstrip(b'\r\n')
with open('/output/' + name[:-3] + '.out', 'wb') as target:
    target.write(encode(data))
