import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import json
import os
import re
import html
import logging
import requests
import mistune
from mistune import HTMLRenderer
from pygments import highlight
from pygments.lexers import get_lexer_by_name, guess_lexer
from pygments.formatters import HtmlFormatter
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from cryptography.fernet import Fernet

# 环境配置：0=生产（启用SSL验证），1=开发（禁用SSL警告）
ENV_MODE = os.environ.get("WECHAT_ENV", "0")

if ENV_MODE != "1":
    requests.packages.urllib3.disable_warnings()

# ===================== 自定义Markdown渲染器 =====================
class HighlightRenderer(HTMLRenderer):
    """自定义渲染器，实现代码高亮和美观样式"""
    def __init__(self):
        super().__init__()
        self.formatter = HtmlFormatter(
            style='monokai',
            noclasses=False,
            linenos=False,
            lineanchors='code-line',
            anchorlinenos=True
        )

    def block_code(self, code, lang=None, info=None):
        """渲染代码块（简化版，兼容微信）"""
        escaped = html.escape(code)
        return f'<pre><code>{escaped}</code></pre>'

    def heading(self, text, level, **attrs):
        """渲染标题，添加美观样式"""
        return f'''
<h{level} class="text-heading font-bold mt-8 mb-4 pb-2 border-b border-gray-200">
    {text}
</h{level}>
'''

    def list_item(self, text):
        """渲染列表项，修复换行问题"""
        return f'<li class="mb-2 pl-2">{text}</li>\n'

    def list(self, text, ordered, **attrs):
        """渲染列表容器"""
        if ordered:
            return f'<ol class="pl-8 mb-6 list-decimal">{text}</ol>\n'
        else:
            return f'<ul class="pl-8 mb-6 list-disc">{text}</ul>\n'

    def paragraph(self, text):
        """渲染段落"""
        return f'<p>{text}</p>\n'

    def link(self, text, url, title=None):
        """渲染链接"""
        return f'<a href="{url}">{text}</a>'

    def image(self, text, url, title=None):
        """渲染图片（直接返回，不加样式）"""
        return f'<p>{text}</p>'

