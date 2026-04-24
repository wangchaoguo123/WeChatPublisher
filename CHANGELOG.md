# 更新日志

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [1.1.0] - 2026-04-24

### Added

- 窗口根据屏幕尺寸动态调整（80% 宽度，90% 高度，最大 1250x900）
- IP 白名单错误时显示当前 IP 地址

### Changed

- 左右面板比例调整为 45:55（左侧编辑区 45%，右侧预览区 55%）
- 所有区域 padding 从 10 调整为 5
- Markdown 编辑区高度缩短为固定 12 行
- 右侧 H5 预览区 expand=True 占据全部可用高度

### Fixed

- 修复发布设置区在笔记本电脑上被遮挡的问题
- 修复 Markdown 编辑区占用过多垂直空间的问题

## [1.0.0] - 2026-04-23

### Added

- 初始版本发布
- Markdown 编辑器，支持语法高亮
- H5 美化输出（Tailwind CSS）
- 微信公众号文章发布
- 草稿本地保存（JSON 格式）
- 定时发布任务
- 配置加密存储（Fernet）
- Tkinter GUI 界面

### Architecture

模块化重构后的项目结构：

- `wechat_publisher.core` - 核心功能
  - `config.py` - 配置管理
  - `scheduler.py` - 定时任务
  - `draft.py` - 草稿管理
- `wechat_publisher.markdown` - Markdown 处理
  - `renderer.py` - 渲染器
  - `converter.py` - 转换器
- `wechat_publisher.wechat` - 微信 API
  - `api.py` - API 接口
  - `models.py` - 数据模型
- `wechat_publisher.ui` - 界面
  - `main_window.py` - 主窗口

### Security

- AppSecret 使用 Fernet 加密存储
- 环境变量优先读取密钥（`WECHAT_FERNET_KEY`）
- 输入校验防止空字符串
- 文件路径安全校验（防止路径遍历攻击）
- XSS 防护（HTML 转义）

### Fixed

- 修复空字符串导致配置被覆盖的问题
- 修复异常处理过于宽泛的问题
- 修复代码冗余（重复 strip 调用）

### Changed

- 日志信息改为英文（生产环境）
- 文档注释保持中英混排

## [0.0.1] - 2024-XX-XX

### Added

- 项目初始创建（原始单文件版本）

---

版本历史：

- [1.1.0] - 当前版本
- [1.0.0] - 初始版本
- [0.0.1] - 初始版本
