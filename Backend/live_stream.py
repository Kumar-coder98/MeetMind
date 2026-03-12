import os
import tempfile
import uuid
import time
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from pydantic import BaseModel

from transcription import transcribe_audio
from video_processor import extract_keyframes_and_ocr
from chroma_db import store_live_chunk, retrieve_live_chunks
from groq_client import generate_live_answer
import asyncio
import subprocess
import imageio_ffmpeg

ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()

router = APIRouter()

# In-memory storage for active live sessions
active_sessions = {}

class AskLiveRequest(BaseModel):
    session_id: str
    question: str

async def extract_and_transcribe_audio(webm_path: str, wav_path: str) -> str:
    print("[LIVE DEBUG] 🛠️ Running FFmpeg audio extraction...")

    def run_ffmpeg_audio():
        return subprocess.run([
            ffmpeg_path, "-y", "-err_detect", "ignore_err", "-loglevel", "error",
            "-fflags", "+genpts",
            "-i", webm_path,
            "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
            wav_path
        ], capture_output=True, text=True)

    result = await asyncio.to_thread(run_ffmpeg_audio)

    if result.returncode != 0:
        print(f"[LIVE DEBUG] ❌ FFmpeg Error extracting audio: {result.stderr}")
        return ""

    if os.path.exists(wav_path):
        wav_size = os.path.getsize(wav_path)
        print(f"[LIVE DEBUG] 🔉 FFmpeg generated WAV file. Size: {wav_size} bytes")
        if wav_size > 4096:
            try:
                print("[LIVE DEBUG] 🤖 Audio Model ON: Whisper is analyzing the voice chunk...")
                # Run CPU-bound whisper transcription in threadpool
                transcript_result = await asyncio.to_thread(transcribe_audio, wav_path)
                chunk_text = transcript_result["text"].strip()
                if chunk_text:
                    print(f"[LIVE DEBUG] 🗣️ Whisper detected speech: '{chunk_text}'")
                else:
                    print("[LIVE DEBUG] 🤫 Whisper analyzed successfully but found no audible words (Silence).")
                return chunk_text
            except Exception as e:
                print(f"[LIVE DEBUG] ❌ Transcription AI error: {e}")
        else:
            print("[LIVE DEBUG] 🔇 Audio file too small (< 4KB). Likely pure silence without a track structure.")
    return ""


async def extract_and_ocr_video(webm_path: str, mp4_path: str) -> str:
    print("[LIVE DEBUG] 👁️ Running FFmpeg video/OCR extraction...")
    if not os.path.exists(webm_path) or os.path.getsize(webm_path) < 1000:
        return ""

    def run_ffmpeg_video():
        return subprocess.run([
            ffmpeg_path, "-y", "-err_detect", "ignore_err", "-loglevel", "error",
            "-i", webm_path,
            "-c:v", "libx264", "-preset", "ultrafast", "-an",
            mp4_path
        ], capture_output=True, text=True)

    result = await asyncio.to_thread(run_ffmpeg_video)

    if os.path.exists(mp4_path) and os.path.getsize(mp4_path) > 1000:
        try:
            print("[LIVE DEBUG] 📸 Vision Model ON: OpenCV + PyTesseract analyzing slides...")
            # Run CPU-bound OCR in threadpool
            ocr_text = await asyncio.to_thread(extract_keyframes_and_ocr, mp4_path)
            ocr_text = ocr_text.strip()
            if ocr_text:
                print(f"[LIVE DEBUG] 📄 OCR detected slide text: '{ocr_text[:50]}...'")
            return ocr_text
        except Exception as e:
            print(f"[LIVE DEBUG] ❌ OCR Vision error: {e}")
    return ""


