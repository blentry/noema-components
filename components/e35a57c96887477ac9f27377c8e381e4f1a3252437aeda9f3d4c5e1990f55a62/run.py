"""Ordinary Python driver for a single explicitly scoped OWL 2 DL query."""

from reasoning import evaluate


def run(inputs, parameters):
    return {"result": evaluate(inputs["request"], parameters)}
