"""
对话脚本生成服务模块
使用视觉语言模型(VL)生成双人对话播客脚本
"""

import httpx
import json
import base64
import io
from typing import List, Optional, Dict, Any
from PIL import Image

from ..config import config
from ..utils.helpers import image_to_base64, clean_text_for_tts


class ScriptService:
    """
    对话脚本生成服务类
    
    调用Qwen3-VL视觉语言模型，根据PPT图片内容
    生成适合播客形式的双人对话脚本。
    """
    
    def __init__(self):
        """初始化脚本生成服务"""
        self.api_url = f"{config.SILICONFLOW_BASE_URL}/chat/completions"
        self.api_key = config.SILICONFLOW_API_KEY
        self.model = config.VL_MODEL
        
        # HTTP客户端配置 - 视觉模型需要更长的处理时间
        self.timeout = httpx.Timeout(
            connect=30.0,    # 连接超时30秒
            read=300.0,      # 读取超时5分钟(VL模型推理较慢)
            write=60.0,      # 写入超时60秒
            pool=30.0        # 连接池超时30秒
        )
        
        # 角色设定
        self.host_name = "主持人"  # S1
        self.guest_name = "嘉宾"   # S2
    
    async def generate_dialogue_script(
        self,
        image_paths: List[str],
        topic: Optional[str] = None,
        style: str = "轻松自然",
        host_role: str = "主持人",
        guest_role: str = "专家嘉宾",
        additional_instructions: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        根据PPT图片生成完整的双人对话脚本
        
        Args:
            image_paths: PPT图片路径列表(按页码顺序)
            topic: 播客主题(可选，会自动从PPT内容推断)
            style: 对话风格(如"轻松自然"、"专业严谨"等)
            host_role: 主持人角色设定
            guest_role: 嘉宾角色设定
            additional_instructions: 额外的生成指令
        
        Returns:
            Dict包含:
                - full_script: 完整的对话脚本
                - page_scripts: 每页的对话脚本列表
                - metadata: 元数据(页数、预估时长等)
        """
        page_scripts = []
        
        # 逐页生成对话脚本
        for i, image_path in enumerate(image_paths):
            page_num = i + 1
            total_pages = len(image_paths)
            
            # 确定页面位置(用于生成合适的过渡语)
            is_first_page = (page_num == 1)
            is_last_page = (page_num == total_pages)
            
            # 生成当前页的对话脚本
            script = await self._generate_page_script(
                image_path=image_path,
                page_num=page_num,
                total_pages=total_pages,
                is_first_page=is_first_page,
                is_last_page=is_last_page,
                topic=topic,
                style=style,
                host_role=host_role,
                guest_role=guest_role,
                previous_content=page_scripts[-1] if page_scripts else None,
                additional_instructions=additional_instructions
            )
            
            page_scripts.append({
                "page_num": page_num,
                "script": script,
                "image_path": image_path
            })
        
        # 合并为完整脚本
        full_script = self._merge_scripts(page_scripts)
        
        # 计算预估时长(按每秒4个字估算)
        total_chars = len(full_script.replace("[S1]", "").replace("[S2]", ""))
        estimated_duration = total_chars / 4  # 秒
        
        return {
            "full_script": full_script,
            "page_scripts": page_scripts,
            "metadata": {
                "total_pages": len(image_paths),
                "total_characters": total_chars,
                "estimated_duration_seconds": estimated_duration,
                "estimated_duration_formatted": self._format_duration(estimated_duration)
            }
        }
    
    async def _generate_page_script(
        self,
        image_path: str,
        page_num: int,
        total_pages: int,
        is_first_page: bool,
        is_last_page: bool,
        topic: Optional[str],
        style: str,
        host_role: str,
        guest_role: str,
        previous_content: Optional[Dict],
        additional_instructions: Optional[str]
    ) -> str:
        """
        生成单页PPT的对话脚本
        
        Args:
            image_path: 当前页图片路径
            page_num: 当前页码
            total_pages: 总页数
            is_first_page: 是否为第一页
            is_last_page: 是否为最后一页
            topic: 播客主题
            style: 对话风格
            host_role: 主持人角色
            guest_role: 嘉宾角色
            previous_content: 上一页的脚本内容(用于衔接)
            additional_instructions: 额外指令
        
        Returns:
            str: 格式为 [S1]...[S2]...[S1]... 的对话脚本
        """
        # 构建系统提示词
        system_prompt = self._build_system_prompt(
            style=style,
            host_role=host_role,
            guest_role=guest_role
        )
        
        # 构建用户提示词
        user_prompt = self._build_user_prompt(
            page_num=page_num,
            total_pages=total_pages,
            is_first_page=is_first_page,
            is_last_page=is_last_page,
            topic=topic,
            previous_content=previous_content,
            additional_instructions=additional_instructions
        )
        
        # 将图片转换为base64 (压缩后)
        image_base64 = self._compress_and_encode_image(image_path)
        
        print(f"处理第{page_num}页，图片base64长度: {len(image_base64)}")
        
        # 构建API请求 - 视觉模型需要特定格式
        messages = [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": image_base64,
                            "detail": "auto"
                        }
                    },
                    {
                        "type": "text",
                        "text": user_prompt
                    }
                ]
            }
        ]
        
        # 调用API
        response = await self._call_api(messages)
        
        # 提取并清理脚本内容
        script = self._extract_script(response)
        
        return script
    
    def _build_system_prompt(
        self,
        style: str,
        host_role: str,
        guest_role: str
    ) -> str:
        """
        构建系统提示词
        
        Args:
            style: 对话风格
            host_role: 主持人角色
            guest_role: 嘉宾角色
        
        Returns:
            str: 系统提示词
        """
        return f"""你是一个专业的播客脚本撰写专家。你的任务是根据PPT幻灯片内容，生成双人对话形式的播客脚本。

## 角色设定
- **S1 ({host_role})**: 负责引导话题、提出问题、做总结过渡
- **S2 ({guest_role})**: 负责深入讲解、分享见解、回答问题

## 对话风格
- 风格要求：{style}
- 对话要自然流畅，像真实的播客对话
- 包含适当的互动，如提问、回应、补充
- 避免生硬的念稿感，要有交流感

## 输出格式要求
- 必须严格使用 [S1] 和 [S2] 标记来区分两个说话人
- 格式示例：[S1]主持人的话[S2]嘉宾的话[S1]主持人的话...
- 不要添加其他格式标记或说明文字
- 直接输出对话内容，不要输出"脚本："等前缀

## 时长控制【最重要】
- 每页PPT的对话时长控制在约30秒
- 每页对话总字数严格控制在80-100字以内
- 极度精简，只说最核心的1-2个要点
- S1和S2各说1轮即可，每轮20-40字
- 绝对不要展开讨论，点到为止

## 连贯性要求【极其重要】
- 这是一个完整演示文稿的连续讲解，不是独立的多期节目
- 整个PPT是一个完整的主题，每页只是其中的一部分
- 不要在每页都重新介绍话题或做开场白
- 只有第一页需要简短开场，中间页直接承接上文继续讲解
- 使用自然的过渡语连接，如"接下来"、"说到这个"、"那么"等
- 保持对话的延续感，就像在持续讨论同一个话题
- 不要每页都总结，只在最后一页做整体总结

## 内容要求
- 准确解读PPT内容，抓住核心要点
- 用口语化的方式表达，适合听众收听
- 不要过度展开，聚焦当前页面内容"""

    def _build_user_prompt(
        self,
        page_num: int,
        total_pages: int,
        is_first_page: bool,
        is_last_page: bool,
        topic: Optional[str],
        previous_content: Optional[Dict],
        additional_instructions: Optional[str]
    ) -> str:
        """
        构建用户提示词
        
        Args:
            page_num: 当前页码
            total_pages: 总页数
            is_first_page: 是否为第一页
            is_last_page: 是否为最后一页
            topic: 播客主题
            previous_content: 上一页内容
            additional_instructions: 额外指令
        
        Returns:
            str: 用户提示词
        """
        prompt_parts = []
        
        # 基本信息
        prompt_parts.append(f"这是第 {page_num}/{total_pages} 页幻灯片。")
        
        if topic:
            prompt_parts.append(f"播客主题：{topic}")
        
        # 位置相关的指令
        if is_first_page:
            prompt_parts.append("""
这是开场页（第1页），请生成：
1. 简短的开场白（1-2句话即可）
2. 直接进入本页PPT内容的讲解
注意：开场要简洁，重点是内容讲解""")
        elif is_last_page:
            prompt_parts.append("""
这是最后一页，请生成：
1. 承接上文，讲解本页内容
2. 简短总结整个演示的核心要点（1-2句话）
3. 简洁的结束语
注意：不要重复前面讲过的内容""")
        else:
            prompt_parts.append(f"""
这是中间页（第{page_num}页），请生成：
1. 用过渡语自然承接上一页内容
2. 讲解本页PPT的核心内容
注意：不要做独立开场，直接延续对话""")
        
        # 衔接提示 - 提供更多上下文
        if previous_content:
            prev_script = previous_content.get("script", "")
            if prev_script:
                # 取最后150个字符作为参考，确保有足够的上下文
                last_part = prev_script[-150:] if len(prev_script) > 150 else prev_script
                prompt_parts.append(f"""
【上一页对话结尾】
...{last_part}

请从这里自然延续对话，使用过渡语如"接下来"、"说到这"、"那么"等连接。""")
        
        # 额外指令
        if additional_instructions:
            prompt_parts.append(f"\n额外要求：{additional_instructions}")
        
        prompt_parts.append("\n请根据图片内容生成双人对话脚本：")
        
        return "\n".join(prompt_parts)
    
    def _compress_and_encode_image(self, image_path: str, max_size: int = 1024) -> str:
        """
        压缩图片并转换为base64编码
        
        Args:
            image_path: 图片路径
            max_size: 最大边长(像素)
        
        Returns:
            str: base64编码的图片(带data URI前缀)
        """
        # 打开图片
        img = Image.open(image_path)
        
        # 转换为RGB模式
        if img.mode != "RGB":
            img = img.convert("RGB")
        
        # 计算缩放比例
        width, height = img.size
        if width > max_size or height > max_size:
            ratio = min(max_size / width, max_size / height)
            new_width = int(width * ratio)
            new_height = int(height * ratio)
            img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # 压缩为JPEG格式
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=85, optimize=True)
        buffer.seek(0)
        
        # 转换为base64
        base64_data = base64.b64encode(buffer.getvalue()).decode("utf-8")
        
        return f"data:image/jpeg;base64,{base64_data}"
    
    async def _call_api(self, messages: List[Dict]) -> str:
        """
        调用SiliconFlow API
        
        Args:
            messages: 消息列表
        
        Returns:
            str: API响应内容
        
        Raises:
            RuntimeError: API调用失败
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": 200,  # 限制输出长度，约100字
            "temperature": 0.7
        }
        
        # 重试机制
        max_retries = 3
        last_error = None
        
        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    print(f"API调用尝试 {attempt + 1}/{max_retries}...")
                    response = await client.post(
                        self.api_url,
                        headers=headers,
                        json=payload
                    )
                    response.raise_for_status()
                    
                    result = response.json()
                    
                    # 提取回复内容
                    if "choices" in result and len(result["choices"]) > 0:
                        content = result["choices"][0]["message"]["content"]
                        print(f"API调用成功，响应长度: {len(content)}")
                        return content
                    else:
                        raise RuntimeError(f"API响应格式异常: {result}")
                        
            except httpx.HTTPStatusError as e:
                last_error = f"API请求失败: {e.response.status_code} - {e.response.text}"
                print(f"尝试 {attempt + 1} 失败: {last_error}")
            except httpx.ReadTimeout as e:
                last_error = f"请求超时(第{attempt + 1}次)"
                print(f"尝试 {attempt + 1} 超时，等待后重试...")
                import asyncio
                await asyncio.sleep(5)  # 等待5秒后重试
            except httpx.RequestError as e:
                last_error = f"网络请求错误: {str(e)}"
                print(f"尝试 {attempt + 1} 失败: {last_error}")
                import asyncio
                await asyncio.sleep(3)
        
        raise RuntimeError(last_error or "API调用失败")
    
    def _extract_script(self, response: str) -> str:
        """
        从API响应中提取并清理脚本内容
        
        处理Thinking模型可能包含的思考过程
        
        Args:
            response: API原始响应
        
        Returns:
            str: 清理后的脚本内容
        """
        # Qwen3-VL-Thinking模型可能在回复中包含思考过程
        # 格式通常是 <think>思考内容</think>实际回复
        
        # 移除思考标签内的内容
        import re
        script = re.sub(r'<think>.*?</think>', '', response, flags=re.DOTALL)
        
        # 移除可能的markdown代码块标记
        script = re.sub(r'```[a-z]*\n?', '', script)
        script = re.sub(r'```', '', script)
        
        # 移除开头可能的说明文字(如"脚本："、"对话如下：")
        script = re.sub(r'^[^[]*(?=\[S[12]\])', '', script.strip())
        
        # 确保脚本以[S1]或[S2]开头
        if not script.startswith('[S'):
            # 尝试找到第一个标记
            match = re.search(r'\[S[12]\]', script)
            if match:
                script = script[match.start():]
        
        # 清理多余的空白
        script = re.sub(r'\n+', '', script)
        script = re.sub(r'\s+', ' ', script)
        
        # 确保标记格式正确
        script = re.sub(r'\[\s*S\s*1\s*\]', '[S1]', script)
        script = re.sub(r'\[\s*S\s*2\s*\]', '[S2]', script)
        
        return script.strip()
    
    def _merge_scripts(self, page_scripts: List[Dict]) -> str:
        """
        合并所有页面的脚本
        
        Args:
            page_scripts: 页面脚本列表
        
        Returns:
            str: 合并后的完整脚本
        """
        merged = ""
        
        for page_data in page_scripts:
            script = page_data["script"]
            if script:
                # 确保脚本之间有适当的分隔
                if merged and not merged.endswith(']'):
                    merged += " "
                merged += script
        
        return merged
    
    def _format_duration(self, seconds: float) -> str:
        """
        格式化时长显示
        
        Args:
            seconds: 秒数
        
        Returns:
            str: 格式化的时长字符串(如 "5分30秒")
        """
        minutes = int(seconds // 60)
        remaining_seconds = int(seconds % 60)
        
        if minutes > 0:
            return f"{minutes}分{remaining_seconds}秒"
        else:
            return f"{remaining_seconds}秒"
    
    async def regenerate_page_script(
        self,
        image_path: str,
        page_num: int,
        total_pages: int,
        feedback: str,
        original_script: str,
        style: str = "轻松自然"
    ) -> str:
        """
        根据用户反馈重新生成某页的脚本
        
        Args:
            image_path: 页面图片路径
            page_num: 页码
            total_pages: 总页数
            feedback: 用户反馈/修改要求
            original_script: 原始脚本
            style: 对话风格
        
        Returns:
            str: 重新生成的脚本
        """
        system_prompt = self._build_system_prompt(
            style=style,
            host_role="主持人",
            guest_role="专家嘉宾"
        )
        
        user_prompt = f"""这是第 {page_num}/{total_pages} 页幻灯片。

原始脚本：
{original_script}

用户反馈：{feedback}

请根据用户反馈修改脚本，保持[S1][S2]的对话格式。"""
        
        image_base64 = image_to_base64(image_path)
        
        messages = [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": image_base64}
                    },
                    {
                        "type": "text",
                        "text": user_prompt
                    }
                ]
            }
        ]
        
        response = await self._call_api(messages)
        return self._extract_script(response)

