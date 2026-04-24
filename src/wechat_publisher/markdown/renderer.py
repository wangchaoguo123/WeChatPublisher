import html
import mistune
from mistune import HTMLRenderer
from pygments import highlight
from pygments.lexers import get_lexer_by_name, guess_lexer
from pygments.formatters import HtmlFormatter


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
