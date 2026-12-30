import numpy as np
def read_hdr(p):
    b=open(p,'rb').read(); i=b.index(b'\n\n')+2; j=b.index(b'\n',i); h,w=[int(x) for x in b[i:j].split()[1::2]]
    d=np.frombuffer(b,np.uint8); p=j+1; out=np.zeros((h,w,4),np.uint8)
    for y in range(h):
        assert d[p]==2 and d[p+1]==2; p+=4
        for c in range(4):
            x=0
            while x<w:
                n=int(d[p]); p+=1
                if n>128: out[y,x:x+n-128,c]=d[p]; p+=1; x+=n-128
                else: out[y,x:x+n,c]=d[p:p+n]; p+=n; x+=n
    f=np.ldexp(1.0,out[...,3].astype(int)-136); f[out[...,3]==0]=0
    return (out[...,:3].astype(np.float64)+0.5)*f[...,None]
