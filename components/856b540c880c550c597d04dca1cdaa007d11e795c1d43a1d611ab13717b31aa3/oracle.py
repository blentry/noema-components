"""Independent exact reference check for the pinned process invocation."""


def check(outputs: dict, parameters: dict) -> bool:
    request = parameters["inputs"]["request"]
    result = outputs.get("result")
    if not isinstance(request, dict) or not isinstance(result, dict):
        return False
    environment = result.get("environment")
    return (
        result.get("result") == parameters.get("reference")
        and isinstance(environment, dict)
        and "sha256:" + environment["entry_sha256"]
        == request.get(
            "entry_source_digest",
            "sha256:5c0242d211e77c4081e1e0eda11653db67924241c19db925a39592dc8dc8d198",
        )
        and environment.get("python") == request.get("expected_python_version")
        and environment.get("packages") == request.get("expected_packages")
    )
