"""Select the mass properties for one longitudinal model per route."""


def run(inputs, parameters):
    train = inputs["request"]["train"]
    return {"request": {
        "mass_kg": train["mass_kg"],
        "rotating_mass_kg": train.get("rotating_mass_kg", 0),
    }}
