# SO100 LeRobot 技术手册

本文记录当前 SO100 机械臂在 LeRobot 框架中的硬件配置、录制数据、合并数据、训练模型和真机推理流程。

## 1. 当前硬件

- 项目路径：`/Users/wangmiao/Desktop/lerobot`
- Python 环境：`/Users/wangmiao/.local/share/mamba/envs/lerobot`
- follower 端口：`/dev/tty.usbmodem5B3D0488361`
- leader 端口：`/dev/tty.usbmodem5B3D0427291`
- follower id：`my_so100_follower`
- leader id：`my_so100_leader`
- robot type：`so100_follower`
- teleop type：`so100_leader`
- `HF_LEROBOT_HOME`：`/Users/wangmiao/Desktop/lerobot/.lerobot_home`

SO100 电机 ID：

| 关节 | motor name | ID |
| --- | --- | --- |
| 底座左右转 | `shoulder_pan` | 1 |
| 肩部抬升 | `shoulder_lift` | 2 |
| 肘部弯曲 | `elbow_flex` | 3 |
| 手腕俯仰 | `wrist_flex` | 4 |
| 手腕旋转 | `wrist_roll` | 5 |
| 夹爪开合 | `gripper` | 6 |

## 2. 摄像头

- Camera 0：侧面机械臂摄像头之一，`1920x1080 @ 5fps`
- Camera 1：侧面机械臂摄像头之一，`1920x1080 @ 5fps`
- Camera 2：中间/front 摄像头，`1920x1080 @ 5fps`
- Camera 3：Mac 内置摄像头，`1280x720 @ 15fps`

抓取任务第一版推荐只用 Camera 2，录制和推理都显式写 `--camera 2` 或 `index_or_path: 2`。

预览 Camera 2：

```bash
cd /Users/wangmiao/Desktop/lerobot

/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/python preview_camera.py \
  --camera 2 \
  --width 640 \
  --height 480 \
  --fps 5
```

## 3. 录制数据

使用中文录制脚本：

```bash
cd /Users/wangmiao/Desktop/lerobot
export HF_LEROBOT_HOME=/Users/wangmiao/Desktop/lerobot/.lerobot_home

/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/python record_so100_cn.py \
  --episodes 1 \
  --episode-time-s 20 \
  --camera 2
```

录多条：

```bash
/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/python record_so100_cn.py \
  --episodes 30 \
  --episode-time-s 20 \
  --camera 2
```

录制中按键：

- `n` 或右方向键：提前结束当前条
- `r` 或左方向键：丢弃当前条并重录
- `q` 或 `Esc`：停止录制
- 每条结束后，`Enter` 或 `s` 保存
- 每条结束后，`p` 保存后暂停
- 每条结束后，`d` 丢弃并退出

注意事项：

- leader 用手掰示教，follower 会跟随。
- 不建议用手柄录机械臂 6 自由度抓取，leader 手掰数据更自然。
- 起始姿态先保持相近，物体位置做小范围变化。
- 第一批数据优先追求成功率，不要一开始变化太大。
- front 画面应包含夹爪、目标物、桌面接触区域和抓取路径前半段。
- 当前录制是 5fps，所以 follower 看起来会有一格一格的动作，这是正常但不理想。

## 4. 数据位置和合并

单条录制数据会保存到：

```text
/Users/wangmiao/Desktop/lerobot/.lerobot_home/local/so100_simple_grasp_时间戳
```

当前已合并训练集：

```text
repo_id: local/so100_simple_grasp_merged_2026-06-23_16-35-08
root: /Users/wangmiao/Desktop/lerobot/.lerobot_home/local/so100_simple_grasp_merged_2026-06-23_16-35-08
episodes: 40
frames: 3902
fps: 5
```

以后录完一批后合并：

```bash
cd /Users/wangmiao/Desktop/lerobot

/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/python merge_so100_datasets.py \
  --keep-separate-files
```

说明：

- 合并脚本会扫描 `.lerobot_home/local/so100_simple_grasp_2026-*`。
- 空数据集会自动跳过。
- `--keep-separate-files` 不重新拼视频，速度更快。
- 合并会生成新目录，不会删除原始数据。

## 5. 本机训练

当前已训练模型：

```text
outputs/train/act_so100_grasp_40eps_v2/checkpoints/003000/pretrained_model
```

本机训练命令：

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

如果 `mps` 报错，改为：

```bash
--policy.device=cpu
```

## 6. GPU 机器训练

打包目录：

```text
/Users/wangmiao/Desktop/lerobot/transfer_gpu_train
```

里面有：

- `README_GPU_TRAIN.md`
- `lerobot_code_2026-06-23.tar.gz`
- `so100_simple_grasp_merged_2026-06-23_16-35-08.tar.gz`

远程机器不需要识别机器人，只需要代码、数据和 CUDA 训练环境。

## 7. 真机推理

第一次只跑 10 秒，手放在电源/急停旁边。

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

如果动作方向正常，再跑 20 秒：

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

推理注意事项：

- 推理时不需要 leader，只连接 follower 和摄像头。
- follower 起始姿态和物体位置要尽量接近训练数据。
- 当前模型用 5fps 数据训练，所以推理也用 `--fps=5`。
- `--interpolation_multiplier=4` 会把电机控制插值到约 20Hz，动作更顺。
- 如果模型动作明显不对，立刻 `Ctrl+C` 或断电。
- 如果 Camera 2 报超时，关闭其它占用摄像头的程序，或增加 `warmup_s`。

## 8. 常见问题

### 8.1 串口报 `Device not configured`

含义：macOS 发现串口设备掉线或不可用了。

处理：

```bash
ls /dev/tty.usbmodem*
```

确认 follower 和 leader 端口还在。如果少了一个，拔插对应 USB，等 2 秒再运行。

常见原因：

- USB 线松动
- USB hub 供电不稳
- 电机电源瞬间掉电
- 另一个程序占用串口
- follower/leader 端口填反

### 8.2 follower 卡卡的

当前录制和推理是 5fps，电机每 0.2 秒收到一次目标，因此会有跳动感。

推理时使用：

```bash
--interpolation_multiplier=4
```

下一批数据如果想更顺，可以尝试 10fps 或 15fps 录制并重新训练。

### 8.3 多条数据在同一个视频里

这是 LeRobot 正常格式。多个 episode 可以拼在同一个 mp4 中，边界由 `meta/episodes/*.parquet` 里的 `from_timestamp` 和 `to_timestamp` 记录。训练时不会混淆。

### 8.4 数据量建议

- 40 条：可以做第一版验证。
- 80-150 条：更适合稳定单物体抓取。
- 200 条以上：可以逐步增加物体位置、起始姿态和轻微干扰。

先做窄任务，成功率稳定后再扩大变化范围。
