"""
Configuration management module.
"""
import json
import os
import logging
from cryptography.fernet import Fernet


class ConfigManager:
    """Configuration manager for WeChat Official Account credentials."""
    
    DEFAULT_CONFIG_FILE = "wechat_config.json"
    DEFAULT_KEY_FILE = "wechat_key.key"
    ENV_KEY_NAME = "WECHAT_FERNET_KEY"
    
    def __init__(self, config_file=None, key_file=None):
        """
        Initialize config manager.
        
        Args:
            config_file: Config file path, default is wechat_config.json
            key_file: Key file path, default is wechat_key.key
        """
        self.config_file = config_file if config_file is not None else self.DEFAULT_CONFIG_FILE
        self.key_file = key_file if key_file is not None else self.DEFAULT_KEY_FILE
        self.cipher = self._get_cipher()
    
    def _get_cipher(self) -> Fernet:
        """
        Get Fernet cipher.
        
        Priority:
        1. Environment variable WECHAT_FERNET_KEY
        2. Key file wechat_key.key
        3. Auto-generate new key
        
        Returns:
            Fernet: Cipher instance
        """
        env_key = os.environ.get(self.ENV_KEY_NAME)
        if env_key:
            try:
                return Fernet(env_key.encode())
            except (ValueError, TypeError) as e:
                logging.warning(f"Invalid key format in env var: {e}, fallback to key file")
        
        if os.path.exists(self.key_file):
            try:
                with open(self.key_file, "rb") as f:
                    return Fernet(f.read())
            except (ValueError, OSError) as e:
                logging.warning(f"Failed to read key file: {e}")
        
        key = Fernet.generate_key()
        try:
            with open(self.key_file, "wb") as f:
                f.write(key)
            logging.info("Generated new encryption key")
        except OSError:
            logging.warning("Cannot write key file")
        return Fernet(key)
    
    def load_config(self) -> dict:
        """
        Load configuration.
        
        Returns:
            dict: Config dict with appid and decrypted appsecret
        """
        config = {"appid": "", "appsecret": ""}
        
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    config["appid"] = data.get("appid", "")
                    
                    encrypted = data.get("appsecret", "")
                    if encrypted:
                        try:
                            decrypted = self.cipher.decrypt(encrypted.encode()).decode()
                            config["appsecret"] = decrypted
                        except Exception:
                            logging.warning("Failed to decrypt appsecret")
                            config["appsecret"] = ""
                
                logging.info("Config loaded successfully")
            else:
                logging.info("Config file not found, using empty config")
        except Exception as e:
            logging.error(f"Failed to load config: {str(e)}")
        
        return config
    
    def save_config(self, appid: str, appsecret: str) -> bool:
        """
        Save configuration.
        
        Args:
            appid: WeChat AppID
            appsecret: WeChat AppSecret
            
        Returns:
            bool: Whether save succeeded
        """
        # Input validation
        if not appid or not appsecret:
            logging.error("AppID and AppSecret cannot be empty")
            return False
        
        try:
            appsecret = appsecret.strip()
            appid = appid.strip()
            
            if not appsecret or not appid:
                logging.error("AppID and AppSecret cannot be empty")
                return False
            
            encrypted = self.cipher.encrypt(appsecret.encode()).decode()
            
            config = {
                "appid": appid,
                "appsecret": encrypted
            }
            
            with open(self.config_file, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            
            logging.info("Config saved successfully")
            return True
        except Exception as e:
            logging.error(f"Failed to save config: {str(e)}")
            return False