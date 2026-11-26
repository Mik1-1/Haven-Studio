from __future__ import annotations
import io, json, os, re, secrets, unicodedata, shutil, stat, sys, tempfile, time, urllib.parse, urllib.request, urllib.error, uuid, webbrowser, zipfile, xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Timer, RLock
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict
from datetime import datetime
from PIL import Image
import numpy as np
import subprocess, socket, hashlib
import geometry
import textures as cwtextures
import engine_setup
import game_textures
import download_sources as ds

ROOT = Path(__file__).resolve().parent
HOME = Path(os.environ.get('HAVEN_HOME', ROOT)).resolve()
DATA = Path(os.environ.get('HAVEN_DATA', HOME / 'workspace')).resolve()
DATA.mkdir(parents=True, exist_ok=True)
PROJECTS=DATA/'projects'; PROJECTS.mkdir(exist_ok=True)
BACKUPS=DATA/'backups'; BACKUPS.mkdir(exist_ok=True)
TOKEN=secrets.token_urlsafe(24)
LOCK=RLock(); MAX_UPLOAD=250*1024*1024; MAX_EXPANDED=700*1024*1024
META={'vehicles.meta':'VEHICLE_METADATA_FILE','handling.meta':'HANDLING_FILE','carcols.meta':'CARCOLS_FILE','carvariations.meta':'VEHICLE_VARIATION_FILE','vehiclelayouts.meta':'VEHICLE_LAYOUTS_FILE','vehiclelayouts_*.meta':'VEHICLE_LAYOUTS_FILE'}
ROOT_TYPES={'CVehicleModelInfo__InitDataList':'VEHICLE_METADATA_FILE','CHandlingDataMgr':'HANDLING_FILE','CVehicleModelInfoVarGlobal':'CARCOLS_FILE','CVehicleModelInfoVariation':'VEHICLE_VARIATION_FILE','CVehicleMetadataMgr':'VEHICLE_LAYOUTS_FILE'}
STATIC_STREAM={'.yft','.ytd','.ydr','.ydd'}
STREAM={'.yft','.ytd','.ydr','.ydd','.ybn','.ytyp','.ycd','.ypt','.ymap'}
CATALOG=[
 {'name':'FiveM Lore Friendly Pack','description':'Biblioteca de vehículos lore-friendly. Varios tipos de vehículos; consulta autores y permisos.','url':'https://github.com/SpiritsCreations/FiveM-Lore-Friendly-Pack','repo':'SpiritsCreations/FiveM-Lore-Friendly-Pack','tags':'civil coche pack lore friendly police','source':'GitHub'},
 {'name':'Lore-Friendly Cars — LividDS','description':'Colección de vehículos; repositorio archivado, versiones publicadas.','url':'https://github.com/LividDS/Lorefriendly-Cars/releases','repo':'LividDS/Lorefriendly-Cars','tags':'civil deportivo pack lore friendly','source':'GitHub'},
 {'name':'FiveM Lore-Friendly Vehicles','description':'Catálogo de coches civiles con referencias a sus autores y códigos de spawn.','url':'https://github.com/Aweetumn-LLC/FiveM-Lorefriendly-Vehicles','repo':'Aweetumn-LLC/FiveM-Lorefriendly-Vehicles','tags':'civil sedan deportivo pack lore friendly','source':'GitHub'},
 {'name':'Police Vapid Scout','description':'Publicación policial no ELS; el recurso indica escrow. Puede no ser editable.','url':'https://forum.cfx.re/t/free-police-vapid-scout-non-els-lore-friendly/5379155','tags':'policia police suv patrulla vapid scout gratis','source':'Cfx.re'},
 {'name':'[FREE] Unmarked Buffalo 4 Police Vehicle','description':'Vehículo policial publicado en Cfx.re.','url':'https://forum.cfx.re/t/free-unmarked-buffalo-4-police-vehicle/5198223','tags':'policia police buffalo gratis','source':'Cfx.re'},
 {'name':'FiveM Civ Car Pack','description':'Biblioteca civil con enlaces a modelos y autores.','url':'https://github.com/PLKMJNB/FiveM-Civ-Car-Pack','repo':'PLKMJNB/FiveM-Civ-Car-Pack','tags':'civil sedan deportivo coche pack','source':'GitHub'}]

# Public releases explicitly advertised as free by their authors. Some require entitlement.
CATALOG += [dict(name=name,description='Publicación gratuita del autor; comprueba condiciones y descarga.',url='https://forum.cfx.re/t/'+ident,tags=tags+' gratis free',source='Cfx.re') for name,ident,tags in [
 ('[FREE] Wasteland 4x4 Pickup','5438750','pickup offroad apocalypse civil'),
 ('[FREE] Annis Elegy WB US Police','5413906','police policia deportivo'),
 ('[FREE] Rebla Phantom Sport SUV','5439041','civil deportivo suv escrow'),
 ('[FREE] Police Declasse Alamo 2700LX','5332049','police policia suv escrow'),
 ('[FREE] Police Vapid Scout 2020','5318964','police policia suv escrow'),
 ('[FREE] ONX Benefactor Jogger','5381767','civil van furgoneta escrow'),
 ('[FREE] ONX Vapid Scout Police Interceptor Utility 2025','5408440','police policia suv escrow'),
 ('[FREE] Albany Esperanto','5237978','civil sedan coche'),
 ('[FREE] Bravado Bison Box Truck','5269964','civil truck camion'),
 ('Vapid STX [Free | FiveM]','5318949','civil coche'),
 ('[FREE] RUNE Pirog M3X Christmas Delivery Truck','5439944','truck camion civil'),
 ('[FREE] Driveschool Car','5363882','civil coche'),
 ('[FREE] Ubermacht Rhinehart Stage 3','5421907','civil deportivo lore friendly'),
 ('[FREE] Inverto Coquette E10','5241997','civil deportivo coquette electric car'),
 ('[FREE] Police Invetero Coquette','5050021','police policia deportivo coquette car'),
 ('[FREE] Police Vapid Torrence','5050013','police policia sedan torrence car'),
 ('[FREE] Police Bravado Buffalo S','5050017','police policia sedan buffalo car'),
 ('[FREE] Police Vapid Scout (Noisiak)','5050005','police policia suv scout car')]]

def require(ok,msg):
 if not ok: raise ValueError(msg)

def slug(s):
 s=re.sub(r'[^a-z0-9_-]+','_',s.lower()).strip('_-')[:64]
 require(s and not s.startswith('.'),'Nombre de recurso no válido'); return s

def safe_rel(s):
 require(isinstance(s,str) and '\\' not in s and '\x00' not in s and ':' not in s,'Ruta no válida')
 p=PurePosixPath(s); require(not p.is_absolute() and p.parts and all(x not in ('.','..') for x in p.parts),'Ruta no válida')
 for x in p.parts:
  require(not any(c in x for c in '<>"|?*') and not x.endswith(('.', ' ')) and not re.match(r'(?i)^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)',x),'Nombre incompatible con Windows')
 return Path(*p.parts)

def under(base,s):
 p=(base/safe_rel(s)).resolve(); require(p.is_relative_to(base.resolve()),'Ruta fuera del proyecto');return p

def project(pid):
 require(re.fullmatch(r'[0-9a-f]{32}',str(pid)),'Proyecto no válido'); p=PROJECTS/pid
 require(p.is_dir(),'Proyecto no encontrado'); return p

def write_json(p,obj):
 tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,p)

def extract_zip(raw,target):
 require(zipfile.is_zipfile(raw),'Selecciona un ZIP válido; RAR y 7z deben extraerse antes.')
 with zipfile.ZipFile(raw) as z:
  infos=z.infolist();require(len(infos)<=12000,'ZIP con demasiados archivos');require(sum(i.file_size for i in infos)<=MAX_EXPANDED,'ZIP demasiado grande descomprimido (700 MB máx.)')
  seen=set()
  for i in infos:
   if i.is_dir():continue
   p=under(target,i.filename);key=str(p.relative_to(target)).casefold();require(key not in seen,'Archivos duplicados en el ZIP');seen.add(key)
   require(not stat.S_ISLNK(i.external_attr>>16),'ZIP con enlaces simbólicos no permitido')
   p.parent.mkdir(parents=True,exist_ok=True)
   with z.open(i) as inp,p.open('wb') as out: shutil.copyfileobj(inp,out)

def files_in(p):return sorted((f for f in p.rglob('*') if f.is_file()),key=lambda x:str(x).lower())

def meta_type(f):
 try:
  tag=ET.parse(f).getroot().tag.split('}')[-1]
 except ET.ParseError as exc:raise ValueError(f'META XML inválido: {f.name} (línea {exc.position[0]}, columna {exc.position[1]}). {exc.msg}')
 return META.get(f.name.lower()) or ROOT_TYPES.get(tag)

def safe_runtime_requirement(dep):
 return isinstance(dep,str) and bool(re.fullmatch(r'/(?:gameBuild:[0-9]{3,6}|server:[0-9]{1,8}|onesync|assetpacks|policy:[A-Za-z0-9_-]{1,64}|native:0x[0-9a-fA-F]{1,16})',dep))

def manifest_for(p, build_requirements=()):
 lines=["fx_version 'cerulean'","game 'gta5'","", "-- Generated by Haven Studio (static vehicles only)"]
 metas=[]
 for dep in build_requirements:
  require(safe_runtime_requirement(dep),'Requisito de ejecución inválido')
  lines.append("dependency '"+dep+"'")
 for f in files_in(p):
  if f.suffix.lower()=='.meta':
   typ=meta_type(f); require(typ,f'META no reconocido: {f.name}'); rel=f.relative_to(p).as_posix();require("'" not in rel and '\n' not in rel and '\r' not in rel,'Nombre META no válido');metas.append((typ,rel))
 order=['HANDLING_FILE','VEHICLE_LAYOUTS_FILE','VEHICLE_METADATA_FILE','CARCOLS_FILE','VEHICLE_VARIATION_FILE']
 metas.sort(key=lambda x:order.index(x[0]) if x[0] in order else 9)
 if metas:
  lines+=['','files {']+[f"    '{r}'," for _,r in metas]+['}']+[f"data_file '{t}' '{r}'" for t,r in metas]
 return '\n'.join(lines)+'\n'

