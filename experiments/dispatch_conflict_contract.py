"""Standalone transactional effect experiment; no external dispatch."""
import sqlite3, tempfile, subprocess, sys, os, json

def apply(path, payload, phase):
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE IF NOT EXISTS effects (key TEXT PRIMARY KEY, payload TEXT NOT NULL)')
        db.commit()
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT payload FROM effects WHERE key=?', ('slot-1',)).fetchone()
        if row is not None and row[0] != payload:
            return 19
        if row is None:
            db.execute('INSERT INTO effects VALUES (?, ?)', ('slot-1', payload))
        if phase == 'before':
            os._exit(17)
        db.commit()
        if phase == 'after':
            os._exit(18)
    return 0

def run():
    results = []
    for phase, code, initial in [('before',17,[]),('after',18,[('slot-1','original')])]:
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d,'effects.db')
            def invoke(payload, stage):
                return subprocess.run([sys.executable,__file__,path,payload,stage],timeout=10).returncode
            def rows():
                with sqlite3.connect(path) as db:
                    return db.execute('SELECT * FROM effects').fetchall()
            assert invoke('original',phase)==code
            assert rows()==initial
            assert invoke('original','normal')==0
            assert invoke('different','normal')==19
            assert invoke('original','normal')==0
            assert rows()==[('slot-1','original')]
            results.append({'phase':phase,'conflict_exit':19,'final_rows':rows()})
    print(json.dumps({'python':sys.version,'sqlite':sqlite3.sqlite_version,'results':results},indent=2))

if __name__=='__main__':
    if len(sys.argv)>1:
        sys.exit(apply(*sys.argv[1:]))
    run()
