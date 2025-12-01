"""
PPT处理服务模块
负责将PPT/PDF文件转换为图片序列
"""

import os
import sys
import tempfile
import shutil
from typing import List, Optional
from PIL import Image

from ..config import config
from ..utils.helpers import (
    generate_unique_id, 
    ensure_directory, 
    get_file_extension,
    safe_filename
)


class PPTService:
    """
    PPT/PDF处理服务类
    
    支持将.pptx和.pdf文件转换为高清图片序列，
    用于后续的视频生成流程。
    """
    
    def __init__(self):
        """初始化PPT服务"""
        # 确保输出目录存在
        self.output_base_dir = ensure_directory(
            os.path.join(config.OUTPUT_DIR, "slides")
        )
        # 图片DPI设置
        self.dpi = config.PPT_DPI
        # 目标分辨率
        self.target_resolution = config.VIDEO_RESOLUTION
    
    async def convert_to_images(
        self, 
        file_path: str, 
        output_dir: Optional[str] = None
    ) -> List[str]:
        """
        将PPT/PDF文件转换为图片序列
        
        Args:
            file_path: PPT或PDF文件路径
            output_dir: 输出目录(可选，默认自动生成)
        
        Returns:
            List[str]: 生成的图片文件路径列表(按页码顺序)
        
        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 不支持的文件格式
        """
        # 检查文件是否存在
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"文件不存在: {file_path}")
        
        # 获取文件扩展名
        ext = get_file_extension(file_path)
        
        # 创建输出目录
        if output_dir is None:
            unique_id = generate_unique_id()
            output_dir = ensure_directory(
                os.path.join(self.output_base_dir, f"slides_{unique_id}")
            )
        else:
            ensure_directory(output_dir)
        
        # 根据文件类型选择转换方法
        if ext == "pdf":
            return await self._convert_pdf_to_images(file_path, output_dir)
        elif ext == "pptx":
            return await self._convert_pptx_to_images(file_path, output_dir)
        else:
            raise ValueError(f"不支持的文件格式: .{ext}，仅支持 .pptx 和 .pdf")
    
    async def _convert_pdf_to_images(
        self, 
        pdf_path: str, 
        output_dir: str
    ) -> List[str]:
        """
        将PDF文件转换为图片序列
        
        优先使用pymupdf(不需要额外安装)，备选pdf2image+poppler
        
        Args:
            pdf_path: PDF文件路径
            output_dir: 输出目录
        
        Returns:
            List[str]: 图片文件路径列表
        """
        # 优先尝试使用pymupdf (无需poppler)
        try:
            return await self._convert_pdf_with_pymupdf(pdf_path, output_dir)
        except ImportError:
            pass
        
        # 备选方案：使用pdf2image + poppler
        try:
            from pdf2image import convert_from_path
        except ImportError:
            raise ImportError(
                "请安装pymupdf: pip install pymupdf\n"
                "或安装pdf2image + Poppler"
            )
        
        poppler_path = self._find_poppler_path()
        
        try:
            if poppler_path:
                images = convert_from_path(
                    pdf_path, 
                    dpi=self.dpi,
                    poppler_path=poppler_path
                )
            else:
                images = convert_from_path(pdf_path, dpi=self.dpi)
        except Exception as e:
            raise RuntimeError(
                f"PDF转换失败: {str(e)}\n"
                "请安装pymupdf: pip install pymupdf"
            )
        
        # 保存图片并调整尺寸
        image_paths = []
        for i, image in enumerate(images):
            resized_image = self._resize_image(image)
            image_path = os.path.join(output_dir, f"slide_{i+1:03d}.png")
            resized_image.save(image_path, "PNG", quality=95)
            image_paths.append(image_path)
        
        return image_paths
    
    async def _convert_pdf_with_pymupdf(
        self,
        pdf_path: str,
        output_dir: str
    ) -> List[str]:
        """
        使用pymupdf将PDF转换为图片(无需poppler)
        
        Args:
            pdf_path: PDF文件路径
            output_dir: 输出目录
        
        Returns:
            List[str]: 图片文件路径列表
        """
        import fitz  # pymupdf
        
        image_paths = []
        
        # 打开PDF文件
        doc = fitz.open(pdf_path)
        
        # 计算缩放比例以达到目标DPI
        zoom = self.dpi / 72  # PDF默认72 DPI
        matrix = fitz.Matrix(zoom, zoom)
        
        for i, page in enumerate(doc):
            # 渲染页面为图片
            pix = page.get_pixmap(matrix=matrix)
            
            # 转换为PIL Image
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            
            # 调整尺寸
            resized_image = self._resize_image(img)
            
            # 保存图片
            image_path = os.path.join(output_dir, f"slide_{i+1:03d}.png")
            resized_image.save(image_path, "PNG", quality=95)
            image_paths.append(image_path)
        
        doc.close()
        return image_paths
    
    async def _convert_pptx_to_images(
        self, 
        pptx_path: str, 
        output_dir: str
    ) -> List[str]:
        """
        将PPTX文件转换为图片序列
        
        在Windows上使用COM接口调用PowerPoint，
        在其他系统上尝试使用LibreOffice转换
        
        Args:
            pptx_path: PPTX文件路径
            output_dir: 输出目录
        
        Returns:
            List[str]: 图片文件路径列表
        """
        if sys.platform == "win32":
            return await self._convert_pptx_windows(pptx_path, output_dir)
        else:
            return await self._convert_pptx_libreoffice(pptx_path, output_dir)
    
    async def _convert_pptx_windows(
        self, 
        pptx_path: str, 
        output_dir: str
    ) -> List[str]:
        """
        Windows平台：使用PowerPoint COM接口转换PPTX
        
        Args:
            pptx_path: PPTX文件路径
            output_dir: 输出目录
        
        Returns:
            List[str]: 图片文件路径列表
        """
        try:
            import comtypes.client
        except ImportError:
            raise ImportError("请安装comtypes: pip install comtypes")
        
        # 获取绝对路径
        pptx_path = os.path.abspath(pptx_path)
        output_dir = os.path.abspath(output_dir)
        
        powerpoint = None
        presentation = None
        
        try:
            # 创建PowerPoint应用实例
            powerpoint = comtypes.client.CreateObject("PowerPoint.Application")
            powerpoint.Visible = 1  # 设置为可见(某些版本需要)
            
            # 打开演示文稿
            presentation = powerpoint.Presentations.Open(pptx_path, WithWindow=False)
            
            # 导出每张幻灯片为图片
            image_paths = []
            for i, slide in enumerate(presentation.Slides):
                image_path = os.path.join(output_dir, f"slide_{i+1:03d}.png")
                # 导出幻灯片为PNG
                slide.Export(image_path, "PNG", self.target_resolution[0], self.target_resolution[1])
                image_paths.append(image_path)
            
            return image_paths
            
        except Exception as e:
            raise RuntimeError(
                f"PPTX转换失败: {str(e)}\n"
                "请确保已安装Microsoft PowerPoint"
            )
        finally:
            # 清理资源
            if presentation:
                presentation.Close()
            if powerpoint:
                powerpoint.Quit()
    
    async def _convert_pptx_libreoffice(
        self, 
        pptx_path: str, 
        output_dir: str
    ) -> List[str]:
        """
        非Windows平台：使用LibreOffice转换PPTX
        
        先转换为PDF，再转换为图片
        
        Args:
            pptx_path: PPTX文件路径
            output_dir: 输出目录
        
        Returns:
            List[str]: 图片文件路径列表
        """
        import subprocess
        
        # 创建临时目录存放PDF
        temp_dir = tempfile.mkdtemp()
        
        try:
            # 使用LibreOffice将PPTX转换为PDF
            cmd = [
                "libreoffice",
                "--headless",
                "--convert-to", "pdf",
                "--outdir", temp_dir,
                pptx_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode != 0:
                raise RuntimeError(
                    f"LibreOffice转换失败: {result.stderr}\n"
                    "请确保已安装LibreOffice"
                )
            
            # 找到生成的PDF文件
            pdf_filename = os.path.splitext(os.path.basename(pptx_path))[0] + ".pdf"
            pdf_path = os.path.join(temp_dir, pdf_filename)
            
            if not os.path.exists(pdf_path):
                raise RuntimeError("PDF文件生成失败")
            
            # 将PDF转换为图片
            return await self._convert_pdf_to_images(pdf_path, output_dir)
            
        finally:
            # 清理临时目录
            shutil.rmtree(temp_dir, ignore_errors=True)
    
    def _resize_image(self, image: Image.Image) -> Image.Image:
        """
        调整图片尺寸以匹配目标分辨率
        
        保持宽高比，使用黑色背景填充
        
        Args:
            image: 原始PIL图片对象
        
        Returns:
            Image.Image: 调整后的图片
        """
        target_width, target_height = self.target_resolution
        
        # 计算缩放比例(保持宽高比)
        width_ratio = target_width / image.width
        height_ratio = target_height / image.height
        ratio = min(width_ratio, height_ratio)
        
        # 计算新尺寸
        new_width = int(image.width * ratio)
        new_height = int(image.height * ratio)
        
        # 缩放图片
        resized = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # 创建目标尺寸的黑色背景
        background = Image.new("RGB", (target_width, target_height), (0, 0, 0))
        
        # 居中粘贴
        x = (target_width - new_width) // 2
        y = (target_height - new_height) // 2
        background.paste(resized, (x, y))
        
        return background
    
    def _find_poppler_path(self) -> Optional[str]:
        """
        尝试查找Poppler安装路径(Windows)
        
        Returns:
            Optional[str]: Poppler的bin目录路径，未找到返回None
        """
        if sys.platform != "win32":
            return None
        
        # 常见的Poppler安装位置
        possible_paths = [
            r"C:\Program Files\poppler\Library\bin",
            r"C:\Program Files\poppler\bin",
            r"C:\Program Files (x86)\poppler\Library\bin",
            r"C:\Program Files (x86)\poppler\bin",
            r"C:\poppler\Library\bin",
            r"C:\poppler\bin",
            os.path.expanduser(r"~\poppler\Library\bin"),
            os.path.expanduser(r"~\poppler\bin"),
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                return path
        
        return None
    
    def get_slide_count(self, file_path: str) -> int:
        """
        获取PPT/PDF的页数
        
        Args:
            file_path: 文件路径
        
        Returns:
            int: 页数
        """
        ext = get_file_extension(file_path)
        
        if ext == "pdf":
            return self._get_pdf_page_count(file_path)
        elif ext == "pptx":
            return self._get_pptx_slide_count(file_path)
        else:
            raise ValueError(f"不支持的文件格式: .{ext}")
    
    def _get_pdf_page_count(self, pdf_path: str) -> int:
        """获取PDF页数"""
        try:
            from pdf2image import pdfinfo_from_path
            info = pdfinfo_from_path(pdf_path)
            return info.get("Pages", 0)
        except Exception:
            # 如果pdfinfo失败，尝试其他方法
            try:
                from pdf2image import convert_from_path
                images = convert_from_path(pdf_path, first_page=1, last_page=1)
                # 这种方法效率较低，但作为后备方案
                from pdf2image import pdfinfo_from_path
                return pdfinfo_from_path(pdf_path).get("Pages", 0)
            except Exception:
                return 0
    
    def _get_pptx_slide_count(self, pptx_path: str) -> int:
        """获取PPTX幻灯片数量"""
        try:
            from pptx import Presentation
            prs = Presentation(pptx_path)
            return len(prs.slides)
        except Exception:
            return 0