def tuning_models(p):
 # carcols mod kits reference component drawables, not spawnable vehicles.
 names=set()
 for f in files_in(p):
  if f.suffix.lower()!='.meta':continue
  try:r=ET.parse(f).getroot()
  except (ET.ParseError,OSError):continue
  if r.tag.split('}')[-1]!='CVehicleModelInfoVarGlobal' and f.name.casefold()!='carcols.meta':continue
  for mod in r.findall('.//visibleMods/Item'):
   for item in mod.iter('modelName'):
    if item.text:names.add(item.text.strip().casefold())
  for mod in r.findall('.//linkMods/Item'):
   for item in mod.iter('modelName'):
    if item.text:names.add(item.text.strip().casefold())
 return names

def inspect(p):
 allf=files_in(p); stream=[f for f in allf if f.suffix.lower() in STREAM]; yfts=[f for f in stream if f.suffix.lower()=='.yft' and not f.stem.lower().endswith('_hi')];ytds=[f for f in stream if f.suffix.lower()=='.ytd']; warnings=[];errors=[];models=[]; handling=set(); refs=[]
 if not yfts:errors.append('No hay modelos YFT principales.')
 names={f.stem.casefold() for f in yfts}; counts={}
 for f in stream:
  key=f.name.casefold();counts[key]=counts.get(key,0)+1
  if f.suffix.lower() in STATIC_STREAM:
   with f.open('rb') as h:magic=h.read(4)
   if magic!=b'RSC7':errors.append(f'{f.name}: cabecera no RSC7; posible archivo protegido, inválido o formato no soportado.')
  if f.stat().st_size>16*1024*1024:warnings.append(f'{f.name}: supera 16 MiB; revisar tamaño y streaming.')
 for n,c in counts.items():
  if c>1:errors.append(f'Archivo de streaming duplicado: {n}')
 for f in allf:
  if f.suffix.lower()!='.meta':continue
  try:
   typ=meta_type(f);r=ET.parse(f).getroot()
   if not typ:errors.append(f'META no soportado: {f.name}')
   if typ=='VEHICLE_METADATA_FILE':
    for item in r.findall('.//InitDatas/Item'):
     n=(item.findtext('modelName') or '').strip();h=(item.findtext('handlingId') or '').strip();td=(item.findtext('txdName') or '').strip()
     if n:
      models.append(n);refs.append((n,h,td))
      if n.casefold() not in names:errors.append(f'Modelo de vehicles.meta sin YFT: {n}')
   if typ=='HANDLING_FILE': handling.update((x.text or '').strip().casefold() for x in r.iter('handlingName'))
  except (ValueError,ET.ParseError) as e:errors.append(str(e))
 if len({m.casefold() for m in models})!=len(models):errors.append('modelName duplicado en los META.')
 if not models and yfts: warnings.append('Sin vehicles.meta con modelos: podría ser un reemplazo de un vehículo base, no un add-on.')
 parts=tuning_models(p)-{m.casefold() for m in models}
 if models:
  unknown=[f.name for f in yfts if f.stem.casefold() not in {m.casefold() for m in models}|parts]
  if unknown:warnings.append(f'{len(unknown)} modelos YFT no declarados en vehicles.meta (pueden ser piezas o variantes): '+', '.join(unknown))
 if not ytds:warnings.append('Sin YTD externo: puede usar texturas embebidas o del juego.')
 tdnames={f.stem.casefold() for f in ytds}
 for n,h,td in refs:
  if h and h.casefold() not in handling:warnings.append(f'{n}: handling {h} no incluido; podría depender del juego u otro recurso.')
  if td and td.casefold() not in tdnames:warnings.append(f'{n}: diccionario {td} no incluido; podría ser compartido o embebido.')
 return {'models':models or [f.stem for f in yfts if f.stem.casefold() not in parts], 'tuning_parts': sorted(f.stem for f in yfts if f.stem.casefold() in parts),'textures':[f.relative_to(p).as_posix() for f in ytds], 'size':sum(f.stat().st_size for f in allf),'files':len(allf),'warnings':list(dict.fromkeys(warnings)),'errors':list(dict.fromkeys(errors))}

def literal_car_names(text):
 # Accept ONLY literal AddTextEntry calls, optionally inside the standard one-shot
 # Citizen.CreateThread(function() ... end) wrapper. Never run or copy this Lua.
 text=re.sub(r'(?m)^\s*--[^\n]*','',text).strip()
 text=re.sub(r'^\s*(?:Citizen\.)?CreateThread\s*\(\s*function\s*\(\s*\)\s*','',text)
 text=re.sub(r'\s*end\s*\)\s*;?\s*$','',text)
 call=r"AddTextEntry\s*\(\s*(['\"])[A-Za-z0-9_]{1,64}\1\s*,\s*(['\"])[^'\"\\\r\n]{1,128}\2\s*\)\s*;?"
 return bool(re.search(call,text)) and not re.sub(call,'',text).strip()

def manifest_policy(text, label_paths=()):
 # Inspect literal declarations only. Never execute or copy the original manifest.
 # Unknown/complex dependencies stay blocked for installation.
 text=re.sub(r'--\[\[.*?\]\]', '', text, flags=re.S)
 text=re.sub(r'(?m)^\s*--[^\n]*','',text)
 warnings=[];blocked=[];builds=[]
 # Only remove literal client declarations for paths already checked as label-only.
 allowed={x.casefold() for x in label_paths}
 def remove_label_declaration(m):
  body=m.group(1) if m.group(1) is not None else m.group(2)
  vals=re.findall(r"['\"]([^'\"\r\n]+)['\"]",body)
  leftover=re.sub(r"['\"][^'\"\r\n]+['\"]",'',body)
  if vals and not re.sub(r'[\s,;]','',leftover) and all(v.removeprefix('./').casefold() in allowed for v in vals):return ''
  return m.group(0)
 text=re.sub(r"\bclient_scripts\s*\{([^}]*?)\}|\bclient_script\s*(?:\(\s*)?(['\"][^'\"\r\n]+['\"])(?:\s*\))?",remove_label_declaration,text,flags=re.I|re.S)
 if re.search(r'\bescrow_ignore\b',text,re.I):warnings.append('El manifest declara escrow_ignore; no indica por sí solo cifrado. Se comprueban los archivos reales.')
 if re.search(r'\b(?:client_scripts?|server_scripts?|shared_scripts?|ui_page)\b',text,re.I):blocked.append('El manifest declara scripts o interfaz ejecutable. Solo se permite editar los archivos estáticos; instalación bloqueada.')
 if re.search(r'\bdata_file\s*[\( ]*?[\"\']AUDIO_',text,re.I):blocked.append('Audio personalizado no admitido todavía; se requiere conservar su configuración para instalar.')
 dep_pattern=r"\bdependencies\s*\{([^}]*?)\}|\bdependency\s*(?:\(\s*)?(['\"])([^'\"\r\n]+)\2"
 matches=list(re.finditer(dep_pattern,text,re.I|re.S))
 for m in matches:
  if m.group(1) is not None:
   vals=re.findall(r"['\"]([^'\"]+)['\"]",m.group(1)); leftover=re.sub(r"['\"][^'\"]+['\"]",'',m.group(1))
   if re.sub(r'[\s,;]','',leftover) or not vals:blocked.append('Declaración de dependencias no reconocida.')
  else:vals=[m.group(3)]
  for dep in vals:
   if safe_runtime_requirement(dep):builds.append(dep);warnings.append('Requisito original '+dep+' conservado en el manifest generado.')
   else:blocked.append('Dependencia no admitida para instalación automática: '+dep)
 if re.search(r'\bdependenc(?:y|ies)\b',re.sub(dep_pattern,'',text,flags=re.I|re.S),re.I):blocked.append('Declaración de dependencias no reconocida.')
 return warnings,blocked,list(dict.fromkeys(builds))

def normalize(source,dest):
 dest.mkdir(); allf=files_in(source); ignored=[]; blocked=[]; warnings=[]; builds=[]
 labels={f for f in allf if f.name.lower() in ('car_names.lua','vehicle_names.lua','labels.lua') and f.stat().st_size<=256*1024 and literal_car_names(f.read_text(encoding='utf-8-sig',errors='replace'))}
 for f in allf:
  rel=f.relative_to(source); ext=f.suffix.lower(); name=f.name.lower()
  if name in ('fxmanifest.lua','__resource.lua'):
   w,b,g=manifest_policy(f.read_text(encoding='utf-8',errors='replace'),[x.relative_to(f.parent).as_posix() for x in labels if x.is_relative_to(f.parent)]);warnings.extend(w);blocked.extend(b);builds.extend(g)
   continue
  if f in labels:
   ignored.append(rel.as_posix());warnings.append(rel.as_posix()+' contiene solo nombres de vehículos y se ha omitido sin ejecutar. Los nombres personalizados pueden no aparecer en el juego.');continue
  if name=='.fxap' or ext in ('.awc','.rpf','.rel','.lua','.js','.dll','.exe','.asi','.so','.bat','.cmd','.ps1','.vbs','.msi','.scr','.com','.lnk','.hta','.py','.jar','.sh','.cpl','.sys','.pif','.wsf'):
   blocked.append(f'Archivo no soportado en recurso estático: {rel.as_posix()}');continue
  if ext in STREAM and ext not in STATIC_STREAM:
   blocked.append(f'Formato fuera del modo vehículo estático: {rel.as_posix()}');continue
  if ext in STREAM or ext=='.meta':
   if ext in STREAM:
    tail=Path(*rel.parts[1:]) if rel.parts[0].lower()=='stream' else rel
    dst=dest/'stream'/tail
   else:
    tail=Path(*rel.parts[1:]) if rel.parts[0].lower()=='data' else rel
    dst=dest/'data'/tail
   require(not dst.exists(),f'Colisión de rutas: {dst.name}');dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,dst)
  else:ignored.append(rel.as_posix())
 builds=list(dict.fromkeys(builds));errors=blocked[:]
 try:(dest/'fxmanifest.lua').write_text(manifest_for(dest,builds),encoding='utf-8')
 except ValueError as e:errors.append(str(e))
 return ignored,errors,list(dict.fromkeys(warnings)),builds

