"""Install the optional third-party Windows engine from its upstream repository."""
import hashlib, io, json, os, shutil, stat, subprocess, tempfile, urllib.request, urllib.parse, zipfile
from pathlib import Path
SOURCE='https://codeload.github.com/argonz-dev/argonz-fivem-skills/zip/refs/heads/master'
MAX=100*1024*1024
ALLOWED={'.exe','.dll','.config','.txt','.md','.json','.xml'}
REQUIRED={'codewalker-cli.exe','codewalker.core.dll','sharpdx.dll','sharpdx.mathematics.dll'}

def unpack(raw,dest):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        seen=set(); total=0
        for info in z.infolist():
            parts=info.filename.split('/')
            if len(parts)!=4 or parts[1:3]!=['tools','CodeWalkerCLI'] or info.is_dir(): continue
            name=parts[-1]; low=name.lower()
            if Path(name).suffix.lower() not in ALLOWED: continue
            if not name or any(c in name for c in '\\:<>|?*"') or name.rstrip(' .')!=name or low in seen or stat.S_ISLNK(info.external_attr>>16): raise ValueError('Archivo del motor no válido.')
            if low.endswith('.exe') and low!='codewalker-cli.exe': continue
            total+=info.file_size
            if total>MAX: raise ValueError('Motor demasiado grande.')
            seen.add(low)
            with z.open(info) as src,(dest/name).open('xb') as dst: shutil.copyfileobj(src,dst)
        if not REQUIRED<=seen: raise ValueError('El paquete del motor no contiene todas las dependencias esperadas.')

def probe(exe):
    r=subprocess.run([str(exe.resolve()),'version','--json'],cwd=str(exe.parent),capture_output=True,timeout=30,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if r.returncode!=0: raise ValueError('El motor no arranca. Comprueba .NET Framework 4.8. '+r.stderr.decode(errors='replace')[:300])

def install(root,scan):
    if os.name!='nt': raise ValueError('El motor requiere Windows x64 y .NET Framework 4.8.')
    dest=root/'vendor'/'codewalker'; exe=dest/'codewalker-cli.exe'
    if exe.is_file() and (dest/'haven-install.json').is_file(): return exe
    if dest.exists(): raise ValueError('Ya existe una carpeta de motor no gestionada. No se sobrescribirá.')
    dest.parent.mkdir(parents=True,exist_ok=True)
    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            u=urllib.parse.urlsplit(newurl)
            if u.scheme!='https' or u.hostname!='codeload.github.com': raise ValueError('Redirección de descarga no autorizada.')
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    with urllib.request.build_opener(Redirect()).open(urllib.request.Request(SOURCE,headers={'User-Agent':'Haven-Studio/0.8'}),timeout=60) as r:
        raw=r.read(MAX+1)
    if len(raw)>MAX: raise ValueError('Descarga demasiado grande.')
    with tempfile.TemporaryDirectory(dir=dest.parent) as td:
        stage=Path(td)/'engine';stage.mkdir();unpack(raw,stage)
        scan(stage)
        probe(stage/'codewalker-cli.exe')
        (stage/'haven-install.json').write_text(json.dumps({'source':SOURCE,'archive_sha256':hashlib.sha256(raw).hexdigest()},indent=2))
        stage.rename(dest)
    return exe
