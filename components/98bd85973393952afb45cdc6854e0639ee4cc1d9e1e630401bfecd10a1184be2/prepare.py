"""Select the mass properties for one longitudinal model per cycle."""


def run(inputs, parameters):
    vehicle = inputs["request"]["vehicle"]
    return {"request": {
        "mass_kg": vehicle["mass_kg"],
        "rotating_mass_kg": vehicle.get("rotating_mass_kg", 0),
    }}
