"""
配置管理模块
管理API密钥、模型配置等应用配置项
"""

import os
from dotenv import load_dotenv

# 加载.env文件中的环境变量
load_dotenv()


class Config:
    """应用配置类"""
    
    # ==================== API配置 ====================
    # SiliconFlow API基础URL
    SILICONFLOW_BASE_URL: str = "https://api.siliconflow.cn/v1"
    
    # SiliconFlow API密钥 (从环境变量读取，如果没有则使用默认值)
    SILICONFLOW_API_KEY: str = os.getenv(
        "SILICONFLOW_API_KEY", 
        "sk-zbvommqrfotuaztggipjfvqhlwbjyikbjojwrlpfiizaenhc"
    )
    
    # ==================== 模型配置 ====================
    # 视觉语言模型 - 用于生成对话脚本
    VL_MODEL: str = "Qwen/Qwen2.5-VL-32B-Instruct"
    
    # 语音合成模型 - 用于双人对话语音生成
    TTS_MODEL: str = "fnlp/MOSS-TTSD-v0.5"
    
    # ==================== 文件路径配置 ====================
    # 上传文件存储目录
    UPLOAD_DIR: str = os.path.join(os.path.dirname(os.path.dirname(__file__)), "uploads")
    
    # 输出文件存储目录
    OUTPUT_DIR: str = os.path.join(os.path.dirname(os.path.dirname(__file__)), "outputs")
    
    # ==================== 视频配置 ====================
    # 视频帧率 (PPT视频不需要高帧率，1fps足够)
    VIDEO_FPS: int = 1
    
    # 视频分辨率 (宽, 高) - 使用720p加速编码
    VIDEO_RESOLUTION: tuple = (1280, 720)
    
    # 视频编码格式
    VIDEO_CODEC: str = "libx264"
    
    # 音频编码格式
    AUDIO_CODEC: str = "aac"
    
    # ==================== PPT处理配置 ====================
    # PPT转图片的DPI (越高越清晰，但处理越慢)
    PPT_DPI: int = 150
    
    # ==================== 对话脚本配置 ====================
    # 主持人角色标记
    SPEAKER_1_TAG: str = "[S1]"
    
    # 嘉宾角色标记
    SPEAKER_2_TAG: str = "[S2]"
    
    @classmethod
    def ensure_directories(cls):
        """确保必要的目录存在"""
        os.makedirs(cls.UPLOAD_DIR, exist_ok=True)
        os.makedirs(cls.OUTPUT_DIR, exist_ok=True)


# 创建全局配置实例
config = Config()

# 确保目录存在
config.ensure_directories()

