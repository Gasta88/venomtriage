"""Stub — raises ModuleNotFoundError if dependencies not installed."""


def predict_mhci(*args, **kwargs):
    raise ModuleNotFoundError(
        "MHCflurry not installed. "
        "Install with: pip install venomtriage[mhci]"
    )
