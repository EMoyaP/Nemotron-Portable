import sqlite3
import unittest
import chat_store as s

class ChatStoreTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.addCleanup(self.c.close)
        self.c.row_factory=sqlite3.Row
        self.c.execute("CREATE TABLE chats(id TEXT PRIMARY KEY,title TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP)")
        self.c.execute("INSERT INTO chats(id,title) VALUES('legacy','Old')")
        s.migrate(self.c)
        self.c.execute("INSERT INTO chats(id,title,workspace) VALUES('one','A','a'),('two','B','b')")
        self.c.execute("INSERT INTO messages(chat,role,content) VALUES('one','user','A private'),('two','user','B private')")
    def test_legacy_migration(self):
        self.assertEqual([x["id"] for x in s.list_chats(self.c,".")],["legacy"])
        s.migrate(self.c)
        self.assertEqual(len(s.list_chats(self.c,".")),1)
    def test_list_and_read_scoped(self):
        self.assertEqual([x["id"] for x in s.list_chats(self.c,"a")],["one"])
        self.assertEqual(s.history(self.c,"a","one")[0]["content"],"A private")
        with self.assertRaises(ValueError):s.history(self.c,"a","two")
        with self.assertRaises(ValueError):s.history(self.c,"a","two",20)
    def test_delete_scoped(self):
        with self.assertRaises(ValueError):s.delete_chat(self.c,"a","two")
        s.delete_chat(self.c,"a","one")
        self.assertEqual(s.list_chats(self.c,"a"),[])
        self.assertEqual(s.history(self.c,"b","two")[0]["content"],"B private")
if __name__=="__main__":unittest.main()