def import_zip(raw,label):
 with tempfile.TemporaryDirectory(dir=DATA) as td:
  temp=Path(td);extract_zip(raw,temp)
  if os.name=='nt':defender_scan(temp)
  roots=sorted({f.parent for f in files_in(temp) if f.name.lower() in ('fxmanifest.lua','__resource.lua')},key=lambda p:len(p.parts))
  roots=[p for p in roots if not any(q!=p and q in p.parents for q in roots)]
  if not roots:
   yfts=[f for f in files_in(temp) if f.suffix.lower()=='.yft'];require(yfts,'El ZIP no contiene vehículos YFT extraídos.')
   while len(list(temp.iterdir()))==1 and next(temp.iterdir()).is_dir():temp=next(temp.iterdir())
   roots=[temp]
  require(len(roots)<=100,'Demasiados recursos en un solo ZIP; importa por separado.')
  out=[]
  for r in roots:
   if not any(f.suffix.lower()=='.yft' for f in files_in(r)):continue
   pid=uuid.uuid4().hex;p=PROJECTS/pid;p.mkdir()
   try:
    ignored,blocked,import_warnings,builds=normalize(r,p/'resource'); name=slug(r.name if r!=temp else Path(label).stem)
    if name in ('stream','data'):name='haven_vehicle'
    write_json(p/'info.json',{'id':pid,'name':name,'source':label,'ignored':ignored,'blocked':blocked,'import_warnings':import_warnings,'build_requirements':builds,'created':datetime.now().isoformat(timespec='seconds')})
    out.append(details(pid))
   except Exception:shutil.rmtree(p);raise
  require(out,'No se encontraron recursos de vehículos.');return out

def basic_plan(p, d):
 # Only offer a clearly labelled static fallback. Never copy original scripts,
 # protected assets or unrecognised dependencies, and never invent XML data.
 if not d.get('errors'):return None
 resource=p/'resource'; omitted=[]; invalid=[]
 for f in files_in(resource):
  if f.is_symlink():return None
  if f.suffix.lower() not in STATIC_STREAM|{'.meta'} and f!=resource/'fxmanifest.lua':return None
  if f.suffix.lower()=='.meta':
   try:meta_type(f)
   except ValueError:
    if f.name.casefold() not in ('carcols.meta','carvariations.meta'):return None
    invalid.append(f.name.casefold());omitted.append(f.relative_to(resource).as_posix())
 if 'carcols.meta' in invalid:
  # Variations may reference a modkit in the broken carcols. Do not ship dangling references.
  omitted.extend(f.relative_to(resource).as_posix() for f in files_in(resource) if f.name.casefold()=='carvariations.meta')
 for e in d['errors']:
  if e.startswith('META XML inválido: ') and any(e.startswith('META XML inválido: '+n+' ') for n in invalid):continue
  if e.startswith('Archivo no soportado en recurso estático: ') and Path(e.split(': ',1)[1]).suffix.lower() in ('.lua','.js'):continue
  if e.startswith('El manifest declara scripts o interfaz ejecutable.'):continue
  return None
 if not any(f.suffix.lower()=='.meta' and f.name.casefold()=='vehicles.meta' for f in files_in(resource)):return None
 return {'omit':sorted(set(omitted)), 'scripts':[e.split(': ',1)[1] for e in d['errors'] if e.startswith('Archivo no soportado en recurso estático: ')], 'notice':'Instalación estática: no se ejecutan scripts del autor. Si se omite carcols o carvariations, pueden faltar tuning, luces, colores y extras. No garantiza que el vehículo funcione en juego.'}

def details(pid):
 p=project(pid);i=json.loads((p/'info.json').read_text(encoding='utf-8'));i.update(inspect(p/'resource'));i['vehicle_textures']=vehicle_textures(p/'resource');i['models']=list(dict.fromkeys(i['models']+[n for n in i['vehicle_textures'] if n not in {m.casefold() for m in i['models']}]));i['vehicles']=vehicle_cards(p/'resource');i['errors']+=i.get('blocked',[]);i['warnings']+=i.get('import_warnings',[]);i['errors']=list(dict.fromkeys(i['errors']));i['warnings']=list(dict.fromkeys(i['warnings']));i['manifest']=(p/'resource'/'fxmanifest.lua').read_text(encoding='utf-8') if (p/'resource'/'fxmanifest.lua').exists() else '';i['basic_plan']=basic_plan(p,i);return i

# Search candidates are not guaranteed to contain a vehicle until the archive is checked.
NON_VEHICLE = re.compile(r'\b(photo[ -]?taker|photograph(?:er|y)|screenshot|script|framework|garage system|vehicle shop|dealership|vehicle spawner|vehicle menu|vehicle keys|key system|handling editor|tutorial|template|hud|admin menu|vehicle lock|vehicle rental|vehicle inventory|vehicle damage system|vehicle tracker|vehicle hud|vehicle management|vehicle creator|vehicle image creator|vehicle merger|vehicle spawns|handling pack|vehicle metas|vehicle template|livery pack|liveries pack)\b',re.I)
def vehicle_candidate(name,tags='',description=''):
 title=str(name or '').replace('_',' ').replace('-',' ')
 if NON_VEHICLE.search(title):return False
 if re.search(r'\b(?:script|scripts|tool|tools|utility|utilities|development)\b',tags,re.I) and not re.search(r'\b(?:car|cars|vehicle|vehicles)\b',tags,re.I):return False
 return bool(re.search(r'\b(?:car|cars|vehicle|vehicles|pack|police|suv|pickup|truck|ambulance|interceptor|motorcycle|bike|sedan|coupe|sportscar|lore friendly|vapid|annis|buffalo|declasse|ubermacht|benefactor|rebla|porsche|ferrari|lamborghini|bmw|mercedes|audi|toyota|nissan|ford|chevrolet|pfister|comet|fivem)\b',title+' '+tags,re.I))

def download_key(url):
 m=re.fullmatch(r'https://forum\.cfx\.re/t/(?:[^/?#]+/)?(\d+)/?',url or '')
 return 'cfx:'+m[1] if m else 'github:'+ds.repo_of(url).casefold() if ds.repo_of(url) else ''

def unavailable_downloads():
 try:return {k:v for k,v in json.loads((DATA/'download-unavailable.json').read_text(encoding='utf-8')).items() if isinstance(v,(int,float)) and time.time()-v<86400}
 except (OSError,ValueError,AttributeError):return {}

def remember_download_failure(url,exc):
 k=download_key(url)
 if not k or not str(exc).startswith('No se encontró un ZIP descargable'):return
 try:
  failed=unavailable_downloads();failed[k]=time.time();write_json(DATA/'download-unavailable.json',failed)
 except OSError:pass

# Small bounded cache: never cache network failures or rate-limit responses.
PUBLIC_CACHE=OrderedDict(); PUBLIC_LOCK=RLock()
def public_json(url):
 now=time.monotonic()
 with PUBLIC_LOCK:
  hit=PUBLIC_CACHE.get(url)
  if hit and now-hit[0]<300:
   PUBLIC_CACHE.move_to_end(url);return hit[1]
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Haven-Studio/0.21','Accept':'application/json'}),timeout=8) as r:
  data=json.load(r)
 with PUBLIC_LOCK:
  PUBLIC_CACHE[url]=(time.monotonic(),data);PUBLIC_CACHE.move_to_end(url)
  while len(PUBLIC_CACHE)>128:PUBLIC_CACHE.popitem(last=False)
 return data

def search(q, source="all", price="all", page=1):
 page=max(1,min(10,int(page)));q=q.strip()[:100]
 fold=lambda x: ''.join(c for c in unicodedata.normalize('NFKD',x.casefold()) if not unicodedata.combining(c))
 terms=fold(q).split();translated=' '.join({'policia':'police','coche':'car','coches':'cars','camion':'truck','deportivo':'sports','ambulancia':'ambulance','bomberos':'fire','vehiculo':'vehicle','gratis':'free'}.get(t,t) for t in terms)
 local=[x for x in CATALOG if not terms or all(t in fold(x['name']+' '+x['tags']) for t in terms)] if page==1 else []
 jobs=[];remote=[];errors=[]
 if (q or price=='free') and source in ('all','GitHub'):
  # A brand and FiveM are enough; repositories need not contain the word vehicle.
  jobs.append(('GitHub','https://api.github.com/search/repositories?'+urllib.parse.urlencode({'q':(translated+' fivem in:name,description' if translated else 'fivem vehicle in:name,description'),'sort':'stars','per_page':30,'page':page})))
 if source in ('all','Cfx.re') and (q or price=='free' or page>1):
  queries=[(translated+' #releases tags:car').strip(),(translated+' vehicle #releases').strip()]
  if price=='free':
   queries=[(translated+' #releases tags:car+free').strip(),(translated+' #releases tags:car free').strip(),(translated+' free vehicle #releases').strip()]
   if q:queries.append((translated+' #releases tags:car').strip())
   else:queries=[x+' order:latest' for x in queries]
  jobs.extend(('Cfx.re','https://forum.cfx.re/search.json?'+urllib.parse.urlencode({'q':term,'page':page})) for term in queries)
 def fetch(job):
  provider,url=job
  try:return provider,public_json(url),None
  except Exception as exc:return provider,{},str(exc)
 if jobs:
  with ThreadPoolExecutor(max_workers=5) as pool:
   for provider,data,error in pool.map(fetch,jobs):
    if error:errors.append(provider+' no disponible: '+error);continue
    if provider=='GitHub':
     for x in data.get('items',[]):
      if not x.get('full_name') or not x.get('html_url'):continue
      remote.append({'name':x['full_name'],'description':x.get('description') or 'Repositorio público; precio y archivos por comprobar.','url':x['html_url'],'repo':x['full_name'],'source':provider,'stars':x.get('stargazers_count',0),'license':(x.get('license') or {}).get('spdx_id')})
    else:
     for t in data.get('topics',[])[:50]:
      if not isinstance(t.get('id'),int):continue
      remote.append({'name':t.get('title','Cfx release'),'description':'Publicación de la comunidad.','url':'https://forum.cfx.re/t/'+str(t['id']),'source':provider,'tags':' '.join(str(x.get('name','') if isinstance(x,dict) else x) for x in (t.get('tags') or [])),'image':t.get('image_url')})
 items={}
 for x in local+remote:
  if source!='all' and x['source']!=source:continue
  if not vehicle_candidate(x['name'],x.get('tags',''),x.get('description','')):continue
  k=download_key(x['url']) or x['url'];old=items.get(k,{})
  items[k]={**old,**x,'tags':' '.join(dict.fromkeys((old.get('tags','')+' '+x.get('tags','')).split())), 'image':x.get('image') or old.get('image')}
 failed=unavailable_downloads();results=[{**x,'unavailable':k in failed} for k,x in items.items()]
 def rank(x):
  title=fold(x['name']+' '+x.get('tags',''));return (x['unavailable'],not bool(re.search(r'\b(free|gratis)\b',title)), -sum(t in title for t in translated.split()),not bool(x.get('image')))
 results.sort(key=rank)
 return {'items':results[:120],'page':page,'has_more':page<10 and bool(remote),'notice':' · '.join(dict.fromkeys(errors)) or None,'links':[{'name':'GTA5-Mods','url':'https://www.gta5-mods.com/search/'+urllib.parse.quote(q or 'fivem vehicle')},{'name':'Cfx.re','url':'https://forum.cfx.re/search?q='+urllib.parse.quote((q or 'vehicle')+' #releases')}]}

