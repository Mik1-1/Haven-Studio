"""Read-only recovery of uncompressed BGRA textures from a Legacy RSC7 YTD.
Used only when the XML exporter omitted a named DDS. No modifications to the resource.
"""
import struct, zlib
from pathlib import Path

LIMIT = 256 * 1024 * 1024

def page_size(flags):
    base = 512 << (flags & 15)
    return base * sum(((flags >> shift) & mask)*weight for shift, mask, weight in (
        (4,1,256),(5,3,128),(7,15,64),(11,63,32),(17,127,16),
        (24,1,8),(25,1,4),(26,1,2),(27,1,1)))

class LegacyYtd:
    def __init__(self, file):
        file=Path(file)
        if file.stat().st_size > LIMIT: raise ValueError('YTD demasiado grande')
        raw=file.read_bytes()
        if len(raw)<16 or raw[:4]!=b'RSC7': raise ValueError('YTD Legacy no compatible')
        version, sf, gf=struct.unpack_from('<III',raw,4)
        if version!=13: raise ValueError('Versión YTD no compatible')
        self.system=page_size(sf); self.graphics=page_size(gf)
        size=self.system+self.graphics
        if self.system<64 or size>LIMIT: raise ValueError('Páginas RSC7 no válidas')
        dec=zlib.decompressobj(-15)
        self.data=dec.decompress(raw[16:],size+1)
        if len(self.data)!=size or not dec.eof: raise ValueError('Tamaño RSC7 no válido')
        ptr,count,capacity=struct.unpack_from('<QHH',self.data,0x30)
        if not 0<count<=capacity<=4096: raise ValueError('Diccionario no válido')
        start=self.offset(ptr,count*8,False)
        self.names={}
        for i in range(count):
            p=self.offset(struct.unpack_from('<Q',self.data,start+8*i)[0],0x90,False)
            np=self.offset(struct.unpack_from('<Q',self.data,p+0x28)[0],1,False)
            end=self.data.find(b'\0',np,min(np+512,self.system))
            if end<0: raise ValueError('Nombre inválido')
            name=self.data[np:end].decode('utf-8').casefold()
            if name in self.names: raise ValueError('Nombre duplicado')
            self.names[name]=p
    def offset(self, ptr, length, graphic):
        base=0x60000000 if graphic else 0x50000000
        limit=self.graphics if graphic else self.system
        off=ptr-base
        if off<0 or length<0 or off+length>limit: raise ValueError('Puntero RSC7 inválido')
        return off+(self.system if graphic else 0)
    def bgra_dds(self,name):
        p=self.names.get(name.casefold())
        if p is None: raise ValueError('Textura no incluida en el diccionario')
        w,h,depth,stride,fmt=struct.unpack_from('<HHHHI',self.data,p+0x50)
        mips=self.data[p+0x5d]
        if fmt!=21 or depth!=1 or not (0<w<=8192 and 0<h<=8192 and 1<=mips<=max(w,h).bit_length()) or stride!=w*4:
            raise ValueError('Formato BGRA no compatible')
        length=sum(max(1,w>>i)*max(1,h>>i)*4 for i in range(mips))
        start=self.offset(struct.unpack_from('<Q',self.data,p+0x70)[0],length,True)
        header=bytearray(128); header[:4]=b'DDS '
        struct.pack_into('<7I',header,4,124,0x100f|(0x20000 if mips>1 else 0),h,w,stride,0,mips)
        struct.pack_into('<8I',header,76,32,0x41,0,32,0xff0000,0xff00,0xff,0xff000000)
        struct.pack_into('<I',header,108,0x1000|(0x400008 if mips>1 else 0))
        return bytes(header)+self.data[start:start+length]
