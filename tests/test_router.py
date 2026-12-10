"""Unit tests for file/directory loading, PNG dimension decoding, and mode/domain inference."""

from __future__ import annotations

import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from brutal_council.router import build_review_target, infer_domain, infer_mode


def _make_minimal_png(width: int, height: int) -> bytes:
    """Construct a tiny valid PNG header + IHDR + IEND for dimension testing."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IEND", b"")


class RouterTests(unittest.TestCase):
    def test_domain_and_mode_inference(self) -> None:
        self.assertEqual(infer_domain("const btn = <button className='rounded-2xl'>Hi</button>", Path("Card.tsx")), "ui_ux")
        self.assertEqual(infer_domain("def handler(): pass", Path("worker.py")), "code_pr")
        self.assertEqual(infer_domain("---\nname: x\n---", Path("SKILL.md")), "ai_prompts")
        self.assertEqual(infer_mode(None, ["A", "B", "C"], "options"), "FILTER")
        self.assertEqual(infer_mode(None, [], "6-month rollout migration plan"), "PREMORTEM")

    def test_build_target_from_directory_and_png(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Sample Project\nConcise spec.", encoding="utf-8")
            (root / "node_modules").mkdir()
            (root / "node_modules" / "ignored.js").write_text("x", encoding="utf-8")

            dir_target = build_review_target(str(root))
            self.assertIn("README.md", dir_target.content)
            self.assertNotIn("ignored.js", dir_target.content)

            png_path = root / "ui.png"
            png_path.write_bytes(_make_minimal_png(1440, 900))
            img_target = build_review_target(str(png_path))
            self.assertIsNotNone(img_target.image)
            assert img_target.image is not None
            self.assertEqual(img_target.image.width, 1440)
            self.assertEqual(img_target.image.height, 900)
            self.assertEqual(img_target.domain, "ui_ux")

    def test_missing_image_raises_cleanly(self) -> None:
        with self.assertRaises(FileNotFoundError):
            build_review_target("Sample copy", image_path="/does/not/exist.png")


if __name__ == "__main__":
    unittest.main()
