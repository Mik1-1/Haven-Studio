"""Read legacy YTDs with the existing CodeWalker engine; guarded DDS round-trip."""
import io, hashlib, json, os, shutil, struct, subprocess, tempfile, threading, zlib
from pathlib import Path
import xml.etree.ElementTree as ET
from functools import lru_cache
from PIL import Image
LOCK=threading.RLock()
def run(cli,*args):
 if not cli or not Path(cli).is_file():raise ValueError('Instala el motor 3D y texturas desde Ajustes.')
 exe=Path(cli).resolve()
 p=subprocess.run([str(exe),*map(str,args),'--json'],cwd=exe.parent,capture_output=True,timeout=120,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 if p.returncode:
  detail=(p.stderr or p.stdout or b'').decode('utf-8',errors='replace').strip()[-3000:]
  raise ValueError('CodeWalker no pudo procesar el YTD (código %s). %s'%(p.returncode,detail))
def entries(folder,strict=True):
 xml=next(folder.rglob('*.ytd.xml'),None)
 if not xml:raise ValueError('El motor no exportó el diccionario YTD.')
 root=ET.parse(xml).getroot();items=[]
 for n in root.findall('.//Item'):
  name=n.findtext('Name');fn=n.findtext('FileName')
  if not name or not fn:continue
  # Some exports place DDS files in subdirectories. Never follow a path outside the export.
  fn=fn.replace('\\','/');parts=fn.split('/')
  if any(x in ('','.','..') or ':' in x for x in parts) or not fn.lower().endswith('.dds'):raise ValueError('Nombre DDS no válido.')
  direct=xml.parent.joinpath(*parts)
  candidates=[direct] if direct.is_file() else [p for p in xml.parent.rglob('*') if p.is_file() and p.name.casefold()==parts[-1].casefold()]
  error='' if len(candidates)==1 else ('No se encontró la textura '+name if not candidates else 'Hay varias texturas DDS con el mismo nombre: '+name)
  if error and strict:raise ValueError(error)
  p=candidates[0] if not error else None;fmt=n.findtext('Format','');m=n.find('MipLevels');mips=int(m.get('value','1')) if m is not None else 1
  items.append(dict(index=len(items),name=name,path=p,format=fmt,mips=mips,error=error,filename=fn,width=int(n.find('Width').get('value','0')) if n.find('Width') is not None else 0,height=int(n.find('Height').get('value','0')) if n.find('Height') is not None else 0))
 if not items:raise ValueError('El diccionario no contiene texturas exportables.')
 return xml,items
@lru_cache(maxsize=256)
def file_digest(path,size,mtime,ctime):
 return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def export(f,cli,cache):
 st=f.stat();key=file_digest(str(f.resolve()),st.st_size,st.st_mtime_ns,st.st_ctime_ns);cache.mkdir(parents=True,exist_ok=True);dest=cache/key
 with LOCK:
  if not dest.exists():
   with tempfile.TemporaryDirectory(dir=cache) as td:
    stage=Path(td)/'export';run(cli,'xml','export',f.resolve(),stage);entries(stage,strict=False);stage.rename(dest)
  return recover_missing(dest,f,cache/(key+'-recovered-v014'))

def recover_missing(dest,f,folder):
 xml,items=entries(dest,strict=False)
 pending=[t for t in items if t['error'].startswith('No se encontró') and t['format']=='D3DFMT_A8R8G8B8']
 if not pending:return xml,items
 from legacy_ytd import LegacyYtd
 reader=None;folder.mkdir(exist_ok=True,parents=True)
 for t in pending:
  try:
   p=folder/(hashlib.sha256(t['name'].encode()).hexdigest()+'.dds')
   if not p.exists():
    if reader is None:reader=LegacyYtd(f)
    raw=reader.bgra_dds(t['name']);w,h,m,_=dds_info(raw)
    if m!=t['mips'] or t['width'] not in (0,w) or t['height'] not in (0,h):continue
    tmp=p.with_suffix('.tmp');tmp.write_bytes(raw);os.replace(tmp,p)
   decode_dds(p)
   t.update(path=p,error='',recovered=True)
  except (ValueError,OSError,struct.error,UnicodeError,zlib.error):continue
 return xml,items

def restore_stage(stage,items):
 """Add recovered bytes only to a temporary edit folder; never to original files."""
 xml,stage_items=entries(stage,strict=False)
 for t in items:
  if not t.get('recovered'):continue
  target=stage_items[t['index']]
  if not target['error'] or target['name']!=t['name']:raise ValueError('Exportación incoherente.')
  parts=t['filename'].split('/')
  if len(parts)>1:dest=xml.parent.joinpath(*parts)
  else:
   parents={x['path'].parent for x in stage_items if x['path'] is not None}
   if len(parents)!=1:raise ValueError('No se puede determinar dónde restaurar el DDS.')
   dest=next(iter(parents))/parts[0]
  if dest.exists() or not dest.resolve().is_relative_to(stage.resolve()):raise ValueError('Ruta DDS de recuperación no válida.')
  dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(t['path'],dest)
 return entries(stage)

def dds_info(raw):
 if len(raw)<128 or raw[:4]!=b'DDS ':raise ValueError('DDS inválido.')
 h,w=struct.unpack_from('<II',raw,12);m=max(1,struct.unpack_from('<I',raw,28)[0]);four=raw[84:88];return w,h,m,four

def decode_dds(path):
 """Read DDS for preview, including legacy D3DFMT_A8 (DDPF_ALPHA). Never rewrite input."""
 with Path(path).open('rb') as f:
  header=f.read(128)
  w,h,_,_=dds_info(header)
  if not 0<w<=8192 or not 0<h<=8192:raise ValueError('Dimensiones DDS no compatibles.')
  pf,flags,bits=struct.unpack_from('<II4xI',header,76)
  if pf==32 and flags==2 and bits==8:
   # A8 stores only alpha, not RGB. Direct3D expands absent color channels to white.
   pitch=struct.unpack_from('<I',header,20)[0]
   header_flags=struct.unpack_from('<I',header,8)[0]
   stride=pitch if header_flags&8 and pitch>=w else w
   if stride>8192*4:raise ValueError('Stride DDS inválido.')
   data=f.read(stride*h)
   if len(data)!=stride*h:raise ValueError('DDS A8 incompleto.')
   alpha=Image.frombytes('L',(w,h),data,'raw','L',stride,1)
   image=Image.new('RGBA',(w,h),(255,255,255,255));image.putalpha(alpha);return image
 with Image.open(path) as image:return image.convert('RGBA')

def replace_dds(raw,img):
 w,h,m,four=dds_info(raw)
 if img.size!=(w,h):raise ValueError('Conserva las dimensiones originales de la textura.')
 if m>max(w,h).bit_length() or not 0<w<=8192 or not 0<h<=8192:raise ValueError('Dimensiones o mipmaps no compatibles.')
 header=128;encoder=None
 if four in (b'DXT1',b'DXT3',b'DXT5'):
  block=8 if four==b'DXT1' else 16
  def encoder(im):
   buf=io.BytesIO();im.convert('RGBA').save(buf,format='DDS',pixel_format=four.decode());return buf.getvalue()[128:]
 elif four==b'DX10' and len(raw)>=148 and struct.unpack_from('<I',raw,128)[0] in (97,98,99) and struct.unpack_from('<IIII',raw,132)[:3]==(3,0,1):
  import bc7
  header=148;block=16;encoder=bc7.encode
 elif four in (b'ATI2',b'BC5U') or (four==b'DX10' and len(raw)>=148 and struct.unpack_from('<I',raw,128)[0] in (82,83) and struct.unpack_from('<IIII',raw,132)[:3]==(3,0,1)):
  header=148 if four==b'DX10' else 128;block=16
  def encoder(im):
   buf=io.BytesIO();im.convert('RGB').save(buf,format='DDS',pixel_format='BC5');return buf.getvalue()[148:]
 else:
  pf,flags,bits=struct.unpack_from('<II4xI',raw,76);masks=struct.unpack_from('<4I',raw,92)
  if pf==32 and flags==2 and bits==8 and four==b'\0'*4:encoder=lambda im:im.getchannel('A').tobytes()
  elif pf==32 and flags&64 and bits==32 and four==b'\0'*4 and masks in ((0xff0000,0xff00,0xff,0xff000000),(0xff,0xff00,0xff0000,0xff000000)):
   encoder=lambda im:im.convert('RGBA').tobytes('raw','BGRA' if masks[0]==0xff0000 else 'RGBA')
  else:raise ValueError('Formato DDS aún no compatible con guardado. El borrador PNG queda conservado; el YTD original no se modifica.')
  # Only accept tightly packed legacy mip chains, never guess padding.
  bpp=bits//8
  if struct.unpack_from('<I',raw,8)[0]&8 and struct.unpack_from('<I',raw,20)[0]!=w*bpp:raise ValueError('DDS con padding no compatible.')
 payload=[]
 for i in range(m):
  size=(max(1,w>>i),max(1,h>>i));im=img.resize(size,Image.Resampling.LANCZOS) if i else img;data=encoder(im);payload.append(data)
 result=raw[:header]+b''.join(payload)
 if len(result)!=len(raw):raise ValueError('El tamaño DDS original no coincide; no se modificará.')
 return result

def expand_blank_dds(raw,img):
 # Only expand a transparent local placeholder; preserve its original RGBA-capable format.
 w,h,m,four=dds_info(raw)
 if (w,h,m)!=(4,4,1):raise ValueError('La textura no es una plantilla de 4 × 4 con un mipmap.')
 if img.size!=(1024,1024):raise ValueError('La plantilla debe medir 1024 × 1024.')
 if Image.open(io.BytesIO(raw)).convert('RGBA').getchannel('A').getextrema()!=(0,0):raise ValueError('La plantilla original no es completamente transparente.')
 header_size=128;compressed=True
 if four in (b'DXT3',b'DXT5'):block=16
 elif four==b'DX10' and len(raw)>=148 and struct.unpack_from('<I',raw,128)[0] in (98,99) and struct.unpack_from('<IIII',raw,132)[:3]==(3,0,1):header_size=148;block=16
 elif four==b'\0'*4 and struct.unpack_from('<II4xI',raw,76)[0]==32 and struct.unpack_from('<II4xI',raw,76)[1]&64 and struct.unpack_from('<II4xI',raw,76)[2]==32 and struct.unpack_from('<4I',raw,92) in ((0xff0000,0xff00,0xff,0xff000000),(0xff,0xff00,0xff0000,0xff000000)):
  compressed=False;block=4
 else:raise ValueError('Formato original de blank no compatible con ampliación de color y transparencia.')
 size=lambda x: ((x+3)//4)**2*block if compressed else x*x*block
 if len(raw)!=header_size+size(4):raise ValueError('Tamaño original de la plantilla no válido.')
 header=bytearray(raw[:header_size]);flags=struct.unpack_from('<I',header,8)[0];flags=(flags|0x20000|0x6|(0x80000 if compressed else 8))&~(8 if compressed else 0x80000)
 struct.pack_into('<IIII',header,8,flags,1024,1024,size(1024) if compressed else 4096)
 struct.pack_into('<I',header,28,11);struct.pack_into('<I',header,108,struct.unpack_from('<I',header,108)[0]|0x400008)
 return replace_dds(bytes(header)+bytes(sum(size(max(1,1024>>i)) for i in range(11))),img)

def save(f,index,raw,cli,cache,backups,allow_expand=False):
 import uuid
 with LOCK,tempfile.TemporaryDirectory() as td:
  d=Path(td);xml,items=export(f,cli,cache);src=xml.parent
  if any(t['error'] for t in items):raise ValueError('No se puede guardar: faltan texturas originales. El YTD se conserva.')
  if not 0<=index<len(items):raise ValueError('Textura no encontrada.')
  stage=d/'edit';shutil.copytree(src,stage);xml2,items2=restore_stage(stage,items);t=items2[index];old=t['path'].read_bytes();img=Image.open(io.BytesIO(raw)).convert('RGBA')
  if allow_expand and dds_info(old)[:2]!=img.size:
   if t['name'].casefold()!='blank':raise ValueError('Solo se puede ampliar la plantilla blank.')
   t['path'].write_bytes(expand_blank_dds(old,img));tree=ET.parse(xml2)
   nodes=[n for n in tree.getroot().iter('Item') if n.findtext('Name')==t['name'] and n.findtext('FileName')]
   if len(nodes)!=1:raise ValueError('No se puede identificar la plantilla en el XML.')
   for key,value in [('Width',1024),('Height',1024),('MipLevels',11)]:
    node=nodes[0].find(key)
    if node is None:raise ValueError('El XML no contiene '+key)
    node.set('value',str(value))
   tree.write(xml2,encoding='utf-8',xml_declaration=True);_,items2=entries(stage)
  else:t['path'].write_bytes(replace_dds(old,img))
  out=d/f.name;run(cli,'xml','import',xml2,out)
  verify=d/'verify';run(cli,'xml','export',out,verify);_,check=recover_missing(verify,out,d/'recovered-verify');
  if any(t['error'] for t in check):raise ValueError('La verificación no ha recuperado todas las texturas. El original se conserva.')
  expected={x['name']:(x['format'],x['mips'],x['path'].read_bytes()) for x in items2};actual={x['name']:(x['format'],x['mips'],x['path'].read_bytes()) for x in check}
  # CodeWalker may normalize DDS headers. Require unchanged payload, dimensions, format and mip count.
  def sig(v):return v[:2]+(dds_info(v[2]),v[2][148 if v[2][84:88]==b'DX10' else 128:])
  if len(expected)!=len(items2) or len(actual)!=len(check) or list(expected)!=list(actual) or any(sig(v)!=sig(actual[k]) for k,v in expected.items()):raise ValueError('La verificación del YTD reconstruido no coincide. No se ha guardado ningún cambio.')
  backup=backups/uuid.uuid4().hex;backup.mkdir();shutil.copy2(f,backup/f.name);tmp=f.with_name(f.stem+'.haven-tmp.ytd')
  try:shutil.copy2(out,tmp);os.replace(tmp,f)
  finally:tmp.unlink(missing_ok=True)
  return {'backup':str(backup/f.name),'message':'YTD guardado y verificado. Prueba el recurso en FiveM.'}
