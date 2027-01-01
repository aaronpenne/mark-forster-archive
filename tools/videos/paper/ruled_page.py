# The printed pages, 24 px per mm: header, college ruled lines 7.1 mm apart, red margin, punched holes.
import numpy as np; from PIL import Image,ImageDraw,ImageFilter
K=24; rng=np.random.default_rng(3)
def page(name,w,margin,hole):
    W,H=w*K,150*K; im=Image.new('RGB',(W,H),(250,249,246)); d=ImageDraw.Draw(im)
    for i in range(20): y=(13+i*7.1)*K; d.line([(0,y),(W,y)],fill=(176,200,222),width=5)
    d.line([(margin*K,0),(margin*K,H)],fill=(236,164,164),width=5)
    a=np.asarray(im.filter(ImageFilter.GaussianBlur(1.2))).astype('f4'); n=np.asarray(Image.fromarray(rng.normal(0,1,(H//5,W//5)).astype('f4')).resize((W,H),Image.BICUBIC))
    im=Image.fromarray(np.clip(a+n[...,None]*.9,0,255).astype('uint8')); al=Image.new('L',(W,H),255); q=ImageDraw.Draw(al); y=5.0
    while y<150: q.ellipse([(hole-1.15)*K,(y-1.15)*K,(hole+1.15)*K,(y+1.15)*K],fill=0); y+=6.35
    im.putalpha(al.filter(ImageFilter.GaussianBlur(1))); im.save(name)
page('page.png',130,25,4.2); page('right.png',130,17,4.2); page('left.png',60,7,55.8)
