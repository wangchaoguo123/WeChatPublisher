"""
微信相关数据模型
"""
from dataclasses import dataclass
from typing import Optional


@dataclass
class Article:
    """文章数据类"""
    title: str
    content: str
    thumb_media_id: str
    author: str = ""
    digest: str = ""
    content_source_url: str = ""
    show_cover_pic: int = 1
    need_open_comment: int = 1
    only_fans_can_comment: int = 0