def topic_info(url):
 m=re.fullmatch(r'https://forum\.cfx\.re/t/(?:[^/?#]+/)?(\d+)/?',url or '')
 require(m,'URL de Cfx.re no válida')
 # Topic checks are also used for card images. Cache briefly to reduce rate limiting.
 data=public_json('https://forum.cfx.re/t/'+m[1]+'.json')
 from html.parser import HTMLParser
 class Links(HTMLParser):
  def __init__(self):super().__init__();self.links=[];self.images=[]
  def handle_starttag(self,tag,attrs):
   a=dict(attrs)
   if tag=='a' and a.get('href'):self.links.append(a['href'])
   if tag=='img' and a.get('src') and not any(x in a.get('class','') for x in ('emoji','avatar')):self.images.append(a['src'])
 parser=Links();posts=data.get('post_stream',{}).get('posts',[])
 if posts:parser.feed(posts[0].get('cooked',''))
 links=[]
 for raw in parser.links:
  u=urllib.parse.urljoin('https://forum.cfx.re',raw);v=urllib.parse.urlsplit(u)
  if v.scheme!='https' or not v.hostname or v.username or v.password:continue
  if ds.candidate(u) or re.search(r'\.(zip|rar|7z)$',v.path,re.I) or v.hostname in ('github.com','drive.google.com','www.mediafire.com','mediafire.com','www.gta5-mods.com') or v.hostname.endswith('.tebex.io'):
   if u not in links:links.append(u)
 images=[urllib.parse.urljoin('https://forum.cfx.re',x) for x in parser.images]
 text=re.sub(r'<[^>]+>',' ',posts[0].get('cooked','')) if posts else '';title=data.get('title','');tags=' '.join(str(x.get('name','') if isinstance(x,dict) else x) for x in (data.get('tags') or []));protected=bool(re.search(r'Protected by Escrow\s+(?:Yes|True)\b|Assets are accessible\s+No\b',text,re.I) or re.search(r'\bescrow\b',tags,re.I));paid=bool(re.search(r'\bpaid\b',title+' '+tags,re.I));free=not paid and bool(re.search(r'\b(?:free|gratis)\b',title+' '+tags,re.I));
 return {'image':data.get('image_url') or next(iter(images),None),'images':list(dict.fromkeys(([data['image_url']] if data.get('image_url') else [])+images))[:12],'links':links[:25],'automatic':any(ds.candidate(u) for u in links),'tags':' '.join(str(x.get('name','') if isinstance(x,dict) else x) for x in (data.get('tags') or [])), 'vehicle_candidate':vehicle_candidate(data.get('title',''), ' '.join(str(x.get('name','') if isinstance(x,dict) else x) for x in (data.get('tags') or []))) if data.get('title') else None, 'paid':paid,'free':free,'protected':protected}

def cfx_zip_allowed(url):
 v=urllib.parse.urlsplit(url);h=v.hostname or ''
 return v.scheme=='https' and not v.username and not v.password and v.port in (None,443) and h in ('forum.cfx.re','forum-cfx-re.akamaized.net','dzyhasb6k2lmu.cloudfront.net')

def download_cfx(topic,url):
 require(url in topic_info(topic)['links'],'El enlace no figura en la publicación original.')
 require(cfx_zip_allowed(url) and urllib.parse.urlsplit(url).path.lower().endswith('.zip'),'Descarga externa: abre el enlace y selecciona el ZIP manualmente.')
 class Redirect(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,req,fp,code,msg,headers,newurl):
   require(cfx_zip_allowed(newurl),'Redirección externa: descarga manualmente.')
   return super().redirect_request(req,fp,code,msg,headers,newurl)
 with tempfile.TemporaryFile() as fp:
  with urllib.request.build_opener(Redirect()).open(urllib.request.Request(url,headers={'User-Agent':'Haven-Studio/0.3'}),timeout=35) as r:
   n=0
   while True:
    b=r.read(1024*1024)
    if not b:break
    n+=len(b);require(n<=MAX_UPLOAD,'ZIP superior a 250 MB.');fp.write(b)
  fp.seek(0);return import_zip(fp,urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit('/',1)[-1]))

def valid_repo(repo):
 require(re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo or '') and all(x not in ('.','..') for x in repo.split('/')),'Repositorio inválido')

def release_zips(repo):
 valid_repo(repo)
 releases=public_json('https://api.github.com/repos/'+repo+'/releases?per_page=10')
 out=[]
 for release in releases:
  if release.get('draft'):continue
  for asset in release.get('assets',[]):
   name=asset.get('name','');url=asset.get('browser_download_url','');size=asset.get('size',0)
   if name.lower().endswith('.zip') and 0<size<=MAX_UPLOAD and url.startswith('https://github.com/'+repo+'/releases/download/'):
    out.append({'name':name,'url':url,'size':size,'tag':release.get('tag_name','')})
 return out[:30]

def github_info(repo):
 valid_repo(repo);base='https://api.github.com/repos/'+repo;images=[];models=None;releases=[];warnings=[]
 def add(u):
  if not u:return
  v=urllib.parse.urlsplit(u)
  if v.scheme=='https' and v.hostname and not v.username and not v.password and not re.search(r'badge|shields|logo|avatar|workflow|icon|banner',u,re.I) and u not in images:images.append(u)
 try:
  data=public_json(base+'/readme');import base64
  text=base64.b64decode(data.get('content','')).decode('utf-8','replace')
  for u in re.findall(r'!\[[^\]]*\]\(([^\s)]+)',text)+re.findall(r'<img[^>]+src=[\"\']([^\"\']+)',text,re.I):
   add(urllib.parse.urljoin(data.get('download_url') or '',u))
 except Exception:warnings.append('README no disponible')
 try:
  meta=public_json(base);branch=meta.get('default_branch','main');tree=public_json(base+'/git/trees/'+urllib.parse.quote(branch,safe='')+'?recursive=1');paths=[x['path'] for x in tree.get('tree',[]) if x.get('type')=='blob'];models=sum(x.lower().endswith('.yft') for x in paths)
  if tree.get('truncated') and not models:models=None
  pics=[x for x in paths if re.search(r'\.(png|jpe?g|webp)$',x,re.I) and not re.search(r'(^|/)(textures?|ui|node_modules|\.github)(/|$)|badge|logo|avatar|icon|template|uvmap',x,re.I)]
  pics.sort(key=lambda x:(not bool(re.search(r'screenshot|preview|showcase|gallery|vehicle|car|photo',x,re.I)),len(x)))
  for path in pics[:12]:add('https://raw.githubusercontent.com/'+repo+'/'+urllib.parse.quote(branch,safe='')+'/'+urllib.parse.quote(path,safe='/'))
 except Exception:warnings.append('Archivos del repositorio no verificados')
 return {'image':next(iter(images),None),'images':images[:12],'models':models,'warnings':warnings}

def github_image(repo):return github_info(repo)['image']

def txd_parents(p,model):
 parents={};roots=[model.casefold()]
 for f in files_in(p):
  if f.suffix.lower()!='.meta':continue
  try:
   root=ET.parse(f).getroot()
   for item in root.findall('.//InitDatas/Item'):
    if (item.findtext('modelName') or '').strip().casefold()==model.casefold():
     txd=(item.findtext('txdName') or '').strip().casefold()
     if txd:roots.insert(0,txd)
   for item in root.findall('.//txdRelationships/Item'):
    child=(item.findtext('child') or '').strip().casefold();parent=(item.findtext('parent') or '').strip().casefold()
    if re.fullmatch(r'[a-z0-9_+-]{1,128}',child) and re.fullmatch(r'[a-z0-9_+-]{1,128}',parent):parents[child]=parent
  except (ET.ParseError,OSError):continue
 out=[];visited=set(roots)
 for root in roots:
  while root in parents and parents[root] not in visited and len(out)<16:
   root=parents[root];visited.add(root);out.append(root)
 return out

def vehicle_textures(p):
 refs={}
 for f in files_in(p):
  if f.suffix.lower()!='.meta':continue
  try:
   for item in ET.parse(f).getroot().findall('.//InitDatas/Item'):
    n=(item.findtext('modelName') or '').strip().casefold();td=(item.findtext('txdName') or '').strip().casefold()
    if n and td:refs[n]=td
  except ET.ParseError:pass
 textures=[f for f in files_in(p) if f.suffix.lower()=='.ytd'];out={};parts=tuning_models(p)-set(refs)
 for f in files_in(p):
  if f.suffix.lower()!='.yft' or f.stem.lower().endswith('_hi'):continue
  n=f.stem.casefold()
  if n in parts:continue
  keys={n,refs.get(n,n),*txd_parents(p,n)}
  out[n]=[t.relative_to(p).as_posix() for t in textures if any(t.stem.casefold() in (k,k+'_hi',k+'+hi',k+'_+hi') for k in keys)]
 return out

