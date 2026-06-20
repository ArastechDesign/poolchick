"""PoolChick - Main Application"""
from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timedelta
from secrets import token_hex
from models import get_db, init_db, seed_demo
import os

app = Flask(__name__, template_folder='templates')
app.secret_key = os.environ.get('SECRET_KEY', token_hex(16))

# Ensure DB exists
init_db()
# Auto-seed demo on first run (fresh DB)
seed_demo()

# --------------- AUTH ---------------
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('login.html')

@app.route('/login', methods=['POST'])
def login():
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE username=?", (request.form['username'],)).fetchone()
    db.close()
    if user and check_password_hash(user['password_hash'], request.form['password']):
        session['user_id'] = user['id']
        session['username'] = user['username']
        session['full_name'] = user['full_name']
        return redirect(url_for('dashboard'))
    return render_template('login.html', error='Invalid credentials')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        db = get_db()
        try:
            db.execute(
                "INSERT INTO users (username, password_hash, full_name, phone) VALUES (?, ?, ?, ?)",
                (request.form['username'], generate_password_hash(request.form['password']),
                 request.form['full_name'], request.form.get('phone', ''))
            )
            db.commit()
            db.close()
            return redirect(url_for('index'))
        except Exception as e:
            db.close()
            return render_template('register.html', error=str(e))
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# --------------- DASHBOARD ---------------
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    uid = session['user_id']
    
    # User's groups
    groups = db.execute("""
        SELECT g.*, gm.role FROM groups_ g
        JOIN group_members gm ON g.id = gm.group_id
        WHERE gm.user_id = ?
        ORDER BY g.name
    """, (uid,)).fetchall()
    
    # Active batches across groups
    batches = db.execute("""
        SELECT b.*, g.name as group_name FROM batches b
        JOIN groups_ g ON b.group_id = g.id
        JOIN group_members gm ON g.id = gm.group_id
        WHERE gm.user_id = ? AND b.status = 'active'
        ORDER BY b.start_date DESC
        LIMIT 5
    """, (uid,)).fetchall()
    
    # Completed batches (for stats)
    completed_batches = db.execute("""
        SELECT b.*, g.name as group_name FROM batches b
        JOIN groups_ g ON b.group_id = g.id
        JOIN group_members gm ON g.id = gm.group_id
        WHERE gm.user_id = ? AND b.status = 'completed'
        ORDER BY b.harvest_date DESC
        LIMIT 20
    """, (uid,)).fetchall()
    
    # Pending tasks assigned to user
    pending_tasks = db.execute("""
        SELECT t.*, g.name as group_name FROM tasks t
        JOIN groups_ g ON t.group_id = g.id
        WHERE t.assignee_id = ? AND t.status = 'pending'
        ORDER BY t.due_date ASC
        LIMIT 10
    """, (uid,)).fetchall()
    
    # Dashboard stats
    stats = {}
    
    # Total active groups
    stats['total_groups'] = len(groups)
    
    # Total investments by user
    my_investments = db.execute("""
        SELECT COALESCE(SUM(i.amount), 0) as total FROM investments i
        JOIN investment_pools p ON i.pool_id = p.id
        JOIN group_members gm ON p.group_id = gm.group_id AND i.user_id = gm.user_id
        WHERE i.user_id = ?
    """, (uid,)).fetchone()
    stats['my_investments'] = my_investments['total'] if my_investments else 0
    
    # Total profit from completed batches (user's share)
    profit_data = db.execute("""
        SELECT b.harvest_revenue, b.total_cost, b.id as batch_id
        FROM batches b
        JOIN group_members gm ON b.group_id = gm.group_id
        JOIN investment_pools p ON b.pool_id = p.id
        JOIN investments i ON p.id = i.pool_id AND i.user_id = gm.user_id
        WHERE gm.user_id = ? AND b.status = 'completed'
        LIMIT 50
    """, (uid,)).fetchall()
    
    total_profit_share = 0
    completed_count = 0
    for b in profit_data:
        batch_profit = (b['harvest_revenue'] or 0) - (b['total_cost'] or 0)
        # Get user's share percentage for this batch
        pool = db.execute("""SELECT p.id FROM investment_pools p JOIN batches b2 ON b2.pool_id = p.id WHERE b2.id = ?""", (b['batch_id'],)).fetchone()
        if pool:
            inv = db.execute("""SELECT share_pct FROM investments WHERE pool_id = ? AND user_id = ?""", (pool['id'], uid)).fetchone()
            if inv and inv['share_pct']:
                total_profit_share += batch_profit * (inv['share_pct'] / 100)
                completed_count += 1
    
    stats['total_profit'] = total_profit_share
    stats['completed_batches'] = completed_count
    
    # Recent activity stream
    recent_tasks = db.execute("""
        SELECT 'task' as type, t.title as msg, t.created_at as ts, g.name as group_name
        FROM tasks t
        JOIN groups_ g ON t.group_id = g.id
        JOIN group_members gm ON g.id = gm.group_id
        WHERE gm.user_id = ?
        ORDER BY t.created_at DESC LIMIT 5
    """, (uid,)).fetchall()
    
    recent_feeds = db.execute("""
        SELECT 'feed' as type, f.feed_type || ' - ' || f.quantity_kg || 'kg' as msg, f.created_at as ts, g.name as group_name
        FROM feed_records f
        JOIN batches b ON f.batch_id = b.id
        JOIN groups_ g ON b.group_id = g.id
        JOIN group_members gm ON g.id = gm.group_id
        WHERE gm.user_id = ?
        ORDER BY f.created_at DESC LIMIT 5
    """, (uid,)).fetchall()
    
    recent_harvest = db.execute("""
        SELECT 'harvest' as type, b.name || ' - RM' || b.harvest_revenue as msg, b.harvest_date as ts, g.name as group_name
        FROM batches b
        JOIN groups_ g ON b.group_id = g.id
        JOIN group_members gm ON g.id = gm.group_id
        WHERE gm.user_id = ? AND b.status = 'completed'
        ORDER BY b.harvest_date DESC LIMIT 5
    """, (uid,)).fetchall()
    
    all_activity = sorted(
        [dict(r) for r in recent_tasks] + [dict(r) for r in recent_feeds] + [dict(r) for r in recent_harvest],
        key=lambda x: x.get('ts') or '',
        reverse=True
    )[:10]
    
    db.close()
    
    return render_template('dashboard.html', groups=groups, batches=batches,
                          completed_batches=completed_batches, pending_tasks=pending_tasks,
                          stats=stats, all_activity=all_activity)

