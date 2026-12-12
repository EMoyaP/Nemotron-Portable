"""Workspace-scoped chat storage; legacy chats remain in the managed root."""
def migrate(c):
    # Caller holds a database transaction with an exclusive writer reservation.
    c.execute("CREATE TABLE IF NOT EXISTS chats(id TEXT PRIMARY KEY, title TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP, workspace TEXT NOT NULL DEFAULT '.')")
    if "workspace" not in {row[1] for row in c.execute("PRAGMA table_info(chats)")}:
        c.execute("ALTER TABLE chats ADD COLUMN workspace TEXT NOT NULL DEFAULT '.'")
    c.execute("CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, chat TEXT NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP)")
    c.execute("CREATE TABLE IF NOT EXISTS codex_threads(chat TEXT PRIMARY KEY, thread TEXT NOT NULL)")
    if "activity" not in {row[1] for row in c.execute("PRAGMA table_info(messages)")}:
        c.execute("ALTER TABLE messages ADD COLUMN activity TEXT")
    c.execute("CREATE INDEX IF NOT EXISTS chats_workspace ON chats(workspace)")
    c.execute("CREATE INDEX IF NOT EXISTS messages_chat ON messages(chat,id)")

def require_chat(c,scope,cid):
    if not isinstance(cid,str) or not c.execute("SELECT 1 FROM chats WHERE id=? AND workspace=?",(cid,scope)).fetchone():
        raise ValueError("Conversation does not belong to the selected workspace.")

def list_chats(c,scope):
    return [dict(row) for row in c.execute("SELECT id,title,created FROM chats WHERE workspace=? ORDER BY rowid DESC",(scope,))]

def history(c,scope,cid,limit=None):
    require_chat(c,scope,cid)
    if limit is None:
        return [dict(row) for row in c.execute("SELECT role,content,activity FROM messages WHERE chat=? ORDER BY id",(cid,))]
    return [dict(row) for row in c.execute("SELECT role,content FROM messages WHERE chat=? ORDER BY id DESC LIMIT ?",(cid,limit))][::-1]

def delete_chat(c,scope,cid):
    require_chat(c,scope,cid)
    c.execute("DELETE FROM codex_threads WHERE chat=?",(cid,))
    c.execute("DELETE FROM messages WHERE chat=?",(cid,))
    c.execute("DELETE FROM chats WHERE id=? AND workspace=?",(cid,scope))

def rename_chat(c,scope,cid,title):
    require_chat(c,scope,cid)
    if not isinstance(title,str):
        raise ValueError("Conversation title must be text.")
    title=title.strip()[:100]
    if not title:
        raise ValueError("Conversation title cannot be empty.")
    c.execute("UPDATE chats SET title=? WHERE id=? AND workspace=?",(title,cid,scope))
    return title