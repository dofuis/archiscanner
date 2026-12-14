"""Capture and count visible soul stones in the selected grid."""
import ctypes
import io
import os
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageGrab

ASSETS = Path(__file__).parent / "assets"
USER32 = ctypes.windll.user32
USER32.GetForegroundWindow.restype = wintypes.HWND
USER32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
USER32.GetCursorPos.restype = wintypes.BOOL
USER32.GetSystemMetrics.argtypes = [ctypes.c_int]
USER32.GetSystemMetrics.restype = ctypes.c_int


def capture(rect):
    x, y, width, height = rect
    return np.asarray(ImageGrab.grab((x, y, x + width, y + height), all_screens=True))


def capture_cursor_region(width=1100, height=760):
    """Capture a large local crop around the cursor without saving or uploading it."""
    point = wintypes.POINT()
    if not USER32.GetCursorPos(ctypes.byref(point)):
        raise OSError("Cannot read the mouse position.")
    left_edge = USER32.GetSystemMetrics(76)
    top_edge = USER32.GetSystemMetrics(77)
    screen_width = USER32.GetSystemMetrics(78)
    screen_height = USER32.GetSystemMetrics(79)
    left = max(left_edge, point.x - width // 2)
    top = max(top_edge, point.y - height // 2)
    right = min(left_edge + screen_width, left + width)
    bottom = min(top_edge + screen_height, top + height)
    image = ImageGrab.grab((left, top, right, bottom), all_screens=True)
    return image, (left, top, right, bottom), (point.x, point.y)


def tesseract_paths():
    base = (Path(sys._MEIPASS) if getattr(sys, "frozen", False)
            else Path(__file__).resolve().parent / "build" / "vendor")
    directory = base / "tesseract"
    return directory / "tesseract.exe", directory / "tessdata"


def read_cursor_tooltip():
    image, bounds, cursor = capture_cursor_region()
    executable, tessdata = tesseract_paths()
    if not executable.exists() or not (tessdata / "fra.traineddata").exists():
        raise FileNotFoundError("Fast Farm OCR files are missing. Rebuild the app with the Windows build script.")
    # OCR only needs contrast, not RGB color. A grayscale PNG is smaller to
    # encode and decode while preserving the full cursor-centered scan area.
    png = io.BytesIO()
    image.convert("L").save(png, format="PNG", optimize=False)
    environment = os.environ.copy()
    environment["TESSDATA_PREFIX"] = str(tessdata)
    environment["OMP_THREAD_LIMIT"] = "1"
    process = subprocess.run(
        [str(executable), "stdin", "stdout", "--tessdata-dir", str(tessdata),
         "-l", "fra", "--oem", "1", "--psm", "11"],
        input=png.getvalue(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=10, check=False, env=environment,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if process.returncode:
        detail = process.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(detail or "Tesseract could not read the tooltip.")
    return process.stdout.decode("utf-8", errors="replace"), bounds, cursor


def window_rect(widget):
    rect = wintypes.RECT()
    if not USER32.GetWindowRect(wintypes.HWND(int(widget.winId())), ctypes.byref(rect)):
        raise OSError("Cannot read the overlay position.")
    return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top


def normalize(glyph):
    return cv2.resize(glyph, (12, 18), interpolation=cv2.INTER_AREA).astype("float32") / 255


class StoneCounter:
    def __init__(self):
        self.templates = {
            kind: np.asarray(Image.open(ASSETS / (kind + ".png")).convert("RGB"))
            for kind in ("archi", "boss")
        }
        self.digits = []
        for font_name in ("arial.ttf", "segoeui.ttf", "calibri.ttf"):
            for size in (9, 10, 11, 13, 18):
                try:
                    font = ImageFont.truetype(font_name, size)
                except OSError:
                    continue
                for digit in "0123456789":
                    glyph = Image.new("L", (30, 30))
                    ImageDraw.Draw(glyph).text((1, 1), digit, font=font, fill=255)
                    glyph = glyph.point(lambda value: 255 if value >= 125 else 0)
                    self.digits.append((digit, normalize(np.asarray(glyph.crop(glyph.getbbox())))))
        if not self.digits:
            raise OSError("No supported Windows font was found for reading stone quantities.")
        self.digits.append(("2", normalize(np.asarray(Image.open(ASSETS / "two.png").convert("L")))))

    def count(self, image, kind, scale=1):
        template = self.templates[kind]
        hits = []
        for factor in (0.75, 0.85, 0.92, 1, 1.08, 1.18, 1.33, 1.5):
            ratio = scale * factor
            width, height = max(4, round(template.shape[1] * ratio)), max(4, round(template.shape[0] * ratio))
            if image.shape[0] < height or image.shape[1] < width:
                continue
            resized = cv2.resize(template, (width, height))
            response = cv2.matchTemplate(image, resized, cv2.TM_CCOEFF_NORMED)
            peaks = (response >= .78) & (response == cv2.dilate(response, np.ones((5, 5), np.uint8)))
            for y, x in zip(*np.where(peaks)):
                patch = image[y:y + height, x:x + width]
                if np.mean(np.abs(patch.astype("float32") - resized)) < 51:
                    hits.append((float(response[y, x]), x, y, ratio))
        slots = []
        total = 0
        for _, x, y, ratio in sorted(hits, reverse=True):
            if any(abs(x - sx) < 15 * ratio and abs(y - sy) < 15 * ratio for sx, sy in slots):
                continue
            slots.append((x, y))
            total += self.quantity(image, x, y, ratio)
        return total

    def quantity(self, image, x, y, scale):
        # The game draws white digits over the top-left of each occupied slot.
        left, top = max(0, x - round(8 * scale)), max(0, y - round(4 * scale))
        region = image[top:y + round(7 * scale), left:x + round(8 * scale)]
        if not region.size:
            raise ValueError("A stone is cut off by the scan area.")
        mask = ((region.min(axis=2) > 138) & (np.ptp(region, axis=2) < 47)).astype("uint8") * 255
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        glyphs = []
        for index in range(1, count):
            gx, gy, width, height, area = stats[index]
            if height < max(4, round(5 * scale)) or width > 9 * scale or area < 5:
                continue
            if gx > 8 * scale and not glyphs:
                continue
            glyphs.append((gx, gy, width, height, index))
        digits = []
        for gx, gy, width, height, index in sorted(glyphs):
            if not digits and gx > 7 * scale:
                break
            glyph = normalize((labels[gy:gy + height, gx:gx + width] == index).astype("uint8") * 255)
            distance, digit = min((float(np.mean(np.abs(model - glyph))), digit)
                                  for digit, model in self.digits)
            if distance > .40:
                raise ValueError("Unreadable stack quantity. Adjust the area or inspect the result.")
            digits.append(digit)
        return int("".join(digits)) if digits else 1
