#!/usr/bin/env python
"""Chinese guided SO100 teleoperation recorder.

This script keeps LeRobot's native dataset format, but adds a simple
episode-by-episode Chinese workflow for local SO100 recording.
"""

from __future__ import annotations

import argparse
import logging
import os
import select
import sys
import termios
import threading
import time
import tty
from datetime import datetime
from pathlib import Path


DEFAULT_ENV_PYTHON = "/Users/wangmiao/.local/share/mamba/envs/lerobot/bin/python"
DEFAULT_HF_LEROBOT_HOME = "/Users/wangmiao/Desktop/lerobot/.lerobot_home"
DEFAULT_FOLLOWER_PORT = "/dev/tty.usbmodem5B3D0488361"
DEFAULT_LEADER_PORT = "/dev/tty.usbmodem5B3D0427291"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="SO100 中文交互录数据脚本：每条录完确认，支持暂停/继续，数据按时间命名。"
    )
    parser.add_argument("--episodes", type=int, default=30, help="计划录制多少条 episode。")
    parser.add_argument("--episode-time-s", type=float, default=60.0, help="每条最多录制多少秒。")
    parser.add_argument("--task", default="Pick up the cube", help="写入数据集的任务描述。")
    parser.add_argument("--dataset-prefix", default="so100_simple_grasp", help="数据集名称前缀。")
    parser.add_argument("--namespace", default="local", help="repo_id 的命名空间，默认 local。")
    parser.add_argument("--hf-home", default=DEFAULT_HF_LEROBOT_HOME, help="HF_LEROBOT_HOME 路径。")

    parser.add_argument("--follower-port", default=DEFAULT_FOLLOWER_PORT, help="follower 机械臂串口。")
    parser.add_argument("--leader-port", default=DEFAULT_LEADER_PORT, help="leader 机械臂串口。")
    parser.add_argument("--follower-id", default="my_so100_follower", help="follower 校准 id。")
    parser.add_argument("--leader-id", default="my_so100_leader", help="leader 校准 id。")

    parser.add_argument("--camera", type=int, default=1, help="OpenCV 摄像头编号。")
    parser.add_argument("--camera-name", default="front", help="写入数据集的相机名称。")
    parser.add_argument("--width", type=int, default=640, help="录制图像宽度。")
    parser.add_argument("--height", type=int, default=480, help="录制图像高度。")
    parser.add_argument("--fps", type=int, default=5, help="数据集和控制频率，建议先和摄像头 fps 一致。")
    parser.add_argument("--camera-warmup-s", type=int, default=5, help="摄像头启动预热秒数。")
    parser.add_argument(
        "--camera-backend",
        choices=["any", "avfoundation"],
        default="avfoundation",
        help="macOS 推荐 avfoundation。遇到摄像头打不开可试 any。",
    )

    parser.add_argument(
        "--streaming-encoding",
        action="store_true",
        help="边录边编码视频，保存更快；如果机器卡顿就先不要开。",
    )
    parser.add_argument("--encoder-threads", type=int, default=None, help="视频编码线程数，默认自动。")
    parser.add_argument("--image-writer-threads", type=int, default=4, help="每个摄像头写图线程数。")
    parser.add_argument("--display-data", action="store_true", help="打开 Rerun 可视化窗口。")
    return parser.parse_args()


def make_unique_dataset_name(prefix: str, hf_home: Path, namespace: str) -> tuple[str, str, Path]:
    now = datetime.now()
    display_time = now.strftime("%Y-%m-%d %H:%M:%S")
    safe_time = now.strftime("%Y-%m-%d_%H-%M-%S")
    base_name = f"{prefix}_{safe_time}"

    for idx in range(1, 1000):
        name = base_name if idx == 1 else f"{base_name}_{idx:02d}"
        root = hf_home / namespace / name
        if not root.exists():
            return name, display_time, root

    raise RuntimeError("无法生成新的数据集目录：同一秒内重名太多。")


def ask(prompt: str, default: str = "") -> str:
    text = input(prompt).strip().lower()
    return text if text else default


def wait_before_episode(episode_idx: int, total: int, dataset_root: Path) -> str:
    print()
    print(f"准备录第 {episode_idx}/{total} 条。")
    print(f"数据会保存到：{dataset_root}")
    print("请摆好物体、leader 和 follower 的初始姿态。")
    print("录制中可用：右方向键=提前结束本条，左方向键=本条重录，Esc=停止录制。")
    print("备用键：n=提前结束本条，r=本条重录，q=停止录制。")
    return ask("按 Enter 开始；输入 p 暂停；输入 q 结束：", default="start")


def pause_menu() -> str:
    print()
    print("已暂停。你可以调整摄像头、物体、机械臂或休息一下。")
    return ask("按 Enter/输入 c 继续下一条；输入 q 结束：", default="c")


