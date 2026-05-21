# LeVo 调试微调

这组文件用于在服务器上做最小化 LoRA 调试训练，不修改原有 `SongGeneration` 推理文件，方便快速回滚。

## 文件

- `debug_train_lora.py`：独立调试训练脚本
- `debug_train_lora.yaml`：调试训练配置
- `train_debug.jsonl`：最小样本数据

## 当前已验证风险点

- 需要先注册 `OmegaConf` 的 `eval`、`concat`、`load_yaml` resolver
- 需要补充 `cfg.mode = inference`
- 需要把 `codeclm/tokenizer/Flow1dVAE` 加入 `sys.path`
- LoRA 可插入到 `transformer` 与 `transformer2` 的 `q_proj/k_proj/v_proj/o_proj`
- 主 tokenizer 只输出 1 路 code，而模型期望 3 路 code；调试阶段采用 `repeat` 策略快速跑通

## 建议流程

1. 先把本目录复制到服务器
2. 使用 `train_debug.jsonl` 跑通 1~2 step
3. 观察 shape、loss、显存
4. 再替换成真实训练集


ssh -p 33651 root@connect.nmb2.seetacloud.com