# ===================== 主应用类 =====================
class WeChatPublisher:
    def __init__(self, root):
        self.root = root
        self.root.title("微信公众号文章发布工具")
        
        # 解决Windows中文乱码
        self.default_font = ('Microsoft YaHei UI', 9)
        self.root.option_add("*Font", self.default_font)
        
        # 动态设置窗口大小（根据屏幕尺寸自适应）
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        
        # 计算合理的窗口大小（屏幕的80%宽度，90%高度，最大不超过1250x900）
        window_width = min(int(screen_width * 0.8), 1250)
        window_height = min(int(screen_height * 0.9), 900)
        
        # 设置窗口大小和最小尺寸
        self.root.geometry(f"{window_width}x{window_height}")
        self.root.minsize(700, 600)
        
        # 窗口居中显示
        x_position = (screen_width - window_width) // 2
        y_position = (screen_height - window_height) // 2
        self.root.geometry(f"{window_width}x{window_height}+{x_position}+{y_position}")
        
        # 初始化Markdown解析器
        self.renderer = HighlightRenderer()
        self.md = mistune.create_markdown(
            renderer=self.renderer,
            plugins=['table', 'footnotes'],
            escape=False,
            hard_wrap=True
        )
        
        # 配置变量
        self.appid = tk.StringVar()
        self.appsecret = tk.StringVar()
        
        # 文章变量
        self.title = tk.StringVar()
        self.digest = tk.StringVar()
        self.author = tk.StringVar()
        self.original_url = tk.StringVar()
        
        # 图片变量
        self.image_path = tk.StringVar()
        self.media_id = tk.StringVar()
        
        # 定时发布变量
        self.is_scheduled = tk.BooleanVar()
        self.scheduled_time = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d %H:%M"))
        
        # 初始化调度器
        try:
            self.scheduler = BackgroundScheduler()
            self.scheduler.start()
        except Exception:
            logging.warning("定时任务调度器启动失败")
            self.scheduler = None
        
        # 初始化加密器
        self.cipher = self._get_cipher()
        
        # 定时任务防重入标志
        self._is_publishing = False
        
        # 创建UI
        self.create_widgets()
        
        # 加载配置
        self.load_config()

    def create_widgets(self):
        """创建界面组件"""
        # 主容器
        main_container = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 左侧编辑区
        left_frame = ttk.Frame(main_container, width=400)
        main_container.add(left_frame, weight=45)
        
        # 右侧预览区
        right_frame = ttk.Frame(main_container, width=600)
        main_container.add(right_frame, weight=55)
        
        # ========== 左侧编辑区 ==========
        # 配置区域
        config_frame = ttk.LabelFrame(left_frame, text="账号配置", padding=(5, 5))
        config_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(config_frame, text="AppID:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=3)
        ttk.Entry(config_frame, textvariable=self.appid, width=30).grid(row=0, column=1, padx=5, pady=3)
        ttk.Button(config_frame, text="保存配置", command=self.save_config).grid(row=0, column=2, padx=5)
        
        ttk.Label(config_frame, text="AppSecret:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=3)
        ttk.Entry(config_frame, textvariable=self.appsecret, width=30, show="*").grid(row=1, column=1, padx=5, pady=3)
        ttk.Button(config_frame, text="测试连接", command=self.test_connection).grid(row=1, column=2, padx=5)
        
        # 文章信息区域
        article_info_frame = ttk.LabelFrame(left_frame, text="文章信息", padding=(5, 5))
        article_info_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(article_info_frame, text="标题:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=3)
        ttk.Entry(article_info_frame, textvariable=self.title, width=40).grid(row=0, column=1, columnspan=2, padx=5, pady=3)
        
        ttk.Label(article_info_frame, text="摘要:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=3)
        ttk.Entry(article_info_frame, textvariable=self.digest, width=40).grid(row=1, column=1, columnspan=2, padx=5, pady=3)
        
        ttk.Label(article_info_frame, text="作者:").grid(row=2, column=0, sticky=tk.W, padx=5, pady=3)
        ttk.Entry(article_info_frame, textvariable=self.author, width=20).grid(row=2, column=1, padx=5, pady=3)
        
        ttk.Label(article_info_frame, text="原文链接:").grid(row=2, column=2, sticky=tk.W, padx=5, pady=3)
        ttk.Entry(article_info_frame, textvariable=self.original_url, width=20).grid(row=2, column=3, padx=5, pady=3)
        
        # 封面图片区域
        image_frame = ttk.LabelFrame(left_frame, text="封面图片", padding=(5, 5))
        image_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Button(image_frame, text="选择图片", command=self.select_image).grid(row=0, column=0, padx=5, pady=3)
        ttk.Entry(image_frame, textvariable=self.image_path, width=40, state="readonly").grid(row=0, column=1, padx=5, pady=3)
        ttk.Button(image_frame, text="上传图片", command=self.upload_image).grid(row=0, column=2, padx=5, pady=3)
        
        ttk.Label(image_frame, text="Media ID:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=3)
        self.media_id_entry = ttk.Entry(image_frame, textvariable=self.media_id, width=50, state="readonly")
        self.media_id_entry.grid(row=1, column=1, columnspan=2, padx=5, pady=3, sticky=tk.W)
        
        # Markdown编辑区域
        edit_frame = ttk.LabelFrame(left_frame, text="Markdown编辑", padding=(5, 5))
        edit_frame.pack(fill=tk.X, padx=5, pady=2)
        
        # 编辑区按钮
        btn_frame = ttk.Frame(edit_frame)
        btn_frame.pack(fill=tk.X, pady=2)
        
        ttk.Button(btn_frame, text="导入MD文件", command=self.import_md_file).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="清空内容", command=self.clear_content).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="预览H5", command=self.preview_h5).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="导出HTML", command=self.export_html).pack(side=tk.LEFT, padx=2)
        
        # 编辑框
        self.content_text = scrolledtext.ScrolledText(edit_frame, wrap=tk.WORD, font=('Consolas', 10), height=18)
        self.content_text.pack(fill=tk.BOTH, padx=5, pady=2)
        
        # 发布设置区域
        publish_frame = ttk.LabelFrame(left_frame, text="发布设置", padding=(5, 5))
        publish_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Checkbutton(publish_frame, text="定时发布", variable=self.is_scheduled,
                        command=self.toggle_scheduled).grid(row=0, column=0, padx=5, pady=3, sticky=tk.W)
        
        ttk.Label(publish_frame, text="发布时间:").grid(row=0, column=1, sticky=tk.W, padx=5, pady=3)
        self.time_entry = ttk.Entry(publish_frame, textvariable=self.scheduled_time, state="disabled")
        self.time_entry.grid(row=0, column=2, padx=5, pady=3)
        
        # 发布按钮
        btn_publish_frame = ttk.Frame(publish_frame)
        btn_publish_frame.grid(row=0, column=3, padx=10, pady=3)
        
        ttk.Button(btn_publish_frame, text="保存草稿", command=self.save_draft).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_publish_frame, text="立即发布", command=self.publish_now).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_publish_frame, text="设置定时", command=self.schedule_publish).pack(side=tk.LEFT, padx=2)
        
        # ========== 右侧预览区 ==========
        preview_frame = ttk.LabelFrame(right_frame, text="H5预览", padding=(5, 5))
        preview_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=2)
        
        self.preview_text = scrolledtext.ScrolledText(preview_frame, wrap=tk.WORD, font=('Consolas', 9))
        self.preview_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.preview_text.configure(state='disabled')
        
        # 状态栏
        self.status_var = tk.StringVar(value="就绪 - 请输入Markdown内容")
        self.status_bar = ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    # ========== 基础功能 ==========
    def toggle_scheduled(self):
        """切换定时发布状态"""
        self.time_entry.config(state="normal" if self.is_scheduled.get() else "disabled")

    def load_config(self):
        """加载配置文件（解密读取 AppSecret）"""
        try:
            if os.path.exists("wechat_config.json"):
                with open("wechat_config.json", "r", encoding="utf-8") as f:
                    config = json.load(f)
                    self.appid.set(config.get("appid", ""))
                    
                    encrypted = config.get("appsecret", "")
                    if encrypted:
                        try:
                            decrypted = self.cipher.decrypt(encrypted.encode()).decode()
                            self.appsecret.set(decrypted)
                        except Exception:
                            self.appsecret.set("")
                            logging.warning("AppSecret 解密失败")
                    
                self.status_var.set("配置文件加载成功")
            else:
                self.status_var.set("未找到配置文件，将使用新配置")
        except Exception as e:
            messagebox.showerror("错误", f"加载配置失败：{str(e)}")
            self.status_var.set("配置加载失败")

    def save_config(self):
        """保存配置文件（加密存储 AppSecret）"""
        # 敏感操作二次确认
        if os.path.exists("wechat_config.json"):
            if not messagebox.askyesno("确认", "配置文件已存在，确定要覆盖吗？"):
                return
        
        try:
            appsecret = self.appsecret.get().strip()
            encrypted = self.cipher.encrypt(appsecret.encode()).decode()
            
            config = {
                "appid": self.appid.get().strip(),
                "appsecret": encrypted
            }
            with open("wechat_config.json", "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            messagebox.showinfo("成功", "配置保存成功！")
            self.status_var.set("配置已保存")
        except Exception as e:
            messagebox.showerror("错误", f"保存配置失败：{str(e)}")
            self.status_var.set("配置保存失败")

    # ========== 图片处理 ==========
    def select_image(self):
        """选择封面图片"""
        file_path = filedialog.askopenfilename(
            title="选择封面图片",
            filetypes=[("图片文件", "*.png *.jpg *.jpeg *.gif *.webp"), ("所有文件", "*.*")]
        )
        if file_path:
            # 检查文件大小（微信限制10M）
            file_size = os.path.getsize(file_path) / 1024 / 1024
            if file_size > 10:
                messagebox.showwarning("警告", f"图片大小{file_size:.2f}MB，超过微信10M限制！")
                return
            self.image_path.set(file_path)
            self.status_var.set(f"已选择图片：{os.path.basename(file_path)}")

    def upload_image(self):
        """上传图片到微信素材库"""
        if not self.image_path.get():
            messagebox.showwarning("警告", "请先选择图片！")
            return
        
        token = self.get_access_token()
        if not token:
            return
        
        try:
            url = f"https://api.weixin.qq.com/cgi-bin/material/add_material?access_token={token}&type=image"
            
            with open(self.image_path.get(), "rb") as f:
                files = {"media": f}
                safe_title = html.escape(self.title.get() or "封面图片")
                data = {
                    "description": json.dumps({
                        "title": safe_title,
                        "introduction": "公众号文章封面图片"
                    }, ensure_ascii=False)
                }
                
                response = requests.post(url, files=files, data=data, timeout=30, verify=(ENV_MODE == "0"))
                result = response.json()
            
            if "media_id" in result:
                self.media_id.set(result["media_id"])
                messagebox.showinfo("成功", "图片上传成功！")
                self.status_var.set("图片上传成功，Media ID已更新")
            else:
                messagebox.showerror("错误", f"图片上传失败：{result.get('errmsg', '未知错误')}")
                self.status_var.set("图片上传失败")
                
        except Exception as e:
            messagebox.showerror("错误", f"上传图片异常：{str(e)}")
            self.status_var.set("图片上传异常")

    # ========== Markdown处理 ==========
    def import_md_file(self):
        """导入Markdown文件"""
        try:
            file_path = filedialog.askopenfilename(
                title="选择Markdown文件",
                filetypes=[("Markdown文件", "*.md *.markdown *.mdx"), ("所有文件", "*.*")]
            )
            if file_path:
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                self.content_text.delete("1.0", tk.END)
                self.content_text.insert(tk.END, content)
                self.content_text.update_idletasks()
                self.status_var.set(f"已导入文件：{os.path.basename(file_path)}")
                messagebox.showinfo("成功", "Markdown文件导入成功！")
                # 自动预览（在提示之后）
                self.preview_h5()
        except Exception as e:
            messagebox.showerror("错误", f"导入失败：{str(e)}")
            self.status_var.set("文件导入失败")

    def clear_content(self):
        """清空编辑内容"""
        if messagebox.askyesno("确认", "确定要清空所有内容吗？"):
            self.content_text.delete("1.0", tk.END)
            self.status_var.set("内容已清空")

    def convert_markdown_to_html(self):
        """将Markdown转换为美观的H5 HTML"""
        content = self.content_text.get("1.0", tk.END)
        # 保留原始内容，只检查是否真的为空
        if not content.strip():
            return ""
        
        # 预处理：修复换行和格式问题
        content = self.preprocess_markdown(content)
        
        # 转换Markdown到HTML
        body_html = self.md(content)
        
        # 转义用户输入（防止XSS）
        safe_title = html.escape(self.title.get() or "文章标题")
        safe_author = html.escape(self.author.get() or "")
        safe_digest = html.escape(self.digest.get() or "")
        safe_url = html.escape(self.original_url.get() or "")
        
        # 构建完整的H5页面
        full_html = f'''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{safe_title}</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://cdn.jsdelivr.net/npm/font-awesome@4.7.0/css/font-awesome.min.css" rel="stylesheet">
    <script>
        tailwind.config = {{
            theme: {{
                extend: {{
                    colors: {{
                        primary: '#165DFF',
                    }},
                    fontFamily: {{
                        sans: ['Inter', 'system-ui', 'sans-serif'],
                        mono: ['Consolas', 'Monaco', 'monospace'],
                    }},
                }}
            }}
        }}
    </script>
    <style type="text/tailwindcss">
        @layer utilities {{
            .text-heading {{
                color: #1f2937;
            }}
            .leading-relaxed {{
                line-height: 1.8;
            }}
            .code-block-wrapper {{
                font-family: 'Consolas', 'Monaco', monospace;
            }}
        }}
        
        /* 代码高亮样式 */
        {self.renderer.formatter.get_style_defs('.highlight')}
        
        /* 基础样式 */
        body {{
            font-family: 'Microsoft YaHei UI', 'Inter', sans-serif;
            line-height: 1.6;
            color: #374151;
            background-color: #f9fafb;
            padding: 20px;
            max-width: 800px;
            margin: 0 auto;
        }}
        
        .article-container {{
            background: white;
            padding: 40px;
            border-radius: 12px;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
            margin: 20px auto;
        }}
        
        /* 表格样式 */
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 1.5rem 0;
        }}
        
        th, td {{
            padding: 0.75rem;
            border: 1px solid #e5e7eb;
            text-align: left;
        }}
        
        th {{
            background-color: #f9fafb;
            font-weight: 600;
        }}
        
        tr:nth-child(even) {{
            background-color: #f9fafb;
        }}
    </style>
</head>
<body>
    <div class="article-container">
        <header class="mb-10 text-center">
            <h1 class="text-3xl md:text-4xl font-bold text-gray-800 mb-4">{safe_title}</h1>
            {f'<p class="text-gray-500 mb-2">作者：{safe_author}</p>' if self.author.get() else ''}
            {f'<p class="text-gray-400 text-sm">摘要：{safe_digest}</p>' if self.digest.get() else ''}
        </header>
        
        <main class="prose max-w-none">
            {body_html}
        </main>
        
        <footer class="mt-12 pt-6 border-t border-gray-200 text-center text-gray-500">
            <p>© {datetime.now().year} {safe_author or "未知作者"}</p>
            {f'<p class="mt-2"><a href="{safe_url}" class="text-primary hover:underline">原文链接</a></p>' if self.original_url.get() else ''}
        </footer>
    </div>
</body>
</html>
'''
        return full_html

    def _get_article_content(self):
        """获取仅文章内容部分（用于微信发布）"""
        content = self.content_text.get("1.0", tk.END)
        if not content.strip():
            return ""
        
        content = self.preprocess_markdown(content)
        body_html = self.md(content)
        
        # 清理HTML，移除微信不支持的内容
        body_html = self._clean_html_for_wechat(body_html)
        
        # 检查并截断内容长度（微信限制2万字符）
        if len(body_html) > 20000:
            body_html = body_html[:20000]
        
        safe_title = html.escape(self.title.get() or "文章标题")
        safe_author = html.escape(self.author.get() or "")
        
        article_content = f'''
<h1 class="rich_media_title" id="activity-name">{safe_title}</h1>
<p class="rich_media_meta text_ellipsis">
    <span class="rich_media_meta_nickname">{safe_author}</span>
</p>
<div class="rich_media_content" id="js_content">
    {body_html}
</div>
'''
        return article_content
    
    def _clean_html_for_wechat(self, html_content):
        """清理HTML，移除微信不支持的标签和属性"""
        import re
        # 移除所有 class 属性
        html_content = re.sub(r'\s+class="[^"]*"', '', html_content)
        
        # 移除 style 属性
        html_content = re.sub(r'\s+style="[^"]*"', '', html_content)
        
        # 移除 on* 事件属性
        html_content = re.sub(r'\s+on\w+="[^"]*"', '', html_content)
        
        # 移除 data-* 属性
        html_content = re.sub(r'\s+data-\w+="[^"]*"', '', html_content)
        
        # 移除 id 属性
        html_content = re.sub(r'\s+id="[^"]*"', '', html_content)
        
        # 移除外部图片URL（微信只支持素材库图片）
        # 暂时移除所有图片
        html_content = re.sub(r'<img[^>]*>', '', html_content)
        
        # 移除小程序相关标签
        html_content = re.sub(r'<mp-[^>]*>.*?</mp-[^>]*>', '', html_content, flags=re.DOTALL)
        
        return html_content

    def preprocess_markdown(self, content):
        """预处理Markdown，修复格式问题"""
        # 统一换行符
        content = content.replace('\r\n', '\n').replace('\r', '\n')
        
        # 修复列表项后的换行
        content = re.sub(r'(\n\s*[-*+]\s+.*?)(?=\n\s*[-*+]\s+)', r'\1\n', content, flags=re.DOTALL)
        content = re.sub(r'(\n\s*\d+\.\s+.*?)(?=\n\s*\d+\.\s+)', r'\1\n', content, flags=re.DOTALL)
        
        # 确保代码块前后有空白行
        content = re.sub(r'([^\n])```(\w+)?\n', r'\1\n```\2\n', content)
        content = re.sub(r'\n```([^\n])', r'\n```\n\1', content)
        
        # 移除多余空行
        content = re.sub(r'\n{3,}', '\n\n', content)
        
        return content

    def preview_h5(self):
        """预览H5效果"""
        try:
            html = self.convert_markdown_to_html()
            
            # 先启用编辑再写入，写完再禁用
            self.preview_text.configure(state='normal')
            self.preview_text.delete("1.0", tk.END)
            if html:
                self.preview_text.insert(tk.END, html)
                self.status_var.set("H5预览已更新 - 样式已优化")
            else:
                self.status_var.set("H5预览 - 暂无内容")
            self.preview_text.configure(state='disabled')
        except Exception as e:
            # 显示详细错误信息
            import traceback
            error_detail = traceback.format_exc()
            messagebox.showerror("错误", f"预览失败：{str(e)}\n\n详情：{error_detail}")
            self.status_var.set(f"预览失败：{str(e)}")

    def export_html(self):
        """导出美化的HTML文件"""
        html = self.convert_markdown_to_html()
        if not html:
            return
        
        try:
            file_path = filedialog.asksaveasfilename(
                title="保存H5文件",
                defaultextension=".html",
                filetypes=[("HTML文件", "*.html *.htm"), ("所有文件", "*.*")],
                initialfile=self.title.get() or "article_" + datetime.now().strftime("%Y%m%d")
            )
            
            if file_path:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(html)
                self.status_var.set(f"HTML已导出：{os.path.basename(file_path)}")
                messagebox.showinfo("成功", f"HTML文件已保存到：\n{file_path}")
                
                # 询问是否打开文件
                if messagebox.askyesno("提示", "是否立即打开文件？"):
                    os.startfile(file_path)
                    
        except Exception as e:
            messagebox.showerror("错误", f"导出失败：{str(e)}")
            self.status_var.set(f"导出失败：{str(e)}")

    # ========== 微信接口 ==========
    @staticmethod
    def get_current_ip():
        """获取当前网络的外网 IP 地址"""
        import json
        ip_services = [
            "https://api.ipify.org?format=json",
            "https://icanhazip.com",
            "https://ifconfig.me/ip",
            "https://checkip.amazonaws.com",
        ]
        
        for service in ip_services:
            try:
                response = requests.get(service, timeout=5)
                if response.status_code == 200:
                    try:
                        return response.json().get("ip")
                    except json.JSONDecodeError:
                        return response.text.strip()
            except Exception:
                continue
        return None

    @staticmethod
    def _get_error_hint(errcode: int) -> str:
        """根据微信错误码返回建议提示"""
        hints = {
            -1: "系统繁忙，请稍后重试",
            40001: "AppSecret 错误，请检查 AppSecret 是否正确",
            40002: "请求参数错误，请检查参数",
            40013: "AppID 错误，请检查 AppID 是否正确",
            40125: "AppSecret 错误，请检查 AppSecret 是否正确",
            41002: "AppSecret 错误，请检查 AppSecret 是否正确",
            41004: "公众号/小程序不存在，请检查 AppID",
            42001: "Access token 已过期，请重新获取",
            48001: "API 功能未授权，请确认公众号已开通相关接口权限",
            40164: "IP 不在白名单，请将本机 IP 添加到微信公众号后台",
        }
        return hints.get(errcode, f"未知错误码 [{errcode}]，请查阅微信官方文档")

    def get_access_token(self):
        """获取微信Access Token（改进版）"""
        appid = self.appid.get().strip()
        appsecret = self.appsecret.get().strip()
        
        if not appid or not appsecret:
            messagebox.showwarning("警告", "请先填写AppID和AppSecret！")
            return None
        
        # AppID 格式校验（微信 AppID 通常以 wx 开头）
        if not appid.startswith('wx'):
            messagebox.showwarning("警告", "AppID 格式错误，应以 wx 开头！")
            return None
        
        try:
            url = "https://api.weixin.qq.com/cgi-bin/token"
            params = {
                "grant_type": "client_credential",
                "appid": appid,
                "secret": appsecret
            }
            
            response = requests.get(url, params=params, timeout=15, verify=(ENV_MODE == "0"))
            result = response.json()
            
            if "access_token" in result:
                return result["access_token"]
            else:
                # 完整错误信息
                errcode = result.get("errcode", -1)
                errmsg = result.get("errmsg", "Unknown error")
                error_msg = f"微信API错误 [{errcode}]: {errmsg}"
                
                # IP 白名单相关错误码，显示当前 IP
                if errcode in (-1, 40013, 40125, 41002, 48001, 40164):
                    current_ip = self.get_current_ip()
                    if current_ip:
                        ip_msg = f"\n\n您当前的IP地址: {current_ip}"
                        hint_msg = f"\n请添加IP到微信公众号后台: 设置与开发 - 安全中心 - IP白名单"
                        messagebox.showerror("错误", error_msg + ip_msg + hint_msg)
                    else:
                        messagebox.showerror("错误", error_msg + "\n\n无法获取当前IP地址，请检查网络连接")
                else:
                    # 针对常见错误码提供友好提示
                    hint = self._get_error_hint(errcode)
                    messagebox.showerror("错误", error_msg + f"\n\n建议: {hint}")
                return None
                
        except requests.exceptions.RequestException as e:
            messagebox.showerror("错误", f"网络请求失败：{str(e)}")
            return None
        except Exception as e:
            messagebox.showerror("错误", f"获取Token异常：{str(e)}")
            return None

    def test_connection(self):
        """测试微信接口连接"""
        token = self.get_access_token()
        if token:
            messagebox.showinfo("成功", "微信接口连接测试成功！")
            self.status_var.set("接口连接正常")

    def save_draft(self):
        """保存本地草稿（增强版）"""
        if not messagebox.askyesno("确认", "确定要保存草稿吗？"):
            return
        
        # 检查是否有内容可保存
        content = self.content_text.get("1.0", tk.END).strip()
        title = self.title.get().strip()
        if not content and not title:
            messagebox.showwarning("警告", "没有内容可保存！")
            return
        
        try:
            draft_id = datetime.now().strftime("%H%M%S")
            draft_data = {
                "draft_id": draft_id,
                "title": self.title.get().strip(),
                "digest": self.digest.get().strip(),
                "author": self.author.get().strip(),
                "original_url": self.original_url.get().strip(),
                "content": self.content_text.get("1.0", tk.END),
                "media_id": self.media_id.get().strip(),
                "create_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "html_content": self.convert_markdown_to_html()
            }
            
            # 确保草稿目录存在
            if not os.path.exists("drafts"):
                os.makedirs("drafts")
            
            file_path = f"drafts/draft_{draft_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(draft_data, f, ensure_ascii=False, indent=2)
            
            messagebox.showinfo("成功", f"草稿保存成功！\n草稿ID：{draft_id}")
            self.status_var.set(f"草稿已保存 - ID: {draft_id}")
            
        except Exception as e:
            messagebox.showerror("错误", f"保存草稿失败：{str(e)}")
            self.status_var.set(f"草稿保存失败：{str(e)}")

    def publish_now(self):
        """立即发布文章"""
        # 敏感操作二次确认
        if not messagebox.askyesno("确认发布", "确定要发布文章到微信公众号吗？"):
            return
        
        # 参数校验
        title = self.title.get().strip()
        if not title:
            messagebox.showwarning("警告", "请填写文章标题！")
            return
        
        # 标题长度校验（微信限制64字）
        if len(title) > 64:
            messagebox.showwarning("警告", f"标题不能超过64字，当前{len(title)}字！")
            return
            
        media_id = self.media_id.get().strip()
        if not media_id:
            messagebox.showwarning("警告", "请先上传封面图片获取Media ID！")
            return
        
        # Media ID 格式校验
        if not re.match(r'^[a-zA-Z0-9_-]{10,64}$', media_id):
            messagebox.showwarning("警告", "Media ID 格式无效，请重新上传封面图片！")
            return
            
        # 获取仅文章内容部分（不含完整HTML页面结构）
        html_content = self._get_article_content()
        if not html_content:
            return
            
        token = self.get_access_token()
        if not token:
            return
        
        try:
            # 构建草稿数据
            digest = self.digest.get().strip() or title[:120]
            if len(digest) > 120:
                digest = digest[:120]
            
            draft_data = {
                "articles": [{
                    "title": title,
                    "author": self.author.get().strip() or "",
                    "digest": digest,
                    "content": html_content,
                    "content_source_url": self.original_url.get().strip() or "",
                    "thumb_media_id": media_id,
                    "show_cover_pic": 1,
                    "need_open_comment": 1,
                    "only_fans_can_comment": 0
                }]
            }
            
            # 调试：打印发送的数据
            print("=== 发送的草稿数据 ===")
            print(f"title: {title}")
            print(f"author: {self.author.get().strip()}")
            print(f"digest: {digest}")
            print(f"content长度: {len(html_content)}")
            print(f"content前500字符: {html_content[:500]}")
            print(f"media_id: {media_id}")
            
            # 创建草稿
            draft_url = f"https://api.weixin.qq.com/cgi-bin/draft/add?access_token={token}"
            headers = {"Content-Type": "application/json; charset=utf-8"}
            draft_response = requests.post(
                draft_url,
                data=json.dumps(draft_data, ensure_ascii=False, separators=(',', ':')).encode('utf-8'),
                headers=headers,
                timeout=20,
                verify=(ENV_MODE == "0")
            )
            
            draft_result = draft_response.json()
            
            # 调试：打印API响应
            print("=== 微信API响应 ===")
            print(f"状态码: {draft_response.status_code}")
            print(f"响应内容: {draft_result}")
            
            if "draft_id" in draft_result:
                # 发布草稿
                publish_url = f"https://api.weixin.qq.com/cgi-bin/freepublish/submit?access_token={token}"
                publish_data = {"draft_id": draft_result["draft_id"]}
                publish_response = requests.post(
                    publish_url,
                    data=json.dumps(publish_data, ensure_ascii=False).encode('utf-8'),
                    headers=headers,
                    timeout=20,
                    verify=(ENV_MODE == "0")
                )
                
                publish_result = publish_response.json()
                
                if "publish_id" in publish_result:
                    messagebox.showinfo("成功", f"文章发布成功！\n发布ID：{publish_result['publish_id']}")
                    self.status_var.set(f"发布成功 - ID: {publish_result['publish_id']}")
                else:
                    messagebox.showerror("错误", f"发布失败：{publish_result.get('errmsg', '未知错误')}")
            else:
                messagebox.showerror("错误", f"创建草稿失败：{draft_result.get('errmsg', '未知错误')}")
                
        except Exception as e:
            messagebox.showerror("错误", f"发布异常：{str(e)}")
            self.status_var.set(f"发布异常：{str(e)}")

    def schedule_publish(self):
        """设置定时发布"""
        if not self.is_scheduled.get():
            messagebox.showwarning("警告", "请先勾选定时发布！")
            return
        
        if not self.scheduler:
            messagebox.showwarning("警告", "定时任务调度器启动失败，无法设置定时发布！")
            return
        
        # 定时发布确认
        if not messagebox.askyesno("确认", "确定要设置定时发布吗？"):
            return
            
        time_str = self.scheduled_time.get().strip()
        if not time_str:
            messagebox.showwarning("警告", "请填写发布时间！")
            return
            
        try:
            run_date = datetime.strptime(time_str, "%Y-%m-%d %H:%M")
            if run_date < datetime.now():
                messagebox.showwarning("警告", "发布时间不能早于当前时间！")
                return
                
            # 移除现有任务
            if self.scheduler.get_job('publish_job'):
                self.scheduler.remove_job('publish_job')
            
            # 添加新任务（使用防重入方法）
            self.scheduler.add_job(
                self._publish_scheduled,
                'date',
                run_date=run_date,
                id='publish_job',
                misfire_grace_time=300
            )
            
            messagebox.showinfo("成功", f"定时发布已设置：\n{time_str}")
            self.status_var.set(f"定时任务已创建 - {time_str}")
            
        except ValueError:
            messagebox.showerror("错误", "时间格式错误！请使用：YYYY-MM-DD HH:MM")
        except Exception as e:
            messagebox.showerror("错误", f"设置定时失败：{str(e)}")

    def _publish_scheduled(self):
        """定时发布（带防重入保护）"""
        if self._is_publishing:
            logging.warning("发布任务正在执行中，跳过本次调度")
            return
        self._is_publishing = True
        try:
            self.publish_now()
        finally:
            self._is_publishing = False

    def _get_cipher(self):
        """获取 Fernet 加密器（优先环境变量，后备密钥文件）"""
        env_key = os.environ.get("WECHAT_FERNET_KEY")
        if env_key:
            try:
                return Fernet(env_key.encode())
            except Exception:
                logging.warning("环境变量密钥格式无效，回退到密钥文件")
        
        key_file = "wechat_key.key"
        if os.path.exists(key_file):
            try:
                with open(key_file, "rb") as f:
                    return Fernet(f.read())
            except Exception:
                pass
        
        key = Fernet.generate_key()
        try:
            with open(key_file, "wb") as f:
                f.write(key)
            logging.info("已生成新的加密密钥")
        except Exception:
            logging.warning("无法写入密钥文件")
        return Fernet(key)

    def on_closing(self):
        """窗口关闭处理"""
        if self.scheduler and self.scheduler.running:
            self.scheduler.shutdown(wait=False)
        self.root.destroy()

# ===================== 主程序 =====================
if __name__ == "__main__":
    # 安装依赖提示
    print("""
    所需依赖安装命令：
    pip install requests mistune pygments apscheduler cryptography
    """)
    
    root = tk.Tk()
    app = WeChatPublisher(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    
    # 设置图标（可选）
    try:
        root.iconbitmap(default="icon.ico")
    except Exception:
        pass
    
    root.mainloop()