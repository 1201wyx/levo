import argparse
import json
import os
import sys

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import torch
import torch.nn.functional as F
import torchaudio
from omegaconf import OmegaConf
from peft import LoraConfig, get_peft_model
from torch.utils.data import DataLoader, Dataset


def register_resolvers():
    try:
        OmegaConf.register_new_resolver("eval", lambda x: eval(x))
    except ValueError:
        pass
    try:
        OmegaConf.register_new_resolver("concat", lambda *x: [xxx for xx in x for xxx in xx])
    except ValueError:
        pass
    try:
        OmegaConf.register_new_resolver("load_yaml", lambda x: list(OmegaConf.load(x)))
    except ValueError:
        pass


class JsonlAudioDataset(Dataset):
    def __init__(self, jsonl_path: str, sample_rate: int):
        self.samples = []
        self.sample_rate = sample_rate
        with open(jsonl_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    self.samples.append(json.loads(line))

    def __len__(self):
        return len(self.samples)

    def load_audio(self, path: str):
        wav, sr = torchaudio.load(path)
        if sr != self.sample_rate:
            wav = torchaudio.functional.resample(wav, sr, self.sample_rate)
        if wav.shape[0] > 1:
            wav = wav.mean(dim=0, keepdim=True)
        return wav

    def __getitem__(self, idx):
        item = self.samples[idx]
        return {
            "wav": self.load_audio(item["audio"]),
            "text": item["text"],
            "description": item.get("description", ""),
            "vocal": item.get("vocal"),
            "bgm": item.get("bgm"),
        }


def collate_fn(batch):
    max_len = max(x["wav"].shape[-1] for x in batch)
    wavs = []
    for item in batch:
        wav = item["wav"]
        if wav.shape[-1] < max_len:
            wav = F.pad(wav, (0, max_len - wav.shape[-1]))
        wavs.append(wav)
    return {
        "wavs": torch.stack(wavs, dim=0),
        "texts": [x["text"] for x in batch],
        "descriptions": [x["description"] for x in batch],
        "vocals": [x["vocal"] for x in batch],
        "bgms": [x["bgm"] for x in batch],
    }


def strip_prefix_state_dict(state_dict, prefix):
    out = {}
    for key, value in state_dict.items():
        if key.startswith(prefix):
            out[key[len(prefix):]] = value
    return out


def load_base_model(builders, cfg, ckpt_path):
    audiolm = builders.get_lm_model(cfg)
    checkpoint = torch.load(ckpt_path, map_location="cpu")
    state_dict = checkpoint.get("state_dict", checkpoint)
    missing, unexpected = audiolm.load_state_dict(state_dict, strict=False)
    direct_loaded = len(missing) + len(unexpected) < len(state_dict)
    if not direct_loaded:
        stripped = strip_prefix_state_dict(state_dict, "audiolm.")
        if stripped:
            audiolm.load_state_dict(stripped, strict=False)
    return audiolm


def inject_lora(audiolm, lora_cfg):
    peft_cfg = LoraConfig(
        r=lora_cfg.r,
        lora_alpha=lora_cfg.alpha,
        lora_dropout=lora_cfg.dropout,
        target_modules=list(lora_cfg.target_modules),
        bias="none",
        task_type="CAUSAL_LM",
    )
    if getattr(lora_cfg, "tune_transformer1", True):
        audiolm.transformer = get_peft_model(audiolm.transformer, peft_cfg)
    if getattr(lora_cfg, "tune_transformer2", True):
        audiolm.transformer2 = get_peft_model(audiolm.transformer2, peft_cfg)
    for name, param in audiolm.named_parameters():
        param.requires_grad = "lora_" in name
    return audiolm


def cast_frozen_to_half_keep_lora_fp32(audiolm):
    for name, param in audiolm.named_parameters():
        if param.requires_grad:
            param.data = param.data.float()
        else:
            param.data = param.data.half()
    for _, buffer in audiolm.named_buffers():
        if torch.is_floating_point(buffer):
            buffer.data = buffer.data.half()
    return audiolm


def build_three_stream_codes(batch, audio_tokenizer, separate_tokenizer, sample_rate, strategy):
    wavs = batch["wavs"]
    with torch.no_grad():
        song_codes, _ = audio_tokenizer.encode(wavs)
    if song_codes.dim() != 3:
        raise RuntimeError(f"Unexpected song code shape: {tuple(song_codes.shape)}")

    if separate_tokenizer is not None and all(batch["vocals"]) and all(batch["bgms"]):
        vocal_wavs = []
        bgm_wavs = []
        for vocal_path, bgm_path in zip(batch["vocals"], batch["bgms"]):
            vocal, sr_v = torchaudio.load(vocal_path)
            bgm, sr_b = torchaudio.load(bgm_path)
            if sr_v != sample_rate:
                vocal = torchaudio.functional.resample(vocal, sr_v, sample_rate)
            if sr_b != sample_rate:
                bgm = torchaudio.functional.resample(bgm, sr_b, sample_rate)
            if vocal.shape[0] > 1:
                vocal = vocal.mean(dim=0, keepdim=True)
            if bgm.shape[0] > 1:
                bgm = bgm.mean(dim=0, keepdim=True)
            vocal_wavs.append(vocal)
            bgm_wavs.append(bgm)
        max_len = max(v.shape[-1] for v in vocal_wavs + bgm_wavs)
        vocal_wavs = [F.pad(v, (0, max_len - v.shape[-1])) if v.shape[-1] < max_len else v for v in vocal_wavs]
        bgm_wavs = [F.pad(v, (0, max_len - v.shape[-1])) if v.shape[-1] < max_len else v for v in bgm_wavs]
        vocal_tensor = torch.stack(vocal_wavs, dim=0).to(wavs.device)
        bgm_tensor = torch.stack(bgm_wavs, dim=0).to(wavs.device)
        with torch.no_grad():
            vocal_codes, bgm_codes = separate_tokenizer.encode(vocal_tensor, bgm_tensor)
        min_t = min(song_codes.shape[-1], vocal_codes.shape[-1], bgm_codes.shape[-1])
        return torch.cat([song_codes[:, :, :min_t], vocal_codes[:, :, :min_t], bgm_codes[:, :, :min_t]], dim=1)

    if strategy == "repeat":
        return torch.cat([song_codes, song_codes, song_codes], dim=1)

    eos = torch.full_like(song_codes, 16384)
    return torch.cat([song_codes, eos, eos], dim=1)


def get_autocast_dtype(mixed_precision: str):
    if mixed_precision == "bf16":
        return torch.bfloat16
    return torch.float16


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()

    register_resolvers()
    train_cfg = OmegaConf.load(args.config)
    sys.path.append(train_cfg.project_root)
    sys.path.append(os.path.join(train_cfg.project_root, "codeclm", "tokenizer", "Flow1dVAE"))

    from codeclm.models import builders

    cfg = OmegaConf.load(train_cfg.config_path)
    cfg.mode = "inference"

    device = train_cfg.device if torch.cuda.is_available() else "cpu"
    if device.startswith("cuda"):
        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True

    audio_tokenizer = builders.get_audio_tokenizer_model(cfg.audio_tokenizer_checkpoint, cfg)
    separate_tokenizer = None
    if "audio_tokenizer_checkpoint_sep" in cfg.keys():
        separate_tokenizer = builders.get_audio_tokenizer_model(cfg.audio_tokenizer_checkpoint_sep, cfg)

    audiolm = load_base_model(builders, cfg, train_cfg.checkpoint_path)
    audiolm = inject_lora(audiolm, train_cfg.lora).to(device)
    if device.startswith("cuda"):
        audiolm = cast_frozen_to_half_keep_lora_fp32(audiolm)
    audiolm.train()

    trainable_params = [p for p in audiolm.parameters() if p.requires_grad]
    trainable = sum(p.numel() for p in trainable_params)
    total = sum(p.numel() for p in audiolm.parameters())
    print(f"trainable params: {trainable}")
    print(f"total params: {total}")
    print(f"trainable ratio: {100 * trainable / total:.6f}%")

    dataset = JsonlAudioDataset(train_cfg.train_jsonl, train_cfg.sample_rate)
    loader = DataLoader(dataset, batch_size=train_cfg.batch_size, shuffle=False, collate_fn=collate_fn)

    optimizer = torch.optim.AdamW(trainable_params, lr=train_cfg.lr, weight_decay=train_cfg.weight_decay)
    use_amp = device.startswith("cuda")
    scaler = torch.cuda.amp.GradScaler(enabled=use_amp and train_cfg.mixed_precision == "fp16")
    autocast_dtype = get_autocast_dtype(train_cfg.mixed_precision)

    os.makedirs(train_cfg.output_dir, exist_ok=True)
    prompt_token_len = int(train_cfg.prompt_seconds * cfg.audio_tokenizer_frame_rate)
    max_code_len = int(train_cfg.max_code_len)

    global_step = 0
    for epoch in range(train_cfg.epochs):
        for batch in loader:
            wavs = batch["wavs"].to(device)
            codes = build_three_stream_codes(
                batch,
                audio_tokenizer=audio_tokenizer,
                separate_tokenizer=separate_tokenizer,
                sample_rate=train_cfg.sample_rate,
                strategy=train_cfg.code_strategy,
            ).long().to(device)

            if codes.shape[-1] > max_code_len:
                codes = codes[:, :, :max_code_len]

            prompt_len = min(prompt_token_len, max(8, codes.shape[-1] - 1))
            prompt_codes = codes[:, :, :prompt_len]

            condition_tensors = audiolm.prepare_condition_tensors(
                batch_size=codes.shape[0],
                text=batch["texts"],
                descriptions=batch["descriptions"],
                audio_qt_emb=prompt_codes,
                prepare_null_condition=False,
            )

            optimizer.zero_grad(set_to_none=True)
            with torch.cuda.amp.autocast(enabled=use_amp, dtype=autocast_dtype):
                outputs = audiolm.compute_predictions(codes, condition_tensors)
                logits = outputs.logits
                mask = outputs.mask.bool()
                valid_logits = logits[mask]
                valid_targets = codes[mask]
                if valid_logits.numel() == 0:
                    raise RuntimeError("No valid logits found after masking.")
                loss = F.cross_entropy(valid_logits.float(), valid_targets)

            if not torch.isfinite(loss):
                raise RuntimeError(f"Non-finite loss detected: {loss.item()}")

            print("codes shape:", tuple(codes.shape))
            print("prompt_codes shape:", tuple(prompt_codes.shape))
            print("logits shape:", tuple(logits.shape))
            print("mask shape:", tuple(mask.shape))

            if scaler.is_enabled():
                scaler.scale(loss).backward()
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(trainable_params, max_norm=float(train_cfg.grad_clip_norm))
                scaler.step(optimizer)
                scaler.update()
            else:
                loss.backward()
                torch.nn.utils.clip_grad_norm_(trainable_params, max_norm=float(train_cfg.grad_clip_norm))
                optimizer.step()

            global_step += 1
            print(f"epoch={epoch} step={global_step} loss={loss.item():.6f}")

            if device.startswith("cuda"):
                torch.cuda.empty_cache()

            if global_step >= train_cfg.max_steps:
                break
        if global_step >= train_cfg.max_steps:
            break

    save_dir = os.path.join(train_cfg.output_dir, "stable_adapter")
    os.makedirs(save_dir, exist_ok=True)
    if hasattr(audiolm.transformer, "save_pretrained"):
        audiolm.transformer.save_pretrained(os.path.join(save_dir, "transformer"))
    if hasattr(audiolm.transformer2, "save_pretrained"):
        audiolm.transformer2.save_pretrained(os.path.join(save_dir, "transformer2"))
    print(f"saved adapters to {save_dir}")


if __name__ == "__main__":
    main()
