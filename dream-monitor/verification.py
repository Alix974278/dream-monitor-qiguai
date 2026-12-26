"""报名时只识别平台的人工验证要求，不读取题目或答案。"""

from __future__ import annotations

import re


MANUAL_MESSAGE = (
    "平台要求人工验证。请在助手弹窗里完成验证码（别在手机上登录到梦空间，会把助手踢下线），"
    "验证完助手会自动继续提交。助手不会重复提交。"
)
VERIFY_MESSAGE = (
    "需要你本人验证：请在助手弹窗里完成验证码（别在手机上登录到梦空间，会把助手踢下线）；"
    "验证完助手会自动继续提交。"
)

# Preserve the existing rate limit, session, already registered and full paths.
_PRIORITY_CODES = {"429", "10004", "10005", "10007", "2000011", "2000166"}
_PROMPT = re.compile(
    r"(?:请|(?<![不无])需要?|必须|缺少|未)(?:先|重新)?"
    r"(?:提交|填写|输入|提供|完成|校验|计算|获取)?(?:图形|图片|图像|算术|数学|数字|短信)?验证码"
    r"|验证码(?:的)?(?:计算结果|答案)?(?:不能为空|为空|未填写|未提交|错误|有误|不正确|无效|已?过期|已?失效|校验失败|验证失败)"
    r"|(?:请|(?<![不无])需要?|必须)先?(?:完成|进行|通过)?(?:人机|安全|滑块|图形|数字)验证"
    r"|(?:人机|滑块|图形|数字)验证(?:未通过|失败|已过期)"
    r"|请(?:先)?(?:拖动|滑动)滑块(?:完成|进行)?验证"
)
_EN_PROMPT = re.compile(r"\bcaptcha\s+(?:is\s+)?(?:required|invalid|expired)\b", re.IGNORECASE)
_FLAG = re.compile(
    r"(?:is)?(?:need|requires?)(?:captcha|verifycode|verificationcode|validatecode|checkcode)(?:flag)?"
    r"|(?:captcha|verifycode|verificationcode|validatecode|checkcode)(?:required|flag)"
    r"|(?:is|has|show|enable|open)?captcha"
)


def _prompt(value) -> bool:
    if not isinstance(value, str):
        return False
    return bool(_PROMPT.search("".join(value.split())) or _EN_PROMPT.search(value))


def _body(body, *, envelope: bool = True) -> bool:
    if not isinstance(body, dict):
        return _prompt(body)
    if str(body.get("code")) in _PRIORITY_CODES:
        return False
    sheet = body.get("actionSheet")
    if isinstance(sheet, dict) and _prompt(sheet.get("content")):
        return True
    if any(_prompt(body.get(key)) for key in
           ("msg", "message", "errorMsg", "tip", "joinTip", "unableJoinReason")):
        return True
    for key, value in body.items():
        if not isinstance(key, str) or not _FLAG.fullmatch(key.lower().replace("_", "")):
            continue
        if value is True or (type(value) is int and value == 1):
            return True
        if isinstance(value, str) and value.strip().lower() in {"1", "true", "yes"}:
            return True
    return envelope and _body(body.get("data"), envelope=False)


def requires_verification(value) -> bool:
    """Inspect only the signup envelope and its direct data, never arbitrary form fields."""
    if isinstance(value, BaseException):
        # Import locally so the client can also use this helper.
        from dmclient import ApiError, AuthExpired

        if isinstance(value, ApiError):
            if isinstance(value, AuthExpired) or str(value.code) in _PRIORITY_CODES:
                return False
            if value.code == "BADJSON":
                return False
            if _prompt(value.msg):
                return True
            value = value.payload
        else:
            response = getattr(value, "response", None)
            if response is None or getattr(response, "status_code", None) in (401, 429):
                return False
            try:
                value = response.json()
            except (AttributeError, ValueError, RecursionError):
                return False
    return _body(value)


def _activity_id(value) -> str:
    if isinstance(value, str):
        return value.strip()
    if type(value) is int and 0 <= value < 10**64:
        return str(value)
    return ""


