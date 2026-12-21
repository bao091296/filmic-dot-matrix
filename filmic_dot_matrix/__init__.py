"""
filmic_dot_matrix — Reusable Filmic Circular Dot-Matrix & Relaxing Loop Engine (v2.0).

Exports:
  - Optics & Compositing: DotMatrixRenderer, tone_grade_grid, composite_hero_rgba
  - Water & Reflections:  WaterEngine, make_anisotropic_fbm
  - Physics & Transitions: RigidPendulum, BirchCanopyEngine, ShoreGrassEngine, PerPixelTransitions
  - Foreground Weather:   ForegroundWeatherEngine
  - Layouts & Panoramas:  CodePanelRenderer, extend_panorama_non_mirrored
  - Pure Nature Audio:    NatureAudioEngine
  - Video Export & QC:    VideoExporter, save_qc_sheet
"""

from .audio import NatureAudioEngine
from .layout import CodePanelRenderer, extend_panorama_non_mirrored
from .optics import DotMatrixRenderer, composite_hero_rgba, tone_grade_grid
from .physics import (
    BirchCanopyEngine,
    PerPixelTransitions,
    RigidPendulum,
    ShoreGrassEngine,
    smoothstep,
    smoothstep_arr,
)
from .video import VideoExporter, save_qc_sheet
from .water import WaterEngine, make_anisotropic_fbm
from .weather import ForegroundWeatherEngine

__version__ = "2.0.0"

__all__ = [
    "__version__",
    "DotMatrixRenderer",
    "tone_grade_grid",
    "composite_hero_rgba",
    "WaterEngine",
    "make_anisotropic_fbm",
    "RigidPendulum",
    "BirchCanopyEngine",
    "ShoreGrassEngine",
    "PerPixelTransitions",
    "smoothstep",
    "smoothstep_arr",
    "ForegroundWeatherEngine",
    "CodePanelRenderer",
    "extend_panorama_non_mirrored",
    "NatureAudioEngine",
    "VideoExporter",
    "save_qc_sheet",
]
