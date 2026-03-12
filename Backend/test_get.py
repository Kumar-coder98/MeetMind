import os
import json
from dotenv import load_dotenv
from supabase import create_client

load_dotenv("c:/Users/Revanth.K/meetmind-ai/Backend/.env")
s = create_client(os.environ['SUPABASE_URL'], os.environ['SUPABASE_SERVICE_KEY'])

# 1. Get the most recent meeting ID added to the DB
res = s.table('meetings').select('id, user_id, title').order('created_at', desc=True).limit(1).execute()
recent = res.data[0]
print("LATEST EXTENSION UPLOAD:", recent)

# 2. Get the user_id that the FRONTEND uses (we can grab any active user since there's only 1)
user_res = s.auth.admin.list_users()
print("\nALL USERS IN AUTH SYSTEM:")
for u in user_res:
    print(u.id, u.email)
    
# Are there multiple users? If so, the extension upload picks `res.data[0]["user_id"]` which might be perfectly matching the latest meeting. 
# But wait, what if the extension upload fails?
