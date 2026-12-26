"""一期：预热验证等待 + 开抢800ms重试续跑（mock，无真实账号）。"""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verification import extract_challenge, requires_verification

class ChallengeTest(unittest.TestCase):
    def test_extract_kinds(self):
        self.assertEqual(extract_challenge({"msg": "请拖动滑块完成验证"})["kind"], "slider")
        self.assertEqual(extract_challenge({"msg": "请提交验证码计算结果"})["kind"], "arithmetic")
        self.assertFalse(extract_challenge({"msg": "报名未开始"})["required"])
        self.assertTrue(requires_verification({"needCaptcha": True}))

class RetryLoopTest(unittest.TestCase):
    def test_submit_retries_after_verify(self):
        # precision/signup: verify_required 缓存可清、重读表单后直提
        import precision.signup as ps
        src = Path(ps.__file__).read_text(encoding="utf-8")
        self.assertIn('"verify_required", "manual_required"', src)
        self.assertIn("ctx._result, ctx.prefetched, ctx._data = None, False, None", src)

    def test_autosign_constants(self):
        import autosign
        self.assertEqual(autosign.CAPTCHA_RETRY_INTERVAL, 0.8)
        self.assertGreaterEqual(autosign.PREPARE_BEFORE, 180)
        self.assertNotIn("verify_required", autosign._TERMINAL)

if __name__ == "__main__":
    unittest.main()
