from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.db.database import get_db
from app.models.models import User, UserMBTIReport, MusicGeneration, EmotionAnalysis, EmotionAnalysisMeta, MediaAsset, ModelManagement
from app.api.v1.endpoints import get_current_user
from app.api.v1.endpoints import _ensure_default_recognition_models
import math
from datetime import datetime
import json
from typing import Optional

from app.services.llm_client import LLMClient
from app.core.config import settings

router = APIRouter()

@router.get("", response_model=dict)
async def get_user_profile(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # In the new schema, MBTI is directly on the User model
    return {
        "username": current_user.username,
        "email": current_user.email,
        "mbti_type": current_user.mbti_type,
        "description": f"您的个人情感画像正在基于生成记录持续沉淀中。",
        "mood_trajectory": [] # This could be fetched from UserMBTIReport
    }

@router.get("/emotion_data", response_model=dict)
async def get_emotion_data(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    analyses = (
        db.query(EmotionAnalysis, EmotionAnalysisMeta)
        .outerjoin(
            EmotionAnalysisMeta,
            (EmotionAnalysisMeta.analysis_id == EmotionAnalysis.id)
            & (EmotionAnalysisMeta.user_id == EmotionAnalysis.user_id),
        )
        .filter(EmotionAnalysis.user_id == int(current_user.id))
        .order_by(EmotionAnalysis.created_at.asc())
        .all()
    )

    total_analyses = int(db.query(func.count(EmotionAnalysis.id)).filter(EmotionAnalysis.user_id == current_user.id).scalar() or 0)
    total_generations = int(db.query(func.count(MusicGeneration.id)).filter(MusicGeneration.user_id == current_user.id).scalar() or 0)

    records: list[dict] = []
    mood_counts: dict[str, int] = {}
    keyword_counts: dict[str, int] = {}

    def _top_tag(meta: Optional[EmotionAnalysisMeta], fallback_label: str) -> Optional[str]:
        if meta and isinstance(meta.mood_tags, list) and meta.mood_tags:
            top = meta.mood_tags[0]
            if isinstance(top, dict):
                t = str(top.get("tag") or "").strip()
                if t:
                    return t
            if isinstance(top, str):
                t = str(top).strip()
                if t:
                    return t
        lab = (fallback_label or "").strip()
        return lab or None

    def _iter_keywords(meta: Optional[EmotionAnalysisMeta]) -> list[str]:
        if not meta:
            return []
        kws = meta.dynamic_keywords
        if isinstance(kws, list):
            return [str(x).strip() for x in kws if str(x).strip()]
        raw = meta.raw_qwen_data if isinstance(meta.raw_qwen_data, dict) else {}
        flow = raw.get("flow_analysis") if isinstance(raw, dict) else None
        if isinstance(flow, dict):
            dk = flow.get("dynamic_keywords")
            if isinstance(dk, list):
                return [str(x).strip() for x in dk if str(x).strip()]
        return []

    for ana, meta in analyses:
        top = _top_tag(meta, ana.emotion_label)
        if top:
            mood_counts[top] = mood_counts.get(top, 0) + 1
        for kw in _iter_keywords(meta):
            keyword_counts[kw] = keyword_counts.get(kw, 0) + 1
        records.append(
            {
                "created_at": ana.created_at,
                "generation_id": int(ana.generation_id) if ana.generation_id is not None else None,
                "audio_url": ana.audio_source_url,
                "emotion_label": ana.emotion_label,
                "top_mood_tag": top,
                "mood_tags": meta.mood_tags if meta else None,
                "descriptions": meta.descriptions if meta else None,
                "user_summary": meta.user_summary if meta else None,
                "rationale": meta.rationale if meta else None,
                "dynamic_keywords": meta.dynamic_keywords if meta else None,
            }
        )

    total_tracks = len(records)
    if total_tracks == 0:
        return {
            "mbti": current_user.mbti_type or "未知",
            "total_tracks": 0,
            "stats": {
                "total_generations": total_generations,
                "total_analyses": total_analyses,
                "dominant_mood_tag": None,
                "last_activity_at": None,
            },
            "distributions": {"mood_tags": [], "styles": [], "keywords": []},
            "timeline": {"dates": [], "series": []},
            "recent_tracks": [],
            "summary": "暂无历史数据，先创作或上传一段音频，我们再为你生成更完整的画像。",
        }

    dominant_mood_tag = max(mood_counts.items(), key=lambda kv: kv[1])[0] if mood_counts else None

    mood_list = [{"name": k, "count": int(v)} for k, v in sorted(mood_counts.items(), key=lambda kv: kv[1], reverse=True)[:12]]
    keyword_list = [{"name": k, "count": int(v)} for k, v in sorted(keyword_counts.items(), key=lambda kv: kv[1], reverse=True)[:40]]

    style_rows = (
        db.query(MediaAsset.category, func.count(MediaAsset.id))
        .filter(MediaAsset.user_id == current_user.id)
        .filter(MediaAsset.source_type == "generation")
        .filter(MediaAsset.is_deleted == False)
        .filter(MediaAsset.category.isnot(None))
        .group_by(MediaAsset.category)
        .order_by(func.count(MediaAsset.id).desc())
        .limit(8)
        .all()
    )
    styles = [{"name": (row[0] or "").strip(), "count": int(row[1])} for row in style_rows if (row[0] or "").strip()]

    recent = list(reversed(records[-10:]))
    recent_tracks = [
        {
            "created_at": r["created_at"].isoformat() if r.get("created_at") else None,
            "audio_url": r.get("audio_url"),
            "generation_id": r.get("generation_id"),
            "emotion_label": r.get("emotion_label"),
            "top_mood_tag": r.get("top_mood_tag"),
            "mood_tags": r.get("mood_tags"),
            "descriptions": r.get("descriptions"),
        }
        for r in recent
    ]

    last_activity_at = records[-1]["created_at"].isoformat() if records[-1].get("created_at") else None
    mbti = current_user.mbti_type or "未知"

    summary = f"近 {total_tracks} 条记录显示：你最常出现的情绪标签为「{dominant_mood_tag or '未知'}」。"
    if styles:
        summary += f" 常用风格为「{styles[0]['name']}」。"

    top_for_timeline = [x["name"] for x in mood_list[:3] if x.get("name")]
    day_map: dict[str, dict[str, int]] = {}
    for r in records[-200:]:
        dt = r.get("created_at")
        if not dt:
            continue
        day = dt.strftime("%Y-%m-%d")
        top = (r.get("top_mood_tag") or "").strip()
        if not top or top not in top_for_timeline:
            continue
        if day not in day_map:
            day_map[day] = {}
        day_map[day][top] = int(day_map[day].get(top, 0)) + 1
    dates = sorted(day_map.keys())
    series = [{"name": t, "data": [int(day_map.get(d, {}).get(t, 0)) for d in dates]} for t in top_for_timeline]

    return {
        "mbti": mbti,
        "total_tracks": total_tracks,
        "stats": {
            "total_generations": total_generations,
            "total_analyses": total_analyses,
            "dominant_mood_tag": dominant_mood_tag,
            "last_activity_at": last_activity_at,
        },
        "distributions": {"mood_tags": mood_list, "styles": styles, "keywords": keyword_list},
        "timeline": {"dates": dates, "series": series},
        "recent_tracks": recent_tracks,
        "summary": summary,
    }


def _extract_json_object(text: str) -> Optional[dict]:
    if not text:
        return None
    try:
        return json.loads(text)
    except Exception:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except Exception:
        return None


def _parse_llm_api_url(api_url: str) -> tuple[str, str]:
    raw = (api_url or "").strip()
    if not raw:
        return (settings.LLM_BASE_URL or "").strip(), (settings.LLM_MODEL or "").strip()
    if "?" in raw:
        base, qs = raw.split("?", 1)
        model = ""
        for part in qs.split("&"):
            if part.startswith("model="):
                model = part[len("model=") :]
                break
        return base.strip(), model.strip()
    return raw, ""


def _llm_for_recognition_model(m: ModelManagement) -> Optional[LLMClient]:
    base_url, model = _parse_llm_api_url(m.api_url or "")
    if not base_url or not model:
        return None
    api_key = ""
    if "dashscope.aliyuncs.com" in (base_url or ""):
        api_key = (settings.DASHSCOPE_API_KEY or "").strip()
    return LLMClient(base_url=base_url, api_key=api_key, model=model, timeout_seconds=float(settings.LLM_TIMEOUT_SECONDS or 60))


@router.post("/portrait/llm", response_model=dict)
async def generate_portrait_llm(
    model_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        _ensure_default_recognition_models(db)
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass

    selected: Optional[ModelManagement] = None
    if model_id:
        selected = (
            db.query(ModelManagement)
            .filter(ModelManagement.id == int(model_id))
            .filter(ModelManagement.is_active == True)
            .filter(ModelManagement.model_type == "recognition")
            .first()
        )
        if not selected:
            raise HTTPException(status_code=400, detail="Invalid model_id")
    else:
        selected = (
            db.query(ModelManagement)
            .filter(ModelManagement.is_active == True)
            .filter(ModelManagement.model_type == "recognition")
            .order_by(ModelManagement.is_default.desc(), ModelManagement.created_at.desc())
            .first()
        )
        if not selected:
            raise HTTPException(status_code=500, detail="No recognition model configured")

    data = await get_emotion_data(current_user=current_user, db=db)

    llm = _llm_for_recognition_model(selected)
    if not llm:
        raise HTTPException(status_code=500, detail="Selected recognition model is not configured correctly")

    prompt_context = {
        "mbti_guess": data.get("mbti"),
        "stats": data.get("stats"),
        "distributions": data.get("distributions"),
        "recent_tracks": data.get("recent_tracks"),
        "total_tracks": data.get("total_tracks"),
    }

    system = (
        "你是音乐情感画像分析师。你将根据用户的音乐创作与情感识别记录，给出一段画像描述，并给出 MBTI 类型与理由。"
        "必须只输出一段 JSON（不要 markdown，不要多余文字），格式为："
        '{"portrait_description":"...","mbti_type":"XXXX","mbti_reason":"..."}'
    )
    user_msg = f"用户画像数据如下（JSON）：\n{json.dumps(prompt_context, ensure_ascii=False)}"
    content = llm.chat_completions(
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user_msg},
        ],
        temperature=0.2,
    )

    obj = _extract_json_object(content or "")
    if not obj:
        raise HTTPException(status_code=500, detail="LLM returned invalid JSON")

    portrait_description = str(obj.get("portrait_description") or "").strip()
    mbti_type = str(obj.get("mbti_type") or "").strip()[:4]
    mbti_reason = str(obj.get("mbti_reason") or "").strip()
    if not mbti_type:
        mbti_type = data.get("mbti") or "未知"

    try:
        current_user.mbti_type = mbti_type
        db.add(current_user)
        db.commit()
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass

    try:
        report = UserMBTIReport(
            user_id=current_user.id,
            report_cycle="llm",
            calculated_mbti=mbti_type,
            emotion_trajectory={
                "portrait_description": portrait_description,
                "mbti_reason": mbti_reason,
                "model_name": selected.model_name,
                "model_id": selected.id,
                "created_at": datetime.utcnow().isoformat(),
                "stats": data.get("stats"),
            },
        )
        db.add(report)
        db.commit()
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass

    return {
        "model_id": selected.id,
        "model_name": selected.model_name,
        "portrait_description": portrait_description,
        "mbti_type": mbti_type,
        "mbti_reason": mbti_reason,
    }