def verified_signup_id(detail, aid) -> str:
    """Accept only a positive personal signUpId from a matching activity detail."""
    expected = _activity_id(aid)
    if not isinstance(detail, dict) or not expected:
        return ""
    for key in ("activityId", "id"):
        value = detail.get(key)
        if value is None or (isinstance(value, str) and not value.strip()):
            continue
        if _activity_id(value) != expected:
            return ""
    sid = detail.get("signUpId")
    if type(sid) is int:
        return str(sid) if 0 < sid < 10**64 else ""
    if isinstance(sid, str):
        sid = sid.strip()
        if 0 < len(sid) <= 64 and sid.isascii() and sid.isdigit() and sid.strip("0"):
            return sid
    return ""


def extract_challenge(value) -> dict:
    """归一化验证码信号，只返回类别/来源，绝不回传题目、答案或 token。"""
    if not requires_verification(value):
        return {"required": False, "kind": "", "source": ""}
    text = ""
    source = "prompt"
    body = value
    if isinstance(value, BaseException):
        text = str(getattr(value, "msg", "") or "")
        body = getattr(value, "payload", None)
        source = "exception"
    if isinstance(body, dict):
        for key in ("msg", "message", "errorMsg", "tip", "joinTip", "unableJoinReason"):
            if isinstance(body.get(key), str):
                text += " " + body[key]
        data = body.get("data")
        if isinstance(data, dict):
            for key in ("msg", "message", "errorMsg", "tip"):
                if isinstance(data.get(key), str):
                    text += " " + data[key]
        if any(isinstance(k, str) and _FLAG.fullmatch(k.lower().replace("_", ""))
               for k in body):
            source = "flag"
    # 易盾/算术字段实证：info 下发 openCaptcha+captchaId，或 needCaptcha。
    data = body.get("data") if isinstance(body, dict) else None
    merged = {}
    if isinstance(data, dict): merged.update(data)
    if isinstance(body, dict): merged.update({k:v for k,v in body.items() if k!="data"})
    captcha_id = str(merged.get("captchaId") or merged.get("captcha_id") or "")[:128]
    if merged.get("openCaptcha") in (True,1,"1","true") or captcha_id:
        return {"required": True, "kind": "yidun", "source": "info", "captcha_id": captcha_id}
    if merged.get("needCaptcha") in (True,1,"1","true"):
        q = str(merged.get("captchaQuestion") or merged.get("question") or "")[:200]
        return {"required": True, "kind": "arithmetic", "source": "info", "captcha_id": captcha_id, "question": q}
    kind = "human"
    for name, words in (("slider", ("滑块", "拖动", "滑动")),
                        ("arithmetic", ("算术", "数学", "计算结果")),
                        ("image_text", ("图形", "图片", "图像")),
                        ("sms", ("短信",)),
                        ("point_select", ("点选", "点击"))):
        if any(w in text for w in words):
            kind = name
            break
    return {"required": True, "kind": kind, "source": source, "captcha_id": captcha_id}


def challenge_from_info(info) -> dict:
    """从 signup/info 提取内嵌验证所需信息（captchaId/题面），无验证返回 required=False。"""
    ch = extract_challenge(info)
    if ch.get("required"):
        return ch
    data = info.get("data") if isinstance(info, dict) else None
    merged = {}
    if isinstance(data, dict): merged.update(data)
    if isinstance(info, dict): merged.update({k:v for k,v in info.items() if k!="data"})
    cid = str(merged.get("captchaId") or "")[:128]
    if cid or merged.get("openCaptcha") in (True,1,"1","true"):
        return {"required": True, "kind": "yidun", "source": "info", "captcha_id": cid}
    if merged.get("needCaptcha") in (True,1,"1","true"):
        return {"required": True, "kind": "arithmetic", "source": "info", "captcha_id": cid,
                "question": str(merged.get("captchaQuestion") or merged.get("question") or "")[:200]}
    return {"required": False, "kind": "", "source": "", "captcha_id": ""}
