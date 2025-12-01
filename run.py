"""
PPT双人播客视频生成器 - 启动脚本

使用方法:
    python run.py

这将同时启动:
1. 后端API服务 (http://localhost:8000)
2. 前端静态文件服务 (http://localhost:3000)
"""

import os
import sys
import subprocess
import webbrowser
import time
from threading import Thread


def start_backend():
    """启动后端FastAPI服务"""
    print("正在启动后端服务...")
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    subprocess.run([
        sys.executable, "-m", "uvicorn",
        "backend.main:app",
        "--host", "0.0.0.0",
        "--port", "8000",
        "--reload"
    ])


def start_frontend():
    """启动前端静态文件服务"""
    print("正在启动前端服务...")
    frontend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")
    # 使用cwd参数指定工作目录，避免os.chdir影响其他线程
    subprocess.run(
        [sys.executable, "-m", "http.server", "3000"],
        cwd=frontend_dir
    )


def open_browser():
    """打开浏览器"""
    time.sleep(3)  # 等待服务启动
    print("\n" + "="*50)
    print("PPT双人播客视频生成器已启动!")
    print("="*50)
    print("\n前端地址: http://localhost:3000")
    print("后端API: http://localhost:8000")
    print("API文档: http://localhost:8000/docs")
    print("\n按 Ctrl+C 停止服务")
    print("="*50 + "\n")
    webbrowser.open("http://localhost:3000")


if __name__ == "__main__":
    print("""
    ╔═══════════════════════════════════════════════════╗
    ║     PPT双人播客视频生成器                           ║
    ║     PPT Dual-Speaker Podcast Video Generator      ║
    ╚═══════════════════════════════════════════════════╝
    """)
    
    # 检查依赖
    try:
        import fastapi
        import uvicorn
        import moviepy
        import httpx
    except ImportError as e:
        print(f"缺少依赖: {e}")
        print("请先运行: pip install -r requirements.txt")
        sys.exit(1)
    
    # 启动服务
    backend_thread = Thread(target=start_backend, daemon=True)
    frontend_thread = Thread(target=start_frontend, daemon=True)
    browser_thread = Thread(target=open_browser, daemon=True)
    
    backend_thread.start()
    frontend_thread.start()
    browser_thread.start()
    
    try:
        # 保持主线程运行
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n正在停止服务...")
        sys.exit(0)

