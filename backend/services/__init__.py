"""
服务模块
包含PPT处理、脚本生成、语音合成、视频生成等核心服务
"""

from .ppt_service import PPTService
from .script_service import ScriptService
from .tts_service import TTSService
from .video_service import VideoService

__all__ = ["PPTService", "ScriptService", "TTSService", "VideoService"]

