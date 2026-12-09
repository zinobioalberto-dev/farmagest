import os
import tempfile

_tmp_db = os.path.join(tempfile.gettempdir(), "farmacia_test.db")
if os.path.exists(_tmp_db):
    os.remove(_tmp_db)

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///" + _tmp_db.replace("\\", "/")
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["DEBUG"] = "false"