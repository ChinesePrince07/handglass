"""Draw the Handglass icon (a phone with a signal arc) at 1024 px and export .ico/.png."""
from pathlib import Path
from PIL import Image, ImageDraw

S = 1024
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle([0, 0, S - 1, S - 1], radius=232, fill=(21, 23, 26, 255))
# phone outline
d.rounded_rectangle([336, 144, 688, 880], radius=96, outline=(233, 234, 236, 255), width=48)
# signal: arc + dot (the "glass" you look through)
d.arc([392, 360, 632, 600], start=200, end=340, fill=(77, 157, 255, 255), width=46)
d.ellipse([472, 500, 552, 580], fill=(77, 157, 255, 255))
root = Path(__file__).resolve().parent.parent
web = root / "src" / "handglass" / "web"
img.save(web / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
(root / "docs").mkdir(exist_ok=True)
img.resize((256, 256), Image.LANCZOS).save(root / "docs" / "icon.png")
img.resize((180, 180), Image.LANCZOS).save(web / "icon.png")
print("ok")
