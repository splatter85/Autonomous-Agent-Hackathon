"""Render the desk icons, tools/desk.ico (Launch Desk, the Viewer window) and tools/desk-stop.ico (Stop Desk).

  python -B tools/make_desk_icon.py [--preview DIR]

A leather briefcase with a gold handle, gold latches and a raised lightning bolt, ray-marched in 3D with
soft shadows, ambient occlusion and glossy reflections (no outside art). The Stop icon is the same briefcase
under a glossy red prohibition sign. Needs numpy and Pillow, which only this build step uses: the launcher
and the Viewer just read the committed .ico files. --preview also writes 256 px and 32 px PNGs.
"""
import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
START = REPO / 'tools' / 'desk.ico'
# The same picture under a second name: Windows caches shortcut icons by file name, and a stale
# cached picture under desk.ico kept showing on the desktop. The Viewer favicon still uses desk.ico.
LAUNCH = REPO / 'tools' / 'desk-launch.ico'
STOP = REPO / 'tools' / 'desk-stop.ico'
SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)]
RENDER = 1024  # master size; every icon size is downsampled from it

SEAM_Y = 0.20
BOLT_SCALE = 0.80
BOLT = ((0.02, 0.5), (-0.24, -0.04), (-0.02, -0.04), (-0.14, -0.5), (0.24, 0.08), (0.02, 0.08), (0.20, 0.5))


def _np():
    import numpy
    return numpy


# ---------------------------------------------------------------- signed distances

def round_box(np, x, y, z, bx, by, bz, r):
    qx, qy, qz = np.abs(x) - bx + r, np.abs(y) - by + r, np.abs(z) - bz + r
    outside = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
    return outside + np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0) - r


def polygon(np, x, y, pts):
    d = (x - pts[0][0]) ** 2 + (y - pts[0][1]) ** 2
    s = np.ones_like(x)
    for i in range(len(pts)):
        (vix, viy), (vjx, vjy) = pts[i], pts[i - 1]
        ex, ey, wx, wy = vjx - vix, vjy - viy, x - vix, y - viy
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
        bx, by = wx - ex * t, wy - ey * t
        d = np.minimum(d, bx * bx + by * by)
        c1, c2, c3 = y >= viy, y < vjy, ex * wy > ey * wx
        s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
    return s * np.sqrt(d)


def scene(np, x, y, z, materials=False):
    body = round_box(np, x, y + 0.15, z, 0.95, 0.62, 0.32, 0.14)
    groove = np.maximum(np.abs(y - SEAM_Y) - 0.011, -body - 0.025)  # the lid seam, cut into the surface only
    body = np.maximum(body, -groove)
    hy = 0.50
    ring = np.sqrt(x * x + ((y - hy) * 1.25) ** 2) - 0.28
    arch = np.maximum(np.sqrt(ring * ring + z * z) - 0.07, hy - y)
    vy = np.clip(y, hy - 0.06, hy)
    legs = np.sqrt((np.abs(x) - 0.28) ** 2 + (y - vy) ** 2 + z * z) - 0.07
    handle = np.minimum(arch, legs)
    metal = np.minimum(round_box(np, np.abs(x) - 0.28, y - 0.49, z, 0.10, 0.035, 0.12, 0.03),
                       round_box(np, np.abs(x) - 0.62, y - SEAM_Y, z - 0.32, 0.10, 0.075, 0.035, 0.025))
    flat = polygon(np, x / BOLT_SCALE, (y + 0.29) / BOLT_SCALE, BOLT) * BOLT_SCALE + 0.02
    wz = np.abs(z - 0.325) - 0.04
    bolt = (np.minimum(np.maximum(flat, wz), 0)
            + np.sqrt(np.maximum(flat, 0) ** 2 + np.maximum(wz, 0) ** 2) - 0.02)
    d = np.minimum(np.minimum(body, handle), np.minimum(metal, bolt))
    if not materials:
        return d
    mat = np.zeros(x.shape, dtype=np.int8)
    mat[handle <= d + 1e-6] = 1
    mat[metal <= d + 1e-6] = 2
    mat[bolt <= d + 1e-6] = 3
    return d, mat


# ---------------------------------------------------------------- rendering

