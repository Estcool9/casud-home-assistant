"""Compatibility entry point; the implementation is in the portable engine."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"custom_components"/"casud"))
from engine.pdf_extract import *  # noqa: F403
