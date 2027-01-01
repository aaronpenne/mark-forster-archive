# The printed page: college ruled lines (7.1 mm), red margin, punched holes, perforation. 24 px per mm.
import numpy as np; from PIL import Image,ImageDraw,ImageFilter
import sys; SP=len(sys.argv)>1; MARG=11.5 if SP else 31.0; K=24; W,H=int((57 if SP else 200)*K),int(200*K); rng=np.random.default_rng(3)
im=Image.new('RGB',(W,H),(246,245,240)); d=ImageDraw.Draw(im)
for i in range(40):
    y=(6+i*7.1)*K; d.line([(0,y),(W,y)],fill=(160,188,214),width=7)
for x in (MARG,): d.line([(x*K,0),(x*K,H)],fill=(226,140,146),width=7)
im=im.filter(ImageFilter.GaussianBlur(2.2)); a=np.asarray(im).astype(np.float32)
n=rng.normal(0,1,(H//4,W//4)).astype(np.float32); n=np.asarray(Image.fromarray(n).resize((W,H),Image.BICUBIC).filter(ImageFilter.GaussianBlur(1.2)) if False else Image.fromarray(n).resize((W,H),Image.BICUBIC))
a+=n[...,None]*1.3; im=Image.fromarray(np.clip(a,0,255).astype('uint8'))
al=Image.new('L',(W,H),255); q=ImageDraw.Draw(al); k=0
y=4.0
while y<200: q.ellipse([2.7*K,(y-1.3)*K,5.3*K,(y+1.3)*K],fill=0); y+=6.35
al=al.filter(ImageFilter.GaussianBlur(1.5)); im.putalpha(al); im.save('page2.png' if SP else 'page.png')