def vehicle_cards(p):
 meta={}
 for f in files_in(p):
  if f.suffix.lower()!='.meta':continue
  try:
   for item in ET.parse(f).getroot().findall('.//InitDatas/Item'):
    n=(item.findtext('modelName') or '').strip().casefold()
    if n:meta[n]={'label':(item.findtext('gameName') or '').strip(),'make':(item.findtext('vehicleMakeName') or '').strip()}
  except ET.ParseError:pass
 parts=tuning_models(p)-set(meta);tds=vehicle_textures(p)
 return [{'model':f.stem,'label':meta.get(f.stem.casefold(),{}).get('label') or f.stem,'make':meta.get(f.stem.casefold(),{}).get('make',''),'file':f.relative_to(p).as_posix(),'size':f.stat().st_size,'textures':tds.get(f.stem.casefold(),[])} for f in files_in(p) if f.suffix.lower()=='.yft' and not f.stem.lower().endswith('_hi') and f.stem.casefold() not in parts]

def geometry_cli():
 bundled=HOME/'vendor'/'codewalker'/'codewalker-cli.exe'
 if bundled.is_file():return str(bundled)
 cfg=DATA/'geometry-cli.txt'
 return cfg.read_text(encoding='utf-8').strip() if cfg.exists() else ''

def model_geometry(pid,model):
 p=project(pid); require_unprotected(p); matches=[f for f in files_in(p/'resource') if f.suffix.lower()=='.yft' and f.stem.casefold()==model.casefold()];require(len(matches)==1,'No se puede identificar un único modelo con ese nombre.')
 with matches[0].open('rb') as f:require(f.read(4)==b'RSC7','Modelo protegido o formato incompatible.')
 cli=geometry_cli()
 mesh=geometry.extract(matches[0],cli,DATA/'geometry-cache')
 # GTA's primary and secondary paint are defined independently from the YTD.
 mesh['paint_indices']=vehicle_paint_indices(p/'resource',model)
 return mesh

def vehicle_paint_indices(resource,model):
 for f in files_in(resource):
  if f.suffix.lower()!='.meta':continue
  try:
   root=ET.parse(f).getroot()
   if root.tag!='CVehicleModelInfoVariation':continue
   for item in root.findall('./variationData/Item'):
    if (item.findtext('modelName') or '').casefold()!=model.casefold():continue
    vals=(item.findtext('./colors/Item/indices') or '').split()
    if len(vals)>=2:return [int(vals[0]),int(vals[1])]
  except (ET.ParseError,ValueError,OSError):continue
 return []

def material_report(pid,model,include_shared=True):
 p=project(pid)/'resource';dictionaries=vehicle_textures(p).get(model.casefold(),[]);parents=txd_parents(p,model);dictionaries=list(dictionaries)
 for parent in parents:
  dictionaries.extend(f.relative_to(p).as_posix() for f in files_in(p) if f.suffix.lower()=='.ytd' and f.stem.casefold() in (parent,parent+'_hi',parent+'+hi') and f.relative_to(p).as_posix() not in dictionaries)
 mesh=model_geometry(pid,model);wanted={geometry.texture_key(t['texture']) for g in mesh['groups'] for t in g['textures'] if t.get('texture')};out={};reports=[];shared_errors=[]
 # Embedded textures belong to this model and take precedence over external sources.
 if mesh.get('embedded_key'):
  folder=DATA/'geometry-cache'/(mesh['embedded_key']+'-dds')
  game_textures.resolve(wanted,mesh.get('embedded',[]),out,lambda t:game_textures.png_ref(folder/t['file'],DATA,'YFT integrado'),shared_errors)
 for rel in dictionaries:
  report={'file':rel,'textures':[]}
  try:
   f=texture_path(pid,rel);_,items=cwtextures.export(f,geometry_cli(),DATA/'ytd-cache')
   report['textures']=[{'index':t['index'],'name':t['name'],'description':t['format'],'error':t.get('error',''),'recovered':bool(t.get('recovered'))} for t in items]
   game_textures.resolve(wanted,items,out,lambda t:{**game_textures.png_ref(t['path'],DATA,'YTD del vehículo'),'file':rel,'index':t['index']},shared_errors)
  except Exception as exc:report['error']=str(exc)
  reports.append(report)
 # Local shared dictionaries, never copied to the resource/server.
 game=game_textures.find_game(DATA)
 if include_shared and game and wanted-set(out) and Path(geometry_cli()).is_file():
  try:
   files,archive_errors=game_textures.shared_dictionaries(game,geometry_cli(),DATA,parents);shared_errors.extend(archive_errors)
   for f in files:
    try:
     _,items=cwtextures.export(f,geometry_cli(),DATA/'ytd-cache')
     game_textures.resolve(wanted,items,out,lambda t:game_textures.png_ref(t['path'],DATA,'GTA V / '+f.name),shared_errors)
    except Exception as exc:shared_errors.append(f.name+': '+str(exc))
  except Exception as exc:shared_errors.append(str(exc))
 groups=[{'shader':g['shader'],'uv_channels':list(g['uvs']),'textures':g['textures']} for g in mesh['groups']]
 unique=list({json.dumps(g,sort_keys=True):g for g in groups}.values())
 return {'model':model,'dictionaries':reports,'groups':unique,'matched':out,'geometry_groups':len(groups),'missing':sorted(wanted-set(out)),'game_found':bool(game),'shared_errors':shared_errors,'parent_dictionaries':parents}

def model_materials(pid,model):
 return material_report(pid,model)['matched']

def direct_allowed(url):return ds.allowed(url)
def direct_zip(url):return ds.direct(url)

def vehicle_archive(fp,depth=0,budget=None):
 # A public ZIP can be an outer archive holding a second ZIP of the actual resource.
 # No RAR/7z extraction or executable self-extractors. Check all paths and sizes first.
 if budget is None:budget=[MAX_EXPANDED,12000]
 require(zipfile.is_zipfile(fp),'La descarga no contiene un ZIP válido (puede requerir acceso manual).')
 fp.seek(0)
 with zipfile.ZipFile(fp) as z:
  infos=z.infolist();budget[0]-=sum(i.file_size for i in infos);budget[1]-=len(infos)
  require(budget[0]>=0 and budget[1]>=0,'Límite de seguridad del ZIP excedido.')
  for i in infos:
   if i.is_dir():continue
   safe_rel(i.filename);require(not stat.S_ISLNK(i.external_attr>>16),'ZIP con enlaces simbólicos no permitido')
   require(not i.flag_bits&1,'ZIP protegido por contraseña.')
  if any(i.filename.lower().endswith('.yft') for i in infos):
   fp.seek(0);return fp,False
  if depth<2:
   for i in infos:
    if not i.filename.lower().endswith('.zip'):continue
    require(i.file_size<=MAX_UPLOAD,'ZIP interno demasiado grande.')
    inner=tempfile.TemporaryFile()
    try:
     with z.open(i) as src:shutil.copyfileobj(src,inner)
     inner.seek(0)
     try:result,owns=vehicle_archive(inner,depth+1,budget)
     except ValueError as exc:
      if str(exc)!='La descarga no incluye vehículos YFT extraídos.':raise
      inner.close();continue
     if result is not inner:inner.close()
     return result,True
    except BaseException:inner.close();raise
 raise ValueError('La descarga no incluye vehículos YFT extraídos.')

def fetch_vehicle_zip(url,label):
 require(ds.allowed(url),'El proveedor necesita una descarga externa.')
 with tempfile.TemporaryFile() as fp:
  with ds.open_public(url,timeout=35) as r:
   n=0
   while True:
    b=r.read(1024*1024)
    if not b:break
    n+=len(b);require(n<=MAX_UPLOAD,'Archivo demasiado grande (250 MB máximo).');fp.write(b)
  fp.seek(0)
  # Scan the original download, including any enclosing archive, before parsing/import.
  if os.name=='nt':
   with tempfile.TemporaryDirectory(dir=DATA) as td:
    f=Path(td)/'download.zip'
    with f.open('wb') as out:shutil.copyfileobj(fp,out)
    defender_scan(Path(td))
   fp.seek(0)
  archive,owns=vehicle_archive(fp)
  try:archive.seek(0);return import_zip(archive,label)
  finally:
   if owns:archive.close()

def try_vehicle_sources(candidates):
 errors=[]
 for fn in candidates[:12]:
  try:return fn()
  except Exception as exc:
   msg=str(exc)
   if re.search(r'Defender|antivirus|amenaza|seguridad|ruta|protegido|RSC7|duplicado|colisión|límite|grande|simbólico|contraseña',msg,re.I):raise
   if not (isinstance(exc, (urllib.error.HTTPError, urllib.error.URLError)) or re.search(r'ZIP|YFT|descarga externa|no ofrece|redirección externa|Descarga temporalmente no disponible',msg,re.I)):raise
   errors.append(re.sub(r'^(?:No se encontró un ZIP descargable con vehículos YFT\. (?:Último intento: )?)+','',msg))
 if errors and any(re.search(r'403|429|rate limit|timed out|temporar|name resolution|urlopen error|HTTP Error 5',x,re.I) for x in errors):raise ValueError('Descarga temporalmente no disponible. '+errors[-1])
 raise ValueError('No se encontró un ZIP descargable con vehículos YFT. '+('Último intento: '+errors[-1] if errors else 'El autor no ofrece descarga directa compatible.'))

def auto_repo(repo):
 valid_repo(repo);assets=[]
 try:assets=[a['url'] for a in release_zips(repo)]
 except Exception:pass
 if not assets:
  try:assets=ds.release_html(repo)
  except Exception:pass
 candidates=[lambda u=u:fetch_vehicle_zip(u,urllib.parse.unquote(urllib.parse.urlsplit(u).path.rsplit('/',1)[-1])) for u in assets[:10]]
 candidates.append(lambda:fetch_vehicle_zip('https://github.com/'+repo+'/archive/HEAD.zip',repo.split('/')[-1]+'.zip'))
 return try_vehicle_sources(candidates)

def import_public_link(url):
 repo=ds.repo_of(url)
 if repo:return auto_repo(repo)
 urls=ds.resolve(url)
 return try_vehicle_sources([lambda u=u:fetch_vehicle_zip(u,urllib.parse.unquote(urllib.parse.urlsplit(u).path.rsplit('/',1)[-1]) if urllib.parse.urlsplit(u).path.lower().endswith('.zip') else 'vehicle.zip') for u in urls])

