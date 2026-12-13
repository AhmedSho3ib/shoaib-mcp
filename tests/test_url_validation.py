import unittest

from utils.url_validation import validate_public_http_url


class PublicHttpUrlValidationTests(unittest.TestCase):
    def test_accepts_public_http_and_https_urls(self):
        urls = (
            "http://www.example.com/products/item",
            "https://shop.example.co.uk/search?q=keyboard",
            "https://bücher.de/products/item",
            "https://[2606:4700:4700::1111]/",
        )
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(validate_public_http_url(url), url)

    def test_rejects_unsupported_schemes_and_missing_hosts(self):
        urls = (
            "ftp://example.com/file",
            "file:///etc/passwd",
            "javascript:alert(1)",
            "https:///products/item",
            "http:example.com",
            "",
        )
        for url in urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    validate_public_http_url(url)

    def test_rejects_malformed_urls_and_embedded_credentials(self):
        urls = (
            "http://[::1",
            "https://example.com:invalid/",
            "https://example.com:/",
            "https://user:password@example.com/",
            "https://example.com:0/",
            "https://exa mple.com/",
        )
        for url in urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    validate_public_http_url(url)

    def test_rejects_local_private_link_local_and_reserved_destinations(self):
        urls = (
            "http://localhost/",
            "https://service.local/",
            "https://metadata.google.internal/",
            "http://127.0.0.1/",
            "http://10.0.0.1/",
            "http://192.168.1.1/",
            "http://169.254.169.254/latest/meta-data/",
            "http://[::1]/",
            "http://[fe80::1]/",
            "http://192.0.2.1/",
        )
        for url in urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    validate_public_http_url(url)

    def test_rejects_legacy_numeric_ip_formats(self):
        for hostname in ("127.1", "2130706433", "0x7f.0.0.1"):
            with self.subTest(hostname=hostname):
                with self.assertRaises(ValueError):
                    validate_public_http_url(f"http://{hostname}/")
