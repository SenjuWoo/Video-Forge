"""Video-Forge: editorial video finishing (reframe, loudness, platform exports, captions, burn-in,
thumbnails, HTML renders).

Sibling of AssetForge. AssetForge owns asset-video (loops, retimes, timecode, frames);
Video-Forge owns finishing a clip for viewers. Providers are detected and called,
never installed or modified by this package.
"""

__version__ = "0.3.1"
