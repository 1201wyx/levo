import librosa
import numpy as np
import matplotlib.pyplot as plt
import os
import json
try:
    from openai import OpenAI
except Exception:
    OpenAI = None
from app.core.config import settings
import torch
from app.core.config import settings

QWEN_TEXT_MODEL = (os.getenv("QWEN_TEXT_MODEL", "") or "").strip() or (os.getenv("QWEN_AUDIO_MODEL", "") or "").strip() or "qwen-omni-turbo"

def analyze_audio_emotion(file_path: str):
    """
    Extracts acoustic features and predicts Valence/Arousal.
    In a real scenario, this would load a pre-trained model (like MERT).
    Here, we simulate the logic with Librosa features.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Audio file not found at {file_path}")

    # 1. Load Audio
    y, sr = librosa.load(file_path)
    
    # 2. Extract Acoustic Features
    # RMS Energy (Related to Arousal)
    rms = librosa.feature.rms(y=y)
    energy = float(np.mean(rms))
    
    # Spectral Centroid (Related to Valence/Brightness)
    centroid = librosa.feature.spectral_centroid(y=y, sr=sr)
    brightness = float(np.mean(centroid))
    
    # Tempo (Related to Arousal)
    tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    
    # Zero Crossing Rate (Related to High Frequency Content)
    zcr = librosa.feature.zero_crossing_rate(y=y)
    noise_level = float(np.mean(zcr))
    
    # 3. Simulate V-A Prediction (Placeholder for MERT-based model)
    # Arousal is highly correlated with energy and tempo
    arousal = min(1.0, max(0.0, (energy * 10) + (tempo / 200)))
    
    # Valence is correlated with brightness and less noise
    valence = min(1.0, max(0.0, (brightness / 5000) - (noise_level * 2)))
    
    # 4. Map to Label (Russell's Model)
    label = "Neutral"
    if valence > 0.6 and arousal > 0.6: label = "Happy/Excited"
    elif valence > 0.6 and arousal < 0.4: label = "Calm/Relaxed"
    elif valence < 0.4 and arousal > 0.6: label = "Angry/Anxious"
    elif valence < 0.4 and arousal < 0.4: label = "Sad/Bored"
    
    # --- Qwen3-Omni-Flash Call ---
    qwen_data = None
    if settings.DASHSCOPE_API_KEY and OpenAI is not None:
        try:
            client = OpenAI(
                api_key=settings.DASHSCOPE_API_KEY,
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            )
            prompt = f"""
            请作为一位专业的音乐情感分析师，结合当前音频提取的声学特征（tempo={float(tempo):.1f}bpm, centroid={brightness:.0f}Hz，主情绪为"{label}"），
            对这段音乐进行深度语义分析。请严格按照以下 JSON 格式输出，不包含任何额外文本，不要用 markdown 格式包裹：
            {{
              "user_summary": "一段约50字的温馨乐评，用感性的语言描述这首曲子的氛围。",
              "discrete_emotions": {{
                "Happy": 0~100的分数,
                "Relaxed": 0~100的分数,
                "Sad": 0~100的分数,
                "Angry": 0~100的分数
              }},
              "flow_analysis": {{
                "dynamic_keywords": ["词1", "词2", "词3", "词4", "词5", "词6", "词7", "词8"]
              }}
            }}
            """
            completion = client.chat.completions.create(
                model=QWEN_TEXT_MODEL,
                messages=[
                    {'role': 'system', 'content': '你是一个只能输出 JSON 格式的专业音乐情感分析师。'},
                    {'role': 'user', 'content': prompt}
                ]
            )
            result_text = completion.choices[0].message.content
            # Clean up potential markdown formatting
            if result_text.startswith("```json"):
                result_text = result_text[7:]
            if result_text.endswith("```"):
                result_text = result_text[:-3]
            qwen_data = json.loads(result_text.strip())
        except Exception as e:
            print(f"Qwen API Error: {e}")
            # Fallback to mock if API fails
            qwen_data = None

    if not qwen_data:
        # Fallback Mock Data
        v = valence
        a = arousal
        base_h = max(0, min(100, int((v + a) * 50 + 50)))
        base_r = max(0, min(100, int((v - a) * 50 + 50)))
        base_s = max(0, min(100, int((-v - a) * 50 + 50)))
        base_ang = max(0, min(100, int((-v + a) * 50 + 50)))
        
        qwen_data = {
            "user_summary": "这首曲子情绪饱满，音符之间仿佛在诉说着一段不为人知的故事，适合静下心来慢慢品味。",
            "discrete_emotions": {
                "Happy": base_h,
                "Relaxed": base_r,
                "Sad": base_s,
                "Angry": base_ang
            },
            "flow_analysis": {
                "dynamic_keywords": ["旋律", "情感", "节奏", "深邃", "波澜", "回声", "张力", "释放"]
            }
        }
    
    # 5. Visualization Data (for Three.js)
    # Spectral flux or onset strength for particle movement
    onset_env = librosa.onset.onset_strength(y=y, sr=sr)
    # Downsample for visualization (e.g., to 100 points)
    vis_data = [float(x) for x in np.interp(np.linspace(0, len(onset_env), 100), np.arange(len(onset_env)), onset_env)]
    
    # 6. Generate Spectrogram Image (Visualization)
    S = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=128)
    S_db = librosa.power_to_db(S, ref=np.max)
    
    spec_filename = f"spec_{os.path.basename(file_path)}.png"
    spec_path = os.path.join(settings.STATIC_DIR, spec_filename)
    
    plt.figure(figsize=(10, 4))
    librosa.display.specshow(S_db, sr=sr, x_axis='time', y_axis='mel')
    plt.colorbar(format='%+2.0f dB')
    plt.title('Mel Spectrogram')
    plt.tight_layout()
    plt.savefig(spec_path)
    plt.close()
    
    return {
        "valence": valence,
        "arousal": arousal,
        "label": label,
        "qwen_data": qwen_data,
        "features": {
            "energy": energy,
            "brightness": brightness,
            "tempo": float(tempo),
            "zcr": noise_level
        },
        "visualization": {
            "energy_curve": vis_data,
            "spectrogram_url": f"/static/{spec_filename}"
        }
    }
