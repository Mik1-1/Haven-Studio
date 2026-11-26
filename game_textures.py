"""Read-only GTA V Legacy shared texture discovery and cached preview images."""
import os, json, re, hashlib, tempfile, threading, subprocess
from pathlib import Path
from PIL import Image
import textures, geometry
LOCK=threading.RLock()
SHARED=('vehshare.ytd','vehshare_worn.ytd','vehshare_truck.ytd','vehshare_army.ytd','vehshare+hi.ytd')
def valid_game(p):
 return (p/'GTA5.exe').is_file() and (p/'x64e.rpf').is_file()
def find_game(data):
 candidates=[];cfg=data/'gta-path.txt'
 if cfg.exists():candidates.append(Path(cfg.read_text(encoding='utf-8').strip()))
 if os.name=='nt':
  base=Path(os.environ.get('ProgramData',r'C:\ProgramData'))/'Epic'/'EpicGamesLauncher'/'Data'/'Manifests'
  for p in base.glob('*.item'):
   try:
    loc=json.loads(p.read_text(encoding='utf-8-sig')).get('InstallLocation');
    if loc:candidates.append(Path(loc))
   except (OSError,ValueError):pass
  try:
   import winreg
   for name in (r'SOFTWARE\Rockstar Games\Grand Theft Auto V',r'SOFTWARE\WOW6432Node\Rockstar Games\Grand Theft Auto V'):
    try:
     with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,name) as k:candidates.append(Path(winreg.QueryValueEx(k,'InstallFolder')[0]))
    except OSError:pass
  except ImportError:pass
  for drive in 'CDEFGHI':
   for path in (r'Program Files\Epic Games\GTAV',r'Epic Games\GTAV',r'Program Files\Rockstar Games\Grand Theft Auto V',r'Program Files (x86)\Steam\steamapps\common\Grand Theft Auto V',r'SteamLibrary\steamapps\common\Grand Theft Auto V'):
    candidates.append(Path(drive+':\\'+path))
 return next((p for p in candidates if valid_game(p)),None)
def run_cli(cli,*args):
 exe=Path(cli).resolve()
 if not exe.is_file():raise ValueError('Motor CodeWalker no disponible.')
 r=subprocess.run([str(exe),*map(str,args),'--json'],cwd=exe.parent,capture_output=True,timeout=180,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 if r.returncode:raise ValueError((r.stderr or r.stdout).decode(errors='replace')[-1200:] or 'Error de extracción RPF')
 return r.stdout

def archive_dictionaries(game,cli,data,archive,names):
 stat=archive.stat();key=hashlib.sha256(f'{archive.resolve()}|{stat.st_size}|{stat.st_mtime_ns}'.encode()).hexdigest();folder=data/'shared-preview-v2'/key
 with LOCK:
  folder.mkdir(parents=True,exist_ok=True)
  index=folder/'entries.json'
  if not index.exists():
   raw=run_cli(cli,'rpf','list',archive,'--contains','.ytd','--game-dir',game)
   entries=json.loads(raw)['entries'];found={}
   for item in entries:
    path=item['path'];name=path.replace('\\','/').split('/')[-1].casefold()
    if name.endswith('.ytd') and name not in found:found[name]=path
   index.write_text(json.dumps(found),encoding='utf-8')
  found=json.loads(index.read_text(encoding='utf-8'));files=[];errors=[]
  for name in names:
   if name not in found or not re.fullmatch(r"[a-z0-9_+.-]+\.ytd",name):continue
   dest=folder/name
   try:
    if not dest.is_file():
     with tempfile.TemporaryDirectory(dir=folder) as td:
      target=Path(td)/name;run_cli(cli,'rpf','extract',archive,found[name],target,'--game-dir',game)
      if not target.is_file():raise ValueError('CodeWalker no devolvió el diccionario.')
      with target.open('rb') as f:
       if f.read(4)!=b'RSC7':raise ValueError('Diccionario no compatible con Legacy.')
      os.replace(target,dest)
    files.append(dest)
   except Exception as exc:errors.append(name+': '+str(exc))
  return files,errors

def shared_dictionaries(game,cli,data,parents=()):
 # Look in the stock archive and common DLC locations; no full-game scan or modification.
 base=game/'x64e.rpf';packs=game/'update'/'x64'/'dlcpacks';files=[];errors=[];remaining=list(dict.fromkeys([p+'.ytd' for p in parents]+list(SHARED)))
 likely=('patch2023_02','patch2023_2','patchdayg9ecng','patchday3ng','patchday27ng','mpsecurity','mptuner','mpheist4')
 archives=[base,game/'update'/'update.rpf',game/'update'/'update2.rpf']+[packs/p/'dlc.rpf' for p in likely]
 parent_names={p+'.ytd' for p in parents}
 # Search the rest of installed DLCs for unresolved explicit parents, not every generic texture.
 extra=sorted((f for f in packs.glob('*/dlc.rpf') if f not in archives),key=lambda f:f.parent.name,reverse=True)
 for archive in archives+extra:
  if not archive.is_file():continue
  names=list(remaining) if archive==base else [n for n in remaining if n in parent_names or (archive in archives and n in SHARED)]
  if archive in archives and archive!=base:
   # Updated vehshare dictionaries can provide references absent in the base game.
   names=list(dict.fromkeys(names+['vehshare.ytd']))
  if not names:continue
  try:
   f,e=archive_dictionaries(game,cli,data,archive,names);files.extend(f);errors.extend(e);remaining=[n for n in remaining if n not in {x.name for x in f}]
  except Exception as exc:errors.append(archive.parent.name+'/'+archive.name+': '+str(exc))
 if remaining:
  missing=[p+'.ytd' for p in parents if p+'.ytd' in remaining]
  if missing:errors.append('Diccionarios padre no localizados: '+', '.join(missing))
 # Explicit parent dictionaries before generic fallback dictionaries.
 order={n:i for i,n in enumerate([p+'.ytd' for p in parents]+list(SHARED))}
 return sorted(files,key=lambda f:order.get(f.name,999)),errors

def png_ref(path,data,source):
 # Only server-discovered DDS paths are passed here. No user-supplied file paths are served.
 key=hashlib.sha256(b'preview-v013'+path.read_bytes()).hexdigest();folder=data/'material-preview';folder.mkdir(exist_ok=True,parents=True);dest=folder/(key+'.png')
 with LOCK:
  if not dest.exists():
   img=textures.decode_dds(path);img.thumbnail((4096,4096));tmp=folder/(key+'.tmp');img.save(tmp,format='PNG');os.replace(tmp,dest)
 return {'preview_id':key,'source':source}

def resolve(wanted, entries, result, make_ref, errors=None):
 """Exact name/hash first, never substitute a different numbered livery."""
 by_key={}
 for t in entries:
  if t.get('error'):continue
  name=geometry.texture_key(t['name'])
  if name:by_key.setdefault(name,t);by_key.setdefault('hash_%08x'%geometry.joaat(name),t)
 for name in sorted(wanted-set(result)):
  t=by_key.get(name)
  if t is None:
   t=by_key.get('hash_%08x'%geometry.joaat(name))
  if t is not None:
   try:result[name]=make_ref(t)
   except Exception as exc:
    if errors is not None:errors.append(name+': '+str(exc))
    continue
