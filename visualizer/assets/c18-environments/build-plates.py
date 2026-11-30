"""Rebuild the C18 registered room plates and interchangeable material overlays.

Requires Pillow and NumPy. All coordinates are in the C17 camera. The small
path sampler supports the absolute commands used by the registration outlines.
"""
from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
SIZE = (1536, 865)
AA = 3
LUMINANCE = np.array([.2126, .7152, .0722], dtype='float32')

TABLE = 'M0 544 Q72 530 133 528 L449 529 L1040 529 L1455 530 L1536 542 V865 H0 Z'
INTAKE = 'M126 581 L132 574 L133 509 Q134 451 171 441 L208 435 L211 423 Q274 413 345 420 L351 429 Q418 428 438 469 Q451 491 451 553 L496 580 L500 594 L499 608 L481 615 L480 625 L466 628 L464 619 L340 635 L318 629 L276 606 L275 627 L258 638 L228 639 L218 634 L218 628 L148 606 Q127 607 127 598 Z'
OUTLET = 'M1039 483 Q1039 468 1056 461 L1101 440 Q1097 401 1113 374 Q1129 345 1152 342 Q1194 335 1227 364 Q1252 390 1248 433 L1264 428 L1269 439 L1266 457 Q1294 488 1303 544 L1316 549 L1318 560 L1306 567 L1194 561 L1174 554 L1173 541 L1186 536 L1188 520 L1181 518 L1174 526 L1050 520 Q1037 519 1039 506 Z'
FOOT_GAP = 'M1218 513 L1244 473 Q1261 490 1262 538 L1255 547 L1221 541 Z'
KEYBOARD = 'M633 546 L908 546 L922 570 L919 580 L620 580 L618 569 Z'
MAT = 'M560 597 L867 598 Q879 598 881 609 L904 697 Q906 711 897 714 L507 714 Q494 713 498 701 L543 609 Q549 597 560 597 Z'
TRAY = 'M917 605 Q920 598 935 598 L1091 598 Q1108 598 1115 608 L1153 654 L1155 709 Q1155 714 1148 714 L939 715 Q932 714 932 708 Z'
RINGS = [
    'M43 155 Q50 146 77 148 Q112 144 155 149 L163 155 L167 162 L170 165 L168 177 L160 182 Q112 192 47 182 L41 179 L37 172 L38 164 Z',
    'M1374 157 Q1390 147 1428 147 Q1470 145 1491 152 L1497 158 L1500 171 L1494 181 Q1442 190 1380 184 L1373 178 L1370 170 Z',
    'M207 426 Q253 415 341 419 L349 423 L350 437 Q303 451 221 445 L209 440 Z'
]

def mask(paths, holes=(), signs=False):
    image = Image.new('L', (SIZE[0] * AA, SIZE[1] * AA))
    draw = ImageDraw.Draw(image)
    for outlines, color in [(paths, 255), (holes, 0)]:
        for path in outlines:
            tokens = iter(re.findall(r'[MLQHVZ]|-?\d+(?:\.\d+)?', path))
            x = y = 0
            points = []
            for op in tokens:
                if op == 'Z':
                    break
                if op == 'Q':
                    cx, cy, ex, ey = (float(next(tokens)) for _ in range(4))
                    for t in np.linspace(0, 1, 17)[1:]:
                        points.append(((1-t)**2*x+2*(1-t)*t*cx+t*t*ex,
                                       (1-t)**2*y+2*(1-t)*t*cy+t*t*ey))
                    x, y = ex, ey
                elif op in ('M', 'L'):
                    x, y = float(next(tokens)), float(next(tokens))
                    points.append((x, y))
                elif op in ('H', 'V'):
                    value = float(next(tokens))
                    x, y = (value, y) if op == 'H' else (x, value)
                    points.append((x, y))
                else:
                    raise ValueError('Unsupported path command ' + op)
            draw.polygon([(round(x*AA), round(y*AA)) for x, y in points], fill=color)
    if signs:
        for left in (347, 969):
            draw.rounded_rectangle((left*AA, 17*AA, (left+220)*AA, 111*AA), 10*AA, fill=255)
    return image.resize(SIZE, Image.Resampling.LANCZOS)

def rgb(array):
    return Image.fromarray(np.uint8(np.clip(array, 0, 255)))

def palette(light, positions, colors):
    return np.stack([np.interp(light, positions, [row[i] for row in colors]) for i in range(3)], axis=2)

