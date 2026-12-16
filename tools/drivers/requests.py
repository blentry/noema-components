"""Select explicitly named request fields for a scientific sub-process."""


def select(inputs, parameters):
    return {"request": {key: inputs["request"][key] for key in parameters["fields"]}}


def acquisition(inputs, parameters):
    return {"request": inputs["request"]["acquisition"]}


def condition(inputs, parameters):
    return {
        "request": {
            **inputs["request"]["signal_chain"],
            "acquired_segment": inputs["segment"],
        }
    }
