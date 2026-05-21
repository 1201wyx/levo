"""
Run tests with:
    pytest tests/ -v
    pytest tests/test_auth.py -v

Run with coverage:
    pytest tests/ --cov=app --cov-report=term-missing

Skip slow/integration tests:
    pytest tests/ -v -m "not slow and not integration"
"""
