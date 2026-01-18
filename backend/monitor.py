import cv2
import time
import os
import sys
import threading
import datetime
import uuid
import json

# 不再需要引用上级目录，因为 behavior_engine 已经集成进来了
# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

from behavior_engine import DogBehaviorDetector
from database import init_db, save_alert

# 加载配置
CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.json')

def load_config():
    if not os.path.exists(CONFIG_PATH):
        print("未找到配置文件，使用默认配置")
        return {
            "rtsp_url": "0",
            "check_interval": 2.0,
            "use_gpu": False
        }
    with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
        return json.load(f)

config = load_config()
RTSP_URL = config.get("rtsp_url", "0")
CHECK_INTERVAL = config.get("check_interval", 2.0)
USE_GPU = config.get("use_gpu", False)
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
ALERTS_DIR = os.path.join(DATA_DIR, 'alerts')

def ensure_dirs():
    if not os.path.exists(ALERTS_DIR):
        os.makedirs(ALERTS_DIR)

def draw_detections(image_path, detections):
    """在图片上绘制检测框"""
    img = cv2.imread(image_path)
    if img is None:
        return
        
    for d in detections:
        cat_name = d['category_name']
        
        # 过滤：只显示 人、狗、沙发、垃圾桶
        # 使用关键词匹配，不区分大小写
        keywords = ['Person', 'Dog', 'Couch', 'Trash', 'Bin']
        if not any(k.lower() in cat_name.lower() for k in keywords):
            continue

        bbox = d['bbox']
        x, y, w, h = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
        cat_name = d['category_name']
        score = d['confidence']
        
        # 颜色：狗红色 (BGR: 0, 0, 255)，家具蓝色 (255, 0, 0)，其他绿色 (0, 255, 0)
        if 'Dog' in cat_name:
            color = (0, 0, 255) 
        elif cat_name in ['Couch', 'Bed', 'Chair']:
            color = (255, 0, 0)
        else:
            color = (0, 255, 0)
        
        # 画框
        cv2.rectangle(img, (x, y), (x+w, y+h), color, 2)
        
        # 画标签背景，使文字更清晰
        label = f"{cat_name} {score:.2f}"
        (label_w, label_h), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
        cv2.rectangle(img, (x, y-label_h-10), (x+label_w, y), color, -1)
        
        # 画文字 (白色)
        cv2.putText(img, label, (x, y-5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
    cv2.imwrite(image_path, img)

def monitor_loop():
    print(f"初始化监控系统...")
    ensure_dirs()
    init_db()
    
    # 初始化检测器
    print(f"正在加载模型...")
    detector = DogBehaviorDetector(use_gpu=USE_GPU) 
    print(f"模型加载完成")

    # 连接 RTSP
    print(f"尝试连接视频流: {RTSP_URL}")
    cap = cv2.VideoCapture(RTSP_URL if RTSP_URL != "0" else 0)
    
    if not cap.isOpened():
        print("无法打开视频流")
        return

    last_check_time = 0
    
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                print("读取视频帧失败，尝试重连...")
                cap.release()
                time.sleep(5)
                cap = cv2.VideoCapture(RTSP_URL if RTSP_URL != "0" else 0)
                continue

            current_time = time.time()
            if current_time - last_check_time >= CHECK_INTERVAL:
                # 执行检测
                last_check_time = current_time
                
                # 保存临时图片用于检测
                # 注意：直接传 numpy array 给 behavior_engine 可能需要修改代码
                # 这里为了兼容现有的 file_path 接口，先保存为临时文件
                # 优化方向：修改 behavior_engine 支持直接接收内存图片
                temp_filename = f"temp_{uuid.uuid4()}.jpg"
                temp_path = os.path.join(DATA_DIR, temp_filename)
                cv2.imwrite(temp_path, frame)
                
                try:
                    # 1. 检测
                    detections = detector.detect(temp_path)
                    
                    # 2. 分析
                    result = detector.analyze_behavior(detections)
                    
                    # 3. 判断风险
                    if result['risk_level'] == 'high':
                        print(f"!!! 检测到高风险行为: {result['behaviors']}")
                        
                        # 绘制标注框
                        draw_detections(temp_path, detections)

                        # 将临时文件移动到 alerts 目录作为证据
                        # 按月创建子目录
                        current_month = datetime.datetime.now().strftime("%Y-%m")
                        month_dir = os.path.join(ALERTS_DIR, current_month)
                        if not os.path.exists(month_dir):
                            os.makedirs(month_dir)

                        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                        alert_filename = f"alert_{timestamp}_{uuid.uuid4().hex[:6]}.jpg"
                        
                        # 最终保存路径 (包含子目录)
                        relative_path = os.path.join(current_month, alert_filename)
                        alert_path = os.path.join(ALERTS_DIR, relative_path)
                        
                        os.rename(temp_path, alert_path)
                        
                        # 存库 (存储相对路径，如 2026-01/alert_xxx.jpg)
                        # 注意：Windows下路径分隔符可能是反斜杠，最好统一为正斜杠以兼容Web URL
                        save_path_for_db = relative_path.replace(os.sep, '/')
                        save_alert(save_path_for_db, result['behaviors'], result['details'])
                    else:
                        # 低风险，删除临时文件
                        os.remove(temp_path)
                        
                    # 简单的日志
                    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] 检测完成. 狗: {result['has_dog']}, 风险: {result['risk_level']}")
                    
                except Exception as e:
                    print(f"检测过程出错: {e}")
                    if os.path.exists(temp_path):
                        os.remove(temp_path)
            
            # 简单的帧率控制，避免 CPU 占用过高 (如果不显示画面的话)
            time.sleep(0.01)
            
    except KeyboardInterrupt:
        print("停止监控")
    finally:
        cap.release()

if __name__ == "__main__":
    monitor_loop()