# --------------- GROUPS ---------------
@app.route('/group/create', methods=['GET', 'POST'])
def create_group():
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        db = get_db()
        code = token_hex(6)
        try:
            db.execute(
                "INSERT INTO groups_ (name, description, admin_id, invite_code) VALUES (?, ?, ?, ?)",
                (request.form['name'], request.form.get('description', ''), session['user_id'], code)
            )
            db.commit()
            gid = db.execute("SELECT id FROM groups_ ORDER BY id DESC LIMIT 1").fetchone()['id']
            # Add creator as admin member
            db.execute(
                "INSERT INTO group_members (group_id, user_id, role) VALUES (?, ?, 'admin')",
                (gid, session['user_id'])
            )
            db.commit()
            db.close()
            return redirect(url_for('group_detail', group_id=gid))
        except Exception as e:
            db.close()
            return render_template('group_create.html', error=str(e))
    return render_template('group_create.html')

@app.route('/group/join', methods=['GET', 'POST'])
def join_group():
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        db = get_db()
        group = db.execute("SELECT * FROM groups_ WHERE invite_code=?", (request.form['invite_code'],)).fetchone()
        if not group:
            db.close()
            return render_template('group_join.html', error='Invalid invite code')
        
        # Check if already member
        existing = db.execute(
            "SELECT id FROM group_members WHERE group_id=? AND user_id=?",
            (group['id'], session['user_id'])
        ).fetchone()
        if existing:
            db.close()
            return redirect(url_for('group_detail', group_id=group['id']))
        
        db.execute(
            "INSERT INTO group_members (group_id, user_id, role) VALUES (?, ?, 'member')",
            (group['id'], session['user_id'])
        )
        db.commit()
        db.close()
        return redirect(url_for('group_detail', group_id=group['id']))
    return render_template('group_join.html')