def auto_cfx(topic):
 info=topic_info(topic);links=info['links'];require(info.get('vehicle_candidate') is not False,'Esta publicación es una herramienta o script, no un vehículo.');require(not info.get('paid'),'Recurso de pago: requiere compra autorizada.');require(not info.get('protected'),'El autor indica protección Escrow; no se importará como editable.')
 links=sorted(dict.fromkeys(u for u in links if ds.candidate(u)),key=lambda u:0 if ds.direct(u) else 1 if not ds.repo_of(u) else 2)
 return try_vehicle_sources([lambda u=u:import_public_link(u) for u in links])

def download_repo(repo, asset=None):
 valid_repo(repo)
 if asset:
  require(any(x['url']==asset for x in release_zips(repo)),'El ZIP no pertenece a las versiones publicadas de este repositorio.')
  url=asset
 else:url='https://api.github.com/repos/'+repo+'/zipball'
 allowed={'api.github.com','codeload.github.com','github.com','release-assets.githubusercontent.com','objects.githubusercontent.com','github-releases.githubusercontent.com'}
 class Redirect(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,req,fp,code,msg,headers,newurl):
   v=urllib.parse.urlsplit(newurl);require(v.scheme=='https' and v.hostname in allowed and not v.username and not v.password and v.port in (None,443),'Redirección no permitida')
   return super().redirect_request(req,fp,code,msg,headers,newurl)
 with tempfile.TemporaryFile() as fp:
  with urllib.request.build_opener(Redirect()).open(urllib.request.Request(url,headers={'User-Agent':'Haven-Studio/0.4'}),timeout=35) as r:
   n=0
   while True:
    b=r.read(1024*1024)
    if not b:break
    n+=len(b);require(n<=MAX_UPLOAD,'ZIP superior a 250 MB; descarga un recurso individual.');fp.write(b)
  fp.seek(0);require(zipfile.is_zipfile(fp),'La descarga no es un ZIP válido.');
  with zipfile.ZipFile(fp) as z:require(any(i.filename.lower().endswith('.yft') for i in z.infolist()),'Este ZIP no contiene modelos YFT. Prueba otra versión o descarga el vehículo desde la publicación original.')
  fp.seek(0);return import_zip(fp,urllib.parse.unquote(url.rsplit('/',1)[-1]) if asset else repo.split('/')[-1]+'.zip')

def cfg_paths(value):
 require(isinstance(value,str) and value.strip(),'Selecciona la carpeta del servidor o su server.cfg.')
 p=Path(value.strip().strip('"')).expanduser().resolve()
 if p.is_dir():p=p/'server.cfg'
 require(p.name.lower()=='server.cfg' and p.is_file(),'No se encontró server.cfg. Selecciona la carpeta de datos activa de txAdmin.')
 r=p.parent/'resources';require(r.is_dir(),'No existe resources junto a server.cfg. Usa la carpeta de datos activa de txAdmin.');return p,r.resolve()

def discover_servers(roots=None):
 if roots is None:
  home=Path.home();drive=Path(os.environ.get('SystemDrive','C:')+'/' ) if os.name=='nt' else home
  roots=[ROOT,ROOT.parent,Path.cwd(),home/'Desktop',home/'Documents',home/'Downloads',drive/'FXServer',drive/'FiveM',drive/'txData',drive/'server-data',home/'txData',Path(os.environ.get('LOCALAPPDATA',str(home)))/'FiveM']
  if (DATA/'cfg.txt').is_file():roots.insert(0,Path((DATA/'cfg.txt').read_text(encoding='utf-8')).parent)
 # Explore only known roots and a few conventional subfolders; never scan entire drive.
 queue=[(Path(r),0) for r in roots];seen=set();found=[];budget=240
 while queue and budget>0:
  root,depth=queue.pop(0)
  try:
   root=root.resolve()
   if root in seen or not root.is_dir():continue
   seen.add(root);budget-=1
   if (root/'server.cfg').is_file() and (root/'resources').is_dir():
    found.append({'cfg':str(root/'server.cfg'),'label':root.name});continue
   if depth>=3:continue
   kids=[]
   for child in root.iterdir():
    if len(kids)>=80:break
    if child.is_symlink() or not child.is_dir():continue
    name=child.name.casefold()
    if name in ('resources','cache','node_modules','vendor','workspace','artifacts'):continue
    if name in ('txdata','server-data','data','fxserver','fivem') or 'server' in name or 'fivem' in name or root.name.casefold()=='txdata' or re.search(r'\b(?:esx|qbcore|qbox|cfx)',name):kids.append(child)
   queue.extend((c,depth+1) for c in kids)
  except OSError:continue
 return found[:20]

