"""Limits shared by input schemas, tool bodies, and preview rendering."""

MAX_DIM = 1024
MAX_SCALE = 32
MAX_BATCH_PIXELS = 4096
MAX_FRAMES = 256
VIEW_TARGET = 512  # previews auto-upscale to roughly this size on the long edge
PALETTE_TOP_N = 16
MAX_BATCH_OPS = 128

MAX_FILMSTRIP_FRAMES = 64
MAX_ANIMATION_PIXELS = 16 * 1024 * 1024


def check_animation_pixels(pixels: int) -> None:
    if pixels > MAX_ANIMATION_PIXELS:
        raise ValueError(
            f"Animation output exceeds the {MAX_ANIMATION_PIXELS:,}-pixel budget. "
            "Reduce the scale or number of frames."
        )
