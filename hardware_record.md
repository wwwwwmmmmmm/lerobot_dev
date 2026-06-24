# SO100 录制硬件记录

## 环境

- 项目路径：`/Users/wangmiao/Desktop/lerobot`
- Python 环境：`/Users/wangmiao/.local/share/mamba/envs/lerobot`
- Python 版本：`3.12.13`
- LeRobot 版本：`0.5.2`
- 运行命令前缀：`/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/`

## 机械臂

- follower（实际执行机械臂）：`/dev/tty.usbmodem5B3D0488361`
- leader（手动示教机械臂）：`/dev/tty.usbmodem5B3D0427291`
- robot type：`so100_follower`
- teleop type：`so100_leader`
- follower calibration id：`my_so100_follower`
- leader calibration id：`my_so100_leader`
- 状态：follower 和 leader 都已完成 `setup-motors`，也都已完成校准。

## SO100 电机 ID

follower 和 leader 都使用这套 SO100 电机映射：

| 关节/电机 | motor name | ID |
| --- | --- | --- |
| 底座左右转 | `shoulder_pan` | 1 |
| 肩部抬升 | `shoulder_lift` | 2 |
| 肘部弯曲 | `elbow_flex` | 3 |
| 手腕俯仰 | `wrist_flex` | 4 |
| 手腕旋转 | `wrist_roll` | 5 |
| 夹爪开合 | `gripper` | 6 |

## 摄像头

- OpenCV Camera 0：左/右臂摄像头之一，`1920x1080 @ 5fps`
- OpenCV Camera 1：左/右臂摄像头之一，`1920x1080 @ 5fps`
- OpenCV Camera 2：中间/front 摄像头，`1920x1080 @ 5fps`，单独测试可保存图片
- OpenCV Camera 3：Mac 内置摄像头，`1280x720 @ 15fps`

说明：

- Camera 0 和 Camera 1 分别是两侧机械臂附近的摄像头，左右对应关系需要用 `preview_camera.py` 现场确认。
- Camera 2 是中间/front 视角；多摄像头同时检测时曾经超时，但单独测试成功。
- 抓取任务推荐先只用一个 front 摄像头，画面里尽量包含：夹爪、目标物、桌面接触区域、抓取路径前半段。

第一版录制建议只用中间摄像头：

```bash
--robot.cameras="{ front: {type: opencv, index_or_path: 2, width: 640, height: 480, fps: 5}}"
```

当前中文录制脚本：

```bash
/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/python record_so100_cn.py \
  --episodes 30 \
  --episode-time-s 20 \
  --camera 2
```

## 当前结论

- SO100 硬件依赖已验证：`serial` 和 `scservo_sdk` 可导入。
- `HF_LEROBOT_HOME` 建议使用：`/Users/wangmiao/Desktop/lerobot/.lerobot_home`
- `lerobot-find-cameras` 同时打开多摄像头时 Camera 2 曾失败；但 Camera 2 单独测试成功。
- 目前建议：先录单臂/单摄像头的简单抓取数据，再逐步增加左右摄像头或双臂任务。


## 每次插拔建议运行：
只做两个检查：
ls /dev/tty.usbmodem*
和：
/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/python preview_camera.py --camera 1