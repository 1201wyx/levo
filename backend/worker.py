import redis
import json
import time
import os
import sys
from sqlalchemy.orm import Session
from app.db.database import SessionLocal
from app.models.models import MediaAsset, SystemEvent, User, MusicGeneration, EmotionAnalysis, UserMBTIReport
from app.core.redis import QUEUE_NAME, redis_client
from app.services.analysis_service import analyze_audio_emotion
from app.core.config import settings
from datetime import datetime

def process_generate(payload: dict, db: Session):
    task_id = payload.get("task_id")
    gen_id = payload.get("generation_id")
    prompt = payload.get("prompt")
    
    print(f"[GENERATING] Task {task_id}: {prompt}")
    
    redis_client.hset(f"task:{task_id}", mapping={
        "status": "processing",
        "updated_at": datetime.utcnow().isoformat()
    })

    try:
        gen = db.query(MusicGeneration).filter(MusicGeneration.id == gen_id).first()
        if gen:
            gen.task_status = 1
            db.commit()

        time.sleep(5)

        os.makedirs(settings.STATIC_DIR, exist_ok=True)
        audio_filename = f"audio_{gen_id}.wav"
        audio_path = os.path.join(settings.STATIC_DIR, audio_filename)

        import wave
        with wave.open(audio_path, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(44100)
            wf.writeframes(b'\x00' * 44100 * 2)

        gen = db.query(MusicGeneration).filter(MusicGeneration.id == gen_id).first()
        if gen:
            gen.audio_url = f"/static/{audio_filename}"
            gen.task_status = 2
            gen.completed_at = datetime.utcnow()
            db.commit()

        try:
            exists = db.query(MediaAsset).filter(MediaAsset.file_url == f"/static/{audio_filename}").first()
            if not exists and gen:
                asset = MediaAsset(
                    user_id=gen.user_id,
                    source_type="generation",
                    generation_id=gen.id,
                    analysis_id=None,
                    file_url=f"/static/{audio_filename}",
                    original_filename=audio_filename,
                    title=f"生成作品 #{gen.id}",
                    category=None,
                    tags=None,
                )
                db.add(asset)
                db.commit()
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass

        redis_client.hset(f"task:{task_id}", mapping={
            "status": "done",
            "updated_at": datetime.utcnow().isoformat(),
            "generation_id": str(gen_id),
            "audio_url": f"/static/{audio_filename}",
        })
    except Exception as e:
        try:
            gen = db.query(MusicGeneration).filter(MusicGeneration.id == gen_id).first()
            if gen:
                gen.task_status = 3
                db.commit()
        except Exception:
            pass
        try:
            event = SystemEvent(level="error", source="worker.generate", message="generate failed", detail=str(e))
            db.add(event)
            db.commit()
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass
        redis_client.hset(f"task:{task_id}", mapping={
            "status": "failed",
            "updated_at": datetime.utcnow().isoformat(),
            "error": str(e)
        })

def process_analyze(payload: dict, db: Session):
    task_id = payload.get("task_id")
    gen_id = payload.get("generation_id")
    audio_url = payload.get("audio_url")
    user_id = payload.get("user_id")
    
    print(f"[ANALYZING] Task {task_id}: {audio_url}")
    
    # Resolve local path if it's a /static/ URL
    file_path = audio_url
    if audio_url.startswith("/static/"):
        file_path = os.path.join(settings.STATIC_DIR, audio_url.replace("/static/", ""))

    try:
        redis_client.hset(f"task:{task_id}", mapping={
            "status": "processing",
            "updated_at": datetime.utcnow().isoformat(),
            "generation_id": str(gen_id),
            "audio_url": audio_url
        })

        # Perform Analysis
        results = analyze_audio_emotion(file_path)
        
        # Save to DB
        analysis = EmotionAnalysis(
            user_id=user_id,
            generation_id=gen_id,
            valence_score=results.get("valence"),
            arousal_score=results.get("arousal"),
            emotion_label=results.get("label"),
            audio_source_url=audio_url
        )
        db.add(analysis)
        
        # Update User MBTI (Simplified)
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            # Simple MBTI mapping for demo
            if results.get("valence") > 0.5 and results.get("arousal") > 0.5: user.mbti_type = "ENFP"
            elif results.get("valence") > 0.5 and results.get("arousal") <= 0.5: user.mbti_type = "INFP"
            elif results.get("valence") <= 0.5 and results.get("arousal") > 0.5: user.mbti_type = "ENTP"
            else: user.mbti_type = "INTJ"
            
            # Create a report entry
            report = UserMBTIReport(
                user_id=user_id,
                report_week=datetime.now().strftime("%Y-W%V"),
                calculated_mbti=user.mbti_type,
                emotion_trajectory=[{"date": datetime.now().strftime("%Y-%m-%d"), "v": results.get("valence"), "a": results.get("arousal")}]
            )
            db.add(report)
        
        db.commit()
        
        # Update Redis
        redis_client.hset(f"task:{task_id}", mapping={
            "status": "done",
            "updated_at": datetime.utcnow().isoformat(),
            "results": json.dumps(results, ensure_ascii=False)
        })
                
    except Exception as e:
        print(f"[ERROR ANALYZING] {e}")
        try:
            event = SystemEvent(level="error", source="worker.analyze", message="analyze failed", detail=str(e))
            db.add(event)
            db.commit()
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass
        redis_client.hset(f"task:{task_id}", mapping={
            "status": "failed",
            "updated_at": datetime.utcnow().isoformat(),
            "error": str(e)
        })

def worker():
    print("Worker listening for tasks...")
    while True:
        try:
            task_tuple = redis_client.blpop(QUEUE_NAME, timeout=10)
            if task_tuple:
                task_data = json.loads(task_tuple[1])
                task_type = task_data.get("type")
                payload = task_data.get("payload") or {}

                db = SessionLocal()
                try:
                    if task_type == "generate":
                        process_generate(payload, db)
                    elif task_type == "analyze":
                        process_analyze(payload, db)
                finally:
                    db.close()
        except Exception as e:
            print(f"Worker Error: {e}")
            time.sleep(2)

if __name__ == "__main__":
    worker()
