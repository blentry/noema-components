"""Canonical Roman numerals, 1 through 3999."""
def encode(number):
    if type(number) is not int or not 1 <= number <= 3999:
        raise ValueError("number must be an integer from 1 through 3999")
    symbols = ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"),
               (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"),
               (5, "V"), (4, "IV"), (1, "I"))
    parts = []
    for value, symbol in symbols:
        count, number = divmod(number, value)
        parts.append(symbol * count)
    return "".join(parts)
