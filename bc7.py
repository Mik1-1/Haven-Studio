"""Simple BC7 mode 6 encoder (RGBA, single subset). Lossy, not an optimal compressor.
Bit layout: Microsoft BC7 format mode reference. Preserves original DDS container.
"""
import numpy as np

def encode(image):
    a=np.asarray(image.convert('RGBA'),dtype=np.uint8);h,w=a.shape[:2]
    a=np.pad(a,((0,(-h)%4),(0,(-w)%4),(0,0)),mode='edge')
    blocks=a.reshape(a.shape[0]//4,4,a.shape[1]//4,4,4).transpose(0,2,1,3,4).reshape(-1,16,4)
    out=[];weights=np.array([0,4,9,13,17,21,26,30,34,38,43,47,51,55,60,64],dtype=np.int32)
    for start in range(0,len(blocks),4096):
        b=blocks[start:start+4096].astype(np.int32);n=len(b);ix=np.arange(n)
        # Estimate a principal color axis using the farthest pixel from the mean.
        d=b-b.mean(1,keepdims=True);axis=d[ix,(d*d).sum(2).argmax(1)];proj=(d*axis[:,None]).sum(2)
        endpoints=np.stack([b[ix,proj.argmin(1)],b[ix,proj.argmax(1)]],1)
        q0=np.clip(np.rint(endpoints/2),0,127).astype(np.int32)*2
        q1=np.clip(np.rint((endpoints-1)/2),0,127).astype(np.int32)*2+1
        quant=np.where((((q1-endpoints)**2).sum(2)<((q0-endpoints)**2).sum(2))[...,None],q1,q0)
        palette=(quant[:,0,None,:]*(64-weights[None,:,None])+quant[:,1,None,:]*weights[None,:,None]+32)//64
        ids=((b[:,:,None,:]-palette[:,None,:,:])**2).sum(3).argmin(2)
        swap=ids[:,0]>=8;quant[swap]=quant[swap,::-1,:];ids[swap]=15-ids[swap]
        bits=np.zeros((n,128),dtype=np.uint8);offset=0
        def put(values,width):
            nonlocal offset
            v=np.broadcast_to(values,(n,));bits[:,offset:offset+width]=(v[:,None]>>np.arange(width))&1;offset+=width
        put(64,7)
        for c in range(4):
            for e in range(2):put(quant[:,e,c]>>1,7)
        for e in range(2):put(quant[:,e,0]&1,1)
        for i in range(16):put(ids[:,i],3 if i==0 else 4)
        assert offset==128
        out.append(np.packbits(bits,axis=1,bitorder='little').tobytes())
    return b''.join(out)
