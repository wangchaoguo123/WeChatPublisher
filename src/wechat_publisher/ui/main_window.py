"""
微信公众号发布工具 - UI 主窗口模块

完整实现，使用模块化架构，包含改进的错误处理和 IP 显示功能。
"""
import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import os
import logging
import json
import re
import requests
from datetime import datetime

# 导入各个模块
try:
    from ..core.config import ConfigManager
    from ..core.scheduler import SchedulerManager
    from ..core.draft import DraftManager
    from ..markdown.converter import MarkdownConverter
    from ..wechat.api import WeChatAPI
    from ..wechat.models import Article
    WEChat_PUBLISHER_MODE = "module"
except ImportError as e:
    # 如果模块导入失败，回退到旧模式
    WEChat_PUBLISHER_MODE = "legacy"

# 环境配置
ENV_MODE = os.environ.get("WECHAT_ENV", "0")


class WeChatPublisherWindow:
    """微信公众号发布工具主窗口（模块化版本）"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("微信公众号文章发布工具 - 美化版")
        
        # 解决 Windows 中文乱码
        self.default_font = ("Microsoft YaHei UI", 9)
        self.root.option_add("*Font", self.default_font)
        
        # 动态设置窗口大小（根据屏幕尺寸自适应）
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        
        # 计算合理的窗口大小（屏幕的80%宽度，90%高度，最大不超过1250x900）
        window_width = min(int(screen_width * 0.8), 1250)
        window_height = min(int(screen_height * 0.9), 900)
        
        # 设置窗口大小和最小尺寸
        self.root.minsize(700, 600)
        
        # 窗口居中显示
        x_position = (screen_width - window_width) // 2
        y_position = (screen_height - window_height) // 2
        self.root.geometry(f"{window_width}x{window_height}+{x_position}+{y_position}")
        
        # 初始化各模块
        self.config_manager = ConfigManager()
        self.scheduler_manager = SchedulerManager()
        self.draft_manager = DraftManager()
        self.markdown_converter = MarkdownConverter()
        self.wechat_api = None
        
        # 界面变量
        self.appid = tk.StringVar()
        self.appsecret = tk.StringVar()
        
        self.title = tk.StringVar()
        self.digest = tk.StringVar()
        self.author = tk.StringVar()
        self.original_url = tk.StringVar()
        
        self.image_path = tk.StringVar()
        self.media_id = tk.StringVar()
        
        self.is_scheduled = tk.BooleanVar()
        self.scheduled_time = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d %H:%M"))
        
        self.status_var = tk.StringVar(value="就绪 - 请输入Markdown内容")
        
        # 创建界面
        self.create_widgets()
        
        # 加载配置
        self._load_config()
    
    @staticmethod
    def get_current_ip():
        """获取当前网络的外网 IP 地址"""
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
            40001: "AppSecret 错误，请检查 AppSecret",
            40002: "请求参数错误",
            40013: "AppID 错误",
            40125: "AppSecret 错误",
            40164: "IP 不在白名单，请添加本机 IP",
            41002: "AppSecret 错误",
            41004: "公众号不存在",
            42001: "Access token 已过期",
            48001: "API 功能未授权",
        }
        return hints.get(errcode, f"未知错误码 [{errcode}]")
    
    def _load_config(self):
        """加载配置"""
        config = self.config_manager.load_config()
        self.appid.set(config["appid"])
        self.appsecret.set(config["appsecret"])
        self.status_var.set("配置文件加载成功")
    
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
        ttk.Button(config_frame, text="保存配置", command=self._save_config).grid(row=0, column=2, padx=5)
        
        ttk.Label(config_frame, text="AppSecret:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=3)
        ttk.Entry(config_frame, textvariable=self.appsecret, width=30, show="*").grid(row=1, column=1, padx=5, pady=3)
        ttk.Button(config_frame, text="测试连接", command=self._test_connection).grid(row=1, column=2, padx=5)
        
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
        
        ttk.Button(image_frame, text="选择图片", command=self._select_image).grid(row=0, column=0, padx=5, pady=3)
        ttk.Entry(image_frame, textvariable=self.image_path, width=40, state="readonly").grid(row=0, column=1, padx=5, pady=3)
        ttk.Button(image_frame, text="上传图片", command=self._upload_image).grid(row=0, column=2, padx=5, pady=3)
        
        ttk.Label(image_frame, text="Media ID:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=3)
        self.media_id_entry = ttk.Entry(image_frame, textvariable=self.media_id, width=50, state="readonly")
        self.media_id_entry.grid(row=1, column=1, columnspan=2, padx=5, pady=3, sticky=tk.W)
        
        # Markdown 编辑区域
        edit_frame = ttk.LabelFrame(left_frame, text="Markdown编辑", padding=(5, 5))
        edit_frame.pack(fill=tk.X, padx=5, pady=2)
        
        # 编辑区按钮
        btn_frame = ttk.Frame(edit_frame)
        btn_frame.pack(fill=tk.X, pady=2)
        
        ttk.Button(btn_frame, text="导入MD文件", command=self._import_md_file).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="清空内容", command=self._clear_content).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="预览H5", command=self._preview_h5).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="导出HTML", command=self._export_html).pack(side=tk.LEFT, padx=2)
        
        # 编辑框
        self.content_text = scrolledtext.ScrolledText(edit_frame, wrap=tk.WORD, font=("Consolas", 10), height=18)
        self.content_text.pack(fill=tk.BOTH, padx=5, pady=2)
        
        # 发布设置区域
        publish_frame = ttk.LabelFrame(left_frame, text="发布设置", padding=(5, 5))
        publish_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Checkbutton(publish_frame, text="定时发布", variable=self.is_scheduled,
                       command=self._toggle_scheduled).grid(row=0, column=0, padx=5, pady=3, sticky=tk.W)
        
        ttk.Label(publish_frame, text="发布时间:").grid(row=0, column=1, sticky=tk.W, padx=5, pady=3)
        self.time_entry = ttk.Entry(publish_frame, textvariable=self.scheduled_time, state="disabled")
        self.time_entry.grid(row=0, column=2, padx=5, pady=3)
        
        # 发布按钮
        btn_publish_frame = ttk.Frame(publish_frame)
        btn_publish_frame.grid(row=0, column=3, padx=10, pady=3)
        
        ttk.Button(btn_publish_frame, text="保存草稿", command=self._save_draft).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_publish_frame, text="立即发布", command=self._publish_now).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_publish_frame, text="设置定时", command=self._schedule_publish).pack(side=tk.LEFT, padx=2)
        
        # ========== 右侧预览区 ==========
        preview_frame = ttk.LabelFrame(right_frame, text="H5预览", padding=(5, 5))
        preview_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=2)
        
        self.preview_text = scrolledtext.ScrolledText(preview_frame, wrap=tk.WORD, font=("Consolas", 9))
        self.preview_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.preview_text.configure(state="disabled")
        
        # 状态栏
        self.status_bar = ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
    
    # ========== 基础功能 ==========
    def _toggle_scheduled(self):
        """切换定时发布状态"""
        self.time_entry.config(state="normal" if self.is_scheduled.get() else "disabled")
    
    def _save_config(self):
        """保存配置"""
        if os.path.exists("wechat_config.json"):
            if not messagebox.askyesno("确认", "配置文件已存在，确定要覆盖吗？"):
                return
        
        appid = self.appid.get().strip()
        appsecret = self.appsecret.get().strip()
        
        if self.config_manager.save_config(appid, appsecret):
            messagebox.showinfo("成功", "配置保存成功！")
            self.status_var.set("配置已保存")
        else:
            messagebox.showerror("错误", "保存配置失败！")
            self.status_var.set("配置保存失败")
    
    def _test_connection(self):
        """测试��接"""
        self._init_wechat_api()
        if self.wechat_api:
            token = self.wechat_api.get_access_token()
            if token:
                messagebox.showinfo("成功", "微信接口连接测试成功！")
                self.status_var.set("接口连接正常")
            else:
                # 获取详细的错误信息
                self._show_token_error()
        else:
            messagebox.showerror("错误", "请先配置AppID和AppSecret！")
    
    def _init_wechat_api(self):
        """初始化微信API"""
        appid = self.appid.get().strip()
        appsecret = self.appsecret.get().strip()
        if appid and appsecret:
            self.wechat_api = WeChatAPI(appid, appsecret, ENV_MODE)
        else:
            self.wechat_api = None
    
    def _show_token_error(self):
        """显示 Token 获取错误的详细信息"""
        # 尝试获取 IP
        current_ip = self.get_current_ip()
        
        error_details = "获取Token失败："
        if current_ip:
            error_details += f"\n\n您当前的IP地址: {current_ip}"
            error_details += f"\n\n请将此IP添加到微信公众号后台:"
            error_details += f"\n设置与开发 → 安全中心 → IP白名单"
        else:
            error_details += f"\n\n无法获取当前IP地址"
        
        messagebox.showerror("错误", error_details)
    
    # ========== 图片处理 ==========
    def _select_image(self):
        """选择封面图片"""
        file_path = filedialog.askopenfilename(
            title="选择封面图片",
            filetypes=[("图片文件", "*.png *.jpg *.jpeg *.gif *.webp"), ("所有文件", "*.*")]
        )
        if file_path:
            file_size = os.path.getsize(file_path) / 1024 / 1024
            if file_size > 10:
                messagebox.showwarning("警告", f"图片大小{file_size:.2f}MB，超过微信10M限制！")
                return
            self.image_path.set(file_path)
            self.status_var.set(f"已选择图片：{os.path.basename(file_path)}")
    
    def _upload_image(self):
        """上传图片"""
        if not self.image_path.get():
            messagebox.showwarning("警告", "请先选择图片！")
            return
        
        self._init_wechat_api()
        if not self.wechat_api:
            messagebox.showerror("错误", "请先配置AppID和AppSecret！")
            return
        
        media_id = self.wechat_api.upload_image(self.image_path.get(), self.title.get() or "封面图片")
        if media_id:
            self.media_id.set(media_id)
            messagebox.showinfo("成功", "图片上传成功！")
            self.status_var.set("图片上传成功，Media ID已更新")
        else:
            self._show_token_error()
    
    # ========== Markdown处理 ==========
    def _import_md_file(self):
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
                self._preview_h5()
        except Exception as e:
            messagebox.showerror("错误", f"导入失败：{str(e)}")
            self.status_var.set("文件导入失败")
    
    def _clear_content(self):
        """清空内容"""
        if messagebox.askyesno("确认", "确定要清空所有内容吗？"):
            self.content_text.delete("1.0", tk.END)
            self.status_var.set("内容已清空")
    
    def _preview_h5(self):
        """预览H5"""
        try:
            content = self.content_text.get("1.0", tk.END)
            html = self.markdown_converter.convert_markdown_to_html(
                content,
                self.title.get(),
                self.author.get(),
                self.digest.get(),
                self.original_url.get()
            )
            
            self.preview_text.configure(state="normal")
            self.preview_text.delete("1.0", tk.END)
            if html:
                self.preview_text.insert(tk.END, html)
                self.status_var.set("H5预览已更新 - 样式已优化")
            else:
                self.status_var.set("H5预览 - 暂无内容")
            self.preview_text.configure(state="disabled")
        except Exception as e:
            messagebox.showerror("错误", f"预览失败：{str(e)}")
            self.status_var.set(f"预览失败：{str(e)}")
    
    def _export_html(self):
        """导出HTML"""
        content = self.content_text.get("1.0", tk.END)
        html_content = self.markdown_converter.convert_markdown_to_html(
            content,
            self.title.get(),
            self.author.get(),
            self.digest.get(),
            self.original_url.get()
        )
        
        if not html_content:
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
                    f.write(html_content)
                self.status_var.set(f"HTML已导出：{os.path.basename(file_path)}")
                messagebox.showinfo("成功", f"HTML文件已保存到：\n{file_path}")
                
                if messagebox.askyesno("提示", "是否立即打开文件？"):
                    os.startfile(file_path)
        except Exception as e:
            messagebox.showerror("错误", f"导出失败：{str(e)}")
            self.status_var.set(f"导出失败：{str(e)}")
    
    # ========== 发布功能 ==========
    def _save_draft(self):
        """保存草稿"""
        if not messagebox.askyesno("确认", "确定要保存草稿吗？"):
            return
        
        content = self.content_text.get("1.0", tk.END).strip()
        title = self.title.get().strip()
        
        if not content and not title:
            messagebox.showwarning("警告", "没有内容可保存！")
            return
        
        draft_data = {
            "title": title,
            "digest": self.digest.get().strip(),
            "author": self.author.get().strip(),
            "original_url": self.original_url.get().strip(),
            "content": content,
            "media_id": self.media_id.get().strip(),
            "create_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        
        draft_id = self.draft_manager.save_draft(draft_data)
        if draft_id:
            messagebox.showinfo("成功", f"草稿保存成功！\nID: {draft_id}")
            self.status_var.set(f"草稿已保存：{draft_id}")
        else:
            messagebox.showerror("错误", "保存草稿失败！")
            self.status_var.set("草稿保存失败")
    
    def _publish_now(self):
        """立即发布文章"""
        if not messagebox.askyesno("确认发布", "确定要发布文章到微信公众号吗？"):
            return
        
        title = self.title.get().strip()
        if not title:
            messagebox.showwarning("警告", "请填写文章标题！")
            return
        
        if len(title) > 64:
            messagebox.showwarning("警告", f"标题不能超过64字，当前{len(title)}字！")
            return
        
        media_id = self.media_id.get().strip()
        if not media_id:
            messagebox.showwarning("警告", "请先上传封面图片获取Media ID！")
            return
        
        if not re.match(r'^[a-zA-Z0-9_-]{10,64}$', media_id):
            messagebox.showwarning("警告", "Media ID 格式无效，请重新上传封面图片！")
            return
        
        content = self.content_text.get("1.0", tk.END)
        html_content = self.markdown_converter._get_article_content(content, title, self.author.get())
        if not html_content:
            return
        
        self._init_wechat_api()
        if not self.wechat_api:
            messagebox.showerror("错误", "请先配置AppID和AppSecret！")
            return
        
        # 创建文章对象
        article = Article(
            title=title,
            content=html_content,
            author=self.author.get().strip(),
            digest=self.digest.get().strip(),
            content_source_url=self.original_url.get().strip(),
            thumb_media_id=media_id,
        )
        
        publish_id = self.wechat_api.publish_now(article)
        if publish_id:
            messagebox.showinfo("成功", f"文章发布成功！\n发布ID：{publish_id}")
            self.status_var.set(f"发布成功 - ID: {publish_id}")
        else:
            self._show_token_error()
    
    def _schedule_publish(self):
        """设置定时发布"""
        if not self.is_scheduled.get():
            messagebox.showwarning("警告", "请先勾选定时发布！")
            return
        
        if not self.scheduler_manager.scheduler:
            messagebox.showwarning("警告", "定时任务调度器启动失败，无法设置定时发布！")
            return
        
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
            
            # 创建文章对象
            title = self.title.get().strip()
            content = self.content_text.get("1.0", tk.END)
            html_content = self.markdown_converter._get_article_content(content, title, self.author.get())
            
            article = Article(
                title=title,
                content=html_content,
                author=self.author.get().strip(),
                digest=self.digest.get().strip(),
                content_source_url=self.original_url.get().strip(),
                thumb_media_id=self.media_id.get().strip(),
            )
            
            # 添加定时任务
            self.scheduler_manager.add_job(
                lambda: self._do_scheduled_publish(article),
                'date',
                run_date=run_date,
                id='publish_job'
            )
            
            messagebox.showinfo("成功", f"定时发布已设置：\n{time_str}")
            self.status_var.set(f"定时任务已创建 - {time_str}")
            
        except ValueError:
            messagebox.showerror("错误", "时间格式错误！请使用：YYYY-MM-DD HH:MM")
        except Exception as e:
            messagebox.showerror("错误", f"设置定时失败：{str(e)}")
    
    def _do_scheduled_publish(self, article):
        """执行定时发布"""
        if self.scheduler_manager.is_publishing():
            logging.warning("发布任务正在执行中，跳过本次调度")
            return
        
        self.scheduler_manager.set_publishing(True)
        try:
            self._init_wechat_api()
            if self.wechat_api:
                self.wechat_api.publish_now(article)
        finally:
            self.scheduler_manager.set_publishing(False)


def main():
    """程序入口"""
    root = tk.Tk()
    app = WeChatPublisherWindow(root)
    root.protocol("WM_DELETE_WINDOW", app.root.destroy)
    try:
        root.iconbitmap(default="icon.ico")
    except Exception:
        pass
    root.mainloop()


if __name__ == "__main__":
    main()