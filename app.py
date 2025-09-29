from flask import Flask, render_template, request, jsonify, session, send_file
import os,requests,json,uuid
from datetime import datetime
from utils.oss_handler import OSSHandler
from utils.file_processor import FileProcessor
from utils.knowledge_base import KnowledgeBase
from utils.ai_handler import AIHandler
app = Flask(__name__)
app.secret_key = 'your-secret-key-here-change-this'

# 初始化处理器
oss_handler = OSSHandler()
file_processor = FileProcessor()
knowledge_base = KnowledgeBase()
ai_handler = AIHandler()

# 确保必要的目录存在
os.makedirs('uploads', exist_ok=True)
os.makedirs('reports', exist_ok=True)
os.makedirs('knowledge_base', exist_ok=True)


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username')
    password = data.get('password')

    # 简单的admin登录验证
    if username == 'admin' and password == 'admin':
        session['logged_in'] = True
        session['username'] = username
        return jsonify({'success': True, 'message': '登录成功'})
    else:
        return jsonify({'success': False, 'message': '用户名或密码错误'})


@app.route('/logout')
def logout():
    session.clear()
    return jsonify({'success': True})


@app.route('/check_login')
def check_login():
    return jsonify({'logged_in': session.get('logged_in', False)})


@app.route('/upload_files', methods=['POST'])
def upload_files():
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': '请先登录'})

    try:
        files = request.files.getlist('files')
        uploaded_urls = []

        for file in files:
            if file and file.filename:
                # 保存到临时目录
                filename = f"{uuid.uuid4()}_{file.filename}"
                filepath = os.path.join('uploads', filename)
                file.save(filepath)

                # 处理文件
                processed_files = file_processor.process_file(filepath)

                # 上传到OSS
                for processed_file in processed_files:
                    url = oss_handler.upload_file(processed_file)
                    uploaded_urls.append(url)

                    # 清理临时文件
                    if processed_file != filepath:
                        os.remove(processed_file)

                os.remove(filepath)

        return jsonify({'success': True, 'urls': uploaded_urls})

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


@app.route('/knowledge_base/list')
def list_knowledge_base():
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': '请先登录'})

    rules = knowledge_base.list_rules()
    return jsonify({'success': True, 'rules': rules})


@app.route('/knowledge_base/add', methods=['POST'])
def add_knowledge_rule():
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': '请先登录'})

    data = request.json
    rule_name = data.get('rule_name')
    rule_content = data.get('rule_content')

    success = knowledge_base.add_rule(rule_name, rule_content)
    return jsonify({'success': success})


@app.route('/knowledge_base/upload', methods=['POST'])
def upload_knowledge_document():
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': '请先登录'})

    try:
        file = request.files['file']
        if file and file.filename:
            filename = f"{uuid.uuid4()}_{file.filename}"
            filepath = os.path.join('knowledge_base', filename)
            file.save(filepath)

            # 使用AI提取规则
            rules = ai_handler.extract_rules_from_document(filepath)

            # 保存提取的规则
            for rule in rules:
                knowledge_base.add_rule(rule['name'], rule['content'])

            os.remove(filepath)
            return jsonify({'success': True, 'rules_extracted': len(rules)})

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

# 1. 删除规则
@app.route('/knowledge_base/rule/<int:rule_id>', methods=['DELETE'])
def del_rule(rule_id):
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': '未登录'})
    ok = knowledge_base.delete_rule(rule_id)
    return jsonify({'success': ok})

# 2. 修改规则
@app.route('/knowledge_base/rule/<int:rule_id>', methods=['PUT'])
def edit_rule(rule_id):
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': '未登录'})
    data = request.json
    ok = knowledge_base.update_rule(rule_id, data['name'], data['content'])
    return jsonify({'success': ok})

# 3. 仅上传文档 → 返回 URL（不识别）
@app.route('/knowledge_base/upload_doc', methods=['POST'])
def upload_doc():
    """纯上传 Word/TXT → OSS → 返回 URL"""
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': '未登录'})
    f = request.files['file']
    if not f: return jsonify({'success': False, 'message': '无文件'})
    ext = os.path.splitext(f.filename)[1].lower()
    if ext not in ('.docx', '.doc', '.txt'):
        return jsonify({'success': False, 'message': '仅支持 Word/TXT'})
    tmp = os.path.join('uploads', f"{uuid.uuid4()}_{f.filename}")
    f.save(tmp)
    url = oss_handler.upload_file(tmp)
    os.remove(tmp)
    return jsonify({'success': True, 'url': url})

# 4. 识别规则（复用原 extract_rules_from_document，但入口改为 URL）
@app.route('/knowledge_base/extract_from_url', methods=['POST'])
def extract_from_url():
    """前端：拿到 upload_doc 返回的 url 后，再调用此接口识别规则"""
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': '未登录'})

    try:
        data = request.json
        url = data.get('url')
        if not url:
            return jsonify({'success': False, 'message': '缺少 url'})

        # 下载到临时文件
        tmp = os.path.join('uploads', f"{uuid.uuid4()}_doc")

        # 添加详细的下载日志
        print(f"正在下载文档: {url}")
        r = requests.get(url, timeout=30)
        r.raise_for_status()  # 如果下载失败会抛出异常

        with open(tmp, 'wb') as f:
            f.write(r.content)

        print(f"文档下载完成，大小: {os.path.getsize(tmp)} 字节")

        # 调用AI提取规则
        rules = ai_handler.extract_rules_from_document(tmp)
        print(f"AI提取规则完成，提取到 {len(rules)} 条规则")

        # 批量入库
        success_count = 0
        for rule in rules:
            if knowledge_base.add_rule(rule['name'], rule['content']):
                success_count += 1

        os.remove(tmp)

        return jsonify({
            'success': True,
            'count': success_count,
            'total_extracted': len(rules)
        })

    except requests.RequestException as e:
        print(f"下载文件失败: {str(e)}")
        return jsonify({'success': False, 'message': f'下载文件失败: {str(e)}'})
    except Exception as e:
        print(f"规则提取失败: {str(e)}")
        return jsonify({'success': False, 'message': f'规则提取失败: {str(e)}'})


@app.route('/process_with_ai', methods=['POST'])
def process_with_ai():
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': '请先登录'})

    try:
        data = request.json
        file_urls = data.get('file_urls', [])

        # 获取知识库规则
        rules = knowledge_base.list_rules()

        # ===== 新增：自动分流 =====
        if all(url.lower().endswith(('.jpg', '.jpeg', '.png')) for url in file_urls):
            result = ai_handler.process_images(file_urls, rules)   # 图片闭环
        else:
            result = ai_handler.process_documents(file_urls, rules)  # 原逻辑

        # 保存报告
        report_id = f"report_{uuid.uuid4()}.json"
        report_path = os.path.join('reports', report_id)
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        return jsonify({
            'success': True,
            'result': result,
            'report_id': report_id
        })

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


@app.route('/download_report/<report_id>')
def download_report(report_id):
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': '请先登录'})

    report_path = os.path.join('reports', report_id)
    if os.path.exists(report_path):
        return send_file(report_path, as_attachment=True, download_name=f'cnas_report_{report_id}.json')
    else:
        return jsonify({'success': False, 'message': '报告不存在'})


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)