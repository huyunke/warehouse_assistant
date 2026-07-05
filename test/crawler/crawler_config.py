# -*- coding: utf-8 -*-
"""爬虫与知识库同步配置。"""

from pathlib import Path

CRAWLER_DIR = Path(__file__).resolve().parent
PROJECT_DIR = CRAWLER_DIR.parent
DATA_DIR = CRAWLER_DIR / "data"
PUBLIC_SPECS_PATH = DATA_DIR / "public_specs.json"
KB_FILENAME = "物料知识库_RAG版_完整.md"
KB_PATH = PROJECT_DIR / KB_FILENAME
MATERIALS_JSON_PATH = PROJECT_DIR / "qr" / "materials.json"

# materials.json 字段（爬取结果必须包含这些键）
MATERIAL_FIELDS = ("name", "usage", "zone", "location", "safety", "count")

# 出入库/货位相关字段：以本地为准，爬虫不覆盖
LOCAL_PRESERVE_FIELDS = ("zone", "location", "count")

# 可选：各物料远程 JSON 地址（优先级高于标准库，用于自建规格服务）
SOURCE_URLS = {
    # "BRG-6205-BLUE": "https://your-server/specs/BRG-6205-BLUE.json",
}

# 是否启用维基百科 REST API 补充用途说明（需网络）
ENABLE_WIKIPEDIA = True

REQUEST_TIMEOUT = 30
CRAWL_RETRY = 2
INDEXING_TIMEOUT = 300
INDEXING_POLL_INTERVAL = 3
DIFY_KB_DOC_NAME = KB_FILENAME

# 同步过程中进度播报间隔（秒）
PROGRESS_SPEAK_INTERVAL = 10

# Dify 更新后重新问答：等待索引并重试（秒）
DIFY_REANSWER_WAIT_SEC = 15
DIFY_REANSWER_MAX_ATTEMPTS = 5

# 内部播报文案（问答模式自动触发时使用，非语音指令）
TEXT_CRAWL_UPDATING = "知识库正在更新"
TEXT_CRAWL_DONE = "知识库更新完毕"
TEXT_CRAWL_BUSY = "知识库正在更新中，请稍候。"