async def process_chunk_async(chunk_data: bytes, session_id: str, timestamp: str) -> tuple[str, str]:
    """
    Runs isolated FFmpeg + Whisper AND FFmpeg + PyTesseract asynchronously in parallel.
    """
    temp_dir = tempfile.gettempdir()
    chunk_id = uuid.uuid4().hex[:8]
    webm_path = os.path.join(temp_dir, f"{session_id}_{chunk_id}.webm")
    wav_path = os.path.join(temp_dir, f"{session_id}_{chunk_id}.wav")
    mp4_path = os.path.join(temp_dir, f"{session_id}_{chunk_id}.mp4")
    
    try:
        # Save isolated 5-second chunk
        with open(webm_path, "wb") as f:
            f.write(chunk_data)

        # Run Audio + Vision extraction & AI processing IN PARALLEL
        audio_task = extract_and_transcribe_audio(webm_path, wav_path)
        vision_task = extract_and_ocr_video(webm_path, mp4_path)
        
        chunk_text, ocr_text = await asyncio.gather(audio_task, vision_task)

        # 3. Store to ChromaDB Memory
        if chunk_text or ocr_text:
            await asyncio.to_thread(store_live_chunk, session_id, chunk_text, ocr_text, timestamp)

        return chunk_text, ocr_text

    finally:
        for p in [webm_path, wav_path, mp4_path]:
            if os.path.exists(p):
                try: os.remove(p)
                except: pass

@router.post("/live-stream")
async def receive_live_stream(
    file: UploadFile = File(...),
    session_id: str = Form(...),
    timestamp: str = Form(...)
):
    """
    O(1) receiver for 5-second standalone WebM chunks from Chrome.
    """
    if not session_id:
        raise HTTPException(status_code=400, detail="Missing session_id")

    if session_id not in active_sessions:
        active_sessions[session_id] = {"transcript": [], "ocr": []}
        print(f"\n[LIVE DEBUG] New active session registered: {session_id}")

    chunk_data = await file.read()
    print(f"\n[LIVE DEBUG] 📥 Audio/Video chunk received from browser! Size: {len(chunk_data)} bytes")
    
    if not chunk_data or len(chunk_data) < 100:
        print("[LIVE DEBUG] ⚠️ Chunk data is empty or too small. Skipping processing.")
        return {"status": "success", "extracted_text": "", "extracted_ocr": ""}

    # Hand off to the parallel asyncio pipeline
    print("[LIVE DEBUG] ⚙️ Sending audio chunk to processing pipeline...")
    chunk_text, ocr_text = await process_chunk_async(
        chunk_data, session_id, timestamp
    )

    if chunk_text:
        print(f"[LIVE DEBUG] ✅ Successfully appended AI transcript to meeting memory: '{chunk_text}'")
        active_sessions[session_id]["transcript"].append(chunk_text)
    if ocr_text:
        active_sessions[session_id]["ocr"].append(ocr_text)

    return {
        "status": "success",
        "extracted_text": chunk_text,
        "extracted_ocr": ocr_text
    }


@router.post("/ask-live")
async def ask_live_question(req: AskLiveRequest):
    """
    Query the live ChromaDB vector store for an active meeting session.
    """
    if not req.session_id:
        raise HTTPException(status_code=400, detail="Missing session_id")
    if not req.question:
        raise HTTPException(status_code=400, detail="Missing question")

    try:
        # 1. Search ChromaDB for relevant live chunks
        relevant_chunks = retrieve_live_chunks(req.session_id, req.question)
        
        # Fallback to pure memory if ChromaDB fails or is empty initially
        if not relevant_chunks and req.session_id in active_sessions:
            memory_transcript = "\n".join(active_sessions[req.session_id]["transcript"][-10:])
            relevant_chunks = [memory_transcript] if memory_transcript else []

        if not relevant_chunks:
            return {"answer": "I haven't heard enough context yet to answer that.", "sources": []}

        # 2. Generate LLM answer
        context = "\n".join(relevant_chunks)
        
        # We reuse the Groq engine logic but customize the system prompt for live querying
        answer = generate_live_answer(context, req.question)

        return {
            "answer": answer,
            "sources": relevant_chunks
        }
    except Exception as e:
        print(f"Live RAG Error: {e}")
        raise HTTPException(status_code=500, detail="Error answering question")


@router.get("/live-transcript/{session_id}")
async def get_live_transcript(session_id: str):
    """
    Returns the accumulated transcript to display live on the frontend.
    """
    if session_id not in active_sessions:
        return {"transcript": [], "ocr": []}
    return active_sessions[session_id]


@router.get("/active-live-session")
async def get_active_live_session():
    """
    Returns the most recent active live session ID.
    Used by the frontend to auto-connect without manual input.
    """
    if not active_sessions:
        return {"session_id": None}
    
    # Return the most recently created session
    latest_session_id = list(active_sessions.keys())[-1]
    return {"session_id": latest_session_id}
