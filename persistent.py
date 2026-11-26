"""One-time, non-destructive migration to per-user storage."""
import os, shutil, sys
from pathlib import Path

def copy_missing(src,dst):
    if not src.is_dir():return
    dst.mkdir(parents=True,exist_ok=True)
    for p in src.iterdir():
        if p.is_symlink():continue
        target=dst/p.name
        if p.is_dir():
            # Project directories and engine installations are indivisible.
            if not target.exists():shutil.copytree(p,target)
        elif not target.exists():shutil.copy2(p,target)

def migrate(src,home):
    old=src/'workspace';new=home/'workspace'
    if old.is_dir():
        copy_missing(old,new)
        if (old/'projects').is_dir():copy_missing(old/'projects',new/'projects')
    engine=src/'vendor'/'codewalker';dest=home/'vendor'/'codewalker'
    if engine.is_dir() and (engine/'codewalker-cli.exe').is_file() and (engine/'haven-install.json').is_file() and not dest.exists():
        dest.parent.mkdir(parents=True,exist_ok=True);shutil.copytree(engine,dest)

def main():
    root=Path(__file__).resolve().parent;home=Path(os.environ['HAVEN_HOME']);home.mkdir(parents=True,exist_ok=True)
    if (home/'migration-done').exists():return
    candidates=[]
    for p in [root,root.parent,*[x for x in root.parent.iterdir() if x.is_dir() and x.name.lower().startswith('haven')]]:
        if p not in candidates and (p/'workspace'/'projects').is_dir():candidates.append(p)
    print('\nHaven guarda tus recursos y motor en: '+str(home))
    for i,p in enumerate(candidates,1):print(f'  {i}. {p} ({len(list((p/"workspace"/"projects").glob("*/info.json")))} recursos)')
    print('  0. Empezar sin importar datos anteriores')
    while True:
        answer=input('Elige carpeta anterior (numero o ruta completa): ').strip().strip('"')
        if answer=='0':break
        src=candidates[int(answer)-1] if answer.isdigit() and 1<=int(answer)<=len(candidates) else Path(answer)
        if not answer or not (src/'workspace'/'projects').is_dir():print('No encuentro workspace/projects. Prueba la ruta de tu version anterior.');continue
        migrate(src,home);print('Datos copiados sin borrar los originales.');break
    (home/'migration-done').write_text('1',encoding='utf-8')
if __name__=='__main__':main()
