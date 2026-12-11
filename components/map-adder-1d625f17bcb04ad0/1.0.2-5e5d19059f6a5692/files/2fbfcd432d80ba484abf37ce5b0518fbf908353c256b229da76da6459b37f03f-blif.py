"""Read and measure combinational, single-model BLIF truth-table networks."""

from collections import deque
from hashlib import sha256
import os
import re
from subprocess import run

SIGNAL = re.compile(r"[A-Za-z0-9_$:/@+~.\[\]-]+")
ABC = "yosys-abc"


def logical_lines(data):
    continued = ""
    for line in data.decode("ascii").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        if line.endswith("\\"):
            continued += line[:-1] + " "
        else:
            yield (continued + line).split()
            continued = ""
    if continued:
        raise ValueError("unfinished BLIF line continuation")


def read(data, lut_limit=None):
    """Validate the circuit and compute depth and reachable table count."""
    if lut_limit is not None and len(data) > 4 * 1024 * 1024:
        raise ValueError("BLIF exceeds 4 MiB")
    lines = iter(logical_lines(data))
    declarations = [next(lines, []) for _ in range(3)]
    if any(not line or line[0] != directive
           for line, directive in zip(declarations, (".model", ".inputs", ".outputs"))):
        raise ValueError("expected one model, inputs declaration and outputs declaration")
    (_, *model), (_, *inputs), (_, *outputs) = declarations
    if len(model) != 1 or any(not SIGNAL.fullmatch(s) for s in model + inputs + outputs):
        raise ValueError("invalid BLIF model or signal name")
    if len(set(inputs)) != len(inputs) or len(set(outputs)) != len(outputs):
        raise ValueError("duplicate BLIF port")
    tables = {}
    pins = None
    rows = 0
    polarity = None
    for tokens in lines:
        directive, *args = tokens
        if directive == ".end" and not args and next(lines, None) is None:
            break
        if directive == ".names":
            if not args or any(not SIGNAL.fullmatch(s) for s in args):
                raise ValueError("invalid .names signature")
            *pins, signal = args
            if signal in tables or signal in inputs:
                raise ValueError(f"multiple drivers for {signal}")
            if lut_limit is not None and len(pins) > lut_limit:
                raise ValueError(f"{signal} has more than {lut_limit} inputs")
            tables[signal] = tuple(pins)
            rows = 0
            polarity = None
            continue
        if directive.startswith(".") or pins is None:
            raise ValueError("unexpected BLIF directive or row")
        rows += 1
        if pins:
            if len(tokens) != 2 or len(tokens[0]) != len(pins) or set(tokens[0]) - set("01-"):
                raise ValueError("invalid BLIF cube")
        elif len(tokens) != 1 or rows > 1:
            raise ValueError("invalid BLIF constant")
        if tokens[-1] not in {"0", "1"} or polarity not in (None, tokens[-1]):
            raise ValueError("invalid or mixed cube polarity")
        if lut_limit is not None and rows > 64:
            raise ValueError("a LUT has over 64 rows")
        polarity = tokens[-1]
    else:
        raise ValueError("expected a final .end")
    if lut_limit is not None and len(tables) > 20_000:
        raise ValueError("BLIF exceeds 20,000 tables")
    depth = dict.fromkeys(inputs, 0)
    users = {signal: [] for signal in (*inputs, *tables)}
    missing = {}
    for signal, pins in tables.items():
        missing[signal] = len(pins)
        for pin in pins:
            if pin not in users:
                raise ValueError(f"undriven signal {pin}")
            users[pin].append(signal)
    ready = deque([*inputs, *(s for s, pins in tables.items() if not pins)])
    while ready:
        signal = ready.popleft()
        if signal in tables:
            depth[signal] = 1 + max(depth[p] for p in tables[signal]) if tables[signal] else 0
        for user in users[signal]:
            missing[user] -= 1
            if missing[user] == 0:
                ready.append(user)
    if len(depth) != len(users):
        raise ValueError("BLIF contains a cycle")
    reached = set()
    pending = list(outputs)
    while pending:
        signal = pending.pop()
        if signal not in users:
            raise ValueError(f"undriven output {signal}")
        if signal in tables and signal not in reached:
            reached.add(signal)
            pending.extend(tables[signal])
    metrics = {
        "lut_count": len(reached),
        "lut_depth": max((depth[s] for s in outputs), default=0),
        "constant_drivers": sum(not tables[s] for s in reached),
        "dead_tables": len(tables) - len(reached),
        "max_fanin": max((len(pins) for pins in tables.values()), default=0),
        "inputs": len(inputs),
        "outputs": len(outputs),
    }
    return model[0], inputs, outputs, metrics


def digest(data):
    return sha256(data).hexdigest()


def abc(directory, script, timeout=120):
    result = run(
        [ABC, "-c", script], cwd=directory, text=True, stdout=-1, stderr=-2,
        timeout=timeout, check=True, env={**os.environ, "LC_ALL": "C"},
    )
    return result.stdout
