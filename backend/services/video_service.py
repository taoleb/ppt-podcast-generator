"""
视频生成服务模块
将PPT图片和语音合成为带自动翻页的视频
"""

import os
from typing import List, Dict, Any, Optional, Callable
try:
    # MoviePy 2.x
    from moviepy import (
        ImageClip,
        AudioFileClip,
        concatenate_videoclips,
        concatenate_audioclips,
        CompositeVideoClip,
        CompositeAudioClip
    )
except ImportError:
    # MoviePy 1.x (fallback)
    from moviepy.editor import (
        ImageClip,
        AudioFileClip,
        concatenate_videoclips,
        concatenate_audioclips,
        CompositeVideoClip,
        CompositeAudioClip
    )
from PIL import Image
import numpy as np

from ..config import config
from ..utils.helpers import (
    generate_timestamp_filename,
    ensure_directory
)


class VideoService:
    """
    视频生成服务类
    
    负责将PPT图片序列和对话音频合成为
    带自动翻页效果的播客视频。
    """
    
    def __init__(self):
        """初始化视频服务"""
        # 输出目录
        self.output_dir = ensure_directory(
            os.path.join(config.OUTPUT_DIR, "videos")
        )
        
        # 视频配置
        self.fps = config.VIDEO_FPS
        self.resolution = config.VIDEO_RESOLUTION
        self.video_codec = config.VIDEO_CODEC
        self.audio_codec = config.AUDIO_CODEC
    
    async def generate_video(
        self,
        slide_images: List[str],
        audio_files: List[Dict[str, Any]],
        output_path: Optional[str] = None,
        transition_duration: float = 0.5,
        progress_callback: Optional[Callable[[int, int, str], None]] = None
    ) -> Dict[str, Any]:
        """
        生成PPT播客视频
        
        Args:
            slide_images: PPT图片路径列表(按页码顺序)
            audio_files: 音频文件信息列表，每个元素包含:
                - page_num: 页码
                - audio_path: 音频文件路径
                - duration: 音频时长(秒)
            output_path: 输出视频路径(可选)
            transition_duration: 翻页过渡时长(秒)
            progress_callback: 进度回调函数(current, total, message)
        
        Returns:
            Dict包含:
                - video_path: 生成的视频路径
                - duration: 视频总时长
                - resolution: 视频分辨率
        """
        # 生成输出路径
        if output_path is None:
            output_path = os.path.join(
                self.output_dir,
                generate_timestamp_filename("podcast_video", "mp4")
            )
        
        ensure_directory(os.path.dirname(output_path))
        
        # 报告进度
        if progress_callback:
            progress_callback(0, 100, "开始生成视频...")
        
        # 创建视频片段列表
        video_clips = []
        audio_clips = []
        
        total_pages = len(slide_images)
        
        for i, image_path in enumerate(slide_images):
            page_num = i + 1
            
            # 查找对应的音频
            audio_info = self._find_audio_for_page(audio_files, page_num)
            
            if audio_info and audio_info.get("audio_path"):
                # 有对应音频，使用音频时长
                audio_path = audio_info["audio_path"]
                audio_clip = AudioFileClip(audio_path)
                duration = audio_clip.duration
                audio_clips.append(audio_clip)
            else:
                # 没有音频，使用默认时长(5秒)
                duration = 5.0
                audio_clip = None
            
            # 创建图片视频片段
            image_clip = self._create_image_clip(
                image_path=image_path,
                duration=duration,
                add_transition=(i < total_pages - 1),
                transition_duration=transition_duration
            )
            
            video_clips.append(image_clip)
            
            # 报告进度
            if progress_callback:
                progress = int((i + 1) / total_pages * 50)
                progress_callback(progress, 100, f"处理第 {page_num}/{total_pages} 页...")
        
        # 报告进度
        if progress_callback:
            progress_callback(50, 100, "合并视频片段...")
        
        # 合并视频片段
        final_video = concatenate_videoclips(video_clips, method="compose")
        
        # 合并音频
        if audio_clips:
            final_audio = concatenate_audioclips(audio_clips)
            # MoviePy 2.x 使用 with_audio，1.x 使用 set_audio
            try:
                final_video = final_video.with_audio(final_audio)
            except AttributeError:
                final_video = final_video.set_audio(final_audio)
        
        # 报告进度
        if progress_callback:
            progress_callback(70, 100, "导出视频文件...")
        
        print(f"开始导出视频到: {output_path}")
        print(f"视频时长: {final_video.duration:.2f}秒, 分辨率: {self.resolution}, FPS: {self.fps}")
        
        # 导出视频 - 使用优化参数加速编码
        final_video.write_videofile(
            output_path,
            fps=self.fps,
            codec="libx264",  # 使用H.264编码
            audio_codec="aac",  # AAC音频编码
            threads=4,  # 使用多线程
            preset="ultrafast",  # 最快预设
            ffmpeg_params=[
                "-crf", "28",  # 降低质量换取速度 (18-28范围，28更快)
                "-tune", "stillimage",  # 针对静态图片优化
                "-movflags", "+faststart"  # 支持网页快速播放
            ],
            logger="bar"
        )
        
        print(f"视频导出完成: {output_path}")
        
        # 获取最终视频时长
        total_duration = final_video.duration
        
        # 清理资源
        final_video.close()
        for clip in video_clips:
            clip.close()
        for clip in audio_clips:
            clip.close()
        
        # 报告进度
        if progress_callback:
            progress_callback(100, 100, "视频生成完成!")
        
        return {
            "video_path": output_path,
            "duration": total_duration,
            "duration_formatted": self._format_duration(total_duration),
            "resolution": f"{self.resolution[0]}x{self.resolution[1]}",
            "fps": self.fps
        }
    
    def _create_image_clip(
        self,
        image_path: str,
        duration: float,
        add_transition: bool = False,
        transition_duration: float = 0.5
    ) -> ImageClip:
        """
        创建图片视频片段
        
        Args:
            image_path: 图片路径
            duration: 片段时长
            add_transition: 是否添加过渡效果
            transition_duration: 过渡时长
        
        Returns:
            ImageClip: 视频片段
        """
        # 加载并调整图片尺寸
        image = Image.open(image_path)
        
        # 确保图片是RGB模式
        if image.mode != "RGB":
            image = image.convert("RGB")
        
        # 调整尺寸
        image = self._resize_image_to_fit(image)
        
        # 转换为numpy数组
        image_array = np.array(image)
        
        # 创建图片片段 - MoviePy 2.x 使用 duration 参数
        try:
            # MoviePy 2.x 方式
            clip = ImageClip(image_array, duration=duration)
        except TypeError:
            # MoviePy 1.x 方式 (fallback)
            clip = ImageClip(image_array).set_duration(duration)
        
        # 添加淡入淡出效果
        if add_transition and transition_duration > 0:
            try:
                clip = clip.crossfadeout(transition_duration)
            except AttributeError:
                # MoviePy 2.x 可能使用不同的方法名
                pass
        
        return clip
    
    def _resize_image_to_fit(self, image: Image.Image) -> Image.Image:
        """
        调整图片尺寸以适应视频分辨率
        
        保持宽高比，使用黑色背景填充
        
        Args:
            image: PIL图片对象
        
        Returns:
            Image.Image: 调整后的图片
        """
        target_width, target_height = self.resolution
        
        # 计算缩放比例
        width_ratio = target_width / image.width
        height_ratio = target_height / image.height
        ratio = min(width_ratio, height_ratio)
        
        # 计算新尺寸
        new_width = int(image.width * ratio)
        new_height = int(image.height * ratio)
        
        # 缩放图片
        resized = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # 创建黑色背景
        background = Image.new("RGB", (target_width, target_height), (0, 0, 0))
        
        # 居中粘贴
        x = (target_width - new_width) // 2
        y = (target_height - new_height) // 2
        background.paste(resized, (x, y))
        
        return background
    
    def _find_audio_for_page(
        self,
        audio_files: List[Dict],
        page_num: int
    ) -> Optional[Dict]:
        """
        查找指定页码对应的音频信息
        
        Args:
            audio_files: 音频文件列表
            page_num: 页码
        
        Returns:
            Optional[Dict]: 音频信息，未找到返回None
        """
        for audio_info in audio_files:
            if audio_info.get("page_num") == page_num:
                return audio_info
        return None
    
    def _format_duration(self, seconds: float) -> str:
        """
        格式化时长
        
        Args:
            seconds: 秒数
        
        Returns:
            str: 格式化的时长字符串
        """
        minutes = int(seconds // 60)
        remaining_seconds = int(seconds % 60)
        
        if minutes >= 60:
            hours = minutes // 60
            minutes = minutes % 60
            return f"{hours}小时{minutes}分{remaining_seconds}秒"
        elif minutes > 0:
            return f"{minutes}分{remaining_seconds}秒"
        else:
            return f"{remaining_seconds}秒"
    
    async def generate_video_with_single_audio(
        self,
        slide_images: List[str],
        audio_path: str,
        page_durations: List[float],
        output_path: Optional[str] = None,
        progress_callback: Optional[Callable[[int, int, str], None]] = None
    ) -> Dict[str, Any]:
        """
        使用单个完整音频文件生成视频
        
        当所有页面的对话合成为一个音频文件时使用此方法
        
        Args:
            slide_images: PPT图片路径列表
            audio_path: 完整的音频文件路径
            page_durations: 每页的时长列表(秒)
            output_path: 输出视频路径
            progress_callback: 进度回调
        
        Returns:
            Dict: 视频信息
        """
        if output_path is None:
            output_path = os.path.join(
                self.output_dir,
                generate_timestamp_filename("podcast_video", "mp4")
            )
        
        ensure_directory(os.path.dirname(output_path))
        
        if progress_callback:
            progress_callback(0, 100, "开始生成视频...")
        
        # 加载音频
        audio_clip = AudioFileClip(audio_path)
        
        # 如果没有提供每页时长，则平均分配
        if not page_durations or len(page_durations) != len(slide_images):
            avg_duration = audio_clip.duration / len(slide_images)
            page_durations = [avg_duration] * len(slide_images)
        
        # 创建视频片段
        video_clips = []
        current_time = 0
        
        for i, (image_path, duration) in enumerate(zip(slide_images, page_durations)):
            # 创建图片片段
            clip = self._create_image_clip(
                image_path=image_path,
                duration=duration,
                add_transition=(i < len(slide_images) - 1),
                transition_duration=0.3
            )
            
            video_clips.append(clip)
            current_time += duration
            
            if progress_callback:
                progress = int((i + 1) / len(slide_images) * 50)
                progress_callback(progress, 100, f"处理第 {i+1}/{len(slide_images)} 页...")
        
        if progress_callback:
            progress_callback(50, 100, "合并视频...")
        
        # 合并视频
        final_video = concatenate_videoclips(video_clips, method="compose")
        
        # 如果视频时长与音频不匹配，调整音频
        if abs(final_video.duration - audio_clip.duration) > 0.5:
            # 使用音频的实际时长，调整最后一个片段
            time_diff = audio_clip.duration - final_video.duration
            if time_diff > 0:
                # 音频更长，延长最后一个片段
                video_clips[-1] = video_clips[-1].set_duration(
                    video_clips[-1].duration + time_diff
                )
                final_video = concatenate_videoclips(video_clips, method="compose")
        
        # 设置音频
        final_video = final_video.set_audio(audio_clip)
        
        if progress_callback:
            progress_callback(70, 100, "导出视频...")
        
        # 导出
        final_video.write_videofile(
            output_path,
            fps=self.fps,
            codec=self.video_codec,
            audio_codec=self.audio_codec,
            threads=4,
            preset="medium",
            logger=None
        )
        
        total_duration = final_video.duration
        
        # 清理
        final_video.close()
        audio_clip.close()
        for clip in video_clips:
            clip.close()
        
        if progress_callback:
            progress_callback(100, 100, "完成!")
        
        return {
            "video_path": output_path,
            "duration": total_duration,
            "duration_formatted": self._format_duration(total_duration),
            "resolution": f"{self.resolution[0]}x{self.resolution[1]}",
            "fps": self.fps
        }
    
    async def add_subtitles(
        self,
        video_path: str,
        subtitles: List[Dict[str, Any]],
        output_path: Optional[str] = None,
        font_size: int = 36,
        font_color: str = "white",
        bg_color: str = "black"
    ) -> str:
        """
        为视频添加字幕(可选功能)
        
        Args:
            video_path: 视频文件路径
            subtitles: 字幕列表，每个元素包含:
                - start: 开始时间(秒)
                - end: 结束时间(秒)
                - text: 字幕文本
                - speaker: 说话人(S1/S2)
            output_path: 输出路径
            font_size: 字体大小
            font_color: 字体颜色
            bg_color: 背景颜色
        
        Returns:
            str: 输出视频路径
        """
        try:
            # MoviePy 2.x
            from moviepy import VideoFileClip, TextClip
        except ImportError:
            # MoviePy 1.x
            from moviepy.editor import VideoFileClip, TextClip
        
        if output_path is None:
            base, ext = os.path.splitext(video_path)
            output_path = f"{base}_subtitled{ext}"
        
        # 加载视频
        video = VideoFileClip(video_path)
        
        # 创建字幕片段
        subtitle_clips = []
        
        for sub in subtitles:
            # 根据说话人设置不同颜色
            color = "cyan" if sub.get("speaker") == "S1" else "yellow"
            
            txt_clip = TextClip(
                sub["text"],
                fontsize=font_size,
                color=color,
                bg_color=bg_color,
                method="caption",
                size=(self.resolution[0] - 100, None)
            )
            
            txt_clip = txt_clip.set_position(("center", "bottom"))
            txt_clip = txt_clip.set_start(sub["start"])
            txt_clip = txt_clip.set_duration(sub["end"] - sub["start"])
            
            subtitle_clips.append(txt_clip)
        
        # 合成视频
        final_video = CompositeVideoClip([video] + subtitle_clips)
        
        # 导出
        final_video.write_videofile(
            output_path,
            fps=self.fps,
            codec=self.video_codec,
            audio_codec=self.audio_codec,
            threads=4,
            logger=None
        )
        
        # 清理
        final_video.close()
        video.close()
        
        return output_path
    
    def estimate_video_size(
        self,
        duration_seconds: float,
        resolution: tuple = None
    ) -> str:
        """
        估算视频文件大小
        
        Args:
            duration_seconds: 视频时长(秒)
            resolution: 分辨率(可选)
        
        Returns:
            str: 估算的文件大小
        """
        if resolution is None:
            resolution = self.resolution
        
        # 估算比特率(基于分辨率)
        pixels = resolution[0] * resolution[1]
        
        if pixels >= 1920 * 1080:
            video_bitrate = 8000  # kbps for 1080p
        elif pixels >= 1280 * 720:
            video_bitrate = 5000  # kbps for 720p
        else:
            video_bitrate = 2500  # kbps for lower
        
        audio_bitrate = 192  # kbps
        
        total_bitrate = video_bitrate + audio_bitrate
        size_kb = (total_bitrate * duration_seconds) / 8
        size_mb = size_kb / 1024
        
        if size_mb >= 1024:
            return f"{size_mb / 1024:.1f} GB"
        else:
            return f"{size_mb:.1f} MB"

