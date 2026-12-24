"""The covers as the bookcase shows them: the leather lit, and the gold bright all the time.

Usage: python3 shelf.py   (after export.py; reads what it wrote)

The covers are drawn as dark leather with old gold, which is hard to read at the size of a book
on a shelf. The light is put into the pictures rather than laid over them in CSS, so a shelf still
fetches one picture for each book. Writes, under src/main/resources/static/img/books/:
  shelf/<site slug>.webp        600 x 900
  shelf/<site slug>-400.webp    400 x 600
"""
from pathlib import Path

from PIL import Image, ImageEnhance

BOOKS = Path(__file__).resolve().parents[2] / "src/main/resources/static/img/books"


def lit(cover, gilt):
    alpha = cover.getchannel("A")
    leather = ImageEnhance.Color(ImageEnhance.Brightness(cover.convert("RGB")).enhance(1.45)).enhance(1.12)
    gold = ImageEnhance.Contrast(ImageEnhance.Brightness(gilt.convert("RGB")).enhance(1.3)).enhance(1.05)
    leather.paste(gold, (0, 0), gilt.getchannel("A"))
    leather.putalpha(alpha)
    return leather


if __name__ == "__main__":
    (BOOKS / "shelf").mkdir(exist_ok=True)
    for path in sorted((BOOKS / "gilt").glob("*.webp")):
        cover = lit(Image.open(BOOKS / "covers" / path.name).convert("RGBA"), Image.open(path).convert("RGBA"))
        cover.save(BOOKS / "shelf" / path.name, quality=86, method=6)
        cover.resize((400, 600), Image.LANCZOS).save(BOOKS / "shelf" / f"{path.stem}-400.webp", quality=84, method=6)
