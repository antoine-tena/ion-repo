"""No table of its own: the register lives in code.

This module exists so that Django treats the app as having models: the test database then
creates the sample tables of `tests/privacy_models.py` (app label `privacy`, no migration).
"""
