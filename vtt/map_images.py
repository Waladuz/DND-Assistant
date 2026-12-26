from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from .errors import VttError, invalid

MAX_UPLOAD = 12 * 1024 * 1024
MAX_PIXELS = 24_000_000
TEXTURE_EDGE = 4096
PORTRAIT_EDGE = 256


@dataclass(frozen=True)
class Raster:
    data: bytes
    width: int
    height: int


def decode_map(raw: bytes) -> Raster:
    if len(raw) > MAX_UPLOAD:
        raise VttError(413, "map_image_size", "Das Kartenbild darf höchstens 12 MB groß sein.")
    return decode_raster(raw, TEXTURE_EDGE)


def decode_portrait(raw: bytes) -> Raster:
    if len(raw) > MAX_UPLOAD:
        raise VttError(413, "portrait_image_size", "Das Tokenbild darf höchstens 12 MB groß sein.")
    return decode_raster(raw, PORTRAIT_EDGE, square=True)


def decode_raster(raw: bytes, edge: int, *, square: bool = False) -> Raster:
    try:
        with Image.open(BytesIO(raw), formats=("PNG", "JPEG", "WEBP")) as source:
            if source.width * source.height > MAX_PIXELS or getattr(source, "is_animated", False):
                raise invalid("Verwende ein Einzelbild mit höchstens 24 Megapixeln.")
            image = ImageOps.exif_transpose(source)
            mode = "RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB"
            if square:
                side = min(edge, *image.size)
                image = ImageOps.fit(image.convert(mode), (side, side), Image.Resampling.LANCZOS)
            else:
                image.thumbnail((edge, edge), Image.Resampling.LANCZOS)
            converted = Image.new(mode, image.size)
            converted.paste(image.convert(mode))
            output = BytesIO()
            converted.save(output, format="WEBP", quality=90, method=3)
            return Raster(output.getvalue(), converted.width, converted.height)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError):
        raise invalid("Das Bild konnte nicht gelesen werden. Unterstützt sind PNG, JPEG und WebP.") from None