@app.route('/group/<int:group_id>')
def group_detail(group_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    group = db.execute("SELECT * FROM groups_ WHERE id=?", (group_id,)).fetchone()
    if not group:
        db.close()
        return redirect(url_for('dashboard'))
    
    # Check membership
    membership = db.execute(
        "SELECT * FROM group_members WHERE group_id=? AND user_id=?",
        (group_id, session['user_id'])
    ).fetchone()
    if not membership:
        db.close()
        return redirect(url_for('dashboard'))
    
    members = db.execute("""
        SELECT u.*, gm.role FROM group_members gm
        JOIN users u ON gm.user_id = u.id
        WHERE gm.group_id = ?
        ORDER BY gm.joined_at
    """, (group_id,)).fetchall()
    
    pools = db.execute(
        "SELECT * FROM investment_pools WHERE group_id=? ORDER BY created_at DESC",
        (group_id,)
    ).fetchall()
    
    batches = db.execute(
        "SELECT * FROM batches WHERE group_id=? ORDER BY start_date DESC",
        (group_id,)
    ).fetchall()
    
    tasks = db.execute("""
        SELECT t.*, u.full_name as assignee_name FROM tasks t
        LEFT JOIN users u ON t.assignee_id = u.id
        WHERE t.group_id=? AND t.status='pending'
        ORDER BY t.due_date ASC
    """, (group_id,)).fetchall()
    
    today_rotations = db.execute("""
        SELECT r.*, u.full_name as user_name FROM rotations r
        JOIN users u ON r.user_id = u.id
        WHERE r.group_id=? AND r.start_date = date('now')
        ORDER BY r.shift_type
    """, (group_id,)).fetchall()
    
    db.close()
    
    return render_template('group_detail.html', group=group, members=members, 
                          pools=pools, batches=batches, tasks=tasks, 
                          today_rotations=today_rotations, membership=membership)

# --------------- INVESTMENT POOLS ---------------
@app.route('/group/<int:group_id>/pool/create', methods=['POST'])
def create_pool(group_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    db.execute(
        "INSERT INTO investment_pools (group_id, batch_name, description, target_amount) VALUES (?, ?, ?, ?)",
        (group_id, request.form['batch_name'], request.form.get('description', ''),
         request.form.get('target_amount', 0))
    )
    db.commit()
    db.close()
    return redirect(url_for('group_detail', group_id=group_id))

@app.route('/pool/<int:pool_id>/invest', methods=['POST'])
def add_investment(pool_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    db = get_db()
    pool = db.execute("SELECT * FROM investment_pools WHERE id=?", (pool_id,)).fetchone()
    if not pool:
        db.close()
        return jsonify({'error': 'Pool not found'}), 404
    
    amount = float(request.form['amount'])
    db.execute(
        "INSERT INTO investments (pool_id, user_id, amount) VALUES (?, ?, ?)",
        (pool_id, session['user_id'], amount)
    )
    
    # Update total
    total = db.execute("SELECT SUM(amount) as total FROM investments WHERE pool_id=?", (pool_id,)).fetchone()
    db.execute("UPDATE investment_pools SET total_amount=? WHERE id=?", (total['total'], pool_id))
    
    # Recalculate shares
    investments = db.execute("SELECT id, amount FROM investments WHERE pool_id=?", (pool_id,)).fetchall()
    for inv in investments:
        pct = (inv['amount'] / total['total']) * 100 if total['total'] > 0 else 0
        db.execute("UPDATE investments SET share_pct=? WHERE id=?", (pct, inv['id']))
    
    db.commit()
    db.close()
    return redirect(url_for('group_detail', group_id=pool['group_id']))

# --------------- BATCHES ---------------
@app.route('/group/<int:group_id>/batch/create', methods=['POST'])
def create_batch(group_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    db.execute(
        "INSERT INTO batches (group_id, pool_id, name, doc_count, start_date, status) VALUES (?, ?, ?, ?, ?, 'active')",
        (group_id, request.form.get('pool_id'), request.form['name'],
         request.form.get('doc_count', 0), request.form['start_date'])
    )
    db.commit()
    db.close()
    return redirect(url_for('group_detail', group_id=group_id))

@app.route('/batch/<int:batch_id>')
def batch_detail(batch_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    batch = db.execute("""
        SELECT b.*, g.name as group_name FROM batches b
        JOIN groups_ g ON b.group_id = g.id
        WHERE b.id=?
    """, (batch_id,)).fetchone()
    
    if not batch:
        db.close()
        return redirect(url_for('dashboard'))
    
    # Check member of this group
    membership = db.execute(
        "SELECT * FROM group_members WHERE group_id=? AND user_id=?",
        (batch['group_id'], session['user_id'])
    ).fetchone()
    if not membership:
        db.close()
        return redirect(url_for('dashboard'))
    
    feed = db.execute(
        "SELECT f.*, u.full_name as recorded_by_name FROM feed_records f LEFT JOIN users u ON f.recorded_by=u.id WHERE f.batch_id=? ORDER BY f.record_date DESC",
        (batch_id,)
    ).fetchall()
    
    deaths = db.execute(
        "SELECT m.*, u.full_name as recorded_by_name FROM mortality_records m LEFT JOIN users u ON m.recorded_by=u.id WHERE m.batch_id=? ORDER BY m.record_date DESC",
        (batch_id,)
    ).fetchall()
    
    expenses = db.execute(
        "SELECT e.*, u.full_name as paid_by_name FROM expenses e LEFT JOIN users u ON e.paid_by=u.id WHERE e.batch_id=? ORDER BY e.date_incurred DESC",
        (batch_id,)
    ).fetchall()
    
    tasks = db.execute("""
        SELECT t.*, u.full_name as assignee_name FROM tasks t
        LEFT JOIN users u ON t.assignee_id = u.id
        WHERE t.batch_id=? ORDER BY t.due_date ASC
    """, (batch_id,)).fetchall()
    
    today = date.today().isoformat()
    
    # Calculate batch KPIs
    total_feed = sum(f['quantity_kg'] for f in feed) if feed else 0
    total_deaths = sum(d['count'] for d in deaths) if deaths else 0
    current_birds = batch['doc_count'] - total_deaths if batch['doc_count'] else 0
    fcr = round(total_feed / batch.get('harvest_weight_kg', 1), 2) if batch.get('harvest_weight_kg', 0) > 0 and total_feed > 0 else 'N/A'
    
    db.close()
    
    return render_template('batch_detail.html', batch=batch, feed=feed, deaths=deaths,
                          expenses=expenses, tasks=tasks, today=today,
                          total_feed=total_feed, total_deaths=total_deaths,
                          current_birds=current_birds, fcr=fcr)

@app.route('/batch/<int:batch_id>/feed/add', methods=['POST'])
def add_feed(batch_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    db.execute(
        "INSERT INTO feed_records (batch_id, recorded_by, feed_type, quantity_kg, cost, record_date) VALUES (?, ?, ?, ?, ?, ?)",
        (batch_id, session['user_id'], request.form['feed_type'],
         request.form['quantity_kg'], request.form.get('cost', 0), request.form.get('record_date', date.today().isoformat()))
    )
    # Update batch total feed
    total = db.execute("SELECT SUM(quantity_kg) as total FROM feed_records WHERE batch_id=?", (batch_id,)).fetchone()
    db.execute("UPDATE batches SET feed_total_kg=? WHERE id=?", (total['total'], batch_id))
    db.commit()
    db.close()
    return redirect(url_for('batch_detail', batch_id=batch_id))

@app.route('/batch/<int:batch_id>/mortality/add', methods=['POST'])
def add_mortality(batch_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    db.execute(
        "INSERT INTO mortality_records (batch_id, recorded_by, count, cause, record_date) VALUES (?, ?, ?, ?, ?)",
        (batch_id, session['user_id'], request.form['count'],
         request.form.get('cause', ''), request.form.get('record_date', date.today().isoformat()))
    )
    db.commit()
    
    # Recalculate total mortality
    total = db.execute("SELECT SUM(count) as total FROM mortality_records WHERE batch_id=?", (batch_id,)).fetchone()
    db.execute("UPDATE batches SET mortality_count=? WHERE id=?", (total['total'], batch_id))
    db.commit()
    db.close()
    return redirect(url_for('batch_detail', batch_id=batch_id))

@app.route('/batch/<int:batch_id>/harvest', methods=['POST'])
def harvest_batch(batch_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    # Auto-calculate total cost from expenses
    total_expense = db.execute(
        "SELECT COALESCE(SUM(amount), 0) as total FROM expenses WHERE batch_id=?", (batch_id,)
    ).fetchone()
    total_cost = total_expense['total'] if total_expense else 0
    
    # Also add feed costs
    feed_cost = db.execute(
        "SELECT COALESCE(SUM(cost), 0) as total FROM feed_records WHERE batch_id=?", (batch_id,)
    ).fetchone()
    total_cost += feed_cost['total'] if feed_cost else 0
    
    db.execute(
        "UPDATE batches SET harvest_weight_kg=?, harvest_revenue=?, harvest_date=?, total_cost=?, status='completed' WHERE id=?",
        (request.form['weight_kg'], request.form['revenue'], request.form.get('harvest_date', date.today().isoformat()),
         total_cost, batch_id)
    )
    db.commit()
    db.close()
    return redirect(url_for('batch_detail', batch_id=batch_id))

# --------------- PAYOUT CALCULATOR ---------------
@app.route('/batch/<int:batch_id>/payout')
def batch_payout(batch_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    batch = db.execute("SELECT b.*, g.name as group_name FROM batches b JOIN groups_ g ON b.group_id = g.id WHERE b.id=?", (batch_id,)).fetchone()
    if not batch:
        db.close()
        return redirect(url_for('dashboard'))
    
    # Check membership
    membership = db.execute(
        "SELECT * FROM group_members WHERE group_id=? AND user_id=?",
        (batch['group_id'], session['user_id'])
    ).fetchone()
    if not membership:
        db.close()
        return redirect(url_for('dashboard'))
    
    # Get pool investments
    investments = []
    if batch['pool_id']:
        investments = db.execute("""
            SELECT i.*, u.full_name FROM investments i
            JOIN users u ON i.user_id = u.id
            WHERE i.pool_id = ?
            ORDER BY i.share_pct DESC
        """, (batch['pool_id'],)).fetchall()
    
    revenue = batch['harvest_revenue'] or 0
    total_cost = batch['total_cost'] or 0
    net_profit = revenue - total_cost
    
    payout_items = []
    for inv in investments:
        share_pct = inv['share_pct'] or 0
        individual_profit = net_profit * (share_pct / 100)
        total_return = inv['amount'] + individual_profit
        roi_pct = ((total_return - inv['amount']) / inv['amount']) * 100 if inv['amount'] > 0 else 0
        payout_items.append({
            'name': inv['full_name'],
            'invested': inv['amount'],
            'share_pct': round(share_pct, 1),
            'profit_share': round(individual_profit, 2),
            'total_return': round(total_return, 2),
            'roi': round(roi_pct, 1),
        })
    
    db.close()
    
    return render_template('payout.html', batch=batch, investments=investments,
                          revenue=revenue, total_cost=total_cost, net_profit=net_profit,
                          payout_items=payout_items)

# --------------- TASKS ---------------
@app.route('/group/<int:group_id>/task/create', methods=['POST'])
def create_task(group_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    db.execute(
        "INSERT INTO tasks (group_id, batch_id, title, description, assignee_id, due_date, priority, created_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (group_id, request.form.get('batch_id'), request.form['title'],
         request.form.get('description', ''), request.form.get('assignee_id'),
         request.form['due_date'], request.form.get('priority', 'normal'), session['user_id'])
    )
    db.commit()
    db.close()
    return redirect(url_for('group_detail', group_id=group_id))

@app.route('/task/<int:task_id>/complete', methods=['POST'])
def complete_task(task_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    db = get_db()
    db.execute(
        "UPDATE tasks SET status='completed', completed_at=datetime('now') WHERE id=? AND assignee_id=?",
        (task_id, session['user_id'])
    )
    db.commit()
    db.close()
    return jsonify({'status': 'ok'})

@app.route('/task/<int:task_id>/approve', methods=['POST'])
def approve_task(task_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    db = get_db()
    # Check if user is admin of the group the task belongs to
    task = db.execute("""
        SELECT t.*, g.admin_id FROM tasks t
        JOIN groups_ g ON t.group_id = g.id
        WHERE t.id=?
    """, (task_id,)).fetchone()
    
    if not task or task['admin_id'] != session['user_id']:
        db.close()
        return jsonify({'error': 'Only admin can approve'}), 403
    
    db.execute("UPDATE tasks SET status='approved', approved_by=? WHERE id=?", (session['user_id'], task_id))
    db.commit()
    db.close()
    return jsonify({'status': 'ok'})

# --------------- ROTATIONS ---------------
@app.route('/group/<int:group_id>/rotation/create', methods=['POST'])
def create_rotation(group_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    db.execute(
        "INSERT INTO rotations (group_id, batch_id, user_id, shift_type, start_date, end_date) VALUES (?, ?, ?, ?, ?, ?)",
        (group_id, request.form.get('batch_id'), request.form['user_id'],
         request.form['shift_type'], request.form['start_date'], request.form.get('end_date'))
    )
    db.commit()
    db.close()
    return redirect(url_for('group_detail', group_id=group_id))

# --------------- EXPENSES ---------------
@app.route('/batch/<int:batch_id>/expense/add', methods=['POST'])
def add_expense(batch_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    db.execute(
        "INSERT INTO expenses (group_id, batch_id, category, description, amount, paid_by, date_incurred) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (request.form['group_id'], batch_id, request.form['category'],
         request.form.get('description', ''), request.form['amount'],
         session['user_id'], request.form.get('date_incurred', date.today().isoformat()))
    )
    db.commit()
    db.close()
    return redirect(url_for('batch_detail', batch_id=batch_id))

# --------------- UPLOAD ---------------
import uuid

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    if 'photo' not in request.files:
        return jsonify({'error': 'No file'}), 400
    
    file = request.files['photo']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else 'jpg'
    filename = f"{uuid.uuid4().hex}.{ext}"
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(filepath)
    
    # Save to media_photos
    db = get_db()
    db.execute(
        "INSERT INTO media_photos (group_id, batch_id, task_id, asset_id, photo_path, caption, uploaded_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (request.form.get('group_id'), request.form.get('batch_id'),
         request.form.get('task_id'), request.form.get('asset_id'),
         filename, request.form.get('caption'), session['user_id'])
    )
    db.commit()
    db.close()
    
    return jsonify({'status': 'ok', 'filename': filename, 'path': f'/static/uploads/{filename}'})

# --------------- ASSETS ---------------
@app.route('/group/<int:group_id>/assets')
def list_assets(group_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    assets = db.execute("""
        SELECT a.*, u.full_name as created_by_name FROM assets a
        JOIN users u ON a.created_by = u.id
        WHERE a.group_id = ?
        ORDER BY a.category, a.name
    """, (group_id,)).fetchall()
    
    # Total asset value
    total_value = db.execute(
        "SELECT COALESCE(SUM(purchase_price * quantity), 0) as total FROM assets WHERE group_id=?",
        (group_id,)
    ).fetchone()
    
    # Photos linked to assets
    photos = db.execute("""
        SELECT * FROM media_photos WHERE group_id=? AND asset_id IS NOT NULL
        ORDER BY created_at DESC
    """, (group_id,)).fetchall()
    
    group = db.execute("SELECT * FROM groups_ WHERE id=?", (group_id,)).fetchone()
    db.close()
    
    return render_template('assets.html', group=group, assets=assets,
                          total_value=total_value['total'] if total_value else 0, photos=photos)

@app.route('/group/<int:group_id>/asset/create', methods=['POST'])
def create_asset(group_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    db.execute(
        "INSERT INTO assets (group_id, name, category, description, purchase_price, purchase_date, quantity, condition_status, created_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (group_id, request.form['name'], request.form['category'],
         request.form.get('description', ''), request.form.get('purchase_price', 0),
         request.form.get('purchase_date'), request.form.get('quantity', 1),
         request.form.get('condition_status', 'good'), session['user_id'])
    )
    db.commit()
    db.close()
    return redirect(url_for('list_assets', group_id=group_id))

# --------------- CASH LEDGER ---------------
@app.route('/group/<int:group_id>/cash')
def cash_ledger(group_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    
    # All cash entries
    entries = db.execute("""
        SELECT c.*, u.full_name as recorded_by_name, b.name as batch_name
        FROM cash_ledger c
        LEFT JOIN users u ON c.recorded_by = u.id
        LEFT JOIN batches b ON c.batch_id = b.id
        WHERE c.group_id = ?
        ORDER BY c.created_at DESC
        LIMIT 50
    """, (group_id,)).fetchall()
    
    # Totals
    totals = db.execute("""
        SELECT
            COALESCE(SUM(CASE WHEN type='in' THEN amount ELSE 0 END), 0) as total_in,
            COALESCE(SUM(CASE WHEN type='out' THEN amount ELSE 0 END), 0) as total_out
        FROM cash_ledger WHERE group_id=?
    """, (group_id,)).fetchone()
    
    total_in = totals['total_in'] if totals else 0
    total_out = totals['total_out'] if totals else 0
    balance = total_in - total_out
    
    group = db.execute("SELECT * FROM groups_ WHERE id=?", (group_id,)).fetchone()
    
    # Need batches for modal dropdown
    group_batches = db.execute(
        "SELECT * FROM batches WHERE group_id=? ORDER BY start_date DESC", (group_id,)
    ).fetchall()
    db.close()
    
    return render_template('cash.html', group=group, entries=entries,
                          total_in=total_in, total_out=total_out, balance=balance,
                          group_batches=group_batches, today=date.today().isoformat())

@app.route('/group/<int:group_id>/cash/add', methods=['POST'])
def add_cash_entry(group_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    
    # Calculate new balance after this entry
    previous = db.execute("""
        SELECT COALESCE(
            SUM(CASE WHEN type='in' THEN amount ELSE -amount END), 0
        ) as bal FROM cash_ledger WHERE group_id=?
    """, (group_id,)).fetchone()
    
    prev_balance = previous['bal'] if previous else 0
    new_amount = float(request.form['amount'])
    
    if request.form['type'] == 'in':
        balance_after = prev_balance + new_amount
    else:
        balance_after = prev_balance - new_amount
    
    db.execute(
        "INSERT INTO cash_ledger (group_id, batch_id, type, category, description, amount, balance_after, recorded_by, date_incurred) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (group_id, request.form.get('batch_id'), request.form['type'],
         request.form['category'], request.form.get('description', ''),
         new_amount, balance_after, session['user_id'],
         request.form.get('date_incurred', date.today().isoformat()))
    )
    db.commit()
    db.close()
    return redirect(url_for('cash_ledger', group_id=group_id))

# --------------- GROUP PHOTOS ---------------
@app.route('/group/<int:group_id>/photos')
def group_photos(group_id):
    if 'user_id' not in session:
        return redirect(url_for('index'))
    
    db = get_db()
    photos = db.execute("""
        SELECT p.*, u.full_name as uploaded_by_name FROM media_photos p
        JOIN users u ON p.uploaded_by = u.id
        WHERE p.group_id = ?
        ORDER BY p.created_at DESC
    """, (group_id,)).fetchall()
    
    group = db.execute("SELECT * FROM groups_ WHERE id=?", (group_id,)).fetchone()
    db.close()
    
    return render_template('photos.html', group=group, photos=photos)

# --------------- SEED ---------------
@app.route('/seed-demo')
def seed():
    code = seed_demo()
    if code:
        return f"✅ Demo data seeded! Group code: <strong>{code}</strong><br><a href='/'>> Login with <strong>demo / demo123</strong></a>"
    return "Demo data already exists. Login with <strong>demo / demo123</strong>"

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 6060))
    print(f"🐤 PoolChick running on http://localhost:{port}")
    app.run(debug=True, host='0.0.0.0', port=port)
