"""
conftest.py — Pytest configuration and shared fixtures.
Adds the project root to sys.path so all imports work correctly.
"""
import sys
from pathlib import Path

# Ensure project root is always on the path
sys.path.insert(0, str(Path(__file__).resolve().parent))
