"""Import legacy QuickDock JSON files into QuickDock Web.

Usage: python -m app.migrate_legacy --folder C:/path/to/old/quickdock/data
The importer is additive; it does not delete or overwrite source files.
"""
import argparse, json
from pathlib import Path
from datetime import datetime
from .database import Base, engine, SessionLocal
from . import models as m


def read_json(folder: Path, name: str):
    path=folder/name
    if not path.exists(): return []
    try:
        data=json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data,list) else data.get('tasks' if name=='tasks.json' else 'notes', [])
    except (json.JSONDecodeError, OSError):
        print(f"Skipping unreadable {path}"); return []

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--folder',required=True);args=parser.parse_args();folder=Path(args.folder)
    if not folder.is_dir(): raise SystemExit(f"Folder not found: {folder}")
    Base.metadata.create_all(engine);db=SessionLocal();counts={'tasks':0,'notes':0,'links':0}
    try:
        for row in read_json(folder,'tasks.json'):
            title=row.get('title') or row.get('text') or row.get('task')
            if not title: continue
            db.add(m.Task(title=str(title),description=str(row.get('description','')),completed=bool(row.get('completed',row.get('done',False))),priority=row.get('priority','Medium'),category=row.get('category','Work'),status='Done' if row.get('completed',row.get('done',False)) else row.get('status','Todo'),recurrence=row.get('recurrence','None')));counts['tasks']+=1
        for row in read_json(folder,'notes.json'):
            title=row.get('title','Untitled note');content=row.get('content',row.get('text',''))
            db.add(m.Note(title=str(title),content=str(content),pinned=bool(row.get('pinned',False)),archived=bool(row.get('archived',False))));counts['notes']+=1
        config_path=folder/'config.json'
        if config_path.exists():
            try:
                cfg=json.loads(config_path.read_text(encoding='utf-8'))
                for link in cfg.get('shortcuts',[]):
                    title=link.get('name') or link.get('title');url=link.get('url') or link.get('path')
                    if title and url and str(url).startswith(('http://','https://')):
                        db.add(m.QuickLink(title=str(title),url=str(url),category='Imported'));counts['links']+=1
            except Exception: print('Could not import shortcuts from config.json')
        db.commit();print('Import complete:',counts)
    finally: db.close()
if __name__=='__main__':main()
