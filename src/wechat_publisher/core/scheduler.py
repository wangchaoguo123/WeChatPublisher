"""
定时任务模块
"""
import logging
from apscheduler.schedulers.background import BackgroundScheduler


class SchedulerManager:
    """定时任务管理器"""
    
    def __init__(self):
        """初始化调度器"""
        self.scheduler = None
        self._is_publishing = False
        self._init_scheduler()
    
    def _init_scheduler(self):
        """初始化 BackgroundScheduler"""
        try:
            self.scheduler = BackgroundScheduler()
            self.scheduler.start()
        except Exception:
            logging.warning("定时任务调度器启动失败")
            self.scheduler = None
    
    def add_job(self, func, trigger='date', id=None, **kwargs):
        """添加任务
        
        Args:
            func: 要执行的函数
            trigger: 触发器类型，默认 'date'
            id: 任务ID
            **kwargs: 其他传递给 add_job 的参数
        """
        if not self.scheduler:
            logging.warning("调度器未初始化，无法添加任务")
            return False
        
        try:
            # 移除现有任务
            if id and self.scheduler.get_job(id):
                self.scheduler.remove_job(id)
            
            self.scheduler.add_job(
                func,
                trigger,
                id=id,
                **kwargs
            )
            return True
        except Exception as e:
            logging.error(f"添加任务失败：{str(e)}")
            return False
    
    def is_publishing(self):
        """检查是否正在发布中"""
        return self._is_publishing
    
    def set_publishing(self, value):
        """设置发布状态"""
        self._is_publishing = value
    
    def shutdown(self, wait=False):
        """关闭调度器"""
        if self.scheduler and self.scheduler.running:
            self.scheduler.shutdown(wait=wait)
