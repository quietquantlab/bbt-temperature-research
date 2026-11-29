#!/usr/bin/env python3
"""BBT Video Automated Builder (Command-Line Generator)

Generates 1080p video from slides and voiceover text without CapCut.
Uses Microsoft Edge Neural TTS (edge-tts) for studio-grade human voices,
with fallback to macOS native `say`.
Stitches images and audio into a final MP4 using ffmpeg.

Usage:
    python3 build_video.py --lang zh
    python3 build_video.py --lang en
    python3 build_video.py --lang zh --voice zh-CN-XiaoxiaoNeural
"""

import argparse
import asyncio
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

# Paths configuration
BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent.parent

CONFIG = {
    "zh": {
        "text_file": BASE_DIR / "slices-2" / "v2" / "20261128-口播版_zh-v2.txt",
        "slides_dir": BASE_DIR / "slices_zh",
        "slide_prefix": "slides_zh",
        "output_file": BASE_DIR / "bbt_video_zh.mp4",
        "default_voice": "zh-CN-YunxiNeural",  # 影视科普解说金牌男声
        "fallback_voice": "Tingting",
    },
    "en": {
        "text_file": BASE_DIR / "slices-2" / "v2" / "20261128-voiceover_en-v2.txt",
        "slides_dir": BASE_DIR / "slices_en",
        "slide_prefix": "slides_en",
        "output_file": BASE_DIR / "bbt_video_en.mp4",
        "default_voice": "en-US-GuyNeural",  # 科技纪录片自然男声
        "fallback_voice": "Daniel",
    },
}

TEMP_DIR = BASE_DIR / "build_tmp"


def check_dependencies():
    """Verify ffmpeg and ffprobe are available."""
    for tool in ["ffmpeg", "ffprobe"]:
        if not shutil.which(tool):
            print(f"❌ 错误: 未找到 {tool}。请通过 'brew install ffmpeg' 安装。")
            sys.exit(1)


def read_voiceover_paragraphs(text_path: Path) -> list[str]:
    """Read 12 paragraphs from voiceover text file."""
    if not text_path.exists():
        print(f"❌ 错误: 未找到文案文件 {text_path}")
        sys.exit(1)
    with open(text_path, "r", encoding="utf-8") as f:
        content = f.read()
    paras = [p.strip() for p in content.split("\n\n") if p.strip() and not p.strip().startswith("#")]
    return paras


async def synthesize_edge_tts(text: str, voice: str, out_path: Path):
    """Synthesize audio using edge-tts."""
    import edge_tts
    comm = edge_tts.Communicate(text, voice)
    await comm.save(str(out_path))


def synthesize_macos_say(text: str, voice: str, out_path: Path):
    """Fallback: synthesize audio using macOS say command."""
    aiff_path = out_path.with_suffix(".aiff")
    subprocess.run(["say", "-v", voice, "-o", str(aiff_path), text], check=True)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(aiff_path), "-c:a", "libmp3lame", "-q:a", "2", str(out_path)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )
    if aiff_path.exists():
        aiff_path.unlink()


def synthesize_audio(text: str, voice: str, fallback_voice: str, out_path: Path):
    """Generate audio, trying edge-tts first with fallback to say."""
    has_edge = False
    try:
        import edge_tts
        has_edge = True
    except ImportError:
        pass

    if has_edge:
        try:
            asyncio.run(synthesize_edge_tts(text, voice, out_path))
            return "edge-tts"
        except Exception as e:
            print(f"    ⚠️ edge-tts 调用失败 ({e})，切换为 macOS 本地引擎...")

    synthesize_macos_say(text, fallback_voice, out_path)
    return "macos-say"


def get_audio_duration(audio_path: Path) -> float:
    """Get precise audio duration using ffprobe."""
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(res.stdout.strip())


