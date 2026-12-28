import hashlib
import unittest

from review import review_library


def archive(*objects):
    data = bytearray(b"!<arch>\n")
    for obj in objects:
        data.extend(b"object.o/".ljust(48) + str(len(obj)).encode().ljust(10) + bytes.fromhex("600a"))
        data.extend(obj)
        if len(obj) % 2:
            data.extend(b"\n")
    return bytes(data)


class ArchiveReview(unittest.TestCase):
    def test_exact_toolchain_member_only(self):
        home = b"/Users/runner"
        obj = bytes.fromhex("cffaedfe0c0000010000000001000000") + home + b"/.cargo/test"
        known = {hashlib.sha256(obj).digest()}
        self.assertEqual(review_library(archive(obj), "macos-arm64", home, None, known), 1)
        for changed in [obj + b"x", obj.replace(b"test", b"file")]:
            with self.assertRaises(ValueError):
                review_library(archive(changed), "macos-arm64", home, None, known)
        with self.assertRaises(ValueError):
            review_library(archive(obj), "macos-arm64", home, b"/Users/runner/.cargo", known)

    def test_architecture_and_framing(self):
        elf = b"\x7fELF\x02\x01" + bytes(10) + b"\x01\x00"
        arm = elf + b"\xb7\x00" + bytes(44)
        x64 = elf + b"\x3e\x00" + bytes(44)
        self.assertEqual(review_library(archive(arm), "linux-arm64"), 1)
        self.assertEqual(review_library(archive(x64), "linux-x86_64"), 1)
        for broken in [archive(arm, x64), archive(x64), archive(arm)[:-1], archive(), bytes(32)]:
            with self.assertRaises(ValueError):
                review_library(broken, "linux-arm64")
