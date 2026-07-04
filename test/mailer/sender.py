# -*- coding: utf-8 -*-
"""
纯发邮件，不依赖项目中任何其他模块。

快速测试（在 test/ 目录下）：
    python -c "from mailer.sender import test; test()"
"""

import smtplib
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.header import Header

from .config import EMAIL, PASSWORD


def send(subject, body="", to=None):
    """
    发送一封纯文本邮件。发件人和收件人默认都是 config.py 里的 EMAIL。

    参数:
        subject: 邮件主题
        body:    邮件正文（纯文本）
        to:      收件人邮箱，默认就是你自己的邮箱
    """
    to = to or EMAIL

    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = Header(subject, "utf-8")
    msg["From"] = EMAIL
    msg["To"] = to

    with smtplib.SMTP_SSL("smtp.qq.com", 465, timeout=15) as s:
        s.login(EMAIL, PASSWORD)
        s.sendmail(EMAIL, [to], msg.as_string())

    print(f"[邮件] 已发送 -> {to} | 主题: {subject}")
    return True


def send_image(subject, img_bytes, body="", to=None):
    """
    发送一封带 JPEG 图片附件的邮件。

    参数:
        subject:   邮件主题
        img_bytes: JPEG 图片的 bytes 数据
        body:      邮件正文（纯文本）
        to:        收件人邮箱，默认 = 发件人
    """
    if not EMAIL or not PASSWORD:
        raise RuntimeError("请在 mailer/config.py 配置 EMAIL 和 PASSWORD（QQ 邮箱授权码）")
    if not img_bytes:
        raise ValueError("图片数据为空，无法发送邮件")

    to = to or EMAIL

    msg = MIMEMultipart()
    msg["Subject"] = Header(subject, "utf-8")
    msg["From"] = EMAIL
    msg["To"] = to

    if body:
        msg.attach(MIMEText(body, "plain", "utf-8"))

    image = MIMEImage(img_bytes, _subtype="jpeg")
    image.add_header("Content-Disposition", "attachment", filename="obstacle.jpg")
    msg.attach(image)

    with smtplib.SMTP_SSL("smtp.qq.com", 465, timeout=15) as s:
        s.login(EMAIL, PASSWORD)
        s.sendmail(EMAIL, [to], msg.as_string())

    print(f"[邮件] 已发送图片 -> {to} | 主题: {subject}")
    return True


def test():
    """发一封测试邮件验证配置是否正确。"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    subject = f"慧储行者 · 测试 [{now}]"
    body = f"""
你好，

这封邮件来自慧储行者，SMTP 配置正确。

发送时间: {now}
"""
    send(subject=subject, body=body.strip())
    print("[邮件] 测试完成 ok")


if __name__ == "__main__":
    test()
