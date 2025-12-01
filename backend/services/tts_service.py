"""
语音合成服务模块
使用MOSS-TTSD模型进行双人对话语音合成
"""

import os
import httpx
import json
import base64
from typing import List, Optional, Dict, Any, Tuple

from ..config import config
from ..utils.helpers import (
    generate_unique_id,
    generate_timestamp_filename,
    ensure_directory,
    parse_dialogue_script,
    is_valid_audio_file
)


class TTSService:
    """
    语音合成服务类
    
    调用fnlp/MOSS-TTSD-v0.5模型进行双人对话语音合成，
    支持预设语音和声音克隆两种模式。
    """
    
    def __init__(self):
        """初始化TTS服务"""
        self.base_url = config.SILICONFLOW_BASE_URL
        self.api_key = config.SILICONFLOW_API_KEY
        self.model = config.TTS_MODEL
        
        # API端点
        self.speech_url = f"{self.base_url}/audio/speech"
        self.voices_url = f"{self.base_url}/audio/voice/list"
        self.upload_url = f"{self.base_url}/uploads/audio/voice"  # 上传参考音频
        self.delete_voice_url = f"{self.base_url}/audio/voice/deletions"
        
        # 输出目录
        self.output_dir = ensure_directory(
            os.path.join(config.OUTPUT_DIR, "audio")
        )
        
        # HTTP客户端配置
        self.timeout = httpx.Timeout(300.0)  # 5分钟超时(长音频生成需要时间)
        
        # 存储克隆语音的本地文件路径和参考文本
        # 格式: {voice_uri: {"audio_path": "...", "reference_text": "..."}}
        self.cloned_voices: Dict[str, Dict[str, str]] = {}
    
    async def get_preset_voices(self) -> List[Dict[str, Any]]:
        """
        获取预设语音列表
        
        根据SiliconFlow文档，系统预置了8种音色：
        男声: alex(沉稳), benjamin(低沉), charles(磁性), david(欢快)
        女声: anna(沉稳), bella(激情), claire(温柔), diana(欢快)
        
        Returns:
            List[Dict]: 预设语音列表
        """
        # 系统预置音色 - 直接返回硬编码列表
        preset_voices = [
            # 男声
            {
                "voice_id": "alex",
                "name": "Alex - 沉稳男声",
                "gender": "male",
                "language": "zh-cn",
                "preview_url": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-Alex.mp3"
            },
            {
                "voice_id": "benjamin",
                "name": "Benjamin - 低沉男声",
                "gender": "male",
                "language": "zh-cn",
                "preview_url": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-Benjamin.mp3"
            },
            {
                "voice_id": "charles",
                "name": "Charles - 磁性男声",
                "gender": "male",
                "language": "zh-cn",
                "preview_url": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-Charles.mp3"
            },
            {
                "voice_id": "david",
                "name": "David - 欢快男声",
                "gender": "male",
                "language": "zh-cn",
                "preview_url": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-David.mp3"
            },
            # 女声
            {
                "voice_id": "anna",
                "name": "Anna - 沉稳女声",
                "gender": "female",
                "language": "zh-cn",
                "preview_url": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-Anna.mp3"
            },
            {
                "voice_id": "bella",
                "name": "Bella - 激情女声",
                "gender": "female",
                "language": "zh-cn",
                "preview_url": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-Bella.mp3"
            },
            {
                "voice_id": "claire",
                "name": "Claire - 温柔女声",
                "gender": "female",
                "language": "zh-cn",
                "preview_url": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-Claire.mp3"
            },
            {
                "voice_id": "diana",
                "name": "Diana - 欢快女声",
                "gender": "female",
                "language": "zh-cn",
                "preview_url": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-Diana.mp3"
            }
        ]
        
        return preset_voices
    
    async def upload_reference_audio(
        self,
        audio_path: str,
        custom_name: Optional[str] = None,
        reference_text: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        上传参考音频用于声音克隆
        
        Args:
            audio_path: 音频文件路径(建议10秒左右)
            custom_name: 自定义语音名称
            reference_text: 参考音频的文字内容（可选）
        
        Returns:
            Dict包含:
                - voice_id: 上传后的语音ID(uri)
                - name: 语音名称
                - status: 上传状态
        """
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"音频文件不存在: {audio_path}")
        
        if not is_valid_audio_file(audio_path):
            raise ValueError(f"不支持的音频格式: {audio_path}")
        
        headers = {
            "Authorization": f"Bearer {self.api_key}"
        }
        
        # 准备文件名
        if custom_name is None:
            custom_name = f"voice_{generate_unique_id()}"
        
        # 默认参考文本
        if reference_text is None:
            reference_text = "他又躺在那里，眼睛闭着，仍然沉浸在梦境的气氛里。那是个庞杂而亮堂的梦"
        
        print(f"上传音频到TTS服务: {audio_path}")
        print(f"自定义名称: {custom_name}")
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                # 读取音频文件
                with open(audio_path, "rb") as f:
                    files = {
                        "file": (os.path.basename(audio_path), f, "audio/mpeg")
                    }
                    data = {
                        "model": self.model,
                        "customName": custom_name,
                        "text": reference_text  # 参考音频的文字内容
                    }
                    
                    response = await client.post(
                        self.upload_url,
                        headers=headers,
                        files=files,
                        data=data
                    )
                    
                    print(f"TTS上传响应状态: {response.status_code}")
                    
                    if response.status_code != 200:
                        error_text = response.text
                        print(f"TTS上传错误: {error_text}")
                        raise RuntimeError(f"上传音频失败: {response.status_code} - {error_text}")
                
                result = response.json()
                voice_uri = result.get("uri", "")
                print(f"TTS上传成功: {result}")
                
                # 保存克隆语音的本地文件路径和参考文本，用于后续合成
                self.cloned_voices[voice_uri] = {
                    "audio_path": audio_path,
                    "reference_text": reference_text
                }
                print(f"已保存克隆语音信息: {voice_uri} -> {audio_path}")
                
                return {
                    "voice_id": voice_uri,
                    "name": custom_name,
                    "audio_path": audio_path,  # 返回本地路径供后续使用
                    "status": "success"
                }
                
            except httpx.HTTPStatusError as e:
                raise RuntimeError(f"上传音频失败: {e.response.status_code} - {e.response.text}")
            except httpx.RequestError as e:
                raise RuntimeError(f"网络请求错误: {str(e)}")
    
    async def delete_uploaded_voice(self, voice_id: str) -> bool:
        """
        删除已上传的参考音频
        
        Args:
            voice_id: 语音ID(uri)
        
        Returns:
            bool: 是否删除成功
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    self.delete_voice_url,
                    headers=headers,
                    json={"uri": voice_id}
                )
                response.raise_for_status()
                return True
                
            except Exception:
                return False
    
    async def synthesize_dialogue(
        self,
        script: str,
        voice_s1: str,
        voice_s2: str,
        output_path: Optional[str] = None,
        sample_rate: int = 24000
    ) -> Dict[str, Any]:
        """
        合成双人对话语音
        
        Args:
            script: 对话脚本，格式为 [S1]台词[S2]台词[S1]...
            voice_s1: 说话人S1的语音ID
            voice_s2: 说话人S2的语音ID
            output_path: 输出音频路径(可选，默认自动生成)
            sample_rate: 采样率(默认24000)
        
        Returns:
            Dict包含:
                - audio_path: 生成的音频文件路径
                - duration: 音频时长(秒)
                - script: 原始脚本
        """
        # 生成输出路径
        if output_path is None:
            output_path = os.path.join(
                self.output_dir,
                generate_timestamp_filename("dialogue", "mp3")
            )
        
        # 确保输出目录存在
        ensure_directory(os.path.dirname(output_path))
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        # 系统预置音色的参考音频URL
        voice_urls = {
            "alex": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-Alex.mp3",
            "benjamin": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-Benjamin.mp3",
            "charles": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-Charles.mp3",
            "david": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-David.mp3",
            "anna": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-Anna.mp3",
            "bella": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-Bella.mp3",
            "claire": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-Claire.mp3",
            "diana": "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/voice_template/fish_audio-Diana.mp3"
        }
        
        # 默认参考文本（用于动态语音克隆）
        default_reference_text = "他又躺在那里，眼睛闭着，仍然沉浸在梦境的气氛里。那是个庞杂而亮堂的梦"
        
        # 判断是否使用克隆语音（以 speech: 开头的是用户上传的克隆语音）
        is_cloned_s1 = voice_s1.startswith("speech:")
        is_cloned_s2 = voice_s2.startswith("speech:")
        
        print(f"TTS请求: 模型={self.model}")
        print(f"  S1={voice_s1} (克隆={is_cloned_s1})")
        print(f"  S2={voice_s2} (克隆={is_cloned_s2})")
        print(f"  脚本长度: {len(script)} 字符")
        
        # 辅助函数：将音频文件转换为base64
        def audio_to_base64(audio_path: str) -> str:
            """将音频文件转换为base64编码的data URI"""
            with open(audio_path, "rb") as f:
                audio_data = f.read()
            base64_data = base64.b64encode(audio_data).decode("utf-8")
            # 根据文件扩展名确定MIME类型
            ext = os.path.splitext(audio_path)[1].lower()
            mime_types = {
                ".mp3": "audio/mpeg",
                ".wav": "audio/wav",
                ".m4a": "audio/mp4",
                ".ogg": "audio/ogg"
            }
            mime_type = mime_types.get(ext, "audio/mpeg")
            return f"data:{mime_type};base64,{base64_data}"
        
        # 获取音频源和参考文本
        def get_audio_source(voice_id: str, default_voice: str):
            """
            获取语音的音频源（URL或base64）和参考文本
            返回: (audio_source, reference_text)
            """
            if voice_id.startswith("speech:"):
                # 克隆语音：使用保存的本地文件转换为base64
                if voice_id in self.cloned_voices:
                    cloned_info = self.cloned_voices[voice_id]
                    audio_path = cloned_info.get("audio_path")
                    ref_text = cloned_info.get("reference_text", default_reference_text)
                    
                    if audio_path and os.path.exists(audio_path):
                        print(f"  使用克隆语音(base64): {audio_path}")
                        return audio_to_base64(audio_path), ref_text
                    else:
                        print(f"  警告: 克隆语音文件不存在，使用预设: {default_voice}")
                        return voice_urls.get(default_voice), default_reference_text
                else:
                    print(f"  警告: 未找到克隆语音信息，使用预设: {default_voice}")
                    return voice_urls.get(default_voice), default_reference_text
            else:
                # 预设语音，返回URL
                return voice_urls.get(voice_id.lower(), voice_urls.get(default_voice)), default_reference_text
        
        audio_s1, text_s1 = get_audio_source(voice_s1, "bella")
        audio_s2, text_s2 = get_audio_source(voice_s2, "charles")
        
        # 构建 references 数组
        references = [
            {
                "audio": audio_s1,
                "text": text_s1
            },
            {
                "audio": audio_s2,
                "text": text_s2
            }
        ]
        
        payload = {
            "model": self.model,
            "input": script,
            "references": references,
            "max_tokens": 4096,
            "response_format": "mp3",
            "speed": 1,
            "gain": 0
        }
        
        # 打印音频源信息（截断显示）
        audio_s1_display = audio_s1[:60] + "..." if len(audio_s1) > 60 else audio_s1
        audio_s2_display = audio_s2[:60] + "..." if len(audio_s2) > 60 else audio_s2
        print(f"  Audio S1: {audio_s1_display}")
        print(f"  Audio S2: {audio_s2_display}")
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    self.speech_url,
                    headers=headers,
                    json=payload
                )
                
                if response.status_code != 200:
                    error_text = response.text
                    print(f"TTS API错误: {response.status_code} - {error_text}")
                    raise RuntimeError(f"语音合成失败: {response.status_code} - {error_text}")
                
                # 保存音频文件
                with open(output_path, "wb") as f:
                    f.write(response.content)
                
                print(f"音频已保存: {output_path}")
                
                # 获取音频时长
                duration = await self._get_audio_duration(output_path)
                
                return {
                    "audio_path": output_path,
                    "duration": duration,
                    "script": script
                }
                
            except httpx.HTTPStatusError as e:
                raise RuntimeError(f"语音合成失败: {e.response.status_code} - {e.response.text}")
            except httpx.RequestError as e:
                raise RuntimeError(f"网络请求错误: {str(e)}")
    
    async def synthesize_pages(
        self,
        page_scripts: List[Dict],
        voice_s1: str,
        voice_s2: str
    ) -> List[Dict[str, Any]]:
        """
        按页合成语音(每页单独生成音频)
        
        这种方式便于实现PPT翻页与语音同步
        
        Args:
            page_scripts: 页面脚本列表，每个元素包含 page_num 和 script
            voice_s1: S1语音ID
            voice_s2: S2语音ID
        
        Returns:
            List[Dict]: 每页的音频信息列表
        """
        results = []
        
        for page_data in page_scripts:
            page_num = page_data["page_num"]
            script = page_data["script"]
            
            # 生成输出路径
            output_path = os.path.join(
                self.output_dir,
                f"page_{page_num:03d}_{generate_unique_id()}.mp3"
            )
            
            try:
                # 合成当前页的语音
                result = await self.synthesize_dialogue(
                    script=script,
                    voice_s1=voice_s1,
                    voice_s2=voice_s2,
                    output_path=output_path
                )
                
                result["page_num"] = page_num
                result["status"] = "success"
                results.append(result)
                
            except Exception as e:
                results.append({
                    "page_num": page_num,
                    "status": "error",
                    "error": str(e),
                    "script": script
                })
        
        return results
    
    async def _get_audio_duration(self, audio_path: str) -> float:
        """
        获取音频文件时长
        
        Args:
            audio_path: 音频文件路径
        
        Returns:
            float: 音频时长(秒)
        """
        try:
            # 尝试使用moviepy获取时长
            try:
                from moviepy import AudioFileClip
            except ImportError:
                from moviepy.editor import AudioFileClip
            
            with AudioFileClip(audio_path) as audio:
                return audio.duration
        except Exception:
            # 如果moviepy失败，尝试使用mutagen
            try:
                from mutagen.mp3 import MP3
                audio = MP3(audio_path)
                return audio.info.length
            except Exception:
                # 无法获取时长，返回估算值
                # 基于文件大小估算(MP3约128kbps)
                file_size = os.path.getsize(audio_path)
                return file_size / (128 * 1024 / 8)  # 128kbps
    
    async def clone_voices(
        self,
        audio_s1_path: str,
        audio_s2_path: str,
        name_s1: str = "主持人",
        name_s2: str = "嘉宾"
    ) -> Tuple[str, str]:
        """
        上传两段参考音频进行声音克隆
        
        Args:
            audio_s1_path: S1(主持人)的参考音频路径
            audio_s2_path: S2(嘉宾)的参考音频路径
            name_s1: S1语音名称
            name_s2: S2语音名称
        
        Returns:
            Tuple[str, str]: (S1语音ID, S2语音ID)
        """
        # 上传S1的参考音频
        result_s1 = await self.upload_reference_audio(
            audio_path=audio_s1_path,
            custom_name=f"{name_s1}_{generate_unique_id()}"
        )
        
        # 上传S2的参考音频
        result_s2 = await self.upload_reference_audio(
            audio_path=audio_s2_path,
            custom_name=f"{name_s2}_{generate_unique_id()}"
        )
        
        return result_s1["voice_id"], result_s2["voice_id"]
    
    def get_recommended_voices(self) -> Dict[str, str]:
        """
        获取推荐的预设语音组合
        
        Returns:
            Dict: 推荐的语音组合
        """
        # 这些是常用的预设语音ID示例
        # 实际使用时需要从get_preset_voices获取真实ID
        return {
            "professional": {
                "s1": "male_professional",
                "s2": "female_professional",
                "description": "专业商务风格"
            },
            "casual": {
                "s1": "male_casual",
                "s2": "female_casual",
                "description": "轻松日常风格"
            },
            "energetic": {
                "s1": "male_energetic",
                "s2": "female_energetic",
                "description": "活力充沛风格"
            }
        }

