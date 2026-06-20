import sys, sqlite3, os
sys.stdout.reconfigure(encoding='utf-8')

db_path = os.path.join(os.path.dirname(__file__), 'poolchick.db')
conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row

# Check batch 1
batch = conn.execute("SELECT * FROM batches WHERE id=1").fetchone()
if batch:
    print(f"Batch 1: {batch['name']} | Status: {batch['status']} | Revenue: {batch['harvest_revenue']} | Cost: {batch['total_cost']}")
else:
    print("Batch 1 not found")

# Reset back to active for demo
conn.execute("UPDATE batches SET status='active', harvest_weight_kg=0, harvest_revenue=0, total_cost=0, harvest_date=NULL WHERE id=1")
conn.commit()
print("✅ Batch 1 reset to active for demo")

# Check investments
investments = conn.execute("SELECT i.*, u.full_name FROM investments i JOIN users u ON i.user_id=u.id WHERE i.pool_id=1").fetchall()
print("\nInvestments:")
for inv in investments:
    print(f"  {inv['full_name']}: RM{inv['amount']} ({inv['share_pct']}%)")

conn.close()
