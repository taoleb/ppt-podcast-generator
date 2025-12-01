"""
PPT双人播客视频生成器 - FastAPI后端主入口

提供以下API接口:
- 文件上传(PPT/PDF/音频)
- 对话脚本生成
- 语音合成
- 视频生成
- 文件下载
"""

import os
import json
import asyncio
from typing import Optional, List
from datetime import datetime

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import config
from .services import PPTService, ScriptService, TTSService, VideoService
from .utils.helpers import (
    generate_unique_id,
    generate_timestamp_filename,
    is_valid_ppt_file,
    is_valid_audio_file,
    ensure_directory,
    convert_audio_to_mp3
)


# ==================== 创建FastAPI应用 ====================
app = FastAPI(
    title="PPT双人播客视频生成器",
    description="将PPT/PDF转换为双人对话播客视频的API服务",
    version="1.0.0"
)

# 配置CORS(允许前端跨域访问)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应限制为具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载静态文件目录
app.mount("/uploads", StaticFiles(directory=config.UPLOAD_DIR), name="uploads")
app.mount("/outputs", StaticFiles(directory=config.OUTPUT_DIR), name="outputs")


# ==================== 初始化服务 ====================
ppt_service = PPTService()
script_service = ScriptService()
tts_service = TTSService()
video_service = VideoService()


# ==================== 数据模型 ====================
class ScriptGenerateRequest(BaseModel):
    """脚本生成请求"""
    session_id: str
    topic: Optional[str] = None
    style: str = "轻松自然"
    host_role: str = "主持人"
    guest_role: str = "专家嘉宾"
    additional_instructions: Optional[str] = None


class ScriptUpdateRequest(BaseModel):
    """脚本更新请求"""
    session_id: str
    page_num: int
    new_script: str


class TTSRequest(BaseModel):
    """语音合成请求"""
    session_id: str
    voice_s1: str
    voice_s2: str
    mode: str = "preset"  # preset 或 clone


class VideoGenerateRequest(BaseModel):
    """视频生成请求"""
    session_id: str
    transition_duration: float = 0.5


# ==================== 会话存储(简单内存存储) ====================
# 生产环境应使用Redis或数据库
sessions = {}


def get_session(session_id: str) -> dict:
    """获取会话数据"""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="会话不存在")
    return sessions[session_id]


def create_session() -> str:
    """创建新会话"""
    session_id = generate_unique_id()
    sessions[session_id] = {
        "id": session_id,
        "created_at": datetime.now().isoformat(),
        "status": "created",
        "ppt_path": None,
        "slide_images": [],
        "page_scripts": [],
        "full_script": None,
        "audio_files": [],
        "video_path": None,
        "voice_s1": None,
        "voice_s2": None
    }
    return session_id


# ==================== API路由 ====================

@app.get("/")
async def root():
    """API根路径"""
    return {
        "name": "PPT双人播客视频生成器",
        "version": "1.0.0",
        "status": "running"
    }


@app.post("/api/session/create")
async def create_new_session():
    """
    创建新的工作会话
    
    Returns:
        session_id: 会话ID
    """
    session_id = create_session()
    return {"session_id": session_id, "message": "会话创建成功"}


@app.get("/api/session/{session_id}")
async def get_session_info(session_id: str):
    """
    获取会话信息
    
    Args:
        session_id: 会话ID
    """
    session = get_session(session_id)
    return session


# ==================== 文件上传 ====================

@app.post("/api/upload/ppt")
async def upload_ppt(
    file: UploadFile = File(...),
    session_id: str = Form(...)
):
    """
    上传PPT/PDF文件
    
    Args:
        file: PPT或PDF文件
        session_id: 会话ID
    
    Returns:
        slide_count: 幻灯片页数
        slide_images: 转换后的图片路径列表
    """
    session = get_session(session_id)
    
    # 验证文件类型
    if not is_valid_ppt_file(file.filename):
        raise HTTPException(
            status_code=400, 
            detail="不支持的文件格式，请上传 .pptx 或 .pdf 文件"
        )
    
    # 保存上传的文件
    upload_dir = ensure_directory(os.path.join(config.UPLOAD_DIR, session_id))
    file_path = os.path.join(upload_dir, file.filename)
    
    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)
    
    # 更新会话
    session["ppt_path"] = file_path
    session["status"] = "ppt_uploaded"
    
    try:
        # 转换PPT为图片
        slide_images = await ppt_service.convert_to_images(file_path)
        session["slide_images"] = slide_images
        session["status"] = "slides_converted"
        
        return {
            "message": "文件上传并转换成功",
            "slide_count": len(slide_images),
            "slide_images": [
                f"/outputs/slides/{os.path.basename(os.path.dirname(img))}/{os.path.basename(img)}"
                for img in slide_images
            ]
        }
    except Exception as e:
        session["status"] = "error"
        session["error"] = str(e)
        raise HTTPException(status_code=500, detail=f"PPT转换失败: {str(e)}")


