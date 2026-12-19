"""Local durable task registry, separate from the legacy knowledge database."""
import json
import sqlite3
from contextlib import contextmanager
from sources import DATA
REGISTRY=DATA/'agent_tasks.sqlite3'
CHECKPOINTS=DATA/'agent_checkpoints.sqlite3'

@contextmanager
def connect():
    con=sqlite3.connect(REGISTRY,timeout=20)
    try:
        with con:
            con.execute('CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,body TEXT,state TEXT)')
            yield con
    finally:con.close()

def save(ident,body,state):
    with connect() as con:
        con.execute('INSERT INTO tasks VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body,state=excluded.state',
                    (ident,json.dumps(body,ensure_ascii=False),json.dumps(state,ensure_ascii=False)))

def get(ident):
    with connect() as con:
        row=con.execute('SELECT body,state FROM tasks WHERE id=?',(ident,)).fetchone()
    return (json.loads(row[0]),json.loads(row[1])) if row else None

def active():
    with connect() as con:
        rows=con.execute('SELECT id,body,state FROM tasks').fetchall()
    for ident,body,raw in rows:
        state=json.loads(raw)
        if state.get('status') in ('working','paused','saving','selecting','error'):
            yield ident,json.loads(body),state

def erase(ident):
    from agent_flow import delete_checkpoint
    found=get(ident)
    if found:
        if CHECKPOINTS.exists():delete_checkpoint(ident,CHECKPOINTS)
        with connect() as con:con.execute('DELETE FROM tasks WHERE id=?',(ident,))
