"""Standalone SQLite effect contract; not a production dispatcher."""
import sqlite3, subprocess, sys, tempfile, pathlib, time, json

def child(path, phase):
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE IF NOT EXISTS effects (key TEXT PRIMARY KEY, payload TEXT NOT NULL)')
        db.commit()
        db.execute('INSERT OR IGNORE INTO effects VALUES (?, ?)', ('slot-1','effect'))
        if phase == 'before':
            import os; os._exit(17)
        db.commit()
        if phase == 'after':
            import os; os._exit(18)

if __name__ == '__main__':
    if len(sys.argv)>1: child(*sys.argv[1:]); sys.exit(0)
    results=[]
    for phase,code,expected in [('before',17,0),('after',18,1)]:
        with tempfile.TemporaryDirectory() as d:
            path=str(pathlib.Path(d)/'effects.db')
            start=time.perf_counter()
            assert subprocess.run([sys.executable,__file__,path,phase]).returncode==code
            with sqlite3.connect(path) as db: assert db.execute('SELECT count(*) FROM effects').fetchone()[0]==expected
            for _ in range(2): subprocess.run([sys.executable,__file__,path,'normal'],check=True)
            with sqlite3.connect(path) as db: assert db.execute('SELECT * FROM effects').fetchall()==[('slot-1','effect')]
            results.append({'phase':phase,'exit':code,'before_replay':expected,'after_two_replays':1,'elapsed_s':time.perf_counter()-start})
    print(json.dumps({'python':sys.version,'sqlite':sqlite3.sqlite_version,'results':results},indent=2))
