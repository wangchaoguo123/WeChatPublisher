"""
草稿管理模块
"""
import json
import os
import logging
from datetime import datetime
from typing import Dict, Optional, List


class DraftManager:
    """草稿管理器，负责保存和读取本地文章草稿"""
    
    DEFAULT_DRAFTS_DIR = "drafts"
    
    def __init__(self, drafts_dir: Optional[str] = None):
        """
        初始化草稿管理器
        
        Args:
            drafts_dir: 草稿目录路径，默认为 drafts
        """
        self.drafts_dir = drafts_dir if drafts_dir is not None else self.DEFAULT_DRAFTS_DIR
        self._ensure_drafts_dir()
    
    def _ensure_drafts_dir(self):
        """确保草稿目录存在"""
        if not os.path.exists(self.drafts_dir):
            try:
                os.makedirs(self.drafts_dir)
                logging.info(f"草稿目录已创建：{self.drafts_dir}")
            except Exception as e:
                logging.error(f"创建草稿目录失败：{str(e)}")
    
    def save_draft(
        self,
        title: str = "",
        digest: str = "",
        author: str = "",
        original_url: str = "",
        content: str = "",
        media_id: str = "",
        html_content: str = ""
    ) -> Optional[str]:
        """
        保存草稿
        
        Args:
            title: 文章标题
            digest: 文章摘要
            author: 文章作者
            original_url: 原文链接
            content: Markdown 内容
            media_id: 封面图片 Media ID
            html_content: HTML 内容
            
        Returns:
            Optional[str]: 草稿 ID，失败返回 None
        """
        try:
            draft_id = datetime.now().strftime("%H%M%S")
            draft_data = {
                "draft_id": draft_id,
                "title": title.strip(),
                "digest": digest.strip(),
                "author": author.strip(),
                "original_url": original_url.strip(),
                "content": content,
                "media_id": media_id.strip(),
                "create_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "html_content": html_content
            }
            
            file_path = os.path.join(
                self.drafts_dir,
                f"draft_{draft_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            )
            
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(draft_data, f, ensure_ascii=False, indent=2)
            
            logging.info(f"草稿保存成功：{draft_id}")
            return draft_id
            
        except Exception as e:
            logging.error(f"保存草稿失败：{str(e)}")
            return None
    
    def load_draft(self, file_path: str) -> Optional[Dict]:
        """
        加载草稿
        
        Args:
            file_path: 草稿文件路径
            
        Returns:
            Optional[Dict]: 草稿数据，失败返回 None
        """
        try:
            if not os.path.exists(file_path):
                logging.warning(f"草稿文件不存在：{file_path}")
                return None
            
            with open(file_path, "r", encoding="utf-8") as f:
                draft_data = json.load(f)
            
            logging.info(f"草稿加载成功：{draft_data.get('draft_id', 'unknown')}")
            return draft_data
            
        except Exception as e:
            logging.error(f"加载草稿失败：{str(e)}")
            return None
    
    def list_drafts(self) -> List[Dict]:
        """
        列出所有草稿
        
        Returns:
            List[Dict]: 草稿信息列表，每个元素包含文件路径和基本信息
        """
        drafts = []
        
        try:
            if not os.path.exists(self.drafts_dir):
                return drafts
            
            for filename in os.listdir(self.drafts_dir):
                if filename.startswith("draft_") and filename.endswith(".json"):
                    file_path = os.path.join(self.drafts_dir, filename)
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            data = json.load(f)
                            drafts.append({
                                "file_path": file_path,
                                "draft_id": data.get("draft_id", ""),
                                "title": data.get("title", ""),
                                "author": data.get("author", ""),
                                "create_time": data.get("create_time", "")
                            })
                    except Exception:
                        continue
            
            # 按创建时间倒序排列
            drafts.sort(key=lambda x: x["create_time"], reverse=True)
            logging.info(f"找到 {len(drafts)} 个草稿")
            
        except Exception as e:
            logging.error(f"列出草稿失败：{str(e)}")
        
        return drafts
    
    def delete_draft(self, file_path: str) -> bool:
        """
        删除草稿
        
        Args:
            file_path: 草稿文件路径
            
        Returns:
            bool: 是否删除成功
        """
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                logging.info(f"草稿删除成功：{file_path}")
                return True
            else:
                logging.warning(f"草稿文件不存在：{file_path}")
                return False
                
        except Exception as e:
            logging.error(f"删除草稿失败：{str(e)}")
            return False
