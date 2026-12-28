from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO

from PIL import Image

from .errors import invalid
from .models import BattleMap
from .play import boolean, integer

FOG_COLOR = (18, 23, 29)
FOG_OPACITY = 165


def read_mask(size: tuple[int, int], data: bytes | None) -> Image.Image | None:
    if data is None:
        return None
    with Image.open(BytesIO(data), formats=("PNG",)) as mask:
        if mask.mode != "1" or mask.size != size:
            raise RuntimeError("Invalid stored fog mask.")
        return mask.copy()


@dataclass(frozen=True)
class Visibility:
    enabled: bool
    mask: Image.Image | None = None

    def reveals(self, x: int, y: int) -> bool:
        if not self.enabled:
            return True
        return bool(self.mask and 0 <= x < self.mask.width and 0 <= y < self.mask.height and self.mask.getpixel((x, y)))


def visibility(board: BattleMap) -> Visibility:
    if not board.fog_enabled:
        return Visibility(False)
    return Visibility(True, read_mask((board.width, board.height), board.fog_mask))


def cell_edges(first: int, last: int, limit: int, cell: int, origin: int, radius: int = 0) -> tuple[int, int]:
    start = origin + ((min(first, last) - origin) // cell - radius) * cell
    end = origin + ((max(first, last) - origin) // cell + 1 + radius) * cell
    return max(0, start), min(limit, end)


def edit_area(board: BattleMap, data: dict) -> bool:
    if not board.fog_enabled:
        raise invalid("Aktiviere zuerst den Nebel für diese Karte.")
    x0 = integer(data["x0"], 0, board.width - 1, "Start X")
    y0 = integer(data["y0"], 0, board.height - 1, "Start Y")
    x1 = integer(data["x1"], 0, board.width - 1, "Ende X")
    y1 = integer(data["y1"], 0, board.height - 1, "Ende Y")
    revealed = boolean(data["revealed"])
    left, right = cell_edges(x0, x1, board.width, board.cell_width, board.origin_x)
    top, bottom = cell_edges(y0, y1, board.height, board.cell_height, board.origin_y)
    mask = read_mask((board.width, board.height), board.fog_mask)
    return paint_area(board, mask, (left, top, right, bottom), revealed)


def paint_area(board: BattleMap, mask: Image.Image | None, area: tuple[int, int, int, int], revealed: bool) -> bool:
    if mask is None:
        if not revealed:
            return False
        mask = Image.new("1", (board.width, board.height))
    value = 255 if revealed else 0
    if mask.crop(area).getextrema() == (value, value):
        return False
    mask.paste(value, area)
    if not revealed and mask.getbbox() is None:
        board.fog_mask = None
    else:
        encoded = BytesIO()
        mask.save(encoded, format="PNG")
        board.fog_mask = encoded.getvalue()
    return True


def area_around(board: BattleMap, x: int, y: int, radius: int) -> tuple[int, int, int, int]:
    left, right = cell_edges(x, x, board.width, board.cell_width, board.origin_x, radius)
    top, bottom = cell_edges(y, y, board.height, board.cell_height, board.origin_y, radius)
    return left, top, right, bottom


def reveal_around(board: BattleMap, mask: Image.Image | None, x: int, y: int) -> bool:
    return paint_area(board, mask, area_around(board, x, y, board.fog_reveal_radius), True)


@lru_cache(maxsize=2)
def player_image(size: tuple[int, int], original: bytes | None, mask_data: bytes | None) -> bytes:
    # Encode only composited pixels. Hidden art is absent from the returned raster.
    raster = Image.new("RGBA", size, (*FOG_COLOR, 255))
    if original is not None and mask_data is not None:
        with Image.open(BytesIO(original), formats=("WEBP",)) as source:
            raster.paste(source.convert("RGBA"), (0, 0), read_mask(size, mask_data))
    output = BytesIO()
    raster.save(output, format="WEBP", lossless=True, quality=30, method=0)
    return output.getvalue()


@lru_cache(maxsize=2)
def dm_overlay(size: tuple[int, int], mask_data: bytes | None) -> bytes:
    overlay = Image.new("RGBA", size, (*FOG_COLOR, FOG_OPACITY))
    mask = read_mask(size, mask_data)
    if mask is not None:
        overlay.putalpha(mask.convert("L").point([FOG_OPACITY] * 255 + [0]))
    output = BytesIO()
    overlay.save(output, format="PNG", compress_level=1)
    return output.getvalue()
