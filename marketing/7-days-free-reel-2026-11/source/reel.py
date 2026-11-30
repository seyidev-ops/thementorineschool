"""Mentorine 7-days-free reel: 1080x1920, 30fps, typed words, no captions.
Usage: python3 reel.py            -> renders out/Mentorine-7-Days-Free-Reel.mp4
       python3 reel.py 3.2 12.0   -> stills at those seconds (checking)"""
import sys, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
D = os.path.dirname(os.path.abspath(__file__))
PAPER = (250, 248, 244); INK = (26, 24, 20); SOFT = (87, 82, 74)
NAVY = (48, 93, 133); GREEN = (13, 140, 79); LEAF = (121, 194, 76); WHITE = (255, 255, 255)
F = lambda n, s: ImageFont.truetype(os.path.join(D, 'fonts', n), s)
SERIF, SERIF_I = 'Fraunces_wght_600.ttf', 'Fraunces_ital_wght_1_600.ttf'
SANS, SANS_B = 'DM_Sans_wght_500.ttf', 'DM_Sans_wght_700.ttf'
INTER_B = '/usr/share/fonts/opentype/inter/Inter-Bold.otf'

def cl(x, a=0., b=1.): return max(a, min(b, x))
def P(t, a, b): return cl((t - a) / (b - a))
def ease(t): t = cl(t); return 1 - (1 - t) ** 3
def back(t): t = cl(t); c = 1.6; return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2

# ---------- static layers ----------
def make_bg():
    bg = Image.new('RGB', (W, H), PAPER); d = ImageDraw.Draw(bg)
    for y in range(0, H, 34):
        for x in range(0, W, 34): d.ellipse((x, y, x + 2, y + 2), fill=(232, 229, 222))
    glow = Image.new('RGB', (W, H), PAPER); g = ImageDraw.Draw(glow)
    g.ellipse((-420, -380, 620, 560), fill=(214, 228, 236)); g.ellipse((560, 1100, 1500, 2100), fill=(222, 238, 214))
    glow = glow.filter(ImageFilter.GaussianBlur(160))
    return Image.blend(bg, glow, 0.55)
BG = make_bg()
LOGO = Image.open(os.path.join(D, '..', '..', '..', 'home/user/thementorineschool/assets/logo-full.png')) if False else Image.open('/home/user/thementorineschool/assets/logo-full.png')
_a = np.asarray(LOGO.convert('RGBA')).astype(np.float32)
_white = np.clip((_a[..., :3].min(axis=2) - 215) / 40, 0, 1)        # near-white -> transparent
_a[..., 3] = _a[..., 3] * (1 - _white)
LOGO = Image.fromarray(_a.astype(np.uint8), 'RGBA')
LOGO = LOGO.resize((360, int(LOGO.height * 360 / LOGO.width)), Image.LANCZOS)

PH = {}
def photo(name):
    if name not in PH:
        im = Image.open(os.path.join(D, 'cut', name + '.png')).convert('RGBA'); im = im.crop(im.getbbox()); PH[name] = im
    return PH[name]

# ---------- typing ----------
CPS = 30.0
def seg_w(f, s): return f.getlength(s)
def typed(d, x_center, y, segs, t0, t, caret=True, hold=False):
    """segs: [(text, font, color)]; typed from t0 at CPS. Returns time typing ends."""
    full = sum(seg_w(f, s) for s, f, c in segs); x = x_center - full / 2
    n = int(max(0, (t - t0)) * CPS); total = sum(len(s) for s, f, c in segs); shown = 0
    for s, f, c in segs:
        k = max(0, min(len(s), n - shown)); part = s[:k]
        if part: d.text((x, y), part, font=f, fill=c)
        x += seg_w(f, part); shown += len(s)
        if k < len(s): break
    end = t0 + total / CPS
    if caret and t >= t0 and (t < end or (hold and (t - end) % 0.8 < 0.4)):
        f0 = segs[0][1]; asc = f0.getmetrics()[0]
        d.rectangle((x + 4, y + asc * 0.18, x + 9, y + asc * 1.02), fill=NAVY)
    return end

