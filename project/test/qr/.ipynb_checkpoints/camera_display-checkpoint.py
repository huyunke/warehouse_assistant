# -*- coding: utf-8 -*-
"""
Jupyter 摄像头显示工具。

inline 模式只刷新画面，不清除 Cell 里已 print 的扫描记录。
"""

import cv2

DISPLAY_INLINE = "inline"
DISPLAY_WINDOW = "window"

_inline_image = None


def reset_inline_display():
    """开始新一轮扫描前调用，重置画面显示区域。"""
    global _inline_image
    _inline_image = None


def show_frame(frame, mode=DISPLAY_INLINE, title=""):
    global _inline_image

    if mode == DISPLAY_WINDOW:
        cv2.imshow(title or "Camera", frame)
        cv2.waitKey(1)
        return

    try:
        from IPython.display import display
        import IPython.display as ipd
    except ImportError:
        cv2.imshow(title or "Camera", frame)
        cv2.waitKey(1)
        return

    ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    if not ok:
        return

    img = ipd.Image(data=buf.tobytes())
    if _inline_image is None:
        _inline_image = display(img, display_id=True)
    else:
        _inline_image.update(img)


def destroy_display(mode=DISPLAY_INLINE):
    reset_inline_display()
    if mode == DISPLAY_WINDOW:
        cv2.destroyAllWindows()


def open_camera(index=0, width=320, height=240):
    cap = cv2.VideoCapture(index)
    cap.set(3, width)
    cap.set(4, height)
    return cap
