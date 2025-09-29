# ai_handler.py
import openai
import requests
import json
import os
import base64
import uuid
import mimetypes
from datetime import datetime
from PIL import Image
from .oss_handler import OSSHandler
class AIHandler:
    def __init__(self):
        # ----------- DeepSeek -----------
        self.deepseek_api_key = 'sk-101f63beac15459ba1d69d67ff1960d6'
        self.deepseek_base_url = 'https://api.deepseek.com/v1'
        self.ds_client = openai.OpenAI(
            api_key=self.deepseek_api_key,
            base_url=self.deepseek_base_url
        )

        # ----------- Kimi (Moonshot) --------
        self.kimi_api_key = 'sk-SLmPTf7jkwqAoEOK1DHO1ltcdCQYB3GFcWMafjcVz7sk5PTi'
        self.kimi_client = openai.OpenAI(
            api_key=self.kimi_api_key,
            base_url='https://api.moonshot.cn/v1'
        )
        self.oss = OSSHandler()

    def _upload_local_file(self, local_path: str) -> str:
        if not local_path or not os.path.isfile(local_path):
            raise ValueError(f"待上传文件不存在或路径异常：{local_path}")
        return self.oss.upload_file(local_path)

    # 1. 把本地文件扔 OSS，返回 url
    def _upload_local_file(self, local_path: str) -> str:
        # 直接复用你已有的 oss_handler.upload_file()
        return self.oss.upload_file(local_path)

    # 2. 纯文本 → DeepSeek 出报告
    def _process_text_stream(self, text: str, rules: list, file_urls: list):
        knowledge = self._build_knowledge_content(rules)
        prompt = f"""以下内容为 OCR 或纯文本，请按 CNAS 规则做审核：
    {knowledge}

    文本内容：
    {text}
    """
        resp = self.ds_client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": "你是 CNAS 文件处理专家。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=4000
        )
        return {
            "success": True,
            "report": resp.choices[0].message.content,
            "processed_at": datetime.now().isoformat(),
            "file_urls": file_urls,
            "knowledge_rules_used": len(rules),
            "ocr_raw": text
        }

    # ------------------------------------------------------------------
    # 1. 图片 → Kimi 视觉 OCR（轮胎编号、新旧程度等）
    # ------------------------------------------------------------------
    def ocr_image(self, oss_url: str) -> str:
        """OSS 图片地址 → Kimi 视觉模型 → 文字描述"""
        r = requests.get(oss_url, timeout=30)
        b64 = base64.b64encode(r.content).decode()
        ext = oss_url.split('.')[-1].lower().replace('jpg', 'jpeg')
        image_url = f"data:image/{ext};base64,{b64}"

        resp = self.kimi_client.chat.completions.create(
            model="moonshot-v1-128k-vision-preview",
            messages=[
                {"role": "system",
                 "content": "你是CNAS文件检测专家，请根据网上的Cnas规则，对图片合集进行规则判断，一定要每一张图片都要进行描述，比如有10张图片，那么10张图片都要描述"
                            "并且输入识别到的内容是什么，如果有违规的内容，请按照按条列出。"},
                {"role": "user",
                 "content": [{"type": "image_url", "image_url": {"url": image_url}},
                             {"type": "text", "text": "请详细输出文字与视觉信息。"}]}
            ],
            temperature=0.2
        )
        return resp.choices[0].message.content

    # -----------------------------
    # 工具：任何文件 → 长图
    # -----------------------------
    def _file_to_long_image(self, file_path: str) -> str:
        """
        把 .pdf/.doc/.docx 先统一转成一张长图，返回本地图片路径
        供后续 kimi vision 使用
        """
        ext = os.path.splitext(file_path)[1].lower()
        tmp_dir = "temp_vis"
        os.makedirs(tmp_dir, exist_ok=True)
        out_img = os.path.join(tmp_dir, f"{uuid.uuid4()}.jpg")

        # 1) PDF → 逐页转图 → 纵向拼长图
        if ext == ".pdf":
            from pdf2image import convert_from_path
            pages = convert_from_path(file_path, dpi=200)
            if len(pages) == 1:
                pages[0].save(out_img, "JPEG", quality=95)
            else:
                total_height = sum(p.height for p in pages)
                max_width = max(p.width for p in pages)
                long = Image.new("RGB", (max_width, total_height), "white")
                y = 0
                for p in pages:
                    long.paste(p, (0, y))
                    y += p.height
                long.save(out_img, "JPEG", quality=95)
            return out_img

        # 2) Word → 直接用 python-docx 转 HTML → 再截图（极简方案）
        #    如果你机器已经装好了 libreoffice，也可以 subprocess 调它直接 PDF → 长图
        if ext in (".docx", ".doc"):
            # 这里给出一个【纯 Python 无依赖】的偷懒方案：
            # word → html → 用 imgkit 或 selenium 截图（略）
            # 为了让你 5 分钟跑通，下面用「临时人工标记」方式：
            # 提示用户“请先手动把 Word 另存为 PDF 再上传”，
            # 或者你自己在服务器装 libreoffice，一句话命令：
            #   soffice --headless --convert-to pdf xxx.docx
            # 然后再走上面的 PDF 分支即可。
            # 下面代码演示：直接抛异常，引导前端
            raise RuntimeError(
                "检测到 Word 文件，服务端已启用 vision 模型，"
                "但需先转 PDF。请手动把 Word 另存为 PDF 后重新上传，"
                "或让运维在服务器安装 libreoffice 以实现自动转换。"
            )

        # 3)  txt 不进这里
        return None

    # ------------------------------------------------------------------
    # 2. 文档 → 内容字符串（图片型 PDF 自动转图 → OCR）
    # ------------------------------------------------------------------
    def _read_file_content(self, file_path):
        ext = os.path.splitext(file_path)[1].lower()

        # 1) 图片型 PDF：逐页转图 → 视觉 OCR
        if ext == '.pdf':
            from pdf2image import convert_from_path
            images = convert_from_path(file_path, dpi=300)
            pages = []
            os.makedirs('temp', exist_ok=True)
            for img in images:
                tmp = os.path.join('temp', f'{uuid.uuid4()}.jpg')
                img.save(tmp, 'JPEG')
                pages.append(self.ocr_image(tmp))
                os.remove(tmp)
            return '\n'.join(pages)

        # 2) 纯文本
        if ext == '.txt':
            with open(file_path, encoding='utf-8') as f:
                return f.read()

        # 3) Word
        if ext in ('.docx', '.doc'):
            return f"[Word文件: {file_path}]"

        return f"[文件: {file_path}]"

    # ------------------------------------------------------------------
    # 3. 从文档提取规则（DeepSeek）
    # ------------------------------------------------------------------
    def extract_rules_from_document(self, file_path):
        try:
            content = self._read_file_content(file_path)
            prompt = f"""请从以下文档内容中提取CNAS相关的检测规则和标准，请以JSON格式返回，格式如下：
            [
                {{"name": "规则名称", "content": "规则详细内容"}}
            ]
            文档内容：
            {content}
            """
            resp = self.ds_client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": "你是一个专业的文档分析助手，专门提取技术标准和管理规则。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3
            )
            return json.loads(resp.choices[0].message.content)
        except Exception as e:
            print(f"规则提取失败: {str(e)}")
            return []

    # ------------------------------------------------------------------
    # 4. 批量 URL → CNAS 审核报告（DeepSeek）
    # ------------------------------------------------------------------
    def process_documents(self, file_urls: list, rules: list):
        """
        分流入口：txt -> 文本模型；pdf -> vision 长图
        """
        try:
            # ---- ① 先拉第一个文件探路 ----
            sample_url = file_urls[0]
            # 先解析原始文件名里的扩展名
            ext_guess = mimetypes.guess_extension(
                requests.head(sample_url).headers.get('Content-Type', '')
            ) or '.pdf'  # 默认兜底
            tmp = os.path.join("uploads", f"{uuid.uuid4()}_sample{ext_guess}")
            print(f"[分流] 开始下载 {sample_url}")
            r = requests.get(sample_url, timeout=30)
            r.raise_for_status()
            with open(tmp, "wb") as f:
                f.write(r.content)
            print(f"[分流] 已落盘 {tmp}，大小={os.path.getsize(tmp)}字节")

            ext = os.path.splitext(tmp)[1].lower()
            print(f"[分流] 识别扩展名 -> {ext}")

            # ---- ② txt 分支 ----
            if ext == ".txt":
                with open(tmp, encoding="utf-8") as f:
                    text = f.read()
                os.remove(tmp)
                return self._process_text_stream(text, rules, file_urls)

            # ---- ③ pdf / word 分支 → 先转长图 ----
            long_img_path = self._file_to_long_image(tmp)
            print(f"[分流] 长图生成完毕 -> {long_img_path}")
            if long_img_path is None:  # 兜底
                raise RuntimeError("_file_to_long_image 返回 None，请检查实现")
            os.remove(tmp)  # 原文件已无用

            # ---- ④ 长图上传 OSS ----
            oss_url = self._upload_local_file(long_img_path)
            print(f"[分流] 长图已传 OSS -> {oss_url}")
            os.remove(long_img_path)

            # ---- ⑤ 用 vision 识别文字 → 再走文本审核 ----
            vision_text = self.ocr_image(oss_url)
            print(f"[分流] vision 返回文字长度={len(vision_text)}")
            return self._process_text_stream(vision_text, rules, file_urls)

        except Exception as e:
            print("[分流] 异常捕获 ->", e)
            return {"success": False, "error": str(e)}

    # ------------------------------------------------------------------
    # 5. 工具：拼接知识库文本
    # ------------------------------------------------------------------
    def _build_knowledge_content(self, rules):
        if not rules:
            return "暂无知识库规则"
        content = []
        for rule in rules:
            content.append(f"规则名称: {rule['name']}")
            content.append(f"规则内容: {rule['content']}")
            content.append("-" * 50)
        return "\n".join(content)

        # ------------------------------------------------------------------
        # 6. 图片 URL 列表 → OCR → 规则抽取 → CNAS 审核（一键闭环）
        # ------------------------------------------------------------------
    def process_images(self, image_urls, rules):
        """
        专供图片型文件调用：
        1. 对每张图片做 Kimi OCR
        2. 合并全部 OCR 文本
        3. 走已有 process_documents 逻辑输出审核报告
        """
        ocr_texts = []
        for url in image_urls:
            ocr_texts.append(self.ocr_image(url))
            full_text = '\n'.join(ocr_texts)

            # 用 DeepSeek 出审核报告（复用已有提示词）
            knowledge = self._build_knowledge_content(rules)
            prompt = f"""用户上传的是图片型检测报告，OCR 内容如下：
        {full_text}

        用户知识库：
        {knowledge}

        请按以下格式输出 CNAS 审核报告：
        1. 文件概述
        2. 检测要点和对应规则
        3. 审核结果（逐项）
        4. 不符合项及建议
        5. 总体评价
        """
            # ↓↓↓ 这一行必须顶格（与上一行 prompt 对齐）
            resp = self.ds_client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": "你是 CNAS 文件处理专家。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=4000
            )
            return {
                'success': True,
                'report': resp.choices[0].message.content,
                'processed_at': datetime.now().isoformat(),
                'file_urls': image_urls,
                'knowledge_rules_used': len(rules),
                'ocr_raw': full_text
            }

