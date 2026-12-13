"""Optional engine compatibility patch for the EXACT desktop v1.0.0 source."""
from pathlib import Path
import argparse, hashlib, json, shutil

def install(root):
    here=Path(__file__).resolve().parent;manifest=json.loads((here/'manifest.json').read_text());root=Path(root);targets=[]
    for name,hashes in manifest.items():
        target=root/'livery'/name;source=here/name
        digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        if digest(source)!=hashes['patchedSHA256']:raise ValueError('Patch checksum mismatch: '+name)
        current=digest(target) if target.exists() else None
        if current==hashes['patchedSHA256']:continue
        if current not in ([hashes['originalSHA256']]+([hashes['previousSHA256']] if 'previousSHA256' in hashes else [])+hashes.get('acceptedSHA256',[])):raise ValueError('Not exact desktop 1.0.0: '+str(target))
        if hashes['originalSHA256'] is None:
            targets.append((target,source,None));continue
        backup=target.with_suffix('.py.v100-backup')
        if current!=hashes['originalSHA256'] and not backup.exists():raise ValueError('Previous patch requires original backup: '+str(backup))
        if backup.exists() and digest(backup)!=hashes['originalSHA256']:raise ValueError('Backup conflict: '+str(backup))
        targets.append((target,source,backup))
    for target,source,backup in targets:
        if backup is not None and not backup.exists():shutil.copy2(target,backup)
    for target,source,backup in targets:
        stage=target.with_suffix('.py.patch-tmp');shutil.copy2(source,stage);stage.replace(target)
    print('Compatible engine installed; original .py.v100-backup files retained. Restart desktop studio.')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('desktop_source');install(p.parse_args().desktop_source)