def choose_server_file():
 require(os.name=='nt','Selector de archivos disponible en Windows. Introduce la ruta manualmente.')
 code="import tkinter as t; from tkinter import filedialog; r=t.Tk();r.withdraw();r.attributes('-topmost',True);p=filedialog.askopenfilename(title='Selecciona el server.cfg de txAdmin',filetypes=[('server.cfg','server.cfg')]);print(p);r.destroy()"
 result=subprocess.run([sys.executable,'-c',code],capture_output=True,encoding='utf-8',env={**os.environ,'PYTHONIOENCODING':'utf-8'},timeout=180,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 require(result.returncode==0,'No se pudo abrir el selector de archivos. Introduce la ruta manualmente.')
 raw=result.stdout.strip();return {'cfg':str(cfg_paths(raw)[0]) if raw else ''}

def defender_scan(p):
 require(os.name=='nt','Microsoft Defender solo disponible en Windows. Instalación bloqueada.')
 candidates=sorted((Path(os.environ.get('ProgramData','C:/ProgramData'))/'Microsoft/Windows Defender/Platform').glob('*/MpCmdRun.exe'),reverse=True)
 candidates.append(Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Windows Defender/MpCmdRun.exe')
 exe=next((x for x in candidates if x.is_file()),None);require(exe,'Microsoft Defender no encontrado. Instalación bloqueada.')
 # DisableRemediation prevents silently treating a removed file as a clean result.
 try:r=subprocess.run([str(exe),'-Scan','-ScanType','3','-File',str(p),'-DisableRemediation'],capture_output=True,timeout=300,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 except (OSError,subprocess.TimeoutExpired) as exc:raise ValueError('No se pudo completar el antivirus: '+str(exc))
 require(r.returncode==0,'Defender detectó una amenaza o no pudo completar el análisis (código '+str(r.returncode)+'). Instalación bloqueada.')
 return True

def scan_resource(pid):
 p=project(pid)/'resource'; d=details(pid)
 require(not d['errors'],'Recurso bloqueado por validación estática.')
 for f in files_in(p):
  require(not f.is_symlink(),'Enlace no permitido')
  require(f.suffix.lower() in STATIC_STREAM|{'.meta'} or f==p/'fxmanifest.lua','Archivo no permitido: '+f.name)
 require((p/'fxmanifest.lua').read_text(encoding='utf-8')==manifest_for(p,d.get('build_requirements',[])),'Manifest modificado: instalación bloqueada.')
 defender_scan(p)
 require(not details(pid)['errors'],'Los archivos cambiaron durante el análisis.')
 return {'status':'clean','message':'Defender terminó sin amenazas notificadas. No es garantía absoluta.'}

def activate_local(name,port,password,update=False):
 require(re.fullmatch(r'[a-z0-9_-]{1,64}',name),'Nombre inválido')
 require(isinstance(password,str) and re.fullmatch(r'[A-Za-z0-9_!@#$%*+=.-]{1,128}',password),'Contraseña RCON inválida (sin espacios)')
 require(1<=int(port)<=65535,'Puerto inválido')
 records=[json.loads((b/'info.json').read_text(encoding='utf-8')) for b in BACKUPS.iterdir() if b.is_dir() and (b/'info.json').is_file()]
 require(any(r.get('name')==name and (Path(r['dest'])/'fxmanifest.lua').is_file() for r in records),'No consta instalación de este recurso por Haven.')
 replies=[]
 with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
  sock.settimeout(2.5);sock.connect(('127.0.0.1',int(port)))
  for cmd in ('refresh','ensure '+name):
   sock.send(b'\xff'*4+('rcon '+password+' '+cmd).encode()+b'\n')
   try:reply=sock.recv(65535).decode('utf-8','replace').lstrip('�').strip()
   except socket.timeout:raise ValueError('Sin respuesta RCON. Comprueba puerto, contraseña y servidor iniciado.')
   require(not re.search(r'bad rcon|invalid password|wrong password|failed|error|could not|no such resource',reply,re.I),'RCON rechazó el comando: '+reply[:500])
   replies.append(reply[:2000])
 listed=None
 try:
  with urllib.request.urlopen('http://127.0.0.1:'+str(int(port))+'/info.json',timeout=3) as response: info=json.load(response)
  if isinstance(info.get('resources'),list):listed=name in info['resources']
 except Exception:pass
 return {'replies':replies,'listed':listed,'message':('Recurso presente en la lista HTTP del servidor. Falta probar el spawn.' if listed else 'Comandos enviados; no se ha confirmado el recurso en la lista HTTP. Comprueba txAdmin y el spawn.')} 

def install(pid,cfg,name,approve,basic=False,update=False):
 require(not pending_drafts(pid),'Hay texturas pendientes de guardar. Abre el editor y guarda los borradores antes de instalar.')
 require(approve is True,'Confirma que tienes permiso y revisaste los avisos.');p=project(pid);d=details(pid);name=slug(name);cfg,rs=cfg_paths(cfg)
 if basic is True:
  plan=d.get('basic_plan');require(plan,'No existe una variante estática segura para este recurso.')
  with tempfile.TemporaryDirectory(dir=DATA) as tmp:
   stage=Path(tmp)/'resource';stage.mkdir()
   for f in files_in(p/'resource'):
    rel=f.relative_to(p/'resource').as_posix()
    require(not f.is_symlink(),'Enlace no permitido')
    if rel=='fxmanifest.lua' or rel in plan['omit']:continue
    require(f.suffix.lower() in STATIC_STREAM|{'.meta'},'Archivo no permitido: '+f.name)
    dst=under(stage,rel);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,dst)
   (stage/'fxmanifest.lua').write_text(manifest_for(stage,d.get('build_requirements',[])),encoding='utf-8')
   report=inspect(stage);require(not report['errors'],'La variante básica aún tiene errores: '+'; '.join(report['errors']))
   defender_scan(stage)
   result=install_files(stage,pid,cfg,rs,name,report['models'],update=update);result['basic']=True;result['omitted']=plan['omit']+plan['scripts'];return result
 require(not d['errors'],'Corrige los errores de validación antes de instalar.');scan_resource(pid)
 return install_files(p/'resource',pid,cfg,rs,name,d['models'],update=update)

def installed_by_haven(pid,cfg,dest,name):
 for record in BACKUPS.glob('*/info.json'):
  try:
   data=json.loads(record.read_text(encoding='utf-8'))
   if data.get('pid')==pid and data.get('name')==name and Path(data['dest']).resolve()==dest.resolve() and Path(data['cfg']).resolve()==cfg.resolve():return True
  except (OSError,ValueError,KeyError,TypeError):continue
 return False

def install_files(source,pid,cfg,rs,name,models,update=False):
 group=rs/'[haven]';require(not group.is_symlink(),'La carpeta [haven] no puede ser un enlace.');dest=group/name
 matches=[x for x in rs.rglob('*') if x.is_dir() and x.name.casefold()==name.casefold()]
 updating=bool(matches)
 if updating:
  require(update is True and matches==[dest] and not dest.is_symlink() and installed_by_haven(pid,cfg,dest,name),'Ya existe un recurso con ese nombre. Solo puedes actualizar el mismo proyecto instalado por Haven, con autorización.')
  require(not any(x.is_symlink() for x in dest.rglob('*')),'No se actualizará un recurso con enlaces.')
 existing={f.name.casefold() for f in rs.rglob('*.yft') if not(updating and f.is_relative_to(dest))};collisions=[f.name for f in source.rglob('*.yft') if f.name.casefold() in existing];require(not collisions,'Modelos ya existentes en resources: '+', '.join(collisions[:12]))
 raw=cfg.read_bytes();require(not raw.startswith((b'\xff\xfe',b'\xfe\xff')),'server.cfg UTF-16 no soportado.');text=raw.decode('utf-8-sig',errors='strict')
 has_ensure=bool(re.search(r'^\s*(?:ensure|start)\s+["\']?'+re.escape(name)+r'["\']?\s*(?:#.*)?$',text,re.M|re.I))
 require(updating or not has_ensure,'Ya existe un ensure/start para ese nombre.')
 bid=uuid.uuid4().hex;b=BACKUPS/bid;b.mkdir();(b/'server.cfg').write_bytes(raw)
 if updating:shutil.copytree(dest,b/'previous-resource')
 ending=b'\r\n' if b'\r\n' in raw else b'\n';addition=b'' if has_ensure else ending+b'# Haven Studio'+ending+('ensure '+name).encode()+ending
 group.mkdir(exist_ok=True);stage=rs.parent/('.haven-stage-'+bid);old=rs.parent/('.haven-old-'+bid);tmp=cfg.with_name(cfg.name+'.haven-'+bid+'.tmp');swapped=False;placed=False
 try:
  shutil.copytree(source,stage)
  if updating:dest.rename(old);swapped=True
  stage.rename(dest);placed=True
  if addition:tmp.write_bytes(raw+addition);os.replace(tmp,cfg)
 except Exception:
  if placed:shutil.rmtree(dest,ignore_errors=True)
  if swapped:old.rename(dest)
  raise
 finally:
  shutil.rmtree(stage,ignore_errors=True);tmp.unlink(missing_ok=True)
 if swapped:shutil.rmtree(old,ignore_errors=True)
 write_json(b/'info.json',{'cfg':str(cfg),'dest':str(dest),'name':name,'pid':pid,'date':datetime.now().isoformat(timespec='seconds')})
 return {'name':name,'destination':str(dest),'backup':bid,'commands':['refresh','ensure '+name],'models':models,'updated':updating}

def engine():
 vendor=HOME/'vendor';sys.path.insert(0,str(vendor)) if str(vendor) not in sys.path else None
 try:
  from ytd_editor.core.ytd_handler import YtdFile
  from ytd_editor.core.export_handler import save_ytd_as
  return YtdFile,save_ytd_as
 except ImportError as e:raise ValueError('Motor de texturas no disponible. Instala el motor integrado desde Ajustes. '+str(e))

def require_unprotected(p):
 info=json.loads((p/'info.json').read_text(encoding='utf-8'));require(not any(re.search(r'\.fxap(?:$|/)',v,re.I) for v in info.get('blocked',[])),'Recurso con protección Escrow: no se intentará extraer.')

def texture_path(pid,rel):
 p=project(pid);require_unprotected(p);f=under(p/'resource',rel);require(f.is_file() and f.suffix.lower()=='.ytd','YTD no válido');
 with f.open('rb') as h:require(h.read(4)==b'RSC7','Diccionario protegido o formato incompatible.')
 return f

def ytd_list(f):
 if Path(geometry_cli()).is_file():
  _,items=cwtextures.export(f,geometry_cli(),DATA/'ytd-cache');return [{'index':t['index'],'name':t['name'],'description':t['format'],'error':t.get('error',''),'recovered':bool(t.get('recovered'))} for t in items]
 Y,_=engine();y=Y.open(str(f));return [{'index':int(t.index),'description':str(t.describe()),'name':str(getattr(t,'name',''))} for t in y.textures]

def ytd_image(f,index,thumbnail=False):
 def encode(img):
  if thumbnail:img.thumbnail((96,96),Image.Resampling.LANCZOS)
  b=io.BytesIO();img.save(b,format='PNG',compress_level=1);return b.getvalue()
 if Path(geometry_cli()).is_file():
  _,items=cwtextures.export(f,geometry_cli(),DATA/'ytd-cache');require(0<=index<len(items),'Textura no encontrada.');require(not items[index].get('error'),items[index].get('error',''));img=cwtextures.decode_dds(items[index]['path']);return encode(img)
 Y,_=engine();y=Y.open(str(f));t=next((t for t in y.textures if t.index==index),None);require(t is not None,'Textura no encontrada');img=Image.fromarray(y.decode(t));return encode(img)

def ytd_save(f,index,raw,allow_expand=False):
 if Path(geometry_cli()).is_file():return cwtextures.save(f,index,raw,geometry_cli(),DATA/'ytd-cache',BACKUPS,allow_expand=allow_expand)
 require(not allow_expand,'Ampliar una plantilla requiere CodeWalker.')
 Y,save=engine();y=Y.open(str(f));t=next((t for t in y.textures if t.index==index),None);require(t is not None,'Textura no encontrada');orig=y.decode(t);img=np.array(Image.open(io.BytesIO(raw)).convert('RGBA'));require(img.shape==orig.shape,'Conserva las dimensiones originales de la textura.');bid=uuid.uuid4().hex;b=BACKUPS/bid;b.mkdir();shutil.copy2(f,b/f.name);tmp=f.with_name(f.stem+'.haven-tmp.ytd')
 try:
  save(y,{index:img},str(tmp));require(tmp.is_file(),'El motor no generó el archivo.');Y.open(str(tmp));os.replace(tmp,f)
 finally:tmp.unlink(missing_ok=True)
 return {'backup':str(b/f.name),'message':'YTD guardado en el proyecto. Instala el recurso para probarlo en el juego.'}

def draft_path(pid,file,index):
 texture_path(pid,file);require(0<=index<100000,'Índice de textura no válido.')
 return project(pid)/'drafts'/(hashlib.sha256((file+'|'+str(index)).encode()).hexdigest()+'.png')

def pending_drafts(pid):
 return list((project(pid)/'drafts').glob('*.png'))

def store_draft(pid,file,index,raw,expand=False,model=''):
 with Image.open(io.BytesIO(raw)) as im:
  require(im.format=='PNG' and im.width*im.height<=16777216,'Borrador PNG inválido.')
  im.load()
 p=draft_path(pid,file,index);p.parent.mkdir(exist_ok=True)
 write_json(p.with_suffix('.json'),{'file':file,'index':index,'expand':bool(expand),'model':model})
 tmp=p.with_suffix('.part');tmp.write_bytes(raw);os.replace(tmp,p);return p

def validate_blank_usage(pid,file,index,model):
 f=texture_path(pid,file)
 require(file in vehicle_textures(project(pid)/'resource').get(model.casefold(),[]),'El YTD no pertenece a este vehículo.')
 items=ytd_list(f);require(0<=index<len(items) and geometry.texture_key(items[index]['name'])=='blank','La ampliación solo se permite para la textura blank del diccionario seleccionado.')
 usage=geometry.blank_usage(model_geometry(pid,model))
 require(usage['liveries']>0,'No se ha encontrado una ranura de decoración de carrocería con UV para blank. Materiales: '+('; '.join(usage['references']) or 'sin referencias'))
 return usage

def commit_draft(pid,draft):
 require(draft.parent.resolve()==(project(pid)/'drafts').resolve(),'Borrador fuera del proyecto.')
 meta=json.loads(draft.with_suffix('.json').read_text(encoding='utf-8'));file=meta['file'];idx=int(meta['index']);require(draft==draft_path(pid,file,idx),'Identificador del borrador no coincide.')
 raw=draft.read_bytes();expand=bool(meta.get('expand'));f=texture_path(pid,file);usage=None
 if expand:usage=validate_blank_usage(pid,file,idx,meta.get('model',''))
 result=ytd_save(f,idx,raw,allow_expand=expand)
 draft.unlink(missing_ok=True);draft.with_suffix('.json').unlink(missing_ok=True)
 if usage and usage['other']:result['warning']='blank también está referenciada por otros materiales del vehículo; todos los usos de esta textura local pueden cambiar.'
 return result

def commit_project_drafts(pid):
 saved=0;warnings=[]
 for draft in sorted(pending_drafts(pid)):
  try:
   result=commit_draft(pid,draft);saved+=1
   if result.get('warning'):warnings.append(result['warning'])
  except Exception as exc:
   try:
    m=json.loads(draft.with_suffix('.json').read_text(encoding='utf-8'));label=f"{m['file']} (textura {m['index']})"
   except Exception:label=draft.name
   raise ValueError(f'Guardados {saved} borradores. No se pudo guardar {label}: {exc}. Los borradores restantes se conservan.') from exc
 return {'saved':saved,'warnings':list(dict.fromkeys(warnings))}

class Handler(BaseHTTPRequestHandler):
 def log_message(self,fmt,*args): print(fmt%args)
 def send(self,data,status=200,mime='application/json'):
  if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False).encode()
  self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(data)
 def params(self):return urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
 def readbody(self,limit=MAX_UPLOAD):
  n=int(self.headers.get('Content-Length','0'));require(0<=n<=limit,'Archivo demasiado grande.');return self.rfile.read(n)
 def auth(self):
  require(self.headers.get('Host')==self.server.haven_host,'Host no permitido')
  require(self.headers.get('X-Haven-Token')==TOKEN,'Sesión no válida. Recarga Haven.')
 def do_GET(self):
  try:
   require(self.headers.get('Host')==self.server.haven_host,'Host no permitido');path=urllib.parse.urlsplit(self.path).path;q=self.params();get=lambda k,d='':q.get(k,[d])[0]
   if path=='/':return self.send((ROOT/'web/index.html').read_text(encoding='utf-8').replace('__TOKEN__',TOKEN).encode(),mime='text/html; charset=utf-8')
   if path in ('/style.css','/app.js','/preview.js','/materials.js','/studio.js','/studio.css'):return self.send((ROOT/'web'/path[1:]).read_bytes(),mime='text/css' if path.endswith('css') else 'text/javascript')
   self.auth()
   if path=='/api/search':return self.send(search(get('q'),get('source','all'),get('price','all'),get('page','1')))
   if path=='/api/topic':return self.send(topic_info(get('url')))
   if path=='/api/releases':return self.send({'assets':release_zips(get('repo'))})
   if path=='/api/repo-image':return self.send(github_info(get('repo')))
   if path=='/api/projects':return self.send([details(p.name) for p in PROJECTS.iterdir() if p.is_dir() and (p/'info.json').exists()])
   if path=='/api/server-discover':return self.send(discover_servers())
   if path=='/api/settings':
    try:
     if not Path(geometry_cli()).is_file():engine()
     ok=True
    except ValueError:ok=False
    return self.send({'ytd':ok,'geometry_cli':geometry_cli(), 'geometry_ready':Path(geometry_cli()).is_file(), 'cfg':(DATA/'cfg.txt').read_text(encoding='utf-8') if (DATA/'cfg.txt').exists() else ''})
   if path=='/api/texture-diagnostic':return self.send(material_report(get('pid'),get('model'),include_shared=get('shared','1')!='0'))
   if path=='/api/materials':return self.send(model_materials(get('pid'),get('model')))
   if path=='/api/material-preview':
    ident=get('id');require(re.fullmatch(r'[a-f0-9]{64}',ident),'Identificador inválido.');f=DATA/'material-preview'/(ident+'.png');require(f.is_file(),'Textura no disponible.');return self.send(f.read_bytes(),mime='image/png')
   if path=='/api/game-settings':
    game=game_textures.find_game(DATA);return self.send({'path':str(game) if game else ''})
   if path=='/api/geometry':return self.send(model_geometry(get('pid'),get('model')))
   if path=='/api/model-thumb':
    mesh=model_geometry(get('pid'),get('model'));return self.send(geometry.thumbnail_bytes(mesh,DATA/'thumb-cache'),mime='image/png')
   if path=='/api/ytd':return self.send(ytd_list(texture_path(get('pid'),get('file'))))
   if path=='/api/draft':
    p=draft_path(get('pid'),get('file'),int(get('index')));return self.send(json.loads(p.with_suffix('.json').read_text(encoding='utf-8')) if p.exists() else {})
   if path=='/api/draft-image':
    p=draft_path(get('pid'),get('file'),int(get('index')));require(p.is_file(),'No hay borrador.');return self.send(p.read_bytes(),mime='image/png')
   if path=='/api/texture':return self.send(ytd_image(texture_path(get('pid'),get('file')),int(get('index')),thumbnail=get('thumb')=='1'),mime='image/png')
   if path=='/api/free-draft':
    f=DATA/'standalone-draft.png';require(f.is_file(),'No hay borrador independiente.');return self.send(f.read_bytes(),mime='image/png')
   if path=='/api/export':
    p=project(get('pid'));require(not pending_drafts(get('pid')),'Guarda los borradores antes de exportar.');d=details(get('pid'));require(not d['errors'],'Corrige los errores antes de exportar.');b=io.BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
     for f in files_in(p/'resource'):z.write(f,d['name']+'/'+f.relative_to(p/'resource').as_posix())
    return self.send(b.getvalue(),mime='application/zip')
   self.send({'error':'Ruta no encontrada'},404)
  except Exception as e:self.send({'error':str(e)},400)
 def do_POST(self):
  try:
   self.auth();path=urllib.parse.urlsplit(self.path).path;q=self.params();get=lambda k,d='':q.get(k,[d])[0]
   if path=='/api/server-choose':
    self.readbody(1024);return self.send(choose_server_file())
   with LOCK:
    if path=='/api/import':
     with tempfile.TemporaryFile() as fp:
      n=int(self.headers.get('Content-Length','0'));require(0<n<=MAX_UPLOAD,'ZIP máximo 250 MB.');left=n
      while left:
       chunk=self.rfile.read(min(left,1024*1024));require(chunk,'Carga incompleta');fp.write(chunk);left-=len(chunk)
      fp.seek(0);return self.send(import_zip(fp,get('name','vehicle.zip')))
    if path=='/api/free-draft':
     raw=self.readbody(80*1024*1024)
     with Image.open(io.BytesIO(raw)) as im:
      require(im.format=='PNG' and im.width*im.height<=16777216,'Borrador PNG inválido.');im.load()
     f=DATA/'standalone-draft.png';tmp=f.with_suffix('.part');tmp.write_bytes(raw);os.replace(tmp,f);return self.send({'ok':True})
    if path=='/api/draft/save':
     store_draft(get('pid'),get('file'),int(get('index')),self.readbody(80*1024*1024),get('expand')=='1',get('model'));return self.send({'ok':True})
    if path=='/api/ytd/save':
     expand=get('expand')=='1';pid=get('pid');file=get('file');idx=int(get('index'));raw=self.readbody(80*1024*1024);draft=store_draft(pid,file,idx,raw,expand,get('model'))
     return self.send(commit_draft(pid,draft))
    d=json.loads(self.readbody(1024*1024) or b'{}')
    if path=='/api/drafts/commit':return self.send(commit_project_drafts(d['pid']))
    if path=='/api/discard-draft':
     require(d.get('approve') is True,'Confirma descartar el borrador.');p=draft_path(d['pid'],d['file'],int(d['index']));p.unlink(missing_ok=True);p.with_suffix('.json').unlink(missing_ok=True);return self.send({'ok':True})
    if path=='/api/auto-cfx':
     try:return self.send(auto_cfx(d.get('topic')))
     except Exception as exc:remember_download_failure(d.get('topic'),exc);raise
    if path=='/api/auto-repo':
     try:return self.send(auto_repo(d.get('repo')))
     except Exception as exc:remember_download_failure('https://github.com/'+str(d.get('repo')),exc);raise
    if path=='/api/geometry-install':
     require(d.get('approve') is True,'Autoriza la instalación del motor externo.');cli=engine_setup.install(HOME,defender_scan);return self.send({'ok':True,'path':str(cli)})
    if path=='/api/game-settings':
     raw=d.get('path','').strip();require(raw,'Selecciona la carpeta de GTA V Legacy.');game=Path(raw).expanduser().resolve();require(game_textures.valid_game(game),'Selecciona la carpeta con GTA5.exe y x64e.rpf, no GTA V Enhanced.');(DATA/'gta-path.txt').write_text(str(game),encoding='utf-8');return self.send({'path':str(game)})
    if path=='/api/geometry-settings':
     cli=Path(d.get('path','')).expanduser().resolve();require(cli.is_file() and cli.name.lower()=='codewalker-cli.exe','Selecciona codewalker-cli.exe de una instalación de confianza.');(DATA/'geometry-cli.txt').write_text(str(cli),encoding='utf-8');return self.send({'ok':True})
    if path=='/api/download-cfx':return self.send(download_cfx(d.get('topic'),d.get('url')))
    if path=='/api/download':return self.send(download_repo(d.get('repo'),d.get('asset')))
    if path=='/api/settings':
     cfg,_=cfg_paths(d['cfg']);(DATA/'cfg.txt').write_text(str(cfg),encoding='utf-8');return self.send({'cfg':str(cfg)})
    if path=='/api/import-link':
     url=d.get('url','').strip();require(d.get('approve') is True,'Confirma que tienes permiso de uso.')
     if re.fullmatch(r'https://forum\.cfx\.re/t/(?:[^/?#]+/)?\d+/?',url):return self.send(auto_cfx(url))
     require(ds.candidate(url),'Este enlace no corresponde a una descarga pública compatible.');return self.send(import_public_link(url))
    if path=='/api/scan':return self.send(scan_resource(d['pid']))
    if path=='/api/activate':return self.send(activate_local(d['name'],d['port'],d['password'],d.get('update',False)))
    if path=='/api/install':return self.send(install(d['pid'],d['cfg'],d['name'],d.get('approve'),d.get('basic',False),d.get('update',False)))
    if path=='/api/delete':shutil.rmtree(project(d['pid']));return self.send({'ok':True})
   self.send({'error':'Ruta no encontrada'},404)
  except Exception as e:self.send({'error':str(e)},400)

def main():
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.haven_host=f'127.0.0.1:{server.server_port}';url='http://'+server.haven_host;print('Haven Studio v0.21:',url,flush=True)
 if '--no-browser' not in sys.argv:Timer(.5,lambda:webbrowser.open(url)).start()
 try:server.serve_forever()
 except KeyboardInterrupt:pass
 finally:server.server_close()
if __name__=='__main__':main()
