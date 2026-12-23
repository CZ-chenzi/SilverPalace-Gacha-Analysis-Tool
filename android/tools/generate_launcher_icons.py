"""Generate the Android launcher icons from the supplied portrait.

Android 8+ uses the adaptive icon (a lilac gradient behind the portrait).
Android 7 uses the legacy rounded-square PNGs. Run with Pillow installed:

    python android/tools/generate_launcher_icons.py
"""

from pathlib import Path

from PIL import Image, ImageDraw


ANDROID_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ANDROID_ROOT.parent
SOURCE = ANDROID_ROOT / "tools" / "icon-source.png"
RES = ANDROID_ROOT / "app" / "src" / "main" / "res"
DOC_ICON = REPO_ROOT / "docs" / "app-icon.png"

# Keep these colors in sync with drawable/ic_launcher_background.xml.
GRADIENT_START = (246, 242, 255)  # #F6F2FF
GRADIENT_END = (199, 188, 232)  # #C7BCE8

DENSITIES = {
    "mdpi": 1.0,
    "hdpi": 1.5,
    "xhdpi": 2.0,
    "xxhdpi": 3.0,
    "xxxhdpi": 4.0,
}
LEGACY_SIZE_DP = 48
CORNER_RADIUS_RATIO = 0.225
ADAPTIVE_LAYER_DP = 108
ADAPTIVE_VIEWPORT_DP = 72
MASK_SUPERSAMPLE = 4

PORTRAIT = Image.open(SOURCE).convert("RGBA")


def resize_portrait(size: int) -> Image.Image:
    """Resize with premultiplied alpha so the cut-out edges stay clean."""
    return (
        PORTRAIT.convert("RGBa")
        .resize((size, size), Image.Resampling.LANCZOS)
        .convert("RGBA")
    )


def render_gradient(size: int) -> Image.Image:
    """Top-left to bottom-right lilac gradient, matching the Android drawable."""
    background = Image.new("RGBA", (size, size))
    pixels = background.load()
    span = max(1, 2 * (size - 1))
    for y in range(size):
        for x in range(size):
            t = (x + y) / span
            color = tuple(
                round(start + (end - start) * t)
                for start, end in zip(GRADIENT_START, GRADIENT_END)
            )
            pixels[x, y] = (*color, 255)
    return background


def rounded_mask(size: int) -> Image.Image:
    large = size * MASK_SUPERSAMPLE
    mask = Image.new("L", (large, large), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, large - 1, large - 1),
        radius=round(large * CORNER_RADIUS_RATIO),
        fill=255,
    )
    return mask.resize((size, size), Image.Resampling.LANCZOS)


def render_legacy(size: int) -> Image.Image:
    """Opaque portrait for Android 7, clipped to the familiar rounded square."""
    result = Image.alpha_composite(render_gradient(size), resize_portrait(size))
    result.putalpha(rounded_mask(size))
    return result


def render_adaptive_foreground(scale: float) -> Image.Image:
    """Portrait in the 72dp viewport of a transparent 108dp adaptive layer."""
    layer_size = round(ADAPTIVE_LAYER_DP * scale)
    art_size = round(ADAPTIVE_VIEWPORT_DP * scale)
    offset = (layer_size - art_size) // 2
    art = resize_portrait(art_size)
    # Round the artwork itself too: launchers that zoom the adaptive layer
    # should reveal the gradient, never a hard square edge.
    art.putalpha(rounded_mask(art_size))
    layer = Image.new("RGBA", (layer_size, layer_size), (0, 0, 0, 0))
    layer.alpha_composite(art, (offset, offset))
    return layer


def main() -> None:
    for density, scale in DENSITIES.items():
        legacy_path = RES / f"mipmap-{density}" / "ic_launcher.png"
        legacy_path.parent.mkdir(parents=True, exist_ok=True)
        render_legacy(round(LEGACY_SIZE_DP * scale)).save(
            legacy_path, optimize=True
        )
        print(f"{legacy_path.relative_to(ANDROID_ROOT)}")

        foreground_path = (
            RES / f"drawable-{density}" / "ic_launcher_foreground.png"
        )
        foreground_path.parent.mkdir(parents=True, exist_ok=True)
        render_adaptive_foreground(scale).save(foreground_path, optimize=True)
        print(f"{foreground_path.relative_to(ANDROID_ROOT)}")

    # Small README header image, rendered from the same portrait pipeline.
    DOC_ICON.parent.mkdir(parents=True, exist_ok=True)
    render_legacy(256).save(DOC_ICON, optimize=True)
    print(f"{DOC_ICON.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
