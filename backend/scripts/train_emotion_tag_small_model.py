import argparse
import os
import pickle
import sys
from typing import Any

import numpy as np
import librosa
from sklearn.preprocessing import MultiLabelBinarizer
from sklearn.multiclass import OneVsRestClassifier
from sklearn.linear_model import LogisticRegression

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from app.core.config import settings
from app.db.database import SessionLocal
from app.models.models import EmotionAnalysis, EmotionFeedback


def _norm_tags(v: Any) -> list[str]:
    if v is None:
        return []
    if isinstance(v, list):
        out: list[str] = []
        for x in v:
            if isinstance(x, str):
                t = x.strip()
                if t:
                    out.append(t)
                continue
            if isinstance(x, dict):
                t = str(x.get("tag") or "").strip()
                if t:
                    out.append(t)
        return out
    if isinstance(v, str):
        t = v.strip()
        return [t] if t else []
    return []


def _static_path_from_url(static_dir: str, url: str) -> str | None:
    u = (url or "").strip()
    if not u.startswith("/static/"):
        return None
    rel = u[len("/static/") :]
    base_abs = os.path.abspath(static_dir)
    base_norm = os.path.normcase(base_abs)
    abs_path = os.path.abspath(os.path.join(base_abs, rel))
    norm_path = os.path.normcase(abs_path)
    try:
        if os.path.commonpath([base_norm, norm_path]) != base_norm:
            return None
    except Exception:
        return None
    return abs_path


def _extract_features(path: str, target_sr: int) -> np.ndarray | None:
    try:
        y, sr = librosa.load(path, sr=target_sr, mono=True)
    except Exception:
        return None
    if y is None or len(y) < int(0.2 * target_sr):
        return None

    y = y[: int(target_sr * 20)]

    try:
        tempo, _ = librosa.beat.beat_track(y=y, sr=target_sr)
    except Exception:
        tempo = 0.0

    try:
        centroid = librosa.feature.spectral_centroid(y=y, sr=target_sr)
        centroid_mean = float(np.mean(centroid)) if centroid is not None else 0.0
    except Exception:
        centroid_mean = 0.0

    try:
        rms = librosa.feature.rms(y=y)
        rms_mean = float(np.mean(rms)) if rms is not None else 0.0
    except Exception:
        rms_mean = 0.0

    try:
        mfcc = librosa.feature.mfcc(y=y, sr=target_sr, n_mfcc=13)
        mfcc_mean = np.mean(mfcc, axis=1) if mfcc is not None else np.zeros((13,), dtype=np.float32)
        mfcc_std = np.std(mfcc, axis=1) if mfcc is not None else np.zeros((13,), dtype=np.float32)
    except Exception:
        mfcc_mean = np.zeros((13,), dtype=np.float32)
        mfcc_std = np.zeros((13,), dtype=np.float32)

    feats = np.concatenate(
        [
            np.array([float(tempo), float(centroid_mean), float(rms_mean)], dtype=np.float32),
            mfcc_mean.astype(np.float32),
            mfcc_std.astype(np.float32),
        ],
        axis=0,
    )
    feats = np.nan_to_num(feats, nan=0.0, posinf=0.0, neginf=0.0)
    return feats


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output_model", required=True)
    p.add_argument("--static_dir", default=None)
    p.add_argument("--target_sr", type=int, default=16000)
    p.add_argument("--min_samples", type=int, default=10)
    args = p.parse_args()

    static_dir = args.static_dir or settings.STATIC_DIR

    db = SessionLocal()
    try:
        rows = (
            db.query(EmotionFeedback, EmotionAnalysis)
            .join(EmotionAnalysis, EmotionAnalysis.id == EmotionFeedback.analysis_id)
            .order_by(EmotionFeedback.created_at.asc())
            .all()
        )
    finally:
        db.close()

    X: list[np.ndarray] = []
    Y: list[list[str]] = []

    for fb, ana in rows:
        tags = _norm_tags(fb.selected_mood_tags)
        if not tags:
            continue
        pth = _static_path_from_url(static_dir, str(ana.audio_source_url or ""))
        if not pth or not os.path.isfile(pth):
            continue
        feat = _extract_features(pth, int(args.target_sr))
        if feat is None:
            continue
        X.append(feat)
        Y.append(tags)

    if len(X) < int(args.min_samples):
        raise SystemExit(f"not_enough_samples={len(X)} min_samples={int(args.min_samples)}")

    X_np = np.stack(X, axis=0)
    mlb = MultiLabelBinarizer()
    y_np = mlb.fit_transform(Y)

    clf = OneVsRestClassifier(
        LogisticRegression(
            max_iter=2000,
            solver="liblinear",
        )
    )
    clf.fit(X_np, y_np)

    os.makedirs(os.path.dirname(os.path.abspath(args.output_model)) or ".", exist_ok=True)
    with open(args.output_model, "wb") as f:
        pickle.dump(
            {
                "model": clf,
                "classes": list(mlb.classes_),
                "mlb": mlb,
                "target_sr": int(args.target_sr),
            },
            f,
            protocol=pickle.HIGHEST_PROTOCOL,
        )

    print(f"trained_samples={len(X)} labels={len(mlb.classes_)} saved={args.output_model}")


if __name__ == "__main__":
    main()
