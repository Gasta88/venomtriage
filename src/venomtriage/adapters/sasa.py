"""Stub — raises ModuleNotFoundError if dependencies not installed."""


def compute_sasa(*args, **kwargs):
    raise ModuleNotFoundError(
        "FreeSASA/Biopython not installed. "
        "Install with: pip install venomtriage[structure]"
    )
