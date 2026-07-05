# -*- coding: utf-8 -*-
"""Dify RAG 聊天机器人配置（部署到小车前在此填写）。"""

# Dify 服务地址（以「访问 API」页为准，以下均可）
# - 云端：https://api.dify.ai  或  https://api.dify.ai/v1
# - 本地 PC：http://192.168.x.x
# - 小车本地：http://127.0.0.1
DIFY_BASE_URL = "https://api.dify.ai/v1"

# Dify 应用「访问 API」里复制的 Key，形如 app-xxxxxxxx
DIFY_API_KEY = "app-qDPsNv9tIwGJNnl50iG3z3UO"

# 小车端用户标识，用于 Dify 区分会话来源
DIFY_USER_ID = "warehouse-car-001"

# HTTP 请求超时（秒），网络慢或 RAG 检索时可适当调大
REQUEST_TIMEOUT = 60

# 多轮对话：True 时保留 conversation_id，False 时每轮独立
KEEP_CONVERSATION = True

# 问答模式下：知识库未命中时自动爬取并更新（无需语音指令）
AUTO_UPDATE_KB_ON_MISS = True

# 本地快捷指令（不请求 Dify）
EXIT_KEYWORDS = ("退出", "再见", "结束", "停止")
TEXT_WELCOME = "您好，我是物料助手，请提问。"
TEXT_GOODBYE = "好的，有需要再叫我。"
TEXT_LISTEN_EMPTY = "没有听清，请再说一次。"
TEXT_DIFY_ERROR = "无法连接知识库，请检查网络和 Dify 服务。"
TEXT_DIFY_NOT_CONFIGURED = "请先在 dify/dify_config.py 配置 DIFY_API_KEY。"
TEXT_DIFY_BUSY_QR = "正在扫码，请稍后再问。"
TEXT_DIFY_BUSY_QR_MODE = "扫描模式中，请双手举起结束扫描后再问。"
TEXT_DIFY_BUSY_OUTBOUND = "出库模式中，请双手举起结束出库后再问。"
TEXT_DIFY_BUSY_INBOUND = "入库模式中，请双手举起结束入库后再问。"
TEXT_DIFY_BUSY_PATROL = "巡检模式中，请双手举起结束巡检后再问。"
TEXT_DIFY_BUSY_CRAWLING = "知识库正在更新中，请稍后再问。"
TEXT_XIAOMAI_WAKE_BUSY_PATROL = "巡检模式中，请双手举起结束巡检，再说小麦小麦。"
TEXT_XIAOMAI_WAKE_BUSY_OUT = "出库模式中，请双手举起结束出库，再说小麦小麦。"
TEXT_XIAOMAI_WAKE_BUSY_IN = "入库模式中，请双手举起结束入库，再说小麦小麦。"
TEXT_XIAOMAI_WAKE_BUSY_QR = "正在扫码，请稍后再说小麦小麦。"
TEXT_XIAOMAI_WAKE_BUSY_QR_MODE = "扫描模式中，请双手举起结束扫描，再说小麦小麦。"

# Dify 知识库 API（与聊天应用 app- Key 分开）
# 在 Dify 控制台 → 知识库 → API 访问 中获取 Dataset ID 与 API Key
DIFY_DATASET_ID = "e92a64fa-b31d-4550-8078-55ae1431f1d6"
DIFY_DATASET_API_KEY = "dataset-Z2axGCp3eDbwGLcOBfRs9IKY"

# 固定要更新的知识库文档 ID（浏览器地址栏 documents/ 后面那段 UUID）
DIFY_KB_DOCUMENT_ID = "a4cc985e-0e46-456a-abe9-52070b3765e2"

# 同步方式：append=本地 Markdown 末尾追加后上传（不覆盖已有章节）；replace=整文件替换
DIFY_KB_SYNC_MODE = "append"
