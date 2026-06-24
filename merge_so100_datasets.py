#!/usr/bin/env python
"""Merge timestamped SO100 single-episode datasets into one training dataset."""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime
from pathlib import Path


DEFAULT_HF_LEROBOT_HOME = "/Users/wangmiao/Desktop/lerobot/.lerobot_home"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="合并 SO100 单条录制数据集。")
    parser.add_argument("--hf-home", default=DEFAULT_HF_LEROBOT_HOME, help="HF_LEROBOT_HOME 路径。")
    parser.add_argument("--source-prefix", default="so100_simple_grasp_2026-", help="要扫描的数据集前缀。")
    parser.add_argument("--output-prefix", default="so100_simple_grasp_merged", help="合并后数据集前缀。")
    parser.add_argument("--namespace", default="local", help="repo_id 命名空间。")
    parser.add_argument("--keep-separate-files", action="store_true", help="不拼接视频/数据文件，速度更快。")
    return parser.parse_args()


def read_counts(dataset_dir: Path) -> tuple[int, int]:
    info_path = dataset_dir / "meta" / "info.json"
    if not info_path.exists():
        return 0, 0
    info = json.loads(info_path.read_text())
    return int(info.get("total_episodes", 0)), int(info.get("total_frames", 0))


def make_unique_output(hf_home: Path, namespace: str, output_prefix: str) -> tuple[str, Path]:
    safe_time = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    base_name = f"{output_prefix}_{safe_time}"
    for idx in range(1, 1000):
        name = base_name if idx == 1 else f"{base_name}_{idx:02d}"
        root = hf_home / namespace / name
        if not root.exists():
            return f"{namespace}/{name}", root
    raise RuntimeError("无法生成新的合并数据集目录。")


def main() -> None:
    args = parse_args()
    hf_home = Path(args.hf_home).expanduser()
    os.environ.setdefault("HF_LEROBOT_HOME", str(hf_home))
    os.environ.setdefault("HF_HOME", str(hf_home / ".hf_cache"))
    os.environ.setdefault("HF_DATASETS_CACHE", str(hf_home / ".datasets_cache"))
    os.environ.setdefault("XDG_CACHE_HOME", str(hf_home / ".xdg_cache"))
    for cache_dir in ("HF_HOME", "HF_DATASETS_CACHE", "XDG_CACHE_HOME"):
        Path(os.environ[cache_dir]).mkdir(parents=True, exist_ok=True)

    from lerobot.datasets import LeRobotDataset, merge_datasets

    source_root = hf_home / args.namespace
    candidates = sorted(source_root.glob(f"{args.source_prefix}*"))

    valid_dirs: list[Path] = []
    skipped: list[tuple[str, int, int]] = []
    total_episodes = 0
    total_frames = 0

    for dataset_dir in candidates:
        episodes, frames = read_counts(dataset_dir)
        if episodes > 0 and frames > 0:
            valid_dirs.append(dataset_dir)
            total_episodes += episodes
            total_frames += frames
        else:
            skipped.append((dataset_dir.name, episodes, frames))

    if not valid_dirs:
        raise RuntimeError(f"没有找到有效数据集：{source_root}/{args.source_prefix}*")

    output_repo_id, output_root = make_unique_output(hf_home, args.namespace, args.output_prefix)

    print(f"找到有效数据集：{len(valid_dirs)} 个")
    print(f"总 episodes：{total_episodes}")
    print(f"总 frames：{total_frames}")
    if skipped:
        print("跳过空/无效数据集：")
        for name, episodes, frames in skipped:
            print(f"  - {name} episodes={episodes} frames={frames}")
    print(f"合并输出 repo_id：{output_repo_id}")
    print(f"合并输出目录：{output_root}")

    datasets = [
        LeRobotDataset(repo_id=f"{args.namespace}/{dataset_dir.name}", root=dataset_dir)
        for dataset_dir in valid_dirs
    ]

    merged = merge_datasets(
        datasets=datasets,
        output_repo_id=output_repo_id,
        output_dir=output_root,
        concatenate_videos=not args.keep_separate_files,
        concatenate_data=not args.keep_separate_files,
    )

    print()
    print("合并完成。")
    print(f"episodes：{merged.meta.total_episodes}")
    print(f"frames：{merged.meta.total_frames}")
    print(f"训练时使用：--dataset.repo_id={output_repo_id} --dataset.root={output_root}")


if __name__ == "__main__":
    main()