def pill(img, cx, cy, text, font, fill, fg=WHITE, p=1.0, padx=44, h=None):
    if p <= 0: return
    w = font.getlength(text) + padx * 2; h = h or font.size * 2.0
    s = 0.6 + 0.4 * back(p)
    lay = Image.new('RGBA', (int(w) + 4, int(h) + 4), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((0, 0, w, h), radius=h / 2, fill=fill + (255,))
    d.text((w / 2, h / 2), text, font=font, fill=fg, anchor='mm')
    lay = lay.resize((max(1, int(lay.width * s)), max(1, int(lay.height * s))), Image.LANCZOS)
    a = lay.split()[-1].point(lambda v: int(v * cl(p * 2)))
    img.paste(lay, (int(cx - lay.width / 2), int(cy - lay.height / 2)), a)

def tick(d, x, y, r, col=GREEN):
    d.ellipse((x - r, y - r, x + r, y + r), fill=col)
    d.line([(x - r * .45, y + r * .02), (x - r * .1, y + r * .38), (x + r * .5, y - r * .35)], fill=WHITE, width=max(3, int(r * .28)), joint='curve')

def card(img, x, y, w, h, p):
    if p <= 0: return
    lay = Image.new('RGBA', (w + 30, h + 30), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((12, 16, w + 12, h + 16), radius=22, fill=(20, 30, 40, 22))
    d.rounded_rectangle((8, 8, w + 8, h + 8), radius=22, fill=(255, 255, 255, 255), outline=(225, 222, 214, 255), width=2)
    dy = (1 - ease(p)) * 40
    a = lay.split()[-1].point(lambda v: int(v * ease(p)))
    img.paste(lay, (x - 8, int(y - 8 + dy)), a)

def place_photo(img, name, t, L, width=1000, head_y=840, sway=True, x_off=0):
    im = photo(name)
    s = (width / im.width) * (1.0 + 0.04 * (t / max(L, 0.1)))
    ph = im.resize((int(im.width * s), int(im.height * s)), Image.BILINEAR)
    x = int(W / 2 - ph.width / 2 + x_off + (math.sin(t * 0.9) * 6 if sway else 0))
    img.paste(ph, (x, int(head_y - (s * width / width - 1) * 40)), ph)

# ---------- scenes ----------
fH = F(SERIF, 92); fHi = F(SERIF_I, 92); fH2 = F(SERIF, 78); fH2i = F(SERIF_I, 78)
fBody = F(SANS, 44); fPill = F(SANS_B, 40); fCard = F(SANS, 40); fSmall = F(SANS, 36)
fBig = F(SERIF, 130); fBigI = F(SERIF_I, 130)

def s_hook(img, d, t, L):
    place_photo(img, 'p4_chin', t, L)
    e = typed(d, W / 2, 300, [('Still waiting for a', fH, INK)], 0.25, t)
    e = typed(d, W / 2, 410, [('remote job', fHi, GREEN)], e + 0.1, t)
    typed(d, W / 2, 520, [('to find you?', fH, INK)], e + 0.1, t, hold=True)

def s_problem(img, d, t, L):
    place_photo(img, 'p3_counting_final', t, L, width=820, head_y=760)
    e = typed(d, W / 2, 300, [('Many applications.', fH, INK)], 0.2, t)
    e = typed(d, W / 2, 410, [('Zero ', fH, INK), ('replies.', fHi, GREEN)], e + 0.15, t)
    typed(d, W / 2, 560, [('Most times, the gap is the skill itself.', fBody, SOFT)], e + 0.35, t, hold=True)

def s_offer(img, d, t, L):
    place_photo(img, 'p1_fists', t, L)
    e = typed(d, W / 2, 290, [('Build a', fH, INK)], 0.2, t)
    e = typed(d, W / 2, 400, [('remote-ready', fBigI if False else fHi, GREEN)], e + 0.05, t)
    e = typed(d, W / 2, 510, [('career.', fH, INK)], e + 0.05, t)
    pill(img, W / 2, 700, '7 DAYS  ·  FREE', fPill, NAVY, p=P(t, e + 0.15, e + 0.6))

ITEMS = ['Any 1 of 40+ courses', 'Data, design, marketing, support', 'Real lessons and practicals', 'No card. No payment.']
def s_list(img, d, t, L):
    place_photo(img, 'p5_notes_front_final', t, L, width=880, head_y=1160)
    e = typed(d, W / 2, 270, [('Your free ', fH2, INK), ('7 days', fH2i, GREEN)], 0.15, t)
    for i, it in enumerate(ITEMS):
        t0 = [0.35, 2.7, 5.5, 8.4][i]; y = 420 + i * 158      # as each is spoken
        card(img, 110, y, 860, 128, P(t, t0, t0 + 0.4))
        if t >= t0 + 0.15:
            tick(d, 180, y + 64, 26)
            typed(d, 0, 0, [], 0, 0, caret=False)
            x0 = 230; n = int((t - t0 - 0.15) * 40); d.text((x0, y + 64), it[:n], font=fCard, fill=INK, anchor='lm')

def s_partner(img, d, t, L):
    place_photo(img, 'p2_notes_side_final', t, L)
    e = typed(d, W / 2, 290, [('Enjoying it?', fH, INK)], 0.2, t)
    e = typed(d, W / 2, 410, [('Partner from ', fH, INK), ('₦5,000', fHi, GREEN)], e + 0.15, t)
    typed(d, W / 2, 560, [('and keep it free for the next person.', fBody, SOFT)], e + 0.3, t, hold=True)

def s_cta(img, d, t, L):
    place_photo(img, 'p5_notes_front_final', t, L, width=820, head_y=780)
    e = typed(d, W / 2, 280, [('Start ', fH, INK), ('free', fHi, GREEN), (' today.', fH, INK)], 0.2, t)
    p = P(t, e + 0.1, e + 0.6); pulse = 1 + 0.03 * math.sin(t * 6) * cl(t - e - 0.6)
    pill(img, W / 2, 470, 'thementorineschool.com', F(SANS_B, int(46 * pulse)), GREEN, p=p, padx=50)
    typed(d, W / 2, 590, [('7 days  ·  any one course  ·  one email', fSmall, SOFT)], e + 0.6, t, caret=False)

import json
VO_PRE = 0.3
VO = json.load(open(os.path.join(D, 'vo', 'durs.json')))
BASE = [4.6, 5.2, 4.8, 7.4, 5.4, 6.2]
SCENES = [(fn, max(b, VO_PRE + v + 0.7)) for fn, b, v in zip([s_hook, s_problem, s_offer, s_list, s_partner, s_cta], BASE, VO)]
TOTAL = sum(L for _, L in SCENES)

def frame(T):
    img = BG.copy(); acc = 0
    for i, (fn, L) in enumerate(SCENES):
        if T < acc + L or i == len(SCENES) - 1:
            t = T - acc; d = ImageDraw.Draw(img); fn(img, d, t, L); break
        acc += L
    img.paste(LOGO, (int(W / 2 - LOGO.width / 2), 92), LOGO)
    # top progress bar: navy -> green -> leaf, like the site
    d = ImageDraw.Draw(img); pw = int(W * cl(T / TOTAL))
    d.rectangle((0, 0, W, 9), fill=(232, 229, 222))
    for x in range(0, pw, 6):
        u = x / W; c = tuple(int(a + (b - a) * (u * 2 if u < .5 else 1)) for a, b in zip(NAVY, GREEN)) if u < .5 else tuple(int(a + (b - a) * ((u - .5) * 2)) for a, b in zip(GREEN, LEAF))
        d.rectangle((x, 0, x + 6, 9), fill=c)
    # dip at cuts
    acc = 0
    for fn, L in SCENES[:-1]:
        acc += L; f = 1 - abs(T - acc) / 0.14
        if f > 0: img = Image.blend(img, Image.new('RGB', (W, H), PAPER), cl(f))
    if T > TOTAL - 0.5: img = Image.blend(img, Image.new('RGB', (W, H), PAPER), cl((T - (TOTAL - 0.5)) / 0.5) * 0.0)
    return img

def cover():
    img = BG.copy(); d = ImageDraw.Draw(img)
    img.paste(LOGO, (int(W / 2 - LOGO.width / 2), 262), LOGO)
    place_photo(img, 'p1_fists', 0, 1, width=1000, head_y=900, sway=False)
    d.text((W / 2, 470), 'What if your next', font=fH, fill=INK, anchor='mm')
    d.text((W / 2, 585), 'career skill', font=fHi, fill=GREEN, anchor='mm')
    d.text((W / 2, 700), 'cost ₦0?', font=fH, fill=INK, anchor='mm')
    pill(img, W / 2, 1620, '7 days free  ·  thementorineschool.com', F(SANS_B, 38), NAVY, p=1)
    return img

if __name__ == '__main__':
    os.makedirs(os.path.join(D, 'out'), exist_ok=True)
    if len(sys.argv) > 1:
        for s in sys.argv[1:]:
            if s == 'cover': cover().save(os.path.join(D, 'out', 'still_cover.png')); continue
            frame(float(s)).save(os.path.join(D, 'out', f'still_{s}.png'))
        sys.exit()
    print('total', round(TOTAL, 2))
    cv = cover(); cv.save(os.path.join(D, 'out', 'Mentorine-7-Days-Free-cover.jpg'), quality=93)
    sil = os.path.join(D, 'out', 'silent.mp4')
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', sil], stdin=subprocess.PIPE)
    for _ in range(int(0.5 * FPS)): ff.stdin.write(cv.tobytes())          # cover as first 0.5s
    for i in range(int(TOTAL * FPS)): ff.stdin.write(frame(i / FPS).tobytes())
    ff.stdin.close(); ff.wait()
    # original music bed (same generator as the stickman kit)
    sys.path.insert(0, '/tmp/claude-0/kit'); from engine import music
    dur = TOTAL + 0.5; mus = os.path.join(D, 'out', 'music.wav')
    music(mus, dur, [[45, 52, 57, 61], [42, 49, 54, 57], [47, 54, 59, 62], [44, 52, 56, 59]], 0.375)
    # British male voice-over (en-GB-RyanNeural), each line at its scene start, music ducked under it
    ins, fl, acc = [], [], 0.5
    for i, (fn, L) in enumerate(SCENES):
        ms = int((acc + VO_PRE) * 1000); ins += ['-i', os.path.join(D, 'vo', f'{i}.wav')]
        fl.append(f'[{i+2}:a]aformat=sample_rates=44100:channel_layouts=stereo,adelay={ms}|{ms},volume=1.5[v{i}]'); acc += L
    n = len(SCENES)
    fc = (';'.join(fl) + ';' + ''.join(f'[v{i}]' for i in range(n)) + f'amix=inputs={n}:normalize=0,apad=whole_dur={dur},asplit[vo1][vo2];'
          f'[1:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=0.32[mu];[mu][vo2]sidechaincompress=threshold=0.04:ratio=6:attack=20:release=450[md];'
          f'[md][vo1]amix=inputs=2:normalize=0,alimiter=limit=0.95,afade=t=out:st={dur-1.2}:d=1.2,atrim=0:{dur}[a]')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', sil, '-i', mus] + ins + ['-filter_complex', fc, '-map', '0:v', '-map', '[a]',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart',
                    os.path.join(D, 'out', 'Mentorine-7-Days-Free-Reel.mp4')], check=True)
    print('done')
