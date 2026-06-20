import sys
sys.stdout.reconfigure(encoding='utf-8')
from app.models import get_db
db = get_db()
users = db.execute('SELECT count(*) as c FROM users').fetchone()
groups = db.execute('SELECT count(*) as c FROM groups_').fetchone()
print(f'Users: {users["c"]}, Groups: {groups["c"]}')