def build(source_path, scene_path):
    base = Image.open(source_path).convert('RGB')
    source = np.asarray(base, dtype='float32')
    luminance = source @ LUMINANCE
    blurred = np.asarray(base.convert('L').filter(ImageFilter.GaussianBlur(4)), dtype='float32')
    scene = scene_path.read_text(encoding='utf-8')
    glass_paths = re.findall(r"'(M[^']+)'", re.search(r'const GLASS_SHELLS = \[(.*?)\];', scene, re.S)[1])
    glass = mask(glass_paths)
    # Restore the rear wall visible through the outlet mounting bracket.
    hardware = mask([INTAKE, OUTLET, *RINGS], [FOOT_GAP], signs=True)
    hardware = Image.fromarray(np.maximum(np.asarray(hardware), np.asarray(mask([TABLE]))))
    for name in ('observatory', 'conservatory'):
        wall = Image.open(HERE / (name+'-wall.webp')).convert('RGB')
        backdrop = Image.new('RGB', SIZE)
        backdrop.paste(wall.resize((1536, 548), Image.Resampling.LANCZOS))
        values = np.asarray(backdrop, dtype='float32')
        # Reflection contrast uses the recovered glazing. Transmitted light comes
        # from the actual new room, with the original glints still on its edges.
        refraction = values * .72 + np.array([40, 44, 46])
        refraction *= (1-np.clip((blurred-luminance)/95, 0, .6))[:, :, None]
        glints = np.clip((luminance-blurred)/63, 0, 1)[:, :, None]
        backdrop.paste(rgb(refraction+(250-refraction)*glints), mask=glass)
        backdrop.paste(base, mask=hardware)
        backdrop.save(HERE / (name+'.webp'), quality=93, method=6)
    # The room plates retain their shared source. The live scene and both
    # alternative desk finishes use the same registered front-surface repair.
    walnut = base.copy()
    with Image.open(HERE / 'walnut-front-surface.png') as repair:
        walnut.paste(repair, (512, 716), repair)
    desk_light = np.asarray(walnut, dtype='float32') @ LUMINANCE
    desk_blurred = np.asarray(walnut.convert('L').filter(ImageFilter.GaussianBlur(4)), dtype='float32')
    table = mask([TABLE], [INTAKE, OUTLET, KEYBOARD, MAT, TRAY])
    # Preserve the original objects' contact shadows, desk edge and highlights.
    # The slate surface uses finer grain and a softer sheen than varnished wood.
    rng = np.random.default_rng(1801)
    fine = rng.normal(0, 2.2, size=luminance.shape)
    materials = {
        'slate': (np.clip(.68*desk_blurred+.32*desk_light+fine,0,255),
                  [(14,21,24),(28,40,45),(51,67,72),(94,112,115),(160,174,171)]),
        'maple': (desk_light, [(37,30,25),(104,79,52),(174,141,97),(222,193,148),(251,235,207)])
    }
    for name, (values, colors) in materials.items():
        surface = rgb(palette(values,[0,42,92,160,255],colors)).convert('RGBA')
        surface.putalpha(table)
        surface.crop((0,521,1536,865)).save(HERE / (name+'.webp'), quality=90, method=6)
    # Treat metallic fittings by chroma within registered bolt/rim silhouettes;
    # retain the black throat, the lamp, text, and reflections behind the glass.
    fittings = mask([INTAKE, OUTLET, *RINGS], [FOOT_GAP])
    red, green, blue = source.transpose(2,0,1)
    copper_chroma = np.clip((red-blue-6)/29,0,1) * np.clip((red-green-2)/13,0,1)
    alpha = np.asarray(fittings)/255 * copper_chroma
    glass_alpha = np.asarray(glass)/255
    finishes = {
        'nickel': ([(13,22,25),(47,58,65),(102,115,120),(169,185,187),(247,250,245)], [113,195,217], .12),
        'copper': ([(33,15,14),(95,41,28),(171,80,49),(223,147,100),(255,232,193)], [235,172,112], .09)
    }
    for name, (colors,tint,amount) in finishes.items():
        metal = palette(luminance,[0,50,100,160,255],colors)
        # Straight-alpha source-over composition of glass wash and opaque fittings.
        wash = glass_alpha * amount * (1-alpha)
        opacity = alpha+wash
        mixed = (metal*alpha[:,:,None]+np.array(tint)*wash[:,:,None])/np.maximum(opacity[:,:,None],.00001)
        overlay = rgb(mixed).convert('RGBA')
        overlay.putalpha(Image.fromarray(np.uint8(255*opacity)))
        overlay.crop((0,0,1536,641)).save(HERE/(name+'.webp'),quality=93,method=6)

if __name__ == '__main__':
    visualizer = HERE.parents[1]
    build(visualizer/'assets/recovered-20261127/bright-room-intake-role-panels.jpeg',
          visualizer/'prototype/scene.js')
