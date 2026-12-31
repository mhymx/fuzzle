from PIL import Image
from pathlib import Path

d = Path(__file__).parent / "assets"
im = Image.open(d / "mark512.png")
im.save(d / "FuzzleClips.ico", sizes=[(n, n) for n in [16, 24, 32, 48, 64, 128, 256]])
sheet = Image.new("RGB",(600,302),"#F6F2E8")
from PIL import ImageDraw,ImageFont
draw=ImageDraw.Draw(sheet)
draw.rectangle((0,151,599,301),fill="#161F1D")
for i,v in enumerate(["before","mark"]):
 a=Image.open(d/f"{v}128.png")
 for j in range(2):
    sheet.paste(a,(35+300*i,12+151*j),a)
    draw.text((181+300*i,59+151*j),"RC 1" if i==0 else "Studio",font=ImageFont.truetype("segoeuib.ttf",20),fill="white" if j else "#1c3427")
sheet.save(d/"comparison.png")
