import sys
import os
import math
from typing import List, Dict, Any, Tuple

# 添加当前目录到 sys.path，以支持本地依赖
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PADDLE_DET_PATH = CURRENT_DIR  # 依赖已复制到当前目录
if PADDLE_DET_PATH not in sys.path:
    sys.path.insert(0, PADDLE_DET_PATH)

try:
    import paddle
    from ppdet.core.workspace import load_config, merge_config
    from ppdet.engine import Trainer
    from ppdet.utils.check import check_gpu, check_version, check_config
except ImportError as e:
    print(f"Error importing PaddleDetection: {e}")
    print(f"Please ensure PaddleDetection is installed or the path '{PADDLE_DET_PATH}' is correct.")

# Objects365 类别映射 (精简版，只列出我们关心的，但逻辑上支持所有 365 类)
# ID 映射规则：行号 (从1开始) - 1。例如 Person 是第1行，ID=0。
# Objects365 label list: dataset/objects365/objects365_detection_label_list.txt
# 下面列出关键 ID (0-based)
OBJECTS365_CLASSES = {
    0: "Person",
    2: "Chair",
    44: "Trash bin/Can", # 原文 Trash bin Can
    50: "Couch",
    75: "Bed",
    92: "Dog",
    139: "Cat", # Cat 是 140 行 -> 139
    # 常见垃圾/杂物
    8: "Bottle", 10: "Cup", 18: "Book", 20: "Storage box", 
    35: "Wine Glass", 45: "Slippers", 63: "Cell Phone",
    73: "Laptop", 82: "Apple", 84: "Knife", 88: "Fork", 93: "Spoon",
    112: "Banana", 117: "Pumpkin", 136: "Lemon", 143: "Pizza", 
    150: "Donut", 152: "Carrot", 153: "Toilet", 160: "Toilet Paper",
    226: "Tissue"
}

# 关键类别定义 (0-based ID)
CLASS_ID_DOG = 92 # Dog
CLASS_ID_CAT = 139 # Cat

# 家具类
# Chair(2), Couch(50), Bed(75), Bench(24), Dining Table(98), Desk(9), Cabinet/shelf(12)
CLASS_IDS_FURNITURE = [2, 50, 75, 24, 98, 9, 12] 

# 杂物类 (可能被翻出来的垃圾)
# Trash bin(44) 本身也算，如果狗在垃圾桶旁边
# Bottle(8), Cup(10), Box(20), Slippers(45), Tissue(226), Toilet Paper(160)
CLASS_IDS_TRASH_ITEMS = [44, 8, 10, 20, 45, 226, 160, 35, 150, 143]

