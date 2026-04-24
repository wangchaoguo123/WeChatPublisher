# WeChatPublisher

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/python-3.8+-brightgreen.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Windows-lightgrey.svg)](https://github.com/)

微信公众号文章发布工具，支持 Markdown 到 H5 的转换及定时发布功能。

## 特性

- **Markdown 编辑器**：支持 Markdown 语法高亮，实时预览
- **H5 美化输出**：一键转换为美观的 H5 页面
- **微信公众号发布**：支持草稿保存、定时发布
- **配置加密存储**：AppSecret 加密存储，保障账号安全
- **定时发布任务**：支持设置定时发布

## 环境要求

- Python 3.8+
- Windows 10/11

## 快速开始

### 安装

1. 克隆项目：

```bash
git clone https://github.com/your-org/WeChatPublisher.git
cd WeChatPublisher
```

2. 创建虚拟环境（推荐）：

```bash
python -m venv .venv
```

3. 激活虚拟环境：

```bash
# Windows CMD
.venv\Scripts\activate.bat

# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS/Linux
source .venv/bin/activate
```

4. 安装依赖：

```bash
pip install -r requirements.txt
```

### 运行

```bash
python -m wechat_publisher
```

或使用打包后的可执行文件：

```bash
python setup.py
# 生成：dist/WeChatPublisher.exe
```

## 使用指南

### 1. 配置账号

首次使用需配置微信公众号 AppID 和 AppSecret：

1. 打开应用，在「账号配置」区域填写 AppID 和 AppSecret
2. 点击「保存配置」，凭据将加密存储

### 2. 上传封面图片

1. 点击「选择图片」选择封面图片（支持 PNG、JPG，大小不超过 10MB）
2. 点击「上传图片」上传到微信素材库
3. 获取 Media ID 用于发布

### 3. 编辑文章

- 点击「导入 MD 文件」导入本地 Markdown 文件
- 在编辑区直接编写内容
- 点击「预览 H5」查看效果

### 4. 发布文章

- **保存草稿**：保存到本地 drafts/ 目录
- **立即发布**：直接发布到微信公众号
- **定时发布**：设置发布时间，自动执行

## 项目结构

```
WeChatPublisher/
├── src/
│   ├── wechat_publisher/          # 主包
│   │   ├── core/                # 核心模块
│   │   │   ├── config.py        # 配置管理
│   │   │   ├── scheduler.py   # 定时任务
│   │   │   └── draft.py      # 草稿管理
│   │   ├── markdown/           # Markdown 处理
│   │   │   ├── renderer.py   # 渲染器
│   │   │   └── converter.py  # 转换器
│   │   ├── wechat/             # 微信 API
│   │   │   ├── api.py        # API 接口
│   │   │   └── models.py    # 数据模型
│   │   └── ui/                 # 界面
│   │       └── main_window.py # 主窗口
│   └── main.py                  # 原始入口（保留兼容）
├── tests/                       # 测试
├── docs/                       # 文档
├── img/                        # 资源文件
├── requirements.txt            # 依赖
├── setup.py                  # 打包脚本
└── README.md               # 说明文档
```

## 依赖

| 包 | 版本 | 说明 |
|------|------|------|
| requests | >=2.28.0 | HTTP 请求 |
| mistune | >=3.0.0 | Markdown 解析 |
| pygments | >=2.15.0 | 代码高亮 |
| APScheduler | >=3.10.0 | 定时任务 |
| cryptography | >=41.0.0 | 加密 |

## 常见问题

### Q1: 上传图片失败

A: 检查以下内容：
- AppID 和 AppSecret 是否正确
- 图片大小是否超过 10MB
- 网络是否正常

### Q2: 发布失败

A: 检查以下内容：
- 封面图片是否已上传并获取 Media ID
- 文章标题是否填写（不超过 64 字）
- 内容是否为空

### Q3: 定时发布不生效

A: 检查以下内容：
- 定时发布开关是否勾选
- 设定时间是否晚于当前时间
- 应用是否保持运行

## 贡献指南

欢迎提交 Issue 和 Pull Request。

### 本地开发

```bash
# 安装开发依赖
pip install -r requirements.txt

# 运行测试
pytest tests/

# 运行应用
python -m wechat_publisher
```

## 许可证

[MIT](./LICENSE)

## 更新日志

详见 [CHANGELOG.md](./CHANGELOG.md)