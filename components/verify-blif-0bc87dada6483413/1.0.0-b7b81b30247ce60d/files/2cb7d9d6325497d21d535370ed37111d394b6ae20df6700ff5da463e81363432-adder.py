"""Synthesize a segmented two-operand unsigned adder directly into LUTs."""

from functools import cache
from itertools import product


def network(model, inputs, outputs, operands, sums, carry_out, blocks, split):
    """Emit sum LUTs and sparse carry lookahead at the requested block boundaries."""
    a, b = operands
    tables = {}

    def lut(pins, function, name=None):
        # None denotes a fixed zero. It consumes no LUT pin.
        used = [pin for pin in pins if pin is not None]
        if len(used) > 6:
            raise ValueError("carry construction exceeded six pins")
        if name is None:
            name = f"lut_internal_{len(tables)}"
            while name in inputs or name in outputs or name in tables:
                name += "_"
        if name in inputs or name in tables:
            raise ValueError(f"multiple drivers for {name}")
        rows = []
        for bits in product((0, 1), repeat=len(used)):
            incoming = iter(bits)
            if function(*(0 if pin is None else next(incoming) for pin in pins)):
                rows.append("".join(map(str, bits)) + " 1")
        tables[name] = used, rows
        return name

    def bit_pins(low, high):
        return [pin for pair in zip(a[low:high], b[low:high]) for pin in pair]

    def carry(cin, bits):
        for x, y in zip(bits[::2], bits[1::2]):
            cin = int(x + y + cin >= 2)
        return cin

    @cache
    def propagate(low, high):
        if high - low <= 3:
            return lut(bit_pins(low, high), lambda *bits: all(x ^ y for x, y in zip(bits[::2], bits[1::2])))
        group = 3
        while high - low > 6 * group:
            group *= 6
        return lut([propagate(i, min(i + group, high)) for i in range(low, high, group)], all_bits)

    @cache
    def generate(low, high):
        size = high - low
        if size <= 3:
            return lut(bit_pins(low, high), lambda *bits: carry(0, bits))
        if size <= split:
            return lut([generate(low, high - 2), *bit_pins(high - 2, high)], lambda cin, *bits: carry(cin, bits))
        step = (size + 2) // 3
        ranges = [(i, min(i + step, high)) for i in range(low, high, step)]
        pins = [generate(*ranges[0])]
        for interval in ranges[1:]:
            pins.extend((generate(*interval), propagate(*interval)))
        return lut(pins, combine_groups)

    def combine_groups(cin, *pairs):
        for gen, prop in zip(pairs[::2], pairs[1::2]):
            cin = gen or prop and cin
        return cin

    def all_bits(*bits):
        return all(bits)

    def combine(cin, gen, prop):
        return gen or prop and cin

    cin = None
    low = 0
    for block_index, size in enumerate(blocks):
        high = low + size
        incoming = cin
        for i in range(low, high, 2):
            lut([incoming, *bit_pins(i, i + 1)], lambda c, x, y: c ^ x ^ y, sums[i])
            if i + 1 < high:
                lut([incoming, *bit_pins(i, i + 2)],
                    lambda c, x, y, u, v: carry(c, (x, y)) ^ u ^ v, sums[i + 1])
            end = min(i + 2, high)
            if end < high or high == len(a):
                incoming = lut([incoming, *bit_pins(i, end)], lambda c, *bits: carry(c, bits),
                               carry_out if end == len(a) else None)
        if block_index == 0 and high < len(a):
            cin = generate(low, high)
        elif high < len(a):
            cin = lut([cin, generate(low, high), propagate(low, high)], combine)
        low = high

    needed = set(outputs)
    for name, (pins, rows) in reversed(tables.items()):
        if name in needed:
            needed.update(pins)
    lines = [f".model {model}", ".inputs " + " ".join(inputs), ".outputs " + " ".join(outputs)]
    for name, (pins, rows) in tables.items():
        if name in needed:
            lines.append(".names " + " ".join([*pins, name]))
            lines.extend(rows)
    return ("\n".join([*lines, ".end"]) + "\n").encode("ascii")
