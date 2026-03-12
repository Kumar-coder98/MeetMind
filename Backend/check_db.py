import os
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv("c:/Users/Revanth.K/meetmind-ai/Backend/.env")

url = os.environ.get("SUPABASE_URL")
key = os.environ.get("SUPABASE_SERVICE_KEY")
supabase: Client = create_client(url, key)

print("--- Latest 5 Meetings ---")
res = supabase.table("meetings").select("id, title, user_id, status, created_at").order("created_at", desc=True).limit(5).execute()
for r in res.data:
    print(r)

print("\n--- Recent Summaries ---")
s_res = supabase.table("summaries").select("meeting_id, summary").limit(3).execute()
for s in s_res.data:
    print(f"Meeting {s['meeting_id']}: {s['summary'][:50]}...")
