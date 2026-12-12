import warnings


def test_emits_deprecation_warning() -> None:
    warnings.warn("old api", DeprecationWarning, stacklevel=1)