import argparse
import json
import os
import sys
from datetime import datetime

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import torch
import torch.nn.functional as F
import torchaudio
from omegaconf import OmegaConf
from peft import LoraConfig, PeftModel, get_peft_model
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


class JsonlDpoPairDataset(Dataset):
    def __init__(self, jsonl_path: str, sample_rate: int):
        self.samples = []
        self.sample_rate = sample_rate
        with open(jsonl_path, "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if not s:
                    continue
                self.samples.append(json.loads(s))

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
            "text": item["text"],
            "description": item.get("description", ""),
            "winner_wav": self.load_audio(item["winner_audio"]),
            "loser_wav": self.load_audio(item["loser_audio"]),
            "winner_vocal": item.get("winner_vocal"),
            "winner_bgm": item.get("winner_bgm"),
            "loser_vocal": item.get("loser_vocal"),
            "loser_bgm": item.get("loser_bgm"),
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


def collate_dpo_pair_fn(batch):
    winner = []
    loser = []
    max_len = 0
    for item in batch:
        w = item["winner_wav"]
        l = item["loser_wav"]
        winner.append(w)
        loser.append(l)
        max_len = max(max_len, w.shape[-1], l.shape[-1])

    def pad_stack(xs):
        out = []
        for x in xs:
            if x.shape[-1] < max_len:
                x = F.pad(x, (0, max_len - x.shape[-1]))
            out.append(x)
        return torch.stack(out, dim=0)

    return {
        "winner_wavs": pad_stack(winner),
        "loser_wavs": pad_stack(loser),
        "texts": [x["text"] for x in batch],
        "descriptions": [x.get("description", "") for x in batch],
        "winner_vocals": [x.get("winner_vocal") for x in batch],
        "winner_bgms": [x.get("winner_bgm") for x in batch],
        "loser_vocals": [x.get("loser_vocal") for x in batch],
        "loser_bgms": [x.get("loser_bgm") for x in batch],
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


def build_lora_config(lora_cfg):
    return LoraConfig(
        r=lora_cfg.r,
        lora_alpha=lora_cfg.alpha,
        lora_dropout=lora_cfg.dropout,
        target_modules=list(lora_cfg.target_modules),
        bias="none",
        task_type="CAUSAL_LM",
    )


def inject_lora(audiolm, lora_cfg):
    peft_cfg = build_lora_config(lora_cfg)
    if getattr(lora_cfg, "tune_transformer1", True):
        audiolm.transformer = get_peft_model(audiolm.transformer, peft_cfg)
    if getattr(lora_cfg, "tune_transformer2", True):
        audiolm.transformer2 = get_peft_model(audiolm.transformer2, peft_cfg)
    for name, param in audiolm.named_parameters():
        param.requires_grad = "lora_" in name
    return audiolm


def maybe_resume_adapter(audiolm, lora_cfg, resume_dir):
    if not resume_dir:
        return audiolm
    if getattr(lora_cfg, "tune_transformer1", True):
        t1 = os.path.join(resume_dir, "transformer")
        if os.path.isdir(t1):
            audiolm.transformer = PeftModel.from_pretrained(audiolm.transformer, t1, is_trainable=True)
    if getattr(lora_cfg, "tune_transformer2", True):
        t2 = os.path.join(resume_dir, "transformer2")
        if os.path.isdir(t2):
            audiolm.transformer2 = PeftModel.from_pretrained(audiolm.transformer2, t2, is_trainable=True)
    for name, param in audiolm.named_parameters():
        param.requires_grad = "lora_" in name
    return audiolm


def cast_frozen_to_half_keep_lora_fp32(audiolm):
    for _, param in audiolm.named_parameters():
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


class _DisableLora:
    def __init__(self, audiolm):
        self.audiolm = audiolm
        self.t1 = getattr(audiolm, "transformer", None)
        self.t2 = getattr(audiolm, "transformer2", None)
        self.enabled = False

    def __enter__(self):
        def disable(m):
            if m is None:
                return
            fn = getattr(m, "disable_adapter_layers", None)
            if callable(fn):
                fn()

        disable(self.t1)
        disable(self.t2)
        self.enabled = True
        return self

    def __exit__(self, exc_type, exc, tb):
        def enable(m):
            if m is None:
                return
            fn = getattr(m, "enable_adapter_layers", None)
            if callable(fn):
                fn()

        enable(self.t1)
        enable(self.t2)
        self.enabled = False
        return False


def get_autocast_dtype(mixed_precision: str):
    if mixed_precision == "bf16":
        return torch.bfloat16
    return torch.float16


def log_jsonl(log_path, payload):
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")


def compute_batch_loss(audiolm, batch, audio_tokenizer, separate_tokenizer, train_cfg, cfg, device, use_amp, autocast_dtype):
    wavs = batch["wavs"].to(device)
    codes = build_three_stream_codes(
        batch,
        audio_tokenizer=audio_tokenizer,
        separate_tokenizer=separate_tokenizer,
        sample_rate=train_cfg.sample_rate,
        strategy=train_cfg.code_strategy,
    ).long().to(device)

    if codes.shape[-1] > int(train_cfg.max_code_len):
        codes = codes[:, :, : int(train_cfg.max_code_len)]

    prompt_token_len = int(train_cfg.prompt_seconds * cfg.audio_tokenizer_frame_rate)
    prompt_len = min(prompt_token_len, max(8, codes.shape[-1] - 1))
    prompt_codes = codes[:, :, :prompt_len]

    condition_tensors = audiolm.prepare_condition_tensors(
        batch_size=codes.shape[0],
        text=batch["texts"],
        descriptions=batch["descriptions"],
        audio_qt_emb=prompt_codes,
        prepare_null_condition=False,
    )

    with torch.cuda.amp.autocast(enabled=use_amp, dtype=autocast_dtype):
        outputs = audiolm.compute_predictions(codes, condition_tensors)
        logits = outputs.logits
        mask = outputs.mask.bool()
        valid_logits = logits[mask]
        valid_targets = codes[mask]
        if valid_logits.numel() == 0:
            raise RuntimeError("No valid logits found after masking.")
        loss = F.cross_entropy(valid_logits.float(), valid_targets)

    debug_shapes = {
        "codes": tuple(codes.shape),
        "prompt_codes": tuple(prompt_codes.shape),
        "logits": tuple(logits.shape),
        "mask": tuple(mask.shape),
    }
    return loss, debug_shapes


def _compute_batch_logp_mean(audiolm, wavs, texts, descriptions, vocals, bgms, audio_tokenizer, separate_tokenizer, train_cfg, cfg, device, use_amp, autocast_dtype):
    wavs = wavs.to(device)
    codes = build_three_stream_codes(
        {"wavs": wavs, "texts": texts, "descriptions": descriptions, "vocals": vocals, "bgms": bgms},
        audio_tokenizer=audio_tokenizer,
        separate_tokenizer=separate_tokenizer,
        sample_rate=train_cfg.sample_rate,
        strategy=train_cfg.code_strategy,
    ).long().to(device)

    if codes.shape[-1] > int(train_cfg.max_code_len):
        codes = codes[:, :, : int(train_cfg.max_code_len)]

    prompt_token_len = int(train_cfg.prompt_seconds * cfg.audio_tokenizer_frame_rate)
    prompt_len = min(prompt_token_len, max(8, codes.shape[-1] - 1))
    prompt_codes = codes[:, :, :prompt_len]

    condition_tensors = audiolm.prepare_condition_tensors(
        batch_size=codes.shape[0],
        text=texts,
        descriptions=descriptions,
        audio_qt_emb=prompt_codes,
        prepare_null_condition=False,
    )

    with torch.cuda.amp.autocast(enabled=use_amp, dtype=autocast_dtype):
        outputs = audiolm.compute_predictions(codes, condition_tensors)
        logits = outputs.logits.float()
        mask = outputs.mask.bool()

        if mask.shape != codes.shape:
            raise RuntimeError(f"Unexpected mask shape: {tuple(mask.shape)} vs codes {tuple(codes.shape)}")

        mask = mask.clone()
        mask[:, :, :prompt_len] = False

        logp = F.log_softmax(logits, dim=-1)
        token_logp = torch.gather(logp, dim=-1, index=codes.unsqueeze(-1)).squeeze(-1)
        token_logp = token_logp * mask
        denom = mask.sum(dim=(1, 2)).clamp(min=1)
        return token_logp.sum(dim=(1, 2)) / denom.float()


def compute_dpo_loss(audiolm, batch, audio_tokenizer, separate_tokenizer, train_cfg, cfg, device, use_amp, autocast_dtype):
    beta = float(getattr(train_cfg, "dpo_beta", 0.1))

    pi_w = _compute_batch_logp_mean(
        audiolm,
        batch["winner_wavs"],
        batch["texts"],
        batch["descriptions"],
        batch["winner_vocals"],
        batch["winner_bgms"],
        audio_tokenizer,
        separate_tokenizer,
        train_cfg,
        cfg,
        device,
        use_amp,
        autocast_dtype,
    )
    pi_l = _compute_batch_logp_mean(
        audiolm,
        batch["loser_wavs"],
        batch["texts"],
        batch["descriptions"],
        batch["loser_vocals"],
        batch["loser_bgms"],
        audio_tokenizer,
        separate_tokenizer,
        train_cfg,
        cfg,
        device,
        use_amp,
        autocast_dtype,
    )

    was_training = audiolm.training
    audiolm.eval()
    with torch.no_grad(), _DisableLora(audiolm):
        ref_w = _compute_batch_logp_mean(
            audiolm,
            batch["winner_wavs"],
            batch["texts"],
            batch["descriptions"],
            batch["winner_vocals"],
            batch["winner_bgms"],
            audio_tokenizer,
            separate_tokenizer,
            train_cfg,
            cfg,
            device,
            use_amp,
            autocast_dtype,
        )
        ref_l = _compute_batch_logp_mean(
            audiolm,
            batch["loser_wavs"],
            batch["texts"],
            batch["descriptions"],
            batch["loser_vocals"],
            batch["loser_bgms"],
            audio_tokenizer,
            separate_tokenizer,
            train_cfg,
            cfg,
            device,
            use_amp,
            autocast_dtype,
        )

    if was_training:
        audiolm.train()

    pref = (pi_w - pi_l) - (ref_w - ref_l)
    loss = (-F.logsigmoid(beta * pref)).mean()
    acc = (pref > 0).float().mean()
    stats = {
        "beta": beta,
        "pref_mean": float(pref.mean().item()),
        "pi_margin_mean": float((pi_w - pi_l).mean().item()),
        "ref_margin_mean": float((ref_w - ref_l).mean().item()),
        "acc": float(acc.item()),
    }
    return loss, stats


def evaluate(audiolm, loader, audio_tokenizer, separate_tokenizer, train_cfg, cfg, device, use_amp, autocast_dtype):
    audiolm.eval()
    losses = []
    last_shapes = None
    with torch.no_grad():
        for batch in loader:
            loss, debug_shapes = compute_batch_loss(
                audiolm, batch, audio_tokenizer, separate_tokenizer, train_cfg, cfg, device, use_amp, autocast_dtype
            )
            if not torch.isfinite(loss):
                raise RuntimeError(f"Non-finite validation loss detected: {loss.item()}")
            losses.append(loss.item())
            last_shapes = debug_shapes
    audiolm.train()
    return sum(losses) / max(len(losses), 1), last_shapes


def evaluate_dpo(audiolm, loader, audio_tokenizer, separate_tokenizer, train_cfg, cfg, device, use_amp, autocast_dtype):
    audiolm.eval()
    losses = []
    accs = []
    with torch.no_grad():
        for batch in loader:
            loss, stats = compute_dpo_loss(audiolm, batch, audio_tokenizer, separate_tokenizer, train_cfg, cfg, device, use_amp, autocast_dtype)
            losses.append(float(loss.item()))
            accs.append(float(stats.get("acc", 0.0)))
    audiolm.train()
    return sum(losses) / max(len(losses), 1), sum(accs) / max(len(accs), 1)


def save_adapters(audiolm, save_dir):
    os.makedirs(save_dir, exist_ok=True)
    if hasattr(audiolm.transformer, "save_pretrained"):
        audiolm.transformer.save_pretrained(os.path.join(save_dir, "transformer"))
    if hasattr(audiolm.transformer2, "save_pretrained"):
        audiolm.transformer2.save_pretrained(os.path.join(save_dir, "transformer2"))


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
    audiolm = inject_lora(audiolm, train_cfg.lora)
    audiolm = maybe_resume_adapter(audiolm, train_cfg.lora, train_cfg.resume_adapter_dir)
    audiolm = audiolm.to(device)
    if device.startswith("cuda"):
        audiolm = cast_frozen_to_half_keep_lora_fp32(audiolm)
    audiolm.train()

    trainable_params = [p for p in audiolm.parameters() if p.requires_grad]
    trainable = sum(p.numel() for p in trainable_params)
    total = sum(p.numel() for p in audiolm.parameters())
    print(f"trainable params: {trainable}")
    print(f"total params: {total}")
    print(f"trainable ratio: {100 * trainable / total:.6f}%")

    train_mode = str(train_cfg.get("train_mode") or "sft").strip().lower()
    if train_mode == "dpo":
        train_dataset = JsonlDpoPairDataset(train_cfg.dpo_train_jsonl, train_cfg.sample_rate)
        train_loader = DataLoader(train_dataset, batch_size=train_cfg.batch_size, shuffle=False, collate_fn=collate_dpo_pair_fn)
        val_loader = None
        if train_cfg.get("dpo_val_jsonl"):
            val_dataset = JsonlDpoPairDataset(train_cfg.dpo_val_jsonl, train_cfg.sample_rate)
            val_loader = DataLoader(val_dataset, batch_size=train_cfg.batch_size, shuffle=False, collate_fn=collate_dpo_pair_fn)
    else:
        train_dataset = JsonlAudioDataset(train_cfg.train_jsonl, train_cfg.sample_rate)
        train_loader = DataLoader(train_dataset, batch_size=train_cfg.batch_size, shuffle=False, collate_fn=collate_fn)
        val_loader = None
        if train_cfg.get("val_jsonl"):
            val_dataset = JsonlAudioDataset(train_cfg.val_jsonl, train_cfg.sample_rate)
            val_loader = DataLoader(val_dataset, batch_size=train_cfg.batch_size, shuffle=False, collate_fn=collate_fn)

    optimizer = torch.optim.AdamW(trainable_params, lr=train_cfg.lr, weight_decay=train_cfg.weight_decay)
    use_amp = device.startswith("cuda")
    scaler = torch.cuda.amp.GradScaler(enabled=use_amp and train_cfg.mixed_precision == "fp16")
    autocast_dtype = get_autocast_dtype(train_cfg.mixed_precision)

    os.makedirs(train_cfg.output_dir, exist_ok=True)
    if train_cfg.get("log_jsonl") and os.path.exists(train_cfg.log_jsonl):
        os.remove(train_cfg.log_jsonl)

    global_step = 0
    best_val = float("inf")
    for epoch in range(train_cfg.epochs):
        for batch in train_loader:
            optimizer.zero_grad(set_to_none=True)
            if train_mode == "dpo":
                loss, stats = compute_dpo_loss(
                    audiolm, batch, audio_tokenizer, separate_tokenizer, train_cfg, cfg, device, use_amp, autocast_dtype
                )
                debug_shapes = None
            else:
                loss, debug_shapes = compute_batch_loss(
                    audiolm, batch, audio_tokenizer, separate_tokenizer, train_cfg, cfg, device, use_amp, autocast_dtype
                )
            if not torch.isfinite(loss):
                raise RuntimeError(f"Non-finite train loss detected: {loss.item()}")

            if debug_shapes is not None:
                print("codes shape:", debug_shapes["codes"])
                print("prompt_codes shape:", debug_shapes["prompt_codes"])
                print("logits shape:", debug_shapes["logits"])
                print("mask shape:", debug_shapes["mask"])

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
            train_loss = loss.item()
            if train_mode == "dpo":
                print(f"epoch={epoch} step={global_step} dpo_loss={train_loss:.6f} acc={stats.get('acc', 0.0):.3f} pref_mean={stats.get('pref_mean', 0.0):.4f}")
            else:
                print(f"epoch={epoch} step={global_step} train_loss={train_loss:.6f}")
            if train_cfg.get("log_jsonl"):
                payload = {"time": datetime.now().isoformat(), "epoch": epoch, "step": global_step}
                if train_mode == "dpo":
                    payload.update({"dpo_loss": float(train_loss), **stats})
                else:
                    payload.update({"train_loss": float(train_loss)})
                log_jsonl(train_cfg.log_jsonl, payload)

            if device.startswith("cuda"):
                torch.cuda.empty_cache()

            if val_loader is not None and global_step % int(train_cfg.eval_every_steps) == 0:
                if train_mode == "dpo":
                    val_loss, val_acc = evaluate_dpo(
                        audiolm, val_loader, audio_tokenizer, separate_tokenizer, train_cfg, cfg, device, use_amp, autocast_dtype
                    )
                    val_shapes = None
                    print(f"epoch={epoch} step={global_step} val_dpo_loss={val_loss:.6f} val_acc={val_acc:.3f}")
                else:
                    val_loss, val_shapes = evaluate(
                        audiolm, val_loader, audio_tokenizer, separate_tokenizer, train_cfg, cfg, device, use_amp, autocast_dtype
                    )
                    print(f"epoch={epoch} step={global_step} val_loss={val_loss:.6f}")
                    if val_shapes is not None:
                        print("val codes shape:", val_shapes["codes"])
                        print("val prompt_codes shape:", val_shapes["prompt_codes"])
                if train_cfg.get("log_jsonl"):
                    payload = {"time": datetime.now().isoformat(), "epoch": epoch, "step": global_step}
                    if train_mode == "dpo":
                        payload.update({"val_dpo_loss": float(val_loss), "val_acc": float(val_acc)})
                    else:
                        payload.update({"val_loss": float(val_loss)})
                    log_jsonl(train_cfg.log_jsonl, payload)
                if val_loss < best_val:
                    best_val = val_loss
                    best_dir = os.path.join(train_cfg.output_dir, "best_adapter")
                    save_adapters(audiolm, best_dir)
                    print(f"saved best adapters to {best_dir}")

            if global_step % int(train_cfg.save_every_steps) == 0:
                ckpt_dir = os.path.join(train_cfg.output_dir, f"step_{global_step}")
                save_adapters(audiolm, ckpt_dir)
                print(f"saved step adapters to {ckpt_dir}")

            if global_step >= int(train_cfg.max_steps):
                break
        if global_step >= int(train_cfg.max_steps):
            break

    final_dir = os.path.join(train_cfg.output_dir, "final_adapter")
    save_adapters(audiolm, final_dir)
    print(f"saved final adapters to {final_dir}")


if __name__ == "__main__":
    main()
