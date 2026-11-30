import sys; sys.argv=['x','none']
exec(open('reel.py').read().split("if __name__ == '__main__':")[0])
def graphic(w, h, name, photo_name, pw, head_y, top, x_off=0, gap=190, card_w=500):
    global W, H
    bg = make_bg().resize((w, int(H * w / W))).crop((0, 0, w, h))
    img = bg.copy(); d = ImageDraw.Draw(img)
    img.paste(LOGO, (int(w / 2 - LOGO.width / 2), top), LOGO)
    im = photo(photo_name); s = pw / im.width; ph = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    img.paste(ph, (int(w / 2 - ph.width / 2 + x_off), head_y), ph)
    y = top + gap
    d.text((w / 2, y), 'Build a', font=fH, fill=INK, anchor='mm')
    d.text((w / 2, y + 108), 'remote-ready', font=fHi, fill=GREEN, anchor='mm')
    d.text((w / 2, y + 216), 'career.', font=fH, fill=INK, anchor='mm')
    pill(img, w / 2, y + 340, '7 DAYS  ·  FREE', fPill, NAVY, p=1)
    # checklist card on the lower left
    items = ['Any 1 of 40+ courses', 'No card, no payment', 'Partner from ₦5,000 after']
    cx, cy, cw = 50, h - 420, card_w
    card(img, cx, cy, cw, 70 * len(items) + 40, 1)
    d = ImageDraw.Draw(img)
    for i, it in enumerate(items):
        yy = cy + 55 + i * 70; tick(d, cx + 42, yy, 19)
        d.text((cx + 78, yy), it, font=F(INTER_B, 30) if '₦' in it else F(SANS, 32), fill=INK, anchor='lm')
    pill(img, w / 2, h - 120, 'Start free at thementorineschool.com', F(SANS_B, 38), GREEN, p=1, padx=46)
    img.save(f'out/{name}.png'); img.convert('RGB').save(f'out/{name}.jpg', quality=93)
graphic(1080, 1350, 'Mentorine-7-Days-Free-feed-1080x1350', 'p1_fists', 780, 640, 40, x_off=170, gap=215)
graphic(1080, 1920, 'Mentorine-7-Days-Free-status-1080x1920', 'p1_fists', 1000, 900, 230)
