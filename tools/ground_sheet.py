"""Planche de contact : ground_sheet.py out.jpg cols size img[:label] ..."""
import sys; from PIL import Image, ImageDraw
out,c,s=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); L=sys.argv[4:]
Image.MAX_IMAGE_PIXELS=None
r=-(-len(L)//c); S=Image.new('RGB',(c*s,r*s))
for i,p in enumerate(L):
    im=Image.open(p).convert('RGB'); im.thumbnail((s,s),Image.LANCZOS); S.paste(im,((i%c)*s,(i//c)*s))
    n=p.split('/')[-1].rsplit('.',1)[0]
    ImageDraw.Draw(S).text(((i%c)*s+4,(i//c)*s+4),n,fill=(255,255,0),stroke_width=2,stroke_fill=(0,0,0))
S.save(out,quality=88)
