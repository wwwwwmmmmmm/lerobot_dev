# SO100 LeRobot 命令 README

这个文件只整理常用命令：录制数据、合并数据、训练模型、真机验证/推理。

## 0. 基础环境

每次打开新终端，先进入项目并设置本地数据目录：

```bash
cd /Users/wangmiao/Desktop/lerobot
export HF_LEROBOT_HOME=/Users/wangmiao/Desktop/lerobot/.lerobot_home
```

常用 Python：

```bash
/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/python
```

常用端口：

```text
follower: /dev/tty.usbmodem5B3D0488361
leader:   /dev/tty.usbmodem5B3D0427291
```

## 1. 每次插拔后的检查

检查机械臂串口：

```bash
ls /dev/tty.usbmodem*
```

预览摄像头。你最近记录里 Camera 1 可用；如果画面不是 front，就改成 0/2/3 试：

```bash
/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/python preview_camera.py \
  --camera 1 \
  --width 640 \
  --height 480 \
  --fps 5
```

如果要确认 Camera 2：

```bash
/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/python preview_camera.py \
  --camera 2 \
  --width 640 \
  --height 480 \
  --fps 5
```

## 2. 录制数据

只录 1 条，适合测试：

```bash
cd /Users/wangmiao/Desktop/lerobot
export HF_LEROBOT_HOME=/Users/wangmiao/Desktop/lerobot/.lerobot_home

/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/python record_so100_cn.py \
  --episodes 1 \
  --episode-time-s 20 \
  --camera 2
```

录 30 条：

```bash
cd /Users/wangmiao/Desktop/lerobot
export HF_LEROBOT_HOME=/Users/wangmiao/Desktop/lerobot/.lerobot_home

/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/python record_so100_cn.py \
  --episodes 30 \
  --episode-time-s 20 \
  --camera 2
```

如果当前 front 是 Camera 1，把命令里的 `--camera 2` 改成：

```bash
--camera 1
```

录制中按键：

- `n` 或右方向键：提前结束当前条
- `r` 或左方向键：丢弃当前条并重录
- `q` 或 `Esc`：停止录制
- 录完后 `Enter` 或 `s`：保存
- 录完后 `p`：保存后暂停
- 录完后 `d`：丢弃并退出

录制注意：

- leader 手掰示教，follower 跟随。
- 起始位置先保持相近，物体位置小范围变化。
- front 画面尽量包含夹爪、目标物、桌面接触区域。
- 当前 5fps 录制会有一点卡顿，是正常现象。

## 3. 合并数据

录完一批后合并成训练集：

```bash
cd /Users/wangmiao/Desktop/lerobot
export HF_LEROBOT_HOME=/Users/wangmiao/Desktop/lerobot/.lerobot_home

/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/python merge_so100_datasets.py \
  --keep-separate-files
```

当前已合并训练集：

```text
repo_id: local/so100_simple_grasp_merged_2026-06-23_16-35-08
root: /Users/wangmiao/Desktop/lerobot/.lerobot_home/local/so100_simple_grasp_merged_2026-06-23_16-35-08
episodes: 40
frames: 3902
fps: 5
```

合并说明：

- 脚本会扫描 `.lerobot_home/local/so100_simple_grasp_2026-*`。
- 空数据集会跳过。
- 会生成新的 merged 数据集，不会删除原始数据。

## 4. 本机训练

使用当前 40 条合并数据训练 ACT：

