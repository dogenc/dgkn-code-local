"""Small, explicit translations. Never translate file contents or tool output."""
import os


def tr(de, en):
    return en if os.getenv("DGKN_LANG") == "en" else de
