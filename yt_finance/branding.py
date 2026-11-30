"""財經頻道的頭像與橫幅。 python -m yt_finance.branding → yt_finance/branding/"""
from pathlib import Path

from PIL import ImageDraw

from yt_calm.make_video import make_background
from yt_finance.render import CHANNEL, bold_font, char_img, font

OUT = Path(__file__).resolve().parent / "branding"
TAGLINE = "多多看多、空空看空，龜爺陪你看長期"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    av = make_background(["#13203b", "#27477a"], (800, 800), 2).convert("RGBA")
    g = char_img("guiye", "idle", 600)
    av.alpha_composite(g, ((800 - g.width) // 2, 130))
    av.convert("RGB").save(OUT / "avatar_800.png")

    W, H = 2560, 1440
    bn = make_background(["#13203b", "#27477a"], (W, H), 9).convert("RGBA")
    sx, sy = (W - 1546) // 2, (H - 423) // 2
    x = sx
    for who in ("duoduo", "kongkong", "guiye"):
        im = char_img(who, "idle", 330)
        bn.alpha_composite(im, (x, sy + 60))
        x += im.width - 40
    d = ImageDraw.Draw(bn)
    d.text((x + 40, sy + 100), CHANNEL, font=bold_font(110), fill=(255, 214, 120))
    d.text((x + 46, sy + 250), TAGLINE, font=font(48), fill=(225, 232, 245))
    bn.convert("RGB").save(OUT / "banner_2560x1440.png")
    print("ok")


if __name__ == "__main__":
    main()
