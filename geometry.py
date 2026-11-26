"""Experimental CodeWalker XML geometry adapter. Never modifies game files."""
import os, subprocess, tempfile, math, re, xml.etree.ElementTree as ET, hashlib, json, threading
CACHE_LOCK=threading.RLock()
from pathlib import Path
from PIL import Image, ImageDraw

def texture_key(name):
 return str(name or '').strip().casefold().removesuffix('.dds').replace('\\','/').rsplit('/',1)[-1]

def joaat(name):
 h=0
 for b in name.lower().encode():
  h=(h+b)&0xffffffff;h=(h+(h<<10))&0xffffffff;h^=h>>6
 h=(h+(h<<3))&0xffffffff;h^=h>>11;return (h+(h<<15))&0xffffffff

def texture_match(a,b):
 a,b=texture_key(a),texture_key(b)
 if not a or not b:return False
 if a==b:return True
 if a=='hash_%08x'%joaat(b) or b=='hash_%08x'%joaat(a):return True
 # GTA selects numbered variants of the same livery texture family.
 pattern=r'^(.*(?:_sign|_livery|_liv))_?\d+$'
 x,y=re.fullmatch(pattern,a),re.fullmatch(pattern,b)
 return bool(x and y and x[1]==y[1])

def livery_slot(group, slot):
 """Same paint/livery sampler rule as web/materials.js; require a usable UV."""
 shader=str(group.get('shader','')).casefold()
 param=str(slot.get('parameter','')).casefold()
 if not shader.startswith('vehicle_paint'):return False
 if not (re.search(r'livery|decal',param) or (re.match(r'^vehicle_paint(?:3|4|6|7)(?:[_.]|$)',shader) and param in ('diffusesampler2','diffusesampler3'))):return False
 uvs=group.get('uvs',{})
 return bool(uvs.get('TexCoord1') or uvs.get('TexCoord0') or any(uvs.values()))

def blank_usage(mesh):
 refs=[(g,t) for g in mesh['groups'] for t in g['textures'] if texture_key(t.get('texture'))=='blank' or texture_key(t.get('texture'))=='hash_%08x'%joaat('blank')]
 liveries=[(g,t) for g,t in refs if livery_slot(g,t)]
 return {'liveries':len(liveries),'other':len(refs)-len(liveries),'references':list(dict.fromkeys(str(g.get('shader',''))+' / '+str(t.get('parameter','')) for g,t in refs))}

SHADER_NAMES = ['vehicle_paint'+str(i)+suffix for i in range(1,9) for suffix in ('','_enveff','_lvr','_emissive')] + ['vehicle_mesh','vehicle_generic','vehicle_tire','vehicle_vehglass','vehicle_vehglass_inner','vehicle_lightsemissive','vehicle_lights','vehicle_badges','vehicle_detail','vehicle_interior','vehicle_licenseplate','vehicle_chrome','vehicle_glass']
PARAM_NAMES = ['DiffuseSampler','DiffuseSampler2','DiffuseSampler3','DirtSampler','SpecSampler','BumpSampler','NormalSampler','DetailSampler','LiverySampler','DecalSampler','PlateBgSampler','PlateBgBumpSampler','FontSampler','FontNormalSampler','matDiffuseColor']
def known_name(value,names):
 value=(value or '').strip()
 for name in names:
  for candidate in (name,name+'.sps') if names is SHADER_NAMES else (name,):
   if value.casefold()==f'hash_{joaat(candidate):08x}':return candidate
 return value

def shader_name(shader):
 if shader is None:return ''
 names=[known_name(shader.findtext(k,''),SHADER_NAMES) for k in ('FileName','Name')]
 return next((n for n in names if n and not n.lower().startswith('hash_')), next((n for n in names if n),''))

def mesh_xml(path):
 root=ET.parse(path).getroot(); drawable=root.find('Drawable')
 if drawable is None: raise ValueError('El modelo no contiene un Drawable principal compatible.')
 shaders=drawable.findall('./ShaderGroup/Shaders/Item'); groups=[]
 for lod in ('High','Medium','Low','VeryLow'):
  models=drawable.findall('./DrawableModels'+lod+'/Item')
  if models:break
 for model in models:
  for g in model.findall('./Geometries/Item'):
   vb=g.find('VertexBuffer'); idx=g.findtext('IndexBuffer/Data')
   if vb is None or not idx:continue
   layout=vb.find('Layout'); data=vb.findtext('Data') or vb.findtext('Data2')
   if layout is None or not data:continue
   tags=[el.tag for el in layout]; channels=[k for k in tags if k.startswith('TexCoord')]
   if 'Position' not in tags:continue
   vertices=[];normals=[];uvs={k:[] for k in channels}
   for row in data.strip().splitlines():
    if not row.strip():continue
    fields=re.split(r'\s{2,}|\t+',row.strip())
    if len(fields)!=len(tags):raise ValueError('Formato de vértices XML no compatible.')
    p=list(map(float,fields[tags.index('Position')].split()));vertices.append([p[0],p[2],-p[1]])
    if 'Normal' in tags:
     n=list(map(float,fields[tags.index('Normal')].split()));normals.append([n[0],n[2],-n[1]])
    for k in channels:uvs[k].append(list(map(float,fields[tags.index(k)].split()))[:2])
   indices=list(map(int,idx.split()))
   if len(indices)%3 or not vertices or min(indices)<0 or max(indices)>=len(vertices):raise ValueError('Índices de geometría inválidos.')
   si=int(g.find('ShaderIndex').get('value','0')) if g.find('ShaderIndex') is not None else 0
   shader=shaders[si] if si<len(shaders) else None
   params=[] if shader is None else [{'parameter':known_name(x.get('name',''),PARAM_NAMES),'texture':x.findtext('Name','')} for x in shader.findall('./Parameters/Item') if x.findtext('Name')]
   if not all(math.isfinite(v) for p in vertices for v in p) or not all(math.isfinite(v) for a in uvs.values() for p in a for v in p):raise ValueError('Coordenadas inválidas.')
   groups.append({'positions':vertices,'normals':normals,'uvs':uvs,'indices':indices,'shader':shader_name(shader), 'textures':params})
 if not groups:raise ValueError('No se pudo extraer geometría compatible del YFT.')
 if sum(len(g['indices']) for g in groups)>1500000:raise ValueError('Modelo demasiado complejo para esta versión.')
 return {'groups':groups,'lod':lod,'note':'Geometría principal sin piezas físicas separadas ni simulación de materiales del juego.'}