def build_scene_clip(image_path: Path, audio_path: Path, out_path: Path, pad_seconds: float = 0.4):
    """Stitch a single image and audio into a 1080p mp4 clip."""
    audio_dur = get_audio_duration(audio_path)
    total_dur = audio_dur + pad_seconds

    # -loop 1 image with audio, padded to match duration
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(image_path),
        "-i", str(audio_path),
        "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
        "-c:v", "libx264", "-tune", "stillimage", "-preset", "medium", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        "-af", f"apad=pad_dur={pad_seconds:.2f}",
        "-t", f"{total_dur:.3f}",
        "-r", "30",
        str(out_path)
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)


def concat_clips(clip_paths: list[Path], final_output: Path):
    """Concatenate all scene clips into the final video."""
    list_file = TEMP_DIR / "concat_list.txt"
    with open(list_file, "w", encoding="utf-8") as f:
        for p in clip_paths:
            f.write(f"file '{p.resolve()}'\n")

    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(list_file),
        "-c", "copy",
        str(final_output)
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)


def main():
    parser = argparse.ArgumentParser(description="BBT Automated Video Generator")
    parser.add_argument("--lang", choices=["zh", "en"], default="zh", help="Language choice (zh/en)")
    parser.add_argument("--voice", type=str, default=None, help="TTS Voice (e.g. zh-CN-YunxiNeural)")
    args = parser.parse_args()

    check_dependencies()
    cfg = CONFIG[args.lang]
    voice = args.voice or cfg["default_voice"]
    fallback = cfg["fallback_voice"]

    print(f"\n==========================================")
    print(f"🎬 BBT 视频自动化构建启动 [{args.lang.upper()}]")
    print(f"🎤 语音音色: {voice} (回退: {fallback})")
    print(f"📄 口播文案: {cfg['text_file'].name}")
    print(f"🖼️ 幻灯图片: {cfg['slides_dir'].name}/")
    print(f"🎯 输出目标: {cfg['output_file'].name}")
    print(f"==========================================\n")

    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    paragraphs = read_voiceover_paragraphs(cfg["text_file"])

    if len(paragraphs) != 12:
        print(f"⚠️ 警告: 读取到 {len(paragraphs)} 段文本，预期为 12 段。")

    clip_paths = []

    for i, para in enumerate(paragraphs, 1):
        slide_img = cfg["slides_dir"] / f"{cfg['slide_prefix']}.{i:03d}.png"
        if not slide_img.exists():
            print(f"❌ 缺少幻灯片图片: {slide_img}")
            sys.exit(1)

        audio_file = TEMP_DIR / f"{args.lang}_audio_{i:02d}.mp3"
        clip_file = TEMP_DIR / f"{args.lang}_clip_{i:02d}.mp4"

        print(f"[{i:02d}/12] 生成场景 {i:02d}...")
        print(f"      文本摘要: {para[:35]}...")

        # 1. 生成音频
        engine_used = synthesize_audio(para, voice, fallback, audio_file)
        dur = get_audio_duration(audio_file)
        print(f"      音频时长: {dur:.1f}s ({engine_used})")

        # 2. 合成单场视频切片
        build_scene_clip(slide_img, audio_file, clip_file, pad_seconds=0.4)
        clip_paths.append(clip_file)

    # 3. 串联成片
    print(f"\n🎞️ 正在拼接 12 个场景成片...")
    concat_clips(clip_paths, cfg["output_file"])

    total_dur = sum(get_audio_duration(TEMP_DIR / f"{args.lang}_audio_{i:02d}.mp3") + 0.4 for i in range(1, len(paragraphs) + 1))
    mins, secs = divmod(int(total_dur), 60)

    print(f"\n✅ 渲染完成！")
    print(f"📁 视频路径: {cfg['output_file']}")
    print(f"⏱️ 总时长: {mins:02d}:{secs:02d} ({total_dur:.1f} 秒)")
    print(f"📺 分辨率: 1920x1080 (30 fps, AAC 192k)\n")


if __name__ == "__main__":
    main()