class DogBehaviorDetector:
    """狗狗行为检测器 (Powered by Objects365 Pretrained Model)"""

    def __init__(self, config_path: str = None, weights_url: str = None, use_gpu: bool = True):
        # 默认使用 PP-YOLOE+ Objects365 配置
        if config_path is None:
            config_path = os.path.join(PADDLE_DET_PATH, "configs/ppyoloe/objects365/ppyoloe_plus_crn_s_60e_objects365.yml")
        if weights_url is None:
            # 使用官方预训练权重
            weights_url = "https://bj.bcebos.com/v1/paddledet/models/pretrained/ppyoloe_crn_s_obj365_pretrained.pdparams"
            
        self.config_path = config_path
        self.weights_url = weights_url
        self.use_gpu = use_gpu
        self.trainer = None
        self._initialize_model()

    def _initialize_model(self):
        """初始化 PaddleDetection 模型"""
        try:
            print(f"Loading config from: {self.config_path}")
            cfg = load_config(self.config_path)
            
            # 清空数据集配置，避免加载不存在的标注文件报错
            # 我们只做预测 (Predict)，不需要 GT (Ground Truth)
            if 'TrainDataset' in cfg: cfg['TrainDataset'] = None
            if 'EvalDataset' in cfg: cfg['EvalDataset'] = None
            # 解决 TestDataset 依赖不存在的 annotation 文件的问题
            # 我们手动构造一个纯净的 TestDataset 配置字典
            # 这样既满足了 Trainer 的注册机制，又避开了对标注文件的检查
            # 注意：SchemaDict 是 PaddleDetection 的一种配置包装，我们这里用 dict 即可
            # 如果配置已经被解析为 SchemaDict，我们不能直接赋值，需要先注册
            if 'TestDataset' in cfg:
                # 尝试修改其属性，如果它是对象
                if hasattr(cfg['TestDataset'], 'anno_path'):
                    cfg['TestDataset'].anno_path = None
                # 如果它是字典
                elif isinstance(cfg['TestDataset'], dict):
                    cfg['TestDataset']['anno_path'] = None
            else:
                # 如果没有 TestDataset，我们创建一个
                # 这里我们不创建，因为 Trainer 内部会处理
                pass

            merge_config({
                'use_gpu': self.use_gpu,
                'weights': self.weights_url
            })
            
            self.trainer = Trainer(cfg, mode='test')
            self.trainer.load_weights(cfg.weights)
            print("模型加载完成 (Objects365)")
        except Exception as e:
            print(f"模型加载失败: {e}")
            raise e

    def detect(self, image_path: str) -> List[Dict[str, Any]]:
        """执行目标检测"""
        # 使用 Trainer 预测
        results = self.trainer.predict([image_path])
        parsed_results = []
        
        if results and len(results) > 0:
            for res in results:
                # 假设 res 是字典，包含 'bbox'
                if isinstance(res, dict):
                    if 'bbox' in res:
                        bboxes = res['bbox']
                        for bbox_item in bboxes:
                            # 格式：[class_id, score, x1, y1, x2, y2]
                            if len(bbox_item) >= 6:
                                cat_id = int(bbox_item[0])
                                score = float(bbox_item[1])
                                # 确保所有坐标和宽高都是标准的 Python float，而不是 numpy.float32
                                x1, y1, x2, y2 = float(bbox_item[2]), float(bbox_item[3]), float(bbox_item[4]), float(bbox_item[5])
                                w = x2 - x1
                                h = y2 - y1
                                
                                if score < 0.25: 
                                    continue
                                    
                                parsed_results.append({
                                    'category_id': cat_id,
                                    'category_name': OBJECTS365_CLASSES.get(cat_id, f"class_{cat_id}"),
                                    'confidence': score,
                                    'bbox': [x1, y1, w, h] # 这里的 w, h 也是 float
                                })
        return parsed_results

    def analyze_behavior(self, detections: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        分析检测结果，判断狗狗行为
        """
        # 调试：打印所有检测到的类别ID
        # print(f"DEBUG: All detected IDs: {[d['category_id'] for d in detections]}")

        dogs = [d for d in detections if d['category_id'] == CLASS_ID_DOG]
        furniture = [d for d in detections if d['category_id'] in CLASS_IDS_FURNITURE]
        trash_items = [d for d in detections if d['category_id'] in CLASS_IDS_TRASH_ITEMS]

        result = {
            "has_dog": len(dogs) > 0,
            "dog_count": len(dogs),
            "behaviors": [],
            "risk_level": "low", # low, medium, high
            "details": []
        }

        if not dogs:
            return result

        for dog in dogs:
            dog_box = dog['bbox']
            
            # 1. 检测是否在破坏家具
            for item in furniture:
                iou = self._calculate_iou(dog_box, item['bbox'])
                intersection_ratio = self._calculate_intersection_ratio(dog_box, item['bbox'])
                
                if iou > 0.05 or intersection_ratio > 0.2:
                    behavior = f"狗狗在 {item['category_name']} 上 (可能是破坏行为)"
                    if behavior not in result["behaviors"]:
                        result["behaviors"].append(behavior)
                        result["risk_level"] = "high"
                        result["details"].append({
                            "type": "furniture_interaction",
                            "dog_box": dog_box,
                            "target": item['category_name'],
                            "iou": iou
                        })

            # 2. 检测是否在翻垃圾
            nearby_trash_count = 0
            for item in trash_items:
                dist = self._calculate_distance(dog_box, item['bbox'])
                # 如果物品距离狗很近
                if dist < dog_box[2] * 2.0: # 稍微放宽距离
                    nearby_trash_count += 1
                    # 如果直接检测到垃圾桶且距离很近
                    if item['category_id'] == 44: # Trash bin
                         nearby_trash_count += 2 # 权重加大
            
            if nearby_trash_count >= 1: # 放宽条件，只要有垃圾相关物品
                behavior = "狗狗周围有杂物/垃圾桶 (疑似翻垃圾)"
                if behavior not in result["behaviors"]:
                    result["behaviors"].append(behavior)
                    if result["risk_level"] != "high":
                        result["risk_level"] = "medium"

        if not result["behaviors"]:
            result["behaviors"].append("狗狗很乖 (未检测到异常行为)")

        return result

    def _calculate_iou(self, box1, box2):
        """计算 IoU"""
        x1, y1, w1, h1 = box1
        x2, y2, w2, h2 = box2
        
        xi1 = max(x1, x2)
        yi1 = max(y1, y2)
        xi2 = min(x1 + w1, x2 + w2)
        yi2 = min(y1 + h1, y2 + h2)
        
        inter_area = max(0, xi2 - xi1) * max(0, yi2 - yi1)
        box1_area = w1 * h1
        box2_area = w2 * h2
        union_area = box1_area + box2_area - inter_area
        
        return inter_area / union_area if union_area > 0 else 0

    def _calculate_intersection_ratio(self, dog_box, target_box):
        """计算狗的框有多少比例在目标框内"""
        x1, y1, w1, h1 = dog_box
        x2, y2, w2, h2 = target_box
        
        xi1 = max(x1, x2)
        yi1 = max(y1, y2)
        xi2 = min(x1 + w1, x2 + w2)
        yi2 = min(y1 + h1, y2 + h2)
        
        inter_area = max(0, xi2 - xi1) * max(0, yi2 - yi1)
        dog_area = w1 * h1
        
        return inter_area / dog_area if dog_area > 0 else 0

    def _calculate_distance(self, box1, box2):
        """计算两个框中心的距离"""
        cx1 = box1[0] + box1[2]/2
        cy1 = box1[1] + box1[3]/2
        cx2 = box2[0] + box2[2]/2
        cy2 = box2[1] + box2[3]/2
        return math.sqrt((cx1-cx2)**2 + (cy1-cy2)**2)
