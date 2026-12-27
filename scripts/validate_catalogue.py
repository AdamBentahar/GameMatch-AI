import sqlite3

conn = sqlite3.connect("gamematch.db")
cur = conn.cursor()

total_games = cur.execute("SELECT COUNT(*) FROM games").fetchone()[0]
total_ext = cur.execute("SELECT COUNT(*) FROM game_external_ids").fetchone()[0]
status_breakdown = cur.execute("SELECT ingestion_status, COUNT(*) FROM games GROUP BY ingestion_status").fetchall()
provider_breakdown = cur.execute("SELECT provider, COUNT(*) FROM game_external_ids GROUP BY provider").fetchall()
media_count = cur.execute("SELECT COUNT(*) FROM game_media").fetchone()[0]
screenshots_count = cur.execute("SELECT COUNT(*) FROM game_media WHERE media_type='screenshot'").fetchone()[0]
jobs = cur.execute("SELECT id, provider, job_type, status, last_cursor, processed_count, imported_count FROM catalogue_import_jobs ORDER BY created_at DESC LIMIT 5").fetchall()

print("=" * 70)
print("REAL DATABASE VERIFICATION AUDIT")
print("=" * 70)
print(f"Total Games in Database (games):          {total_games:,}")
print(f"Total External IDs (game_external_ids):   {total_ext:,}")
print("\nIngestion Status Breakdown:")
for status, count in status_breakdown:
    print(f"  - {status:<25}: {count:,}")
print("\nProvider Breakdown:")
for prov, count in provider_breakdown:
    print(f"  - {prov:<25}: {count:,}")
print(f"\nTotal Media Items:                        {media_count:,}")
print(f"Total Authentic Screenshots:              {screenshots_count:,}")
print("\nRecent Checkpoint Import Jobs:")
for j in jobs:
    print(f"  Job {j[0][:8]}... | Provider: {j[1]} | Status: {j[3]:<10} | Cursor: {str(j[4]):<12} | Processed: {j[5]:<6} | Imported: {j[6]}")
print("=" * 70)