def extract(model,cli,cache):
 with CACHE_LOCK:return _extract(model,cli,cache)

def _extract(model,cli,cache):
 if not cli or not Path(cli).is_file():raise ValueError('Instala el motor 3D desde Ajustes con un clic.')
 key=hashlib.sha256(b'geometry-v012'+model.read_bytes()).hexdigest();cache.mkdir(exist_ok=True,parents=True);out=cache/(key+'.json')
 if out.exists():return json.loads(out.read_text())
 with tempfile.TemporaryDirectory() as td:
  dest=Path(td)/'xml';r=subprocess.run([str(Path(cli).resolve()),'xml','export',str(model.resolve()),str(dest),'--json'],cwd=str(Path(cli).resolve().parent),capture_output=True,timeout=90,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  if r.returncode:raise ValueError('El motor 3D no pudo abrir el modelo. Puede estar protegido o usar un formato incompatible.')
  xml=next(dest.rglob('*.yft.xml'),None)
  if not xml:raise ValueError('El motor no devolvió geometría YFT.')
  result=mesh_xml(xml)
  # CodeWalker exports embedded YFT texture DDS files beside the XML. Preserve them.
  import shutil
  embedded=cache/(key+'-dds');embedded.mkdir(exist_ok=True)
  found={}
  for f in dest.rglob('*'):
   if f.is_file() and f.suffix.casefold()=='.dds':
    name=texture_key(f.name)
    if name in found:found[name]=None;continue
    target=embedded/(hashlib.sha256(name.encode()).hexdigest()+'.dds');shutil.copyfile(f,target);found[name]=target.name
  result['embedded']=[{'name':n,'file':v} for n,v in found.items() if v];result['embedded_key']=key
  tmp=out.with_suffix(".tmp");tmp.write_text(json.dumps(result));os.replace(tmp,out);return result

def thumbnail(mesh):
 import numpy as np
 im=Image.new('RGB',(320,180),'#182430');draw=ImageDraw.Draw(im)
 parts=[]
 for g in mesh['groups']:
  p=np.asarray(g['positions'],dtype=float);x=p[:,0]*.8+p[:,2]*.6;y=p[:,1]*.9-p[:,0]*.26+p[:,2]*.26;z=p[:,2]*.8-p[:,0]*.6+p[:,1]*.3;parts.append((np.stack([x,y,z],axis=1),np.asarray(g['indices']).reshape(-1,3),p,g.get('shader','')))
 allp=np.concatenate([p for p,_,_,_ in parts]);lo=allp.min(0);hi=allp.max(0);scale=min(288/max(hi[0]-lo[0],.001),142/max(hi[1]-lo[1],.001));faces=[]
 for p,ix,orig,shader in parts:
  tris=p[ix];tr=orig[ix];n=np.cross(tr[:,1]-tr[:,0],tr[:,2]-tr[:,0]);n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-9);light=.33+.67*np.abs(n@np.array([.42,.81,.41]));pts=tris[:,:,:2].copy();pts[:,:,0]=(pts[:,:,0]-(lo[0]+hi[0])/2)*scale+160;pts[:,:,1]=90-(pts[:,:,1]-(lo[1]+hi[1])/2)*scale
  base=np.array([145,165,185]) if not re.search('glass|tire|tyre|rubber',shader,re.I) else np.array([55,70,85]);colors=np.clip(light[:,None]*base[None,:],0,255).astype(int)
  faces.extend(zip(tris[:,:,2].mean(1).tolist(),pts.tolist(),colors.tolist()))
 for _,pts,col in sorted(faces,key=lambda x:x[0]):draw.polygon([tuple(v) for v in pts],fill=tuple(col))
 return im

def thumbnail_bytes(mesh,cache):
 import io
 key=hashlib.sha256(json.dumps(mesh,separators=(',',':')).encode()).hexdigest();cache.mkdir(parents=True,exist_ok=True);f=cache/(key+'.png')
 with CACHE_LOCK:
  if f.exists():return f.read_bytes()
  b=io.BytesIO();thumbnail(mesh).save(b,format='PNG');raw=b.getvalue();tmp=f.with_suffix('.tmp');tmp.write_bytes(raw);os.replace(tmp,f);return raw
