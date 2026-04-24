import html
import re
from datetime import datetime
import mistune
from .renderer import HighlightRenderer


class MarkdownConverter:
    """Markdown 转换类，用于将 Markdown 转换为 HTML"""
    def __init__(self):
        self.renderer = HighlightRenderer()
        self.md = mistune.create_markdown(
            renderer=self.renderer,
            plugins=['table', 'footnotes'],
            escape=False,
            hard_wrap=True
        )

    def convert_markdown_to_html(self, content, title="", author="", digest="", original_url=""):
        """将Markdown转换为美观的H5 HTML"""
        # 保留原始内容，只检查是否真的为空
        if not content.strip():
            return ""
        
        # 预处理：修复换行和格式问题
        content = self.preprocess_markdown(content)
        
        # 转换Markdown到HTML
        body_html = self.md(content)
        
        # 转义用户输入（防止XSS）- 统一处理默认值
        safe_title = html.escape(title) if title else "文章标题"
        safe_author = html.escape(author) if author else ""
        safe_digest = html.escape(digest) if digest else ""
        safe_url = html.escape(original_url) if original_url else ""
        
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
            {f'<p class="text-gray-500 mb-2">作者：{safe_author}</p>' if author else ''}
            {f'<p class="text-gray-400 text-sm">摘要：{safe_digest}</p>' if digest else ''}
        </header>
        
        <main class="prose max-w-none">
            {body_html}
        </main>
        
        <footer class="mt-12 pt-6 border-t border-gray-200 text-center text-gray-500">
            <p>© {datetime.now().year} {safe_author or "未知作者"}</p>
            {f'<p class="mt-2"><a href="{safe_url}" class="text-primary hover:underline">原文链接</a></p>' if original_url else ''}
        </footer>
    </div>
</body>
</html>
'''
        return full_html

    def _get_article_content(self, content, title="", author=""):
        """获取仅文章内容部分（用于微信发布）"""
        if not content.strip():
            return ""
        
        content = self.preprocess_markdown(content)
        body_html = self.md(content)
        
        # 清理HTML，移除微信不支持的内容
        body_html = self._clean_html_for_wechat(body_html)
        
        # 检查并截断内容长度（微信限制2万字符）
        if len(body_html) > 20000:
            body_html = body_html[:20000]
        
        # 统一处理默认值确保转义
        safe_title = html.escape(title) if title else "文章标题"
        safe_author = html.escape(author) if author else ""
        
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
