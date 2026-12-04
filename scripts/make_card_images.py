"""Writes 640px-wide WebP copies of the residence photos for responsive srcset: python scripts/make_card_images.py"""
import pathlib
from PIL import Image

ASSETS = pathlib.Path(__file__).resolve().parents[1] / 'public' / 'experience' / 'assets'
OUT = ASSETS / 'v2'
OUT.mkdir(exist_ok=True)
(OUT / 'miague').mkdir(exist_ok=True)
ROOMS = [f'miague/{n}' for n in ('room-1', 'room-2', 'room-3', 'room-4', 'kitchen-1', 'kitchen-3', 'bathroom-1', 'bathroom-2', 'bathroom-3')]
for name in ['miague-hero', 'miague-detail', 'miague-side', 'parking', 'parking-2', 'ebene', 'ebene-roof', 'amara', 'amara-roof'] + ROOMS:
    im = Image.open(ASSETS / f'{name}.webp').convert('RGB')
    ratio = 640 / im.width
    im = im.resize((640, round(im.height * ratio)), Image.LANCZOS)
    im.save(OUT / f'{name}-640.webp', 'WEBP', quality=78, method=6)
    print(name, im.size)
