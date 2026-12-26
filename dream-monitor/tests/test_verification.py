"""Offline checks of manual signup handoff and read-only confirmation."""

import json
import unittest

import requests

from dmclient import ApiError, AuthExpired
from verification import MANUAL_MESSAGE, requires_verification, verified_signup_id


def http_error(status, body):
    response = requests.Response()
    response.status_code = status
    response.encoding = "utf-8"
    response._content = body if isinstance(body, bytes) else json.dumps(body).encode()
    return requests.HTTPError("mock error", response=response)


class VerificationTests(unittest.TestCase):
    def test_messages_and_wrappers(self):
        prompt = "请提交验证码计算结果"
        for value in (
            prompt, "报名失败，请先输入图形验证码！", "请提交 验证码 计算结果",
            "需要滑块验证", "请先完成滑块验证", "请拖动滑块完成验证", "请提交数字验证码",
            "需要人机验证", "图形验证失败", "请先通过安全验证", "数字验证未通过",
            "验证码计算结果错误", "报名未开始，请完成人机验证", "CAPTCHA required",
            "缺少验证码", "未提交验证码计算结果", "请提交 验 证 码 计算结果",
            ApiError("123", prompt),
            ApiError("123", "失败", {"actionSheet": {"content": prompt}}),
            ApiError("123", "", {"data": {"message": prompt}}),
            http_error(400, {"msg": prompt}),
            http_error(403, {"actionSheet": {"content": prompt}}),
            {"code": "100", "data": {"joinTip": prompt}},
            {"unableJoinReason": prompt}, {"tip": "需要验证码"}, {"msg": "验证码已过期"},
        ):
            with self.subTest(value=value):
                self.assertTrue(requires_verification(value))

    def test_explicit_flags_only(self):
        for key in ("needCaptcha", "isNeedVerifyCode", "captchaRequired",
                    "need_check_code", "requireVerificationCode", "showCaptcha"):
            for flag in (True, 1, "1", "true", " YES "):
                with self.subTest(key=key, flag=flag):
                    self.assertTrue(requires_verification({key: flag}))
            for flag in (False, None, 0, "0", "false", "no", "2", {}, []):
                with self.subTest(key=key, flag=flag):
                    self.assertFalse(requires_verification({key: flag}))
        self.assertTrue(requires_verification(ApiError("123", "", {"needCaptcha": True})))
        self.assertTrue(requires_verification(http_error(400, {"data": {"needCaptcha": True}})))

    def test_no_inference_from_form_content_or_unrelated_errors(self):
        prompt = "请提交验证码计算结果"
        for value in (
            None, "", 1, [], {}, "报名未开始", "验证码", "无需验证码", "不需要验证码",
            "验证码已通过", "验证通过", "报名资格验证失败", "验证码知识竞赛",
            "不需要完成人机验证", "无需进行安全验证", "captcha is not required",
            {"list": [{"title": prompt}]}, {"name": prompt, "description": prompt},
            {"actionSheet": "irrelevant"}, {"captcha": {"content": prompt}},
            {"verifyCode": "1234", "needVerify": True}, {"data": [{"msg": prompt}]},
            ValueError(prompt), ApiError("BADJSON", prompt), requests.HTTPError(prompt),
            http_error(503, b"not JSON"), http_error(500, None),
        ):
            with self.subTest(value=value):
                self.assertFalse(requires_verification(value))

    def test_priority(self):
        prompt = "请提交验证码计算结果"
        for code in ("429", "10004", "10005", "10007", "2000011", "2000166"):
            body = {"code": int(code), "msg": prompt, "data": {"needCaptcha": True}}
            with self.subTest(code=code):
                self.assertFalse(requires_verification(body))
                self.assertFalse(requires_verification(ApiError(code, prompt, body)))
                self.assertFalse(requires_verification(http_error(400, body)))
        self.assertFalse(requires_verification(AuthExpired("other", prompt)))
        for status in (401, 429):
            self.assertFalse(requires_verification(http_error(status, {"msg": prompt})))

    def test_message_is_fixed_and_actionable(self):
        for phrase in ("助手弹窗", "别在手机上登录到梦空间", "踢下线", "自动继续提交", "不会重复提交"):
            self.assertIn(phrase, MANUAL_MESSAGE)

    def test_personal_id_confirmed_only_for_matching_activity(self):
        for fields in ({}, {"id": 12}, {"activityId": " 12 "}, {"id": None}):
            with self.subTest(fields=fields):
                self.assertEqual(verified_signup_id({**fields, "signUpId": 45}, "12"), "45")
        self.assertEqual(verified_signup_id({"signUpId": " 0045 "}, 12), "0045")
        for fields in ({"id": "13"}, {"activityId": "13"}, {"id": 13, "activityId": 12}):
            with self.subTest(fields=fields):
                self.assertEqual(verified_signup_id({**fields, "signUpId": 45}, "12"), "")

    def test_invalid_ids_and_details(self):
        for sid in (None, "", "0", "000", "００１", "١", "²", True, False, -1, 0, 1.0,
                    "+1", "1.0", "1 2", "3" * 65, 10**5000, [], {}):
            with self.subTest(kind=type(sid).__name__):
                self.assertEqual(verified_signup_id({"signUpId": sid}, "test-1"), "")
        for detail in (None, [], {"injoin": True}, {"signupId": 55}, {"data": {"signUpId": 55}}):
            self.assertEqual(verified_signup_id(detail, "test-1"), "")
        self.assertEqual(verified_signup_id({"signUpId": 55}, " "), "")
        self.assertEqual(verified_signup_id({"activityId": 10**5000, "signUpId": 55}, "12"), "")