@app.post("/api/upload/audio")
async def upload_reference_audio(
    file: UploadFile = File(...),
    session_id: str = Form(...),
    speaker: str = Form(...),  # "s1" 或 "s2"
    reference_text: Optional[str] = Form(None)  # 参考音频的文字内容
):
    """
    上传参考音频用于声音克隆
    
    Args:
        file: 音频文件(建议10秒)
        session_id: 会话ID
        speaker: 说话人标识(s1或s2)
        reference_text: 参考音频的文字内容（可选，有助于提升克隆效果）
    """
    session = get_session(session_id)
    
    if not is_valid_audio_file(file.filename):
        raise HTTPException(
            status_code=400,
            detail="不支持的音频格式"
        )
    
    if speaker not in ["s1", "s2"]:
        raise HTTPException(
            status_code=400,
            detail="speaker参数必须是 's1' 或 's2'"
        )
    
    # 保存音频文件
    upload_dir = ensure_directory(os.path.join(config.UPLOAD_DIR, session_id, "audio"))
    file_path = os.path.join(upload_dir, f"ref_{speaker}_{file.filename}")
    
    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)
    
    # 检查是否需要转换格式（M4A等格式需要转换为MP3）
    try:
        file_path = convert_audio_to_mp3(file_path)
        print(f"音频文件已准备: {file_path}")
    except Exception as e:
        print(f"音频格式转换警告: {e}")
        # 继续尝试，可能API能处理
    
    # 上传到TTS服务进行克隆
    try:
        result = await tts_service.upload_reference_audio(
            audio_path=file_path,
            custom_name=f"{session_id}_{speaker}",
            reference_text=reference_text  # 传递参考文本
        )
        
        # 保存语音ID到会话
        if speaker == "s1":
            session["voice_s1"] = result["voice_id"]
        else:
            session["voice_s2"] = result["voice_id"]
        
        return {
            "message": f"参考音频上传成功",
            "speaker": speaker,
            "voice_id": result["voice_id"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"音频上传失败: {str(e)}")


# ==================== 脚本生成 ====================

@app.post("/api/script/generate")
async def generate_script(request: ScriptGenerateRequest):
    """
    生成双人对话脚本
    
    根据PPT内容生成播客风格的双人对话脚本
    """
    import traceback
    
    session = get_session(request.session_id)
    
    if not session.get("slide_images"):
        raise HTTPException(
            status_code=400,
            detail="请先上传PPT文件"
        )
    
    session["status"] = "generating_script"
    
    try:
        print(f"开始生成脚本，图片数量: {len(session['slide_images'])}")
        print(f"图片路径: {session['slide_images']}")
        
        result = await script_service.generate_dialogue_script(
            image_paths=session["slide_images"],
            topic=request.topic,
            style=request.style,
            host_role=request.host_role,
            guest_role=request.guest_role,
            additional_instructions=request.additional_instructions
        )
        
        session["page_scripts"] = result["page_scripts"]
        session["full_script"] = result["full_script"]
        session["script_metadata"] = result["metadata"]
        session["status"] = "script_generated"
        
        return {
            "message": "脚本生成成功",
            "page_scripts": result["page_scripts"],
            "full_script": result["full_script"],
            "metadata": result["metadata"]
        }
    except Exception as e:
        session["status"] = "error"
        print(f"脚本生成错误: {str(e)}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"脚本生成失败: {str(e)}")


@app.put("/api/script/update")
async def update_script(request: ScriptUpdateRequest):
    """
    更新某页的脚本内容
    
    用户可以手动修改AI生成的脚本
    """
    session = get_session(request.session_id)
    
    if not session.get("page_scripts"):
        raise HTTPException(status_code=400, detail="请先生成脚本")
    
    # 查找并更新指定页的脚本
    for page_data in session["page_scripts"]:
        if page_data["page_num"] == request.page_num:
            page_data["script"] = request.new_script
            break
    else:
        raise HTTPException(status_code=404, detail=f"未找到第{request.page_num}页")
    
    # 重新合并完整脚本
    session["full_script"] = "".join(
        p["script"] for p in session["page_scripts"]
    )
    
    return {"message": "脚本更新成功"}


@app.post("/api/script/regenerate/{session_id}/{page_num}")
async def regenerate_page_script(
    session_id: str,
    page_num: int,
    feedback: str = Form(...)
):
    """
    根据反馈重新生成某页脚本
    """
    session = get_session(session_id)
    
    if not session.get("page_scripts"):
        raise HTTPException(status_code=400, detail="请先生成脚本")
    
    # 查找页面数据
    page_data = None
    for p in session["page_scripts"]:
        if p["page_num"] == page_num:
            page_data = p
            break
    
    if not page_data:
        raise HTTPException(status_code=404, detail=f"未找到第{page_num}页")
    
    try:
        new_script = await script_service.regenerate_page_script(
            image_path=page_data["image_path"],
            page_num=page_num,
            total_pages=len(session["page_scripts"]),
            feedback=feedback,
            original_script=page_data["script"]
        )
        
        page_data["script"] = new_script
        
        # 重新合并
        session["full_script"] = "".join(
            p["script"] for p in session["page_scripts"]
        )
        
        return {
            "message": "脚本重新生成成功",
            "new_script": new_script
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"重新生成失败: {str(e)}")


# ==================== 语音合成 ====================

@app.get("/api/voices/preset")
async def get_preset_voices():
    """
    获取预设语音列表
    """
    try:
        voices = await tts_service.get_preset_voices()
        return {"voices": voices}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取语音列表失败: {str(e)}")


@app.post("/api/tts/synthesize")
async def synthesize_speech(request: TTSRequest):
    """
    合成语音
    
    将对话脚本转换为双人对话语音
    """
    session = get_session(request.session_id)
    
    if not session.get("full_script"):
        raise HTTPException(status_code=400, detail="请先生成脚本")
    
    # 确定使用的语音
    voice_s1 = request.voice_s1 or session.get("voice_s1")
    voice_s2 = request.voice_s2 or session.get("voice_s2")
    
    if not voice_s1 or not voice_s2:
        raise HTTPException(
            status_code=400,
            detail="请选择或上传两个说话人的语音"
        )
    
    session["status"] = "synthesizing"
    session["voice_s1"] = voice_s1
    session["voice_s2"] = voice_s2
    
    try:
        # 按页合成语音
        audio_results = await tts_service.synthesize_pages(
            page_scripts=session["page_scripts"],
            voice_s1=voice_s1,
            voice_s2=voice_s2
        )
        
        session["audio_files"] = audio_results
        session["status"] = "audio_synthesized"
        
        # 检查是否有失败的页面
        failed_pages = [r for r in audio_results if r.get("status") == "error"]
        
        return {
            "message": "语音合成完成",
            "audio_files": [
                {
                    "page_num": r["page_num"],
                    "audio_url": f"/outputs/audio/{os.path.basename(r['audio_path'])}" if r.get("audio_path") else None,
                    "duration": r.get("duration"),
                    "status": r.get("status")
                }
                for r in audio_results
            ],
            "failed_count": len(failed_pages)
        }
    except Exception as e:
        session["status"] = "error"
        raise HTTPException(status_code=500, detail=f"语音合成失败: {str(e)}")


# ==================== 视频生成 ====================

@app.post("/api/video/generate")
async def generate_video(request: VideoGenerateRequest, background_tasks: BackgroundTasks):
    """
    生成最终视频
    
    将PPT图片和语音合成为带自动翻页的视频
    """
    session = get_session(request.session_id)
    
    if not session.get("slide_images"):
        raise HTTPException(status_code=400, detail="请先上传PPT")
    
    if not session.get("audio_files"):
        raise HTTPException(status_code=400, detail="请先合成语音")
    
    session["status"] = "generating_video"
    
    try:
        # 打印调试信息
        print(f"开始生成视频...")
        print(f"幻灯片数量: {len(session['slide_images'])}")
        print(f"音频文件数量: {len(session['audio_files'])}")
        
        # 检查音频文件状态
        for audio in session["audio_files"]:
            status = audio.get("status", "unknown")
            page_num = audio.get("page_num", "?")
            audio_path = audio.get("audio_path", "N/A")
            print(f"  页{page_num}: 状态={status}, 路径={audio_path}")
            if status == "error":
                print(f"    错误: {audio.get('error', 'unknown')}")
        
        # 过滤掉失败的音频
        valid_audio_files = [
            a for a in session["audio_files"] 
            if a.get("status") == "success" and a.get("audio_path")
        ]
        print(f"有效音频文件数量: {len(valid_audio_files)}")
        
        result = await video_service.generate_video(
            slide_images=session["slide_images"],
            audio_files=valid_audio_files,
            transition_duration=request.transition_duration
        )
        
        session["video_path"] = result["video_path"]
        session["status"] = "completed"
        
        return {
            "message": "视频生成成功",
            "video_url": f"/outputs/videos/{os.path.basename(result['video_path'])}",
            "duration": result["duration"],
            "duration_formatted": result["duration_formatted"],
            "resolution": result["resolution"]
        }
    except Exception as e:
        import traceback
        print(f"视频生成失败: {str(e)}")
        print(traceback.format_exc())
        session["status"] = "error"
        raise HTTPException(status_code=500, detail=f"视频生成失败: {str(e)}")


@app.get("/api/video/download/{session_id}")
async def download_video(session_id: str):
    """
    下载生成的视频
    """
    session = get_session(session_id)
    
    if not session.get("video_path"):
        raise HTTPException(status_code=404, detail="视频尚未生成")
    
    video_path = session["video_path"]
    
    if not os.path.exists(video_path):
        raise HTTPException(status_code=404, detail="视频文件不存在")
    
    return FileResponse(
        video_path,
        media_type="video/mp4",
        filename=f"podcast_{session_id}.mp4"
    )


# ==================== 一键生成 ====================

@app.post("/api/generate/full")
async def full_generation(
    file: UploadFile = File(...),
    voice_s1: str = Form(...),
    voice_s2: str = Form(...),
    topic: Optional[str] = Form(None),
    style: str = Form("轻松自然"),
    host_role: str = Form("主持人"),
    guest_role: str = Form("专家嘉宾")
):
    """
    一键完整生成
    
    上传PPT后自动完成脚本生成、语音合成、视频生成的全流程
    """
    # 创建会话
    session_id = create_session()
    session = sessions[session_id]
    
    try:
        # 1. 上传并转换PPT
        if not is_valid_ppt_file(file.filename):
            raise HTTPException(status_code=400, detail="不支持的文件格式")
        
        upload_dir = ensure_directory(os.path.join(config.UPLOAD_DIR, session_id))
        file_path = os.path.join(upload_dir, file.filename)
        
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        session["ppt_path"] = file_path
        slide_images = await ppt_service.convert_to_images(file_path)
        session["slide_images"] = slide_images
        
        # 2. 生成脚本
        script_result = await script_service.generate_dialogue_script(
            image_paths=slide_images,
            topic=topic,
            style=style,
            host_role=host_role,
            guest_role=guest_role
        )
        session["page_scripts"] = script_result["page_scripts"]
        session["full_script"] = script_result["full_script"]
        
        # 3. 合成语音
        audio_results = await tts_service.synthesize_pages(
            page_scripts=session["page_scripts"],
            voice_s1=voice_s1,
            voice_s2=voice_s2
        )
        session["audio_files"] = audio_results
        
        # 4. 生成视频
        video_result = await video_service.generate_video(
            slide_images=slide_images,
            audio_files=audio_results
        )
        session["video_path"] = video_result["video_path"]
        session["status"] = "completed"
        
        return {
            "message": "视频生成成功",
            "session_id": session_id,
            "video_url": f"/outputs/videos/{os.path.basename(video_result['video_path'])}",
            "duration": video_result["duration_formatted"],
            "script": script_result["full_script"]
        }
        
    except Exception as e:
        session["status"] = "error"
        session["error"] = str(e)
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 健康检查 ====================

@app.get("/health")
async def health_check():
    """健康检查接口"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat()
    }


# ==================== 启动服务器 ====================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )

