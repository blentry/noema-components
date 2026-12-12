def decode(text):
    """Decode a canonical uppercase numeral."""
    digits = dict(I=1, V=5, X=10, L=50, C=100, D=500, M=1000)
    if type(text) is not str or not 1 <= len(text) <= 15 or any(c not in digits for c in text):
        raise ValueError("expected a canonical Roman numeral")
    values = [digits[c] for c in text]
    number = sum(-a if a < b else a for a, b in zip(values, values[1:] + [0]))
    if encode(number) != text:
        raise ValueError("expected a canonical Roman numeral")
    return number
