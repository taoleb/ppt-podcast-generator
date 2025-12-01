# PPT双人播客视频生成器

将PPT/PDF文件转换为双人对话播客视频的AI应用。通过视觉语言模型自动生成对话脚本，使用语音合成模型生成双人对话音频，最终合成带自动翻页效果的播客视频。

## 功能特点

- **智能脚本生成**：使用Qwen3-VL视觉语言模型，根据PPT内容自动生成双人对话播客脚本
- **双人语音合成**：使用MOSS-TTSD模型，支持预设语音和声音克隆两种模式
- **自动翻页视频**：PPT翻页与对话进度精确同步，支持自定义过渡效果
- **全流程可编辑**：支持手动修改AI生成的脚本，灵活调整内容

## 技术架构

- **后端**: Python + FastAPI
- **前端**: HTML/CSS/JavaScript
- **视觉语言模型**: Qwen/Qwen3-VL-32B-Thinking (SiliconFlow API)
- **语音合成模型**: fnlp/MOSS-TTSD-v0.5 (SiliconFlow API)
- **视频处理**: MoviePy + FFmpeg

## 项目结构

```
blog_represent/
├── backend/
│   ├── main.py              # FastAPI主入口
│   ├── config.py            # 配置管理
│   ├── services/
│   │   ├── ppt_service.py   # PPT/PDF转图片
│   │   ├── script_service.py # 对话脚本生成
│   │   ├── tts_service.py   # 双人语音合成
│   │   └── video_service.py # 视频生成
│   └── utils/
│       └── helpers.py       # 工具函数
├── frontend/
│   ├── index.html           # 主页面
│   ├── css/style.css        # 样式
│   └── js/app.js            # 前端逻辑
├── uploads/                 # 上传文件存储
├── outputs/                 # 生成结果存储
├── requirements.txt         # Python依赖
└── readme.md               # 项目文档
```

## 快速开始

### 1. 环境准备

**系统要求**：
- Python 3.9+
- FFmpeg (视频处理必需)
- Poppler (PDF转图片必需，Windows用户需单独安装)
- Microsoft PowerPoint (可选，用于PPTX转图片)

**安装FFmpeg**：
```bash
# Windows (使用Chocolatey)
choco install ffmpeg

# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt install ffmpeg
```

**安装Poppler (Windows)**：
1. 从 https://github.com/oschwartz10612/poppler-windows/releases 下载
2. 解压到 `C:\Program Files\poppler`
3. 将 `C:\Program Files\poppler\Library\bin` 添加到系统PATH

### 2. 安装依赖

```bash
# 创建虚拟环境
python -m venv venv

# 激活虚拟环境
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 3. 配置API密钥

项目默认使用SiliconFlow API。如需修改API密钥：

```bash
# 复制环境变量示例文件
cp .env.example .env

# 编辑.env文件，填入你的API密钥
SILICONFLOW_API_KEY=your_api_key_here
```

### 4. 启动服务

```bash
# 启动后端服务
cd backend
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 5. 访问应用

打开浏览器访问前端页面：
- 直接打开 `frontend/index.html` 文件
- 或使用HTTP服务器：`python -m http.server 3000 --directory frontend`

## 使用流程

### 步骤1：上传PPT文件

1. 拖拽或点击上传 `.pptx` 或 `.pdf` 文件
2. 系统自动将PPT转换为图片序列
3. (可选) 上传两段10秒参考音频用于声音克隆

### 步骤2：编辑对话脚本

1. 设置播客主题、对话风格、角色设定
2. 点击"AI生成对话脚本"
3. 查看并编辑AI生成的双人对话脚本
4. 脚本格式：`[S1]主持人台词[S2]嘉宾台词[S1]...`

### 步骤3：选择语音

1. 为主持人(S1)和嘉宾(S2)分别选择语音
2. 可选择预设语音或使用上传的克隆语音
3. 点击"试听"预览语音效果

### 步骤4：生成视频

1. 设置翻页过渡时长
2. 点击"开始生成视频"
3. 等待语音合成和视频生成完成
4. 预览并下载生成的视频

