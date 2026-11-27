"""Loads app config. CI currently fails because the runner image is
missing pyyaml (ModuleNotFoundError: No module named 'yaml')."""
import yaml


def load(path):
    with open(path) as f:
        return yaml.safe_load(f)
