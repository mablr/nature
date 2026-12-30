"""Lecteur glTF minimal (numpy) : load(path) -> [dict(name,mat,pos,nor,uv,idx,M)] avec matrices monde appliquées."""
import json,os,numpy as np
CT={5126:'f4',5125:'u4',5123:'u2',5121:'u1',5120:'i1',5122:'i2'};NC={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}
def load(p):
    J=json.load(open(p));d=os.path.dirname(p);B=[np.memmap(os.path.join(d,b['uri']),mode='r',dtype='u1') for b in J['buffers']]
    def acc(i):
        a=J['accessors'][i];v=J['bufferViews'][a['bufferView']];n=NC[a['type']];t=np.dtype(CT[a['componentType']]);o=v.get('byteOffset',0)+a.get('byteOffset',0)
        s=v.get('byteStride') or n*t.itemsize; assert s==n*t.itemsize
        return np.frombuffer(B[v['buffer']][o:o+a['count']*s].tobytes(),t).reshape(-1,n)
    out=[]
    def rec(i,M):
        N=J['nodes'][i];T=np.eye(4)
        if 'matrix' in N: T=np.array(N['matrix']).reshape(4,4).T
        else:
            x,y,z,w=N.get('rotation',[0,0,0,1]);S=N.get('scale',[1,1,1])
            R=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
            T[:3,:3]=R*S;T[:3,3]=N.get('translation',[0,0,0])
        W=M@T
        if 'mesh' in N:
            for q in J['meshes'][N['mesh']]['primitives']:
                A=q['attributes'];P=acc(A['POSITION'])@W[:3,:3].T+W[:3,3];n=acc(A['NORMAL'])@np.linalg.inv(W[:3,:3]);n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-9
                out.append(dict(name=N.get('name'),mat=J['materials'][q['material']]['name'] if 'material' in q else '',pos=P,nor=n,uv=acc(A['TEXCOORD_0']).astype('f8'),idx=acc(q['indices']).reshape(-1,3).astype('i8'),M=W))
        for c in N.get('children',[]): rec(c,W)
    for r in J['scenes'][J.get('scene',0)]['nodes']: rec(r,np.eye(4))
    return out
if __name__=='__main__':
    import sys
    for p in sys.argv[1:]:
        for m in load(p): print(os.path.basename(p),m['name'],'|',m['mat'],'v',len(m['pos']),'t',len(m['idx']),'min',m['pos'].min(0).round(2),'max',m['pos'].max(0).round(2),'uv',m['uv'].min(0).round(2),m['uv'].max(0).round(2))
