"""
程序入口模块
"""

import sys
import os

# 添加src目录到路径
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# 直接导入并运行原来的main模块
import main

if __name__ == "__main__":
    root = main.tk.Tk()
    app = main.WeChatPublisher(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    try:
        root.iconbitmap(default="icon.ico")
    except Exception:
        pass
    root.mainloop()
