# 慧储行者 · 仓库助手

亚博树莓派小车上的仓储助手：人脸打卡、人体跟随、二维码出入库、Dify 物料问答、循迹巡检拍照发邮件。知识库没查到时，会抓公开规格并同步回 Dify。

主程序是 `test/最新人脸邮箱出入库dify爬虫.ipynb`。用 Jupyter 打开时，工作目录要是 `test/`，小车库在上一级 `project_demo/lib/`。

## 使用前填写

把下面几项改成自己的，留空也能启动，对应功能不可用。

| 文件 | 填写 |
|------|------|
| `test/dify/dify_config.py` | `DIFY_API_KEY`；同步知识库还要 `DIFY_DATASET_ID`、`DIFY_DATASET_API_KEY`、`DIFY_KB_DOCUMENT_ID` |
| `test/speech/speech_config.py` | 通义 TTS 的 `TONGYI_API_KEY`，以及 `ALSA_DEVICE`（`aplay -l` 看 USB 喇叭） |
| `test/listen/listen_config.py` | 通义 ASR 的 `TONGYI_API_KEY` |
| `test/mailer/config.py` | QQ 邮箱和 SMTP 授权码 |

依赖：`opencv-python`、`mediapipe`、`ipywidgets`、`pyzbar`、`qrcode`、`pillow`、`requests`、`dashscope`、`sounddevice`、`numpy`。底盘库 `Raspbot_Lib` 由小车系统提供。

## 怎么用

在 `test/` 里从上到下运行 Notebook。最后一个 Cell 出现按钮后，小车默认不动、也不听语音。

1. 点「启用语音控制」。
2. 说「小车跟随」，或直接点「启动跟随」。
3. 说「小麦出库」「小麦入库」或「开始扫描」。举单手转头扫码，**双手举起**结束（此时不拾音）。
4. 说「小麦小麦」提问，说「小麦再见」退出。没查到会自动更新知识库再答一次。
5. 「停止跟随」只停跟随；「关闭语音控制」会停车并停止监听。

| 说法 | 作用 |
|------|------|
| 上班打卡 / 打卡结束 | 人脸打卡，小车不动 |
| 小车跟随 / 停止跟随 | 人体跟随 |
| 开始自动巡检 / 停止巡检 | 循迹，约每 5 秒拍照发邮件 |
| 小麦出库 / 小麦入库 | 扫码后库存减一或加一（需先跟随） |
| 开始扫描 | 连续扫码（需先跟随） |
| 小麦小麦 / 小麦再见 | 进入或退出问答 |

巡检、扫码、出入库或知识库更新时，不能唤醒问答。跟随结束时会把本段扫码记录发邮件。

常用命令（都在 `test/` 下执行）：

```bash
python qr/init_db.py          # 用 qr/materials.json 建库
python qr/generate_qr.py      # 生成二维码到 qr/qr_labels/
python dify/test_dify.py      # 只测 Dify 文字问答
python crawler/demo_crawl.py  # 在电脑上试爬虫，不上传 Dify
```

## 目录

```text
warehouse_assistant/
├── project_demo/lib/          # 小车底盘。主程序用 McLumk_Wheel_Sports.py
└── test/
    ├── 最新人脸邮箱出入库dify爬虫.ipynb   # 主程序
    ├── 物料知识库_RAG版_完整.md           # 给 Dify 的知识库原文
    ├── load_project.py                    # 注册各模块路径
    ├── qr/          # 物料库、扫码、生成二维码
    ├── speech/      # 通义 TTS 播报
    ├── listen/      # 麦克风识别
    ├── stock/       # 出入库
    ├── dify/        # Dify 问答，以及和其他模式的互斥
    ├── crawler/     # 抓公开规格，写回 Markdown 并上传 Dify
    ├── mailer/      # 扫码报告和巡检照片邮件
    └── pid_lib/     # 巡检循迹 PID
```

各目录里，`*_config.py` 或 `config.py` 是配置，`*_api.py` 是给主程序调用的接口。生成文件不用提交：`qr/warehouse.db`、`qr/qr_labels/`、`speech/.speech_cache/`、`listen/.listen_cache/`。