```bash
cd /Users/wangmiao/Desktop/lerobot

HF_LEROBOT_HOME=/Users/wangmiao/Desktop/lerobot/.lerobot_home \
HF_HOME=/Users/wangmiao/Desktop/lerobot/.lerobot_home/.hf_cache \
HF_DATASETS_CACHE=/Users/wangmiao/Desktop/lerobot/.lerobot_home/.datasets_cache \
XDG_CACHE_HOME=/Users/wangmiao/Desktop/lerobot/.lerobot_home/.xdg_cache \
/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/lerobot-train \
  --dataset.repo_id=local/so100_simple_grasp_merged_2026-06-23_16-35-08 \
  --dataset.root=/Users/wangmiao/Desktop/lerobot/.lerobot_home/local/so100_simple_grasp_merged_2026-06-23_16-35-08 \
  --policy.type=act \
  --policy.device=mps \
  --policy.chunk_size=50 \
  --policy.n_action_steps=50 \
  --policy.push_to_hub=false \
  --batch_size=8 \
  --steps=3000 \
  --save_freq=1000 \
  --wandb.enable=false \
  --output_dir=outputs/train/act_so100_grasp_40eps_v2
```

如果 `mps` 报错，改成：

```bash
--policy.device=cpu
```

当前训练好的模型：

```text
outputs/train/act_so100_grasp_40eps_v2/checkpoints/003000/pretrained_model
```

## 5. GPU 机器训练

打包文件在：

```text
/Users/wangmiao/Desktop/lerobot/transfer_gpu_train
```

传这几个文件到 GPU 机器：

```text
README_GPU_TRAIN.md
lerobot_code_2026-06-23.tar.gz
so100_simple_grasp_merged_2026-06-23_16-35-08.tar.gz
```

远程机器只负责训练，不需要连接机器人。

## 6. 真机验证 / 推理

第一次只跑 10 秒。确认 follower、摄像头、物体位置都和训练时接近。

```bash
cd /Users/wangmiao/Desktop/lerobot
export HF_LEROBOT_HOME=/Users/wangmiao/Desktop/lerobot/.lerobot_home

/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/lerobot-rollout \
  --strategy.type=base \
  --policy.path=outputs/train/act_so100_grasp_40eps_v2/checkpoints/003000/pretrained_model \
  --robot.type=so100_follower \
  --robot.port=/dev/tty.usbmodem5B3D0488361 \
  --robot.id=my_so100_follower \
  --robot.cameras="{ front: {type: opencv, index_or_path: 2, width: 640, height: 480, fps: 5, warmup_s: 5}}" \
  --fps=5 \
  --interpolation_multiplier=4 \
  --duration=10 \
  --task="Pick up the cube" \
  --device=mps \
  --return_to_initial_position=false
```

如果当前 front 是 Camera 1，把这一段：

```text
index_or_path: 2
```

改成：

```text
index_or_path: 1
```

10 秒动作正常后，跑 20 秒：

```bash
/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/lerobot-rollout \
  --strategy.type=base \
  --policy.path=outputs/train/act_so100_grasp_40eps_v2/checkpoints/003000/pretrained_model \
  --robot.type=so100_follower \
  --robot.port=/dev/tty.usbmodem5B3D0488361 \
  --robot.id=my_so100_follower \
  --robot.cameras="{ front: {type: opencv, index_or_path: 2, width: 640, height: 480, fps: 5, warmup_s: 5}}" \
  --fps=5 \
  --interpolation_multiplier=4 \
  --duration=20 \
  --task="Pick up the cube" \
  --device=mps \
  --return_to_initial_position=false
```

推理注意：

- 不需要 leader，只连接 follower 和摄像头。
- 手放在电源/急停旁边。
- 当前模型用 5fps 数据训练，所以推理也用 `--fps=5`。
- `--interpolation_multiplier=4` 用于平滑动作。
- 如果动作明显不对，立刻 `Ctrl+C` 或断电。

## 7. 常见问题速查

串口掉线：

```bash
ls /dev/tty.usbmodem*
```

Camera 超时：

- 关闭其它占用摄像头的程序。
- 换 `--camera 1/2` 重新预览。
- 增加 `warmup_s`。

动作卡顿：

```bash
--interpolation_multiplier=4
```

物体换位置抓不到：

- 补录那个位置的成功示教。
- 把数据补到 100-150 条。
- 重新合并、重新训练。

duration 太长后松爪：

- 当前模型建议 `--duration=10` 或 `--duration=15`。
- 如果要长时间夹住，需要录“抓起后保持闭合 3-5 秒”的数据。