def norm(np, v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def render_case(size=RENDER):
    """RGBA float array (size, size, 4), straight alpha: the briefcase on a transparent background."""
    np = _np()
    yaw, pitch, dist, fov = np.radians(24), np.radians(17), 6.0, np.radians(27)
    target = np.array([0.0, -0.08, 0.0])
    ro = target + dist * np.array([np.sin(yaw) * np.cos(pitch), np.sin(pitch), np.cos(yaw) * np.cos(pitch)])
    fwd = norm(np, target - ro)
    right = norm(np, np.cross(fwd, [0.0, 1.0, 0.0]))
    up = np.cross(right, fwd)
    px = (np.arange(size) + 0.5) / size * 2 - 1
    u, v = np.meshgrid(px, -px)
    rd = norm(np, fwd + (u[..., None] * right + v[..., None] * up) * np.tan(fov / 2)).reshape(-1, 3)
    n_rays = rd.shape[0]

    t = np.full(n_rays, 3.5)
    hit = np.zeros(n_rays, bool)
    live = np.arange(n_rays)
    for _ in range(220):
        p = ro + rd[live] * t[live, None]
        d = scene(np, p[:, 0], p[:, 1], p[:, 2])
        t[live] += d * 0.8
        done = d < 0.0006
        hit[live[done]] = True
        live = live[~done & (t[live] < 9.0)]
        if not live.size:
            break

    rgb = np.zeros((n_rays, 3))
    alpha = np.zeros(n_rays)
    idx = np.nonzero(hit)[0]
    p = ro + rd[idx] * t[idx, None]
    e = 0.0015
    k = np.array([[1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1]], float)
    n = norm(np, sum(k[i] * scene(np, *(p + k[i] * e).T)[:, None] for i in range(4)))
    _, mat = scene(np, *p.T, materials=True)
    view = -rd[idx]

    occ, sc = np.zeros(len(idx)), 1.0
    for i in range(1, 6):
        h = 0.012 + 0.05 * i
        occ += (h - scene(np, *(p + n * h).T)) * sc
        sc *= 0.7
    ao = np.clip(1 - 2.2 * occ, 0, 1)

    def soft_shadow(light, k_soft=9.0):
        res = np.ones(len(idx))
        tt = np.full(len(idx), 0.02)
        origin = p + n * 0.004
        for _ in range(60):
            h = scene(np, *(origin + light * tt[:, None]).T)
            res = np.minimum(res, k_soft * h / tt)
            tt += np.clip(h, 0.01, 0.15)
        return np.clip(res, 0, 1) ** 1.5

    x, y, z = p.T
    grain = np.sin(x * 93 + np.sin(y * 71)) * np.sin(y * 87 + np.sin(z * 63)) * np.sin(z * 97 + np.sin(x * 55))
    albedo = np.empty((len(idx), 3))
    rough = np.empty(len(idx))
    metallic = np.zeros(len(idx))
    leather = mat == 0
    albedo[leather] = np.array([0.30, 0.105, 0.032]) * (1 + 0.08 * grain[leather, None])
    rough[leather] = 0.42
    albedo[mat == 1] = [0.10, 0.04, 0.015]
    rough[mat == 1] = 0.38
    gold = mat == 2
    albedo[gold] = [1.0, 0.74, 0.32]
    rough[gold] = 0.22
    metallic[gold] = 1.0
    bolt = mat == 3
    albedo[bolt] = [1.0, 0.76, 0.05]
    rough[bolt] = 0.16
    metallic[bolt] = 0.55

    lights = [(norm(np, np.array([-0.55, 0.85, 0.75])), np.array([1.0, 0.93, 0.82]) * 3.0, True),
              (norm(np, np.array([0.9, 0.25, 0.45])), np.array([0.55, 0.66, 0.9]) * 0.75, False),
              (norm(np, np.array([0.3, 0.6, -1.0])), np.array([1.0, 0.95, 0.9]) * 1.6, False)]
    f0 = 0.04 * (1 - metallic[:, None]) + albedo * metallic[:, None]
    shin = 2 / np.maximum(rough, 0.05) ** 4 - 2
    color = np.zeros((len(idx), 3))
    for light, light_rgb, shadowed in lights:
        ndl = np.clip(n @ light, 0, 1)
        sh = soft_shadow(light) if shadowed else ao
        half = norm(np, light + view)
        ndh = np.clip(np.sum(n * half, 1), 0, 1)
        fres = f0 + (1 - f0) * (1 - np.clip(np.sum(half * view, 1), 0, 1))[:, None] ** 5
        spec = fres * ((shin + 8) / 25.0 * ndh ** shin)[:, None]
        diffuse = albedo * (1 - metallic[:, None]) / np.pi
        color += (diffuse + spec * 0.12) * (light_rgb * (ndl * sh)[:, None])

    sky = 0.5 + 0.5 * n[:, 1]
    hemi = np.array([0.30, 0.27, 0.24]) * (1 - sky[:, None]) + np.array([0.75, 0.82, 0.95]) * sky[:, None]
    color += albedo * (1 - metallic[:, None]) * hemi * (ao * 0.55)[:, None]

    refl = rd[idx] - 2 * np.sum(rd[idx] * n, 1)[:, None] * n
    env_t = 0.5 + 0.5 * refl[:, 1]
    env = np.array([0.20, 0.16, 0.12]) * (1 - env_t[:, None]) + np.array([0.85, 0.9, 1.0]) * env_t[:, None]
    env += np.exp(-(1 - np.clip(refl @ lights[0][0], -1, 1)) * 14)[:, None] * np.array([4.0, 3.7, 3.3])
    env += np.exp(-(1 - np.clip(refl @ lights[2][0], -1, 1)) * 10)[:, None] * 1.5
    fview = f0 + (1 - f0) * (1 - np.clip(np.sum(n * view, 1), 0, 1))[:, None] ** 5
    gloss = np.clip(1 - rough * 1.6, 0.05, 1)[:, None]
    color += env * fview * gloss * ao[:, None]

    color += np.where(bolt[:, None], np.array([0.30, 0.20, 0.0]), 0)  # the bolt glows a little
    rgb[idx] = color
    alpha[idx] = 1.0

    floor_y = -0.77  # contact shadow on an invisible floor under the case
    miss = np.nonzero(~hit & (rd[:, 1] < 0))[0]
    q = ro + rd[miss] * ((floor_y - ro[1]) / rd[miss, 1])[:, None]
    alpha[miss] = 0.55 * np.clip(1 - scene(np, *q.T) / 0.45, 0, 1) ** 2.2

    c = rgb * 1.25
    c = (c * (2.51 * c + 0.03)) / (c * (2.43 * c + 0.59) + 0.14)
    c = np.clip(c, 0, 1) ** (1 / 2.2)
    return np.concatenate([c, alpha[:, None]], 1).reshape(size, size, 4)


def to_image(rgba):
    np = _np()
    from PIL import Image
    return Image.fromarray(np.clip(rgba * 255 + 0.5, 0, 255).astype(np.uint8), 'RGBA')


def frame(img, margin=0.04):
    """Crop to what is drawn and centre it on a square with a small margin."""
    from PIL import Image
    img = img.crop(img.getchannel('A').point(lambda a: 255 if a > 6 else 0).getbbox())
    side = round(max(img.size) * (1 + 2 * margin))
    square = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    square.alpha_composite(img, ((side - img.width) // 2, (side - img.height) // 2))
    return square.resize((RENDER, RENDER), Image.LANCZOS)


def stop_sign(size=RENDER):
    """RGBA of a glossy red prohibition sign (ring and diagonal bar) with a cream rim and a soft drop shadow."""
    np = _np()
    from PIL import Image, ImageFilter
    c = (np.arange(size) + 0.5) / size - 0.5
    x, y = np.meshgrid(c, c)  # y grows downwards
    radius, half = 0.40, 0.047
    r = np.sqrt(x * x + y * y)
    d_ring = np.abs(r - radius) - half
    along = (x - y) / np.sqrt(2)  # across the top-left to bottom-right bar
    d_bar = np.maximum(np.abs(along) - half, r - radius)
    d = np.minimum(d_ring, d_bar)
    edge = lambda dist: np.clip(0.5 - dist * size / 1.5, 0, 1)
    red_a, rim_a = edge(d), edge(d - 0.014)

    use_ring = d_ring < d_bar
    u = np.clip(np.where(use_ring, (r - radius) / half, along / half), -1, 1)
    gx = np.where(use_ring, x / np.maximum(r, 1e-6), 1 / np.sqrt(2))
    gy = np.where(use_ring, y / np.maximum(r, 1e-6), -1 / np.sqrt(2))
    nx, ny, nz = gx * u, gy * u, np.sqrt(np.clip(1 - u * u, 0, 1))
    light = np.array([-0.45, -0.6, 0.66])
    light /= np.linalg.norm(light)
    ndl = np.clip(nx * light[0] + ny * light[1] + nz * light[2], 0, 1)
    hv = light + np.array([0, 0, 1.0])
    hv /= np.linalg.norm(hv)
    spec = np.clip(nx * hv[0] + ny * hv[1] + nz * hv[2], 0, 1) ** 60
    col = np.array([0.80, 0.04, 0.03]) * (0.30 + 0.85 * ndl)[..., None] + (spec * 1.1)[..., None]
    col = np.clip(col * (1 - 0.35 * np.clip(np.abs(u) - 0.75, 0, 1) / 0.25)[..., None], 0, 1)

    rgb = col * red_a[..., None] + np.array([0.98, 0.95, 0.88]) * (1 - red_a)[..., None]
    sign = to_image(np.concatenate([rgb, rim_a[..., None]], -1))
    shadow = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    shadow.putalpha(Image.fromarray((rim_a * 127).astype(np.uint8)).filter(ImageFilter.GaussianBlur(size * 0.012)))
    out = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    out.alpha_composite(shadow, (round(size * 0.01), round(size * 0.016)))
    out.alpha_composite(sign)
    return out


def build(preview=None):
    from PIL import Image
    start = frame(to_image(render_case()))
    stop = start.copy()
    stop.alpha_composite(stop_sign())
    for img, path in ((start, START), (start, LAUNCH), (stop, STOP)):
        img.resize((256, 256), Image.LANCZOS).save(path, format='ICO', sizes=SIZES)
        if preview:
            Path(preview).mkdir(parents=True, exist_ok=True)
            img.resize((256, 256), Image.LANCZOS).save(Path(preview) / f'{path.stem}-256.png')
            img.resize((32, 32), Image.LANCZOS).save(Path(preview) / f'{path.stem}-32.png')
    return [START, LAUNCH, STOP]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--preview', help='also write 256 px and 32 px PNG previews into this folder')
    args = parser.parse_args(argv)
    for path in build(args.preview):
        print(f'wrote {path.name}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
