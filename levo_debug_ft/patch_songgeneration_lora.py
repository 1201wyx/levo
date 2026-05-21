import argparse
from pathlib import Path


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def patch_generate_py(text: str) -> str:
    if "--lora_dir" not in text:
        text = text.replace(
            "    parser.add_argument('--low_mem', action='store_true',\n"
            "                      help='Whether to use low memory mode (default: False)')\n"
            "    return parser.parse_args()",
            "    parser.add_argument('--low_mem', action='store_true',\n"
            "                      help='Whether to use low memory mode (default: False)')\n"
            "    parser.add_argument('--lora_dir', type=str, default='',\n"
            "                      help='Optional LoRA adapter dir containing transformer/ and transformer2/')\n"
            "    return parser.parse_args()",
        )

    if "from peft import PeftModel" not in text:
        text = text.replace(
            "from omegaconf import OmegaConf\n",
            "from omegaconf import OmegaConf\nfrom peft import PeftModel\n",
        )

    if "use_lora_dir:" not in text:
        needle = "audiolm = audiolm.cuda().to(torch.float16)"
        insert = (
            "audiolm = audiolm.cuda().to(torch.float16)\n\n"
            "    if args.lora_dir:\n"
            "        lora_root = args.lora_dir\n"
            "        t1 = os.path.join(lora_root, 'transformer')\n"
            "        t2 = os.path.join(lora_root, 'transformer2')\n"
            "        if os.path.isdir(t1):\n"
            "            audiolm.transformer = PeftModel.from_pretrained(audiolm.transformer, t1, is_trainable=False).eval()\n"
            "        if os.path.isdir(t2):\n"
            "            audiolm.transformer2 = PeftModel.from_pretrained(audiolm.transformer2, t2, is_trainable=False).eval()\n"
            "        print(f'use_lora_dir: {lora_root}')"
        )
        text = text.replace(needle, insert)

    return text


def patch_generate_sh(text: str) -> str:
    if "--lora_dir" in text:
        return text

    if 'LORA_DIR=""' not in text:
        text = text.replace('GENERATE_TYPE="mixed"', 'GENERATE_TYPE="mixed"\nLORA_DIR=""')

    marker = 'for arg in "$@"; do\n    if [[ $arg == "--vocal" ]]; then\n        GENERATE_TYPE="vocal"\n    fi\ndone'
    if marker in text and "LORA_ARGS" not in text:
        insert = (
            marker
            + "\n\n"
            + "for ((i=1;i<=$#;i++)); do\n"
            + "    if [[ ${!i} == \"--lora_dir\" ]]; then\n"
            + "        j=$((i+1))\n"
            + "        LORA_DIR=${!j}\n"
            + "    fi\n"
            + "done\n\n"
            + "LORA_ARGS=\"\"\n"
            + "if [ -n \"$LORA_DIR\" ]; then\n"
            + "    LORA_ARGS=\"--lora_dir $LORA_DIR\"\n"
            + "fi"
        )
        text = text.replace(marker, insert)

    def add_lora_args(line: str) -> str:
        if "$LORA_ARGS" in line:
            return line
        if line.rstrip().endswith("--low_mem"):
            return line + " $LORA_ARGS"
        if line.rstrip().endswith("--use_flash_attn"):
            return line + " $LORA_ARGS"
        return line

    out_lines = []
    for raw in text.splitlines():
        out_lines.append(add_lora_args(raw))
    text = "\n".join(out_lines) + ("\n" if text.endswith("\n") else "")
    return text


def patch_api_server_py(text: str) -> str:
    if "import shlex" not in text:
        text = text.replace("import asyncio\n", "import asyncio\nimport shlex\n")
    if "from typing import Optional" not in text:
        text = text.replace("from pydantic import BaseModel\n", "from pydantic import BaseModel\nfrom typing import Optional\n")
    if "LORA_DIR_MAP" not in text:
        text = text.replace(
            "app = FastAPI()\n",
            "app = FastAPI()\n\nLORA_DIR_MAP = {\n    'rock': '/root/autodl-tmp/SongGeneration/formal_ft/rock_run1/outputs/best_adapter',\n}\n",
        )
    if "style: Optional[str]" not in text:
        text = text.replace(
            "class SongRequest(BaseModel):\n    lyrics: str\n    description: str\n",
            "class SongRequest(BaseModel):\n    lyrics: str\n    description: str\n    style: Optional[str] = None\n",
        )
    if "--lora_dir" not in text:
        old = "    command = f\"export PYTHONPATH=$PYTHONPATH:{current_dir}:{current_dir}/third_party && bash generate.sh {model_dir} {input_jsonl} {output_dir}\"\n"
        if old in text:
            new = (
                "    style = (req.style or req.description.split('；', 1)[0].split(';', 1)[0]).strip()\n"
                "    style_lower = style.lower() if style else ''\n"
                "    lora_key = None\n"
                "    if ('摇滚' in style) or ('rock' in style_lower):\n"
                "        lora_key = 'rock'\n"
                "    lora_dir = LORA_DIR_MAP.get(lora_key)\n\n"
                "    cmd = [\n"
                "        f\"export PYTHONPATH=$PYTHONPATH:{current_dir}:{current_dir}/third_party\",\n"
                "        \"bash generate.sh\",\n"
                "        shlex.quote(model_dir),\n"
                "        shlex.quote(input_jsonl),\n"
                "        shlex.quote(output_dir),\n"
                "    ]\n"
                "    if lora_dir:\n"
                "        cmd += [\"--lora_dir\", shlex.quote(lora_dir)]\n"
                "    command = ' '.join(cmd)\n"
            )
            text = text.replace(old, new)
    return text


def patch_file(path: Path, patcher, dry_run: bool):
    before = read_text(path)
    after = patcher(before)
    if before == after:
        return False
    if not dry_run:
        write_text(path, after)
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="/root/autodl-tmp/SongGeneration", help="SongGeneration root dir")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    root = Path(args.root)
    targets = [
        (root / "generate.py", patch_generate_py),
        (root / "generate.sh", patch_generate_sh),
        (root / "api_server.py", patch_api_server_py),
    ]

    changed = []
    for path, patcher in targets:
        ok = patch_file(path, patcher, dry_run=args.dry_run)
        changed.append((str(path), ok))

    for p, ok in changed:
        print(("patched" if ok else "no_change"), p)


if __name__ == "__main__":
    main()

