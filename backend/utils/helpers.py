"""
辅助工具函数模块
提供文件处理、编码转换等通用功能
"""

import os
import base64
import uuid
import re
from typing import List, Tuple, Optional
from datetime import datetime


def generate_unique_id() -> str:
    """
    生成唯一ID
    
    Returns:
        str: 基于UUID的唯一标识符
    """
    return str(uuid.uuid4())[:8]


def generate_timestamp_filename(prefix: str, extension: str) -> str:
    """
    生成带时间戳的文件名
    
    Args:
        prefix: 文件名前缀
        extension: 文件扩展名(不含点号)
    
    Returns:
        str: 格式为 prefix_YYYYMMDD_HHMMSS_uuid.extension 的文件名
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = generate_unique_id()
    return f"{prefix}_{timestamp}_{unique_id}.{extension}"


def image_to_base64(image_path: str) -> str:
    """
    将图片文件转换为Base64编码字符串
    
    Args:
        image_path: 图片文件路径
    
    Returns:
        str: Base64编码的图片数据(包含data URI前缀)
    
    Raises:
        FileNotFoundError: 图片文件不存在
    """
    if not os.path.exists(image_path):
        raise FileNotFoundError(f"图片文件不存在: {image_path}")
    
    # 根据文件扩展名确定MIME类型
    ext = os.path.splitext(image_path)[1].lower()
    mime_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
        ".bmp": "image/bmp"
    }
    mime_type = mime_types.get(ext, "image/png")
    
    # 读取文件并编码
    with open(image_path, "rb") as f:
        image_data = f.read()
    
    base64_data = base64.b64encode(image_data).decode("utf-8")
    return f"data:{mime_type};base64,{base64_data}"


def base64_to_image(base64_string: str, output_path: str) -> str:
    """
    将Base64编码字符串保存为图片文件
    
    Args:
        base64_string: Base64编码的图片数据
        output_path: 输出文件路径
    
    Returns:
        str: 保存的文件路径
    """
    # 移除data URI前缀(如果存在)
    if "," in base64_string:
        base64_string = base64_string.split(",")[1]
    
    # 解码并保存
    image_data = base64.b64decode(base64_string)
    with open(output_path, "wb") as f:
        f.write(image_data)
    
    return output_path


def parse_dialogue_script(script: str) -> List[Tuple[str, str]]:
    """
    解析双人对话脚本，提取每段对话及其说话人
    
    Args:
        script: 格式为 [S1]台词1[S2]台词2[S1]台词3... 的脚本文本
    
    Returns:
        List[Tuple[str, str]]: 列表，每个元素为 (说话人标记, 台词内容)
    
    Example:
        >>> parse_dialogue_script("[S1]你好[S2]你好啊[S1]今天天气真好")
        [("S1", "你好"), ("S2", "你好啊"), ("S1", "今天天气真好")]
    """
    # 使用正则表达式匹配 [S1] 或 [S2] 标记及其后续内容
    pattern = r'\[(S[12])\]([^\[]*)'
    matches = re.findall(pattern, script)
    
    # 清理每段台词的空白字符
    result = [(speaker, text.strip()) for speaker, text in matches if text.strip()]
    
    return result


def format_dialogue_script(dialogues: List[Tuple[str, str]]) -> str:
    """
    将对话列表格式化为标准脚本格式
    
    Args:
        dialogues: 对话列表，每个元素为 (说话人标记, 台词内容)
    
    Returns:
        str: 格式化的脚本文本
    """
    return "".join(f"[{speaker}]{text}" for speaker, text in dialogues)


def get_file_extension(filename: str) -> str:
    """
    获取文件扩展名(小写，不含点号)
    
    Args:
        filename: 文件名或文件路径
    
    Returns:
        str: 小写的文件扩展名
    """
    return os.path.splitext(filename)[1].lower().lstrip(".")


def is_valid_ppt_file(filename: str) -> bool:
    """
    检查文件是否为有效的PPT文件
    
    Args:
        filename: 文件名
    
    Returns:
        bool: 是否为有效的PPT文件(.pptx或.pdf)
    """
    ext = get_file_extension(filename)
    return ext in ["pptx", "pdf"]


def is_valid_audio_file(filename: str) -> bool:
    """
    检查文件是否为有效的音频文件
    
    Args:
        filename: 文件名
    
    Returns:
        bool: 是否为有效的音频文件
    """
    ext = get_file_extension(filename)
    return ext in ["mp3", "wav", "m4a", "flac", "ogg", "aac", "opus", "pcm"]


def convert_audio_to_mp3(input_path: str, output_path: str = None) -> str:
    """
    将音频文件转换为MP3格式（用于TTS API）
    
    支持 m4a, flac, ogg, aac, wav 等格式转换为 mp3
    使用 MoviePy 自带的 FFmpeg 进行转换
    
    Args:
        input_path: 输入音频文件路径
        output_path: 输出MP3文件路径（可选，默认在同目录生成）
    
    Returns:
        str: 转换后的MP3文件路径
    """
    import subprocess
    
    # 检查是否已经是支持的格式
    ext = get_file_extension(input_path)
    supported_formats = ["mp3", "wav", "pcm", "opus"]
    
    if ext in supported_formats:
        return input_path  # 无需转换
    
    # 生成输出路径
    if output_path is None:
        base_name = os.path.splitext(input_path)[0]
        output_path = f"{base_name}.mp3"
    
    try:
        # 获取 MoviePy 自带的 FFmpeg 路径
        try:
            from moviepy.config import FFMPEG_BINARY
            ffmpeg_path = FFMPEG_BINARY
        except ImportError:
            # 尝试使用 imageio_ffmpeg
            import imageio_ffmpeg
            ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
        
        print(f"使用FFmpeg: {ffmpeg_path}")
        
        # 使用ffmpeg转换
        cmd = [
            ffmpeg_path, "-y",  # 覆盖输出文件
            "-i", input_path,  # 输入文件
            "-vn",  # 不处理视频
            "-acodec", "libmp3lame",  # MP3编码器
            "-ab", "192k",  # 比特率
            "-ar", "44100",  # 采样率
            output_path
        ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60  # 60秒超时
        )
        
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg转换失败: {result.stderr}")
        
        print(f"音频已转换: {input_path} -> {output_path}")
        return output_path
        
    except subprocess.TimeoutExpired:
        raise RuntimeError("音频转换超时")
    except Exception as e:
        raise RuntimeError(f"音频转换失败: {str(e)}")


def clean_text_for_tts(text: str) -> str:
    """
    清理文本以适合语音合成
    
    Args:
        text: 原始文本
    
    Returns:
        str: 清理后的文本
    """
    # 移除多余的空白字符
    text = re.sub(r'\s+', ' ', text)
    # 移除特殊字符(保留基本标点)
    text = re.sub(r'[^\w\s\u4e00-\u9fff，。！？、；：""''（）【】…—\.\,\!\?\;\:\"\'\(\)\[\]]', '', text)
    return text.strip()


def estimate_audio_duration(text: str, chars_per_second: float = 4.0) -> float:
    """
    估算文本朗读时长
    
    Args:
        text: 要朗读的文本
        chars_per_second: 每秒朗读的字符数(默认4个中文字/秒)
    
    Returns:
        float: 估算的朗读时长(秒)
    """
    # 计算有效字符数(排除标点和空格)
    effective_chars = len(re.sub(r'[\s\W]', '', text))
    return effective_chars / chars_per_second


def ensure_directory(path: str) -> str:
    """
    确保目录存在，如果不存在则创建
    
    Args:
        path: 目录路径
    
    Returns:
        str: 目录路径
    """
    os.makedirs(path, exist_ok=True)
    return path


def safe_filename(filename: str) -> str:
    """
    将文件名转换为安全的文件名(移除特殊字符)
    
    Args:
        filename: 原始文件名
    
    Returns:
        str: 安全的文件名
    """
    # 移除或替换不安全的字符
    unsafe_chars = r'[<>:"/\\|?*]'
    safe_name = re.sub(unsafe_chars, '_', filename)
    return safe_name