def ask_after_episode() -> str:
    print()
    print("这一条已经录完。")
    print("可选：Enter/s=保存，r=重录这一条，p=保存后暂停，q=保存后退出，d=丢弃并退出。")
    return ask("请选择：", default="s")


def reset_events(events: dict) -> None:
    events["exit_early"] = False
    events["rerecord_episode"] = False
    events["stop_recording"] = False


class TerminalKeyListener:
    """Read arrow keys from the current terminal while one episode is recording."""

    def __init__(self, events: dict):
        self.events = events
        self.fd = sys.stdin.fileno()
        self.old_settings = None
        self.stop_event = threading.Event()
        self.thread = None
        self.enabled = sys.stdin.isatty()

    def __enter__(self):
        if not self.enabled:
            return self

        self.old_settings = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=0.2)
        if self.old_settings is not None:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old_settings)
        return False

    def _read_escape_sequence(self, first_char: str) -> str:
        chars = [first_char]
        deadline = time.monotonic() + 0.05
        while time.monotonic() < deadline and select.select([sys.stdin], [], [], 0.01)[0]:
            chars.append(os.read(self.fd, 1).decode(errors="ignore"))
        return "".join(chars)

    def _loop(self) -> None:
        while not self.stop_event.is_set():
            ready, _, _ = select.select([sys.stdin], [], [], 0.05)
            if not ready:
                continue

            char = os.read(self.fd, 1).decode(errors="ignore")
            seq = self._read_escape_sequence(char).lower() if char == "\x1b" else char.lower()

            if seq == "\x1b[c" or seq == "n":
                print("\r\n收到右方向键或 n：提前结束当前条。", flush=True)
                self.events["exit_early"] = True
            elif seq == "\x1b[d" or seq == "r":
                print("\r\n收到左方向键或 r：当前条重录。", flush=True)
                self.events["rerecord_episode"] = True
                self.events["exit_early"] = True
            elif seq == "\x1b" or seq == "q":
                print("\r\n收到 Esc 或 q：停止录制。", flush=True)
                self.events["stop_recording"] = True
                self.events["exit_early"] = True


def safe_disconnect_robot(robot) -> None:
    try:
        if robot.is_connected:
            robot.disconnect()
            return

        bus = getattr(robot, "bus", None)
        if bus is not None and getattr(bus, "is_connected", False):
            bus.disconnect(robot.config.disable_torque_on_disconnect)

        for cam in getattr(robot, "cameras", {}).values():
            if cam.is_connected:
                cam.disconnect()
    except Exception as exc:
        print(f"断开 follower 时遇到问题：{exc}")


def safe_disconnect_device(device, name: str) -> None:
    try:
        if device.is_connected:
            device.disconnect()
    except Exception as exc:
        print(f"断开 {name} 时遇到问题：{exc}")


