import unittest
from vllm_xlam_cpu_wheel import select, REV

class WheelSelect(unittest.TestCase):
    def test_exact_pinned_cpu_arch(self):
        path=f"/{REV}/vllm-0.1+g{REV[:9]}.cpu-cp38-abi3-manylinux_2_34_x86_64.whl"
        url=select(f'<a href="{path}#sha256=abc">wheel</a><a href="{path.replace("x86_64","aarch64")}">arm</a>')
        self.assertEqual(url,f"https://wheels.vllm.ai{path}#sha256=abc")
    def test_fail_closed_not_latest_or_cross_host(self):
        for html in ('<a href="https://pypi.org/latest.whl">bad</a>',
                     f'<a href="https://evil.example/{REV}/vllm-0.1+g{REV[:9]}.cpu-x86_64.whl">bad</a>',
                     f'<a href="/nightly/vllm-0.1+g{REV[:9]}.cpu-x86_64.whl">bad</a>'):
            with self.assertRaises(RuntimeError):
                select(html)
if __name__=="__main__":
    unittest.main()
