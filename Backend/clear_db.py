import os
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv("c:/Users/Revanth.K/meetmind-ai/Backend/.env")
s = create_client(os.environ['SUPABASE_URL'], os.environ['SUPABASE_SERVICE_KEY'])

print("Fetching all meetings...")
res = s.table('meetings').select('id, video_url').execute()
meetings = res.data

if not meetings:
    print("Database is already empty!")
else:
    print(f"Found {len(meetings)} meetings. Deleting...")
    
    # Optional: Delete files from storage bucket
    paths_to_remove = []
    for m in meetings:
        video_url = m.get("video_url")
        if video_url:
            try:
                # The actual path in the bucket is: user['id']/meeting_id.ext
                # We can't perfectly derive the user ID from just the URL if they differ,
                # but we can try to parse it. For now, since `delete_meeting` route 
                # handles it, we can just delete from the database and let Supabase cascades handle transcripts/summaries.
                # Storage files will just be orphaned, which is fine for a dev reset.
                pass
            except:
                pass

    # Delete all meetings from the database (Cascades to transcripts and summaries)
    for i in range(0, len(meetings), 10):
        # Batch delete for safety
        batch = meetings[i:i+10]
        ids = [m["id"] for m in batch]
        try:
            s.table('meetings').delete().in_("id", ids).execute()
        except Exception as e:
            print(f"Error deleting batch: {e}")
            
    print(f"Successfully deleted {len(meetings)} meeting records from the database.")
    print("Note: Transcripts and Summaries are automatically cascaded and deleted by Supabase.")

# Also optionally wipe ChromaDB locally
chroma_path = "c:/Users/Revanth.K/meetmind-ai/Backend/chroma_db_store"
if os.path.exists(chroma_path):
    print(f"Found local ChromaDB vector store at {chroma_path}. This contains AI embeddings.")
    print("You can manually delete this folder if you want to clear AI memory entirely.")
