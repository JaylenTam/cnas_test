import os
from pdf2image import convert_from_path
import PyPDF2
from docx import Document
import tempfile


class FileProcessor:
    def __init__(self):
        self.supported_formats = ['.pdf', '.txt', '.docx', '.doc']

    def process_file(self, file_path):
        """处理上传的文件"""
        file_ext = os.path.splitext(file_path)[1].lower()

        if file_ext not in self.supported_formats:
            raise Exception(f"不支持的文件格式: {file_ext}")

        if file_ext == '.pdf':
            return self._process_pdf(file_path)
        elif file_ext in ['.txt']:
            return [file_path]  # 文本文件直接返回
        elif file_ext in ['.docx', '.doc']:
            return self._process_word(file_path)
        else:
            return [file_path]

    def _process_pdf(self, pdf_path):
        """处理PDF文件，转换为图片"""
        try:
            # 检查是否是扫描版PDF
            is_scanned = self._is_scanned_pdf(pdf_path)

            if is_scanned:
                # 转换为图片
                images = convert_from_path(pdf_path, dpi=300)
                temp_files = []

                for i, image in enumerate(images):
                    temp_file = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False)
                    image.save(temp_file.name, 'JPEG')
                    temp_files.append(temp_file.name)

                return temp_files
            else:
                # 文本PDF直接返回
                return [pdf_path]

        except Exception as e:
            raise Exception(f"PDF处理失败: {str(e)}")

    def _process_word(self, word_path):
        """处理Word文件"""
        try:
            # 可以在这里添加Word文件的特殊处理
            return [word_path]
        except Exception as e:
            raise Exception(f"Word处理失败: {str(e)}")

    def _is_scanned_pdf(self, pdf_path):
        """检查PDF是否是扫描版"""
        try:
            with open(pdf_path, 'rb') as f:
                pdf_reader = PyPDF2.PdfReader(f)

                # 检查前几页是否有文本
                for page_num in range(min(3, len(pdf_reader.pages))):
                    page = pdf_reader.pages[page_num]
                    text = page.extract_text()
                    if text and text.strip():
                        return False

                return True
        except:
            return True