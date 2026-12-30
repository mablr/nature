from PIL import Image; import numpy as np
a=np.asarray(Image.open('shots/dump.png')).astype(float)/255; print(a.shape,[(a[...,k].mean().round(3),(a[...,k]>.5).mean().round(3),np.percentile(a[...,k],[5,25,50,75,95]).round(2)) for k in range(3)])
Image.fromarray((a[:700,:700]*255).astype('uint8')).save('shots/dump_c.png')
