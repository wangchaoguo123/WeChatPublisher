"""
微信 API 接口类
"""
import json
import html
import logging
import re
import os
from typing import Optional

import requests

from .models import Article


class WeChatAPI:
    """微信公众号 API 接口类"""

    def __init__(self, appid: str, appsecret: str, env_mode: str = "0"):
        """
        初始化 WeChatAPI
        
        Args:
            appid: 微信公众号 AppID
            appsecret: 微信公众号 AppSecret
            env_mode: 环境模式，"0" 表示生产（启用 SSL 验证），"1" 表示开发（禁用 SSL 警告）
        """
        self.appid = appid
        self.appsecret = appsecret
        self.env_mode = env_mode
        self.verify_ssl = env_mode == "0"

        if env_mode != "0":
            try:
                requests.packages.urllib3.disable_warnings()
            except Exception:
                pass

    @staticmethod
    def get_current_ip() -> Optional[str]:
        """
        获取当前网络的外网 IP 地址
        
        用于帮助用户将 IP 添加到微信白名单
        
        Returns:
            str: IP 地址，获取失败返回 None
        """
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
                    # 解析不同服务的响应格式
                    try:
                        return response.json().get("ip")
                    except json.JSONDecodeError:
                        return response.text.strip()
            except Exception:
                continue
        
        logging.error("Failed to get current IP from all services")
        return None

    def _get_error_hint(self, errcode: int) -> str:
        """
        根据微信错误码返回建议提示
        
        Args:
            errcode: 微信错误码
            
        Returns:
            str: 建议提示文本
        """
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
        }
        return hints.get(errcode, f"未知错误码，请查阅微信官方文档")

    def get_access_token(self) -> Optional[str]:
        """
        获取微信 Access Token
        
        Returns:
            成功返回 token，失败返回 None
        """
        if not self.appid or not self.appsecret:
            logging.error("AppID and AppSecret cannot be empty")
            return None

        # AppID 格式校验
        if not self.appid.startswith('wx'):
            logging.error("AppID format error, must start with 'wx'")
            return None

        try:
            url = "https://api.weixin.qq.com/cgi-bin/token"
            params = {
                "grant_type": "client_credential",
                "appid": self.appid,
                "secret": self.appsecret
            }

            response = requests.get(url, params=params, timeout=15, verify=self.verify_ssl)
            result = response.json()

            if "access_token" in result:
                return result["access_token"]
            else:
                # 完整错误信息，便于排查问题
                errcode = result.get("errcode", -1)
                errmsg = result.get("errmsg", "Unknown error")
                logging.error(f"WeChat API error: [{errcode}] {errmsg}")
                
                # IP 白名单相关错误码，显示当前 IP
                if errcode in (-1, 40013, 40125, 41002, 48001):
                    current_ip = self.get_current_ip()
                    if current_ip:
                        logging.error(f"Your current IP: {current_ip}")
                        logging.error("Please add this IP to WeChat Official Account IP whitelist")
                        logging.error("Path: WeChat Official Account Admin Platform -> Settings -> Security Center -> IP Whitelist")
                    else:
                        logging.error("Cannot get current IP. Please check your network connection.")
                
                # 针对常见错误码提供友好提示
                hint = self._get_error_hint(errcode)
                if hint:
                    logging.error(f"Suggestion: {hint}")
                return None

        except requests.exceptions.RequestException as e:
            logging.error(f"Network error: {str(e)}")
            logging.error(f"Possible cause: Check your network connection or firewall")
            return None
        except Exception as e:
            logging.error(f"Failed to get token: {str(e)}")
            return None

    def test_connection(self) -> bool:
        """
        测试微信接口连接
        
        Returns:
            连接成功返回 True，失败返回 False
        """
        token = self.get_access_token()
        return token is not None

    def upload_image(self, image_path: str, title: str = "封面图片") -> Optional[str]:
        """
        上传图片到微信素材库
        
        Args:
            image_path: 图片文件路径
            title: 图片标题，默认为 "封面图片"
            
        Returns:
            成功返回 media_id，失败返回 None
        """
        # 路径安全校验：防止路径遍历攻击
        abs_path = os.path.abspath(image_path)
        workdir = os.getcwd()
        if not abs_path.startswith(workdir):
            logging.error("图片路径不安全")
            return None
        
        if not os.path.exists(image_path):
            logging.error(f"Image file not found: {image_path}")
            return None

        # 检查文件大小（微信限制 10M）
        file_size = os.path.getsize(image_path) / 1024 / 1024
        if file_size > 10:
            logging.error(f"Image size {file_size:.2f}MB exceeds 10M limit")
            return None

        token = self.get_access_token()
        if not token:
            return None

        try:
            url = f"https://api.weixin.qq.com/cgi-bin/material/add_material?access_token={token}&type=image"

            with open(image_path, "rb") as f:
                files = {"media": f}
                safe_title = html.escape(title)
                data = {
                    "description": json.dumps({
                        "title": safe_title,
                        "introduction": "公众号文章封面图片"
                    }, ensure_ascii=False)
                }

                response = requests.post(url, files=files, data=data, timeout=30, verify=self.verify_ssl)
                result = response.json()

            if "media_id" in result:
                logging.info(f"图片上传成功，media_id: {result['media_id']}")
                return result["media_id"]
            else:
                logging.error(f"图片上传失败：{result.get('errmsg', '未知错误')}")
                return None

        except Exception as e:
            logging.error(f"上传图片异常：{str(e)}")
            return None

    def publish_now(self, article: Article) -> Optional[str]:
        """
        立即发布文章
        
        Args:
            article: 文章对象
            
        Returns:
            成功返回 publish_id，失败返回 None
        """
        # 参数校验
        if not article.title:
            logging.error("请填写文章标题")
            return None

        if len(article.title) > 64:
            logging.error(f"标题不能超过 64 字，当前 {len(article.title)} 字")
            return None

        if not article.thumb_media_id:
            logging.error("请先上传封面图片获取 media_id")
            return None

        if not re.match(r'^[a-zA-Z0-9_-]{10,64}$', article.thumb_media_id):
            logging.error("media_id 格式无效，请重新上传封面图片")
            return None

        if not article.content:
            logging.error("文章内容不能为空")
            return None

        token = self.get_access_token()
        if not token:
            return None

        try:
            # 确保摘要不超过 120 字
            digest = article.digest or article.title[:120]
            if len(digest) > 120:
                digest = digest[:120]

            # 构建草稿数据
            draft_data = {
                "articles": [{
                    "title": article.title,
                    "author": article.author,
                    "digest": digest,
                    "content": article.content,
                    "content_source_url": article.content_source_url,
                    "thumb_media_id": article.thumb_media_id,
                    "show_cover_pic": article.show_cover_pic,
                    "need_open_comment": article.need_open_comment,
                    "only_fans_can_comment": article.only_fans_can_comment
                }]
            }

            # 创建草稿
            draft_url = f"https://api.weixin.qq.com/cgi-bin/draft/add?access_token={token}"
            headers = {"Content-Type": "application/json; charset=utf-8"}
            draft_response = requests.post(
                draft_url,
                data=json.dumps(draft_data, ensure_ascii=False, separators=(',', ':')).encode('utf-8'),
                headers=headers,
                timeout=20,
                verify=self.verify_ssl
            )
            draft_result = draft_response.json()

            if "draft_id" in draft_result:
                # 发布草稿
                publish_url = f"https://api.weixin.qq.com/cgi-bin/freepublish/submit?access_token={token}"
                publish_data = {"draft_id": draft_result["draft_id"]}
                publish_response = requests.post(
                    publish_url,
                    data=json.dumps(publish_data, ensure_ascii=False).encode('utf-8'),
                    headers=headers,
                    timeout=20,
                    verify=self.verify_ssl
                )
                publish_result = publish_response.json()

                if "publish_id" in publish_result:
                    logging.info(f"文章发布成功，publish_id: {publish_result['publish_id']}")
                    return publish_result["publish_id"]
                else:
                    logging.error(f"发布失败：{publish_result.get('errmsg', '未知错误')}")
            else:
                logging.error(f"创建草稿失败：{draft_result.get('errmsg', '未知错误')}")

        except Exception as e:
            logging.error(f"发布异常：{str(e)}")

        return None

    def _publish_scheduled(self, article: Article) -> Optional[str]:
        """
        定时发布的内部实现
        
        Args:
            article: 文章对象
            
        Returns:
            成功返回 publish_id，失败返回 None
        """
        return self.publish_now(article)
