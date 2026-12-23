import unittest

from silverledger.direct_crypto import (
    CryptoError,
    aes_cbc_decrypt,
    aes_cbc_encrypt,
    aes_decrypt_block,
    aes_encrypt_block,
    aes_gcm_decrypt,
    aes_gcm_encrypt,
    derive_ticket_key,
    p256_point_from_spki,
    p256_scalar_mult,
    p256_shared_secret,
)


class AesBlockTests(unittest.TestCase):
    def test_fips_197_block_vectors_for_all_key_sizes(self):
        plain = bytes.fromhex("00112233445566778899aabbccddeeff")
        vectors = {
            16: ("000102030405060708090a0b0c0d0e0f", "69c4e0d86a7b0430d8cdb78070b4c55a"),
            24: ("000102030405060708090a0b0c0d0e0f1011121314151617", "dda97ca4864cdfe06eaf70a0ec0d7191"),
            32: ("000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f", "8ea2b7ca516745bfeafc49904b496089"),
        }
        for size, (key_hex, expected_hex) in vectors.items():
            with self.subTest(size=size):
                key = bytes.fromhex(key_hex)
                self.assertEqual(aes_encrypt_block(key, plain).hex(), expected_hex)
                self.assertEqual(aes_decrypt_block(key, bytes.fromhex(expected_hex)), plain)

    def test_cbc_round_trip_and_padding_error(self):
        key = bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c")
        iv = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
        plaintext = b"silver-palace-record" * 3
        encrypted = aes_cbc_encrypt(key, iv, plaintext)
        self.assertEqual(aes_cbc_decrypt(key, iv, encrypted), plaintext)
        tampered = encrypted[:-1] + bytes([encrypted[-1] ^ 1])
        with self.assertRaises(CryptoError):
            aes_cbc_decrypt(key, iv, tampered)


class AesGcmTests(unittest.TestCase):
    def test_nist_standard_vector(self):
        key = bytes(16)
        nonce = bytes(12)
        plaintext = bytes(16)
        encrypted = aes_gcm_encrypt(key, nonce, plaintext)
        self.assertEqual(encrypted[:-16].hex(), "0388dace60b6a392f328c2b971b2fe78")
        self.assertEqual(encrypted[-16:].hex(), "ab6e47d42cec13bdf53a67b21257bddf")
        self.assertEqual(aes_gcm_decrypt(key, nonce, encrypted), plaintext)

    def test_key_sizes_and_aad_match_java_reference(self):
        # 由 JDK 21 的 SunJCE AES/GCM/NoPadding 对同一输入独立生成，覆盖三种 AES 密钥长度和 AAD。
        expected = {
            16: (
                "936da5cd621ef15343db6b813aae7e07a33708f547f8ebe1fe38eb360859bc73"
                "a585f9d4d0a591c468dd23cceca4f9bdfcae26c330b2004c167748e9967128db",
                "b717bc7cd28005b867a46e7447b96647",
            ),
            24: (
                "e6f820989dbccf09d83ad689f3a4d27f1e8e21182cb440a967467123d18b3f43"
                "f755d5523e792b2cdb8e3b4f58bf52474eebe857b274f8dd7a1ded94e4934838",
                "8e60eb3dfb86b90098a32310258583c0",
            ),
            32: (
                "4703d418c1e0c41c85489d80bde4766293c79527e46e496b207eff9e01741ead"
                "21318cdf8be434bf5c8d55c6a4aa0617de6852be6ee395ed07ae102224decbd1",
                "c589e8f83ec03c11a0c5d5a1c7476798",
            ),
        }
        for size, (cipher_hex, tag_hex) in expected.items():
            with self.subTest(size=size):
                key = bytes(range(size))
                nonce = bytes(range(12))
                plaintext = bytes(range(64))
                aad = bytes(255 - index for index in range(20))
                encrypted = aes_gcm_encrypt(key, nonce, plaintext, aad)
                self.assertEqual(encrypted[:-16].hex(), cipher_hex)
                self.assertEqual(encrypted[-16:].hex(), tag_hex)
                self.assertEqual(aes_gcm_decrypt(key, nonce, encrypted, aad), plaintext)

    def test_tampered_tag_or_aad_is_rejected(self):
        key = bytes(range(32))
        nonce = bytes(range(12))
        encrypted = aes_gcm_encrypt(key, nonce, b"ticket", b"metadata")
        with self.assertRaises(CryptoError):
            aes_gcm_decrypt(key, nonce, encrypted[:-1] + bytes([encrypted[-1] ^ 1]), b"metadata")
        with self.assertRaises(CryptoError):
            aes_gcm_decrypt(key, nonce, encrypted, b"other")


class P256Tests(unittest.TestCase):
    def test_known_point_and_invalid_spki(self):
        point = p256_scalar_mult(2)
        self.assertEqual(point[0], 0x7CF27B188D034F7E8A52380304B51AC3C08969E277F21B35A60B48FC47669978)
        self.assertEqual(point[1], 0x07775510DB8ED040293D9AC69F7430DBBA7DADE63CE982299E04B79D227873D1)
        with self.assertRaises(CryptoError):
            p256_point_from_spki("not-a-spki")
        with self.assertRaises(CryptoError):
            p256_scalar_mult(1, (1, 1))

    def test_ecdh_matches_java_reference(self):
        scalar = int("0088676f7875b80cbaca1072a4fd9292ff433d8c58aa45663fd8db9d068bef2d2d", 16)
        public_a = "MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEgU5/91daKLsPX8S+e/esYZ7uGJ86FOLIMBbXd9s8y6MrkkdbAhx9cc86XeB1FehSbTUAmAu/qqeZ6KpCwPvksQ=="
        public_b = "MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEhvn8IX/xkr+ggO4WfmkVtlQI2eGS0h9PBmUSQAi1l3vrml6DBsp7/CBlCW8xN6S7r5bomyvEYta9wVTPxGza+g=="
        self.assertEqual(p256_scalar_mult(scalar), p256_point_from_spki(public_a))
        expected = "abdc95a378664bbdb0c8e886ddc12412976bbd43b6c7a8be937db840f1d5f46d"
        self.assertEqual(p256_shared_secret(scalar, public_b).hex(), expected)
        self.assertEqual(derive_ticket_key(scalar, public_b).hex(), __import__("hashlib").sha256(bytes.fromhex(expected)).hexdigest())


if __name__ == "__main__":
    unittest.main()
