"""Use a supplied optional value exactly when it is present."""


def select(inputs, parameters):
    return {name: value is not None for name, value in inputs.items()}
