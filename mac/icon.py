from PIL import Image,ImageDraw
from pathlib import Path
root=Path('.pack/Agent.iconset')
root.mkdir(exist_ok=True)
img=Image.new('RGBA',(1024,1024))
d=ImageDraw.Draw(img)
d.rounded_rectangle((67,67,957,957),radius=202,fill='#f7fffd',outline='#d2ebe7',width=8)
for pts,c in [([(512,190),(853,342),(512,505),(171,342)],'#43c9ab'), ([(512,190),(512,505),(171,342)],'#0b9380')]:
 d.polygon(pts,fill=c)
for y,c in [(425,'#11ae94'),(596,'#087364')]:
 d.polygon([(187,y),(512,y+153),(837,y),(837,y+105),(512,y+258),(187,y+105)],fill=c)
for size in (16,32,128,256,512):
 for scale in (1,2):img.resize((size*scale,)*2,Image.Resampling.LANCZOS).save(root/f"icon_{size}x{size}{'@2x' if scale==2 else ''}.png")