def main() -> None:
    args = parse_args()
    hf_home = Path(args.hf_home).expanduser()
    os.environ.setdefault("HF_LEROBOT_HOME", str(hf_home))

    from lerobot.cameras.configs import Cv2Backends
    from lerobot.cameras.opencv import OpenCVCameraConfig
    from lerobot.datasets import (
        LeRobotDataset,
        VideoEncodingManager,
        aggregate_pipeline_dataset_features,
        create_initial_features,
    )
    from lerobot.processor import make_default_processors
    from lerobot.robots import make_robot_from_config
    from lerobot.robots.so_follower.config_so_follower import SO100FollowerConfig
    from lerobot.teleoperators import make_teleoperator_from_config
    from lerobot.teleoperators.so_leader.config_so_leader import SO100LeaderConfig
    from lerobot.utils.constants import ACTION, OBS_STR
    from lerobot.utils.feature_utils import combine_feature_dicts
    from lerobot.utils.import_utils import register_third_party_plugins
    from lerobot.utils.utils import init_logging
    from lerobot.utils.visualization_utils import init_rerun
    from lerobot.scripts.lerobot_record import record_loop

    register_third_party_plugins()
    init_logging()
    logging.getLogger().setLevel(logging.INFO)

    dataset_name, display_time, dataset_root = make_unique_dataset_name(
        args.dataset_prefix, hf_home, args.namespace
    )
    repo_id = f"{args.namespace}/{dataset_name}"

    backend = Cv2Backends.AVFOUNDATION if args.camera_backend == "avfoundation" else Cv2Backends.ANY
    camera = OpenCVCameraConfig(
        index_or_path=args.camera,
        width=args.width,
        height=args.height,
        fps=args.fps,
        warmup_s=args.camera_warmup_s,
        backend=backend,
    )
    robot_cfg = SO100FollowerConfig(
        port=args.follower_port,
        id=args.follower_id,
        cameras={args.camera_name: camera},
    )
    teleop_cfg = SO100LeaderConfig(port=args.leader_port, id=args.leader_id)

    print()
    print("SO100 中文录制脚本")
    print(f"创建时间：{display_time}")
    print(f"数据集 repo_id：{repo_id}")
    print(f"数据集目录：{dataset_root}")
    print(f"follower：{args.follower_port}，leader：{args.leader_port}")
    print(f"摄像头：OpenCV Camera {args.camera}，{args.width}x{args.height}@{args.fps}fps")
    print()

    robot = make_robot_from_config(robot_cfg)
    teleop = make_teleoperator_from_config(teleop_cfg)
    teleop_action_processor, robot_action_processor, robot_observation_processor = make_default_processors()

    dataset_features = combine_feature_dicts(
        aggregate_pipeline_dataset_features(
            pipeline=teleop_action_processor,
            initial_features=create_initial_features(action=robot.action_features),
            use_videos=True,
        ),
        aggregate_pipeline_dataset_features(
            pipeline=robot_observation_processor,
            initial_features=create_initial_features(observation=robot.observation_features),
            use_videos=True,
        ),
    )

    dataset = LeRobotDataset.create(
        repo_id=repo_id,
        fps=args.fps,
        root=dataset_root,
        robot_type=robot.name,
        features=dataset_features,
        use_videos=True,
        image_writer_processes=0,
        image_writer_threads=args.image_writer_threads * len(robot.cameras),
        batch_encoding_size=1,
        streaming_encoding=args.streaming_encoding,
        encoder_threads=args.encoder_threads,
    )

    events = {"exit_early": False, "rerecord_episode": False, "stop_recording": False}
    saved_episodes = 0

    try:
        if args.display_data:
            init_rerun(session_name="so100_record_cn")

        print("正在连接 follower、leader 和摄像头...")
        robot.connect()
        teleop.connect()
        print("连接完成。")

        if not args.streaming_encoding:
            print("提示：当前不是边录边编码，每条保存时可能会等一会儿。")

        with VideoEncodingManager(dataset):
            while saved_episodes < args.episodes and not events["stop_recording"]:
                command = wait_before_episode(saved_episodes + 1, args.episodes, dataset_root)
                if command == "q":
                    break
                if command == "p":
                    pause_choice = pause_menu()
                    if pause_choice == "q":
                        break

                reset_events(events)
                print(f"开始录第 {saved_episodes + 1} 条，最多 {args.episode_time_s} 秒。")
                with TerminalKeyListener(events):
                    record_loop(
                        robot=robot,
                        events=events,
                        fps=args.fps,
                        teleop_action_processor=teleop_action_processor,
                        robot_action_processor=robot_action_processor,
                        robot_observation_processor=robot_observation_processor,
                        teleop=teleop,
                        dataset=dataset,
                        control_time_s=args.episode_time_s,
                        single_task=args.task,
                        display_data=args.display_data,
                    )

                if events["rerecord_episode"]:
                    print("收到左方向键：丢弃本条，马上准备重录。")
                    dataset.clear_episode_buffer()
                    reset_events(events)
                    continue

                if events["stop_recording"]:
                    choice = ask("收到 Esc。输入 s 保存当前条后退出；Enter/d 丢弃当前条并退出：", default="d")
                    if choice == "s":
                        dataset.save_episode()
                        saved_episodes += 1
                        print(f"已保存第 {saved_episodes} 条。")
                    else:
                        dataset.clear_episode_buffer()
                        print("当前条已丢弃。")
                    break

                while True:
                    choice = ask_after_episode()
                    if choice in {"s", "q", "p"}:
                        dataset.save_episode()
                        saved_episodes += 1
                        print(f"已保存第 {saved_episodes} 条。")
                        if choice == "q":
                            events["stop_recording"] = True
                        elif choice == "p":
                            pause_choice = pause_menu()
                            if pause_choice == "q":
                                events["stop_recording"] = True
                        break
                    if choice == "r":
                        dataset.clear_episode_buffer()
                        print("本条已丢弃，请重新录这一条。")
                        break
                    if choice == "d":
                        dataset.clear_episode_buffer()
                        print("当前条已丢弃，准备退出。")
                        events["stop_recording"] = True
                        break
                    print("没有识别这个输入，请重新选。")

    except KeyboardInterrupt:
        print()
        print("收到 Ctrl+C，正在安全退出。未保存的当前条会被清理。")
        if dataset.has_pending_frames():
            dataset.clear_episode_buffer()
    finally:
        print("正在收尾并断开设备...")
        if dataset:
            dataset.finalize()
        safe_disconnect_robot(robot)
        safe_disconnect_device(teleop, "leader")

    print()
    print("录制结束。")
    print(f"已保存 episode 数：{saved_episodes}")
    print(f"数据目录：{dataset_root}")
    print(f"之后训练时 dataset repo_id 用：{repo_id}")
    print(f"如果要用这个环境运行：{DEFAULT_ENV_PYTHON} record_so100_cn.py --episodes 30")


if __name__ == "__main__":
    main()