## API接口文档

### 会话管理

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/session/create` | POST | 创建新会话 |
| `/api/session/{session_id}` | GET | 获取会话信息 |

### 文件上传

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/upload/ppt` | POST | 上传PPT/PDF文件 |
| `/api/upload/audio` | POST | 上传参考音频 |

### 脚本生成

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/script/generate` | POST | 生成对话脚本 |
| `/api/script/update` | PUT | 更新脚本内容 |
| `/api/script/regenerate/{session_id}/{page_num}` | POST | 重新生成某页脚本 |

### 语音合成

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/voices/preset` | GET | 获取预设语音列表 |
| `/api/tts/synthesize` | POST | 合成双人对话语音 |

### 视频生成

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/video/generate` | POST | 生成视频 |
| `/api/video/download/{session_id}` | GET | 下载视频 |

### 一键生成

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/generate/full` | POST | 完整流程一键生成 |

## 配置说明

配置文件位于 `backend/config.py`：

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `SILICONFLOW_BASE_URL` | API基础URL | https://api.siliconflow.cn/v1 |
| `VL_MODEL` | 视觉语言模型 | Qwen/Qwen3-VL-32B-Thinking |
| `TTS_MODEL` | 语音合成模型 | fnlp/MOSS-TTSD-v0.5 |
| `VIDEO_FPS` | 视频帧率 | 24 |
| `VIDEO_RESOLUTION` | 视频分辨率 | (1920, 1080) |
| `PPT_DPI` | PPT转图片DPI | 150 |

## 对话脚本格式

脚本使用特殊标记区分两个说话人：

```
[S1]欢迎收听今天的播客节目，我是主持人小明。[S2]大家好，我是今天的嘉宾张教授，很高兴来到这里。[S1]张教授，能给我们介绍一下今天要讨论的话题吗？[S2]当然，今天我们要聊的是人工智能在教育领域的应用...
```

- `[S1]`：主持人台词
- `[S2]`：嘉宾台词

## 常见问题

### Q: PDF转换失败怎么办？
A: 请确保已正确安装Poppler并添加到系统PATH。Windows用户可参考上方安装说明。

### Q: PPTX转换失败怎么办？
A: Windows系统需要安装Microsoft PowerPoint。其他系统需要安装LibreOffice。

### Q: 语音合成很慢怎么办？
A: MOSS-TTSD模型生成长音频需要较长时间，这是正常现象。建议耐心等待。

### Q: 视频生成失败怎么办？
A: 请确保已安装FFmpeg并添加到系统PATH。检查outputs目录是否有写入权限。

## 技术细节

### 视觉语言模型调用

使用Qwen3-VL-32B-Thinking模型，支持图片理解和长文本生成：

```python
# 请求格式
{
    "model": "Qwen/Qwen3-VL-32B-Thinking",
    "messages": [
        {
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}},
                {"type": "text", "text": "请根据这张PPT生成对话脚本..."}
            ]
        }
    ]
}
```

### 语音合成模型调用

MOSS-TTSD支持双人对话合成，使用`[S1]`和`[S2]`标记区分说话人：

```python
# 请求格式
{
    "model": "fnlp/MOSS-TTSD-v0.5",
    "input": "[S1]主持人的话[S2]嘉宾的话[S1]...",
    "voice": "voice_id_s1|voice_id_s2"
}
```

## 更新日志

### v1.0.0 (2025-11-28)
- 初始版本发布
- 支持PPT/PDF文件上传和转换
- 支持AI自动生成双人对话脚本
- 支持预设语音和声音克隆
- 支持视频生成和下载

## 许可证

MIT License

## 致谢

- [SiliconFlow](https://siliconflow.cn/) - 提供AI模型API服务
- [Qwen](https://github.com/QwenLM/Qwen) - 视觉语言模型
- [MOSS-TTSD](https://github.com/fnlp/moss-ttsd) - 双人对话语音合成模型
- [MoviePy](https://github.com/Zulko/moviepy) - 视频处理库